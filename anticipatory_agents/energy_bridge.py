"""File/command interface for live energy-agent decisions and exact replay."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import time

from .energy_agent import new_state, packet, apply_decision, public_episode, history, canonical, digest, summary
from .energy_data import load_trace


ROOT = Path(__file__).resolve().parents[1]


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=lambda s: (_ for _ in ()).throw(ValueError("Nonfinite JSON constant: " + s)))


def _publish(session, state, result=None):
    write_json(session / "private/evaluation.json", summary(state, evaluator=True))
    write_json(session / "public/request.json", packet(state))
    write_json(session / "public/observations.json", history(state))
    write_json(session / "public/episode.json", public_episode(state))
    if result is not None:
        write_json(session / "public/last_result.json", result)


def start(session, *, representation="reflective", assessment="consistent", days=7,
          agent_id="energy-agent", provider="unspecified", rows=None):
    session = Path(session)
    if (session / "private/initial_state.json").exists():
        raise ValueError("session already exists; choose a new path")
    if rows is None:
        rows = load_trace(ROOT / "data/energy/trace.csv")
    state = new_state(rows, representation=representation, assessment_condition=assessment,
                      days=days, agent_id=agent_id)
    for name in ("public", "private", "responses", "transcript"):
        (session / name).mkdir(parents=True, exist_ok=True)
    write_json(session / "private/initial_state.json", state)
    write_json(session / "private/state.json", state)
    write_json(session / "private/session_metadata.json", {"provider": provider,
               "representation": representation, "assessment_condition": assessment,
               "days": days, "source_trace_sha256": digest(rows),
               "is_security_sandbox": False, "pure_inference_latency_measured": False,
               "token_usage_measured": False})
    _publish(session, state)
    return {"session": str(session), "public_request": str(session / "public/request.json"),
            "done": False, "packet_id": packet(state)["packet_id"]}


def _apply_raw(state, raw):
    try:
        decision = json.loads(raw.decode("utf-8"), parse_constant=lambda s: (_ for _ in ()).throw(ValueError("Nonfinite JSON constant: " + s)))
        updated, result = apply_decision(state, decision)
        return updated, {"accepted": True, "result": result}, decision
    except (ValueError, TypeError, KeyError, UnicodeError, OverflowError) as error:
        updated = copy.deepcopy(state)
        rejected = {"at_decision": state["decision_index"], "error": str(error),
                    "response_sha256": hashlib.sha256(raw).hexdigest()}
        updated["invalid_decisions"].append(rejected)
        return updated, {"accepted": False, "error": str(error)}, None


def step(session, decision_path, *, provider="unspecified"):
    session = Path(session)
    state = read_json(session / "private/state.json")
    request = packet(state)
    if request["done"]:
        raise ValueError("episode already ended")
    raw = Path(decision_path).read_bytes()
    number = len(list((session / "transcript").glob("attempt-*")))
    attempt = session / "transcript" / f"attempt-{number:03d}"
    attempt.mkdir()
    write_json(attempt / "request.json", request)
    (attempt / "response.txt").write_bytes(raw)
    updated, result, decision = _apply_raw(state, raw)
    if decision is not None:
        write_json(attempt / "decision.json", decision)
    metadata = {"provider": provider, "accepted": result["accepted"],
                "request_sha256": digest(request), "response_sha256": hashlib.sha256(raw).hexdigest(),
                "post_episode_sha256": digest(public_episode(updated)), "tokens": None,
                "pure_inference_latency_seconds": None, "recorded_at_unix": time.time()}
    write_json(attempt / "metadata.json", metadata)
    write_json(attempt / "result.json", result)
    write_json(session / "private/state.json", updated)
    _publish(session, updated, result)
    return {"accepted": result["accepted"], "done": updated["cursor"] >= updated["stop"],
            "error": result.get("error"), "summary": public_episode(updated)["summary"],
            "public_request": str(session / "public/request.json")}


def replay(session):
    session = Path(session)
    state = read_json(session / "private/initial_state.json")
    mismatches = []
    accepted = rejected = 0
    for attempt in sorted((session / "transcript").glob("attempt-*")):
        request = packet(state)
        saved_request = read_json(attempt / "request.json")
        metadata = read_json(attempt / "metadata.json")
        raw = (attempt / "response.txt").read_bytes()
        if request != saved_request or digest(request) != metadata["request_sha256"]:
            mismatches.append(str(attempt.name) + ":request")
        if hashlib.sha256(raw).hexdigest() != metadata["response_sha256"]:
            mismatches.append(str(attempt.name) + ":response_hash")
        state, result, decision = _apply_raw(state, raw)
        if result != read_json(attempt / "result.json"):
            mismatches.append(str(attempt.name) + ":result")
        if decision is not None and decision != read_json(attempt / "decision.json"):
            mismatches.append(str(attempt.name) + ":decision")
        if digest(public_episode(state)) != metadata["post_episode_sha256"]:
            mismatches.append(str(attempt.name) + ":state")
        accepted += int(result["accepted"])
        rejected += int(not result["accepted"])
    if public_episode(state) != read_json(session / "public/episode.json"):
        mismatches.append("final_public_episode")
    if state != read_json(session / "private/state.json"):
        mismatches.append("final_private_state")
    if summary(state, evaluator=True) != read_json(session / "private/evaluation.json"):
        mismatches.append("final_private_evaluation")
    return {"matched": not mismatches, "accepted_decisions": accepted,
            "rejected_decisions": rejected, "mismatches": mismatches,
            "fresh_llm_inference": False, "episode_sha256": digest(public_episode(state))}


def command(session, command_text, *, provider="external_command", max_invalid=3):
    session = Path(session)
    consecutive_invalid = 0
    while True:
        request = read_json(session / "public/request.json")
        if request["done"]:
            return {"done": True, "summary": request["summary"]}
        process = subprocess.run(shlex.split(command_text), input=canonical(request).encode(),
                                 capture_output=True, check=False, timeout=60)
        if process.returncode:
            raise RuntimeError("Controller command failed; stderr was not copied into the public transcript")
        response = session / "responses" / f"command-{len(list((session/'transcript').glob('attempt-*'))):03d}.json"
        response.write_bytes(process.stdout)
        result = step(session, response, provider=provider)
        consecutive_invalid = 0 if result["accepted"] else consecutive_invalid + 1
        if consecutive_invalid >= max_invalid:
            raise RuntimeError("Controller repeatedly returned invalid decisions; episode retained for inspection")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    begin = sub.add_parser("start")
    begin.add_argument("--session", type=Path, required=True)
    begin.add_argument("--representation", choices=("history", "reflective"), default="reflective")
    begin.add_argument("--assessment", choices=("consistent", "stale"), default="consistent")
    begin.add_argument("--days", type=int, default=7)
    begin.add_argument("--agent-id", default="energy-agent")
    begin.add_argument("--provider", default="unspecified")
    advance = sub.add_parser("step")
    advance.add_argument("--session", type=Path, required=True)
    advance.add_argument("--decision", type=Path, required=True)
    advance.add_argument("--provider", default="unspecified")
    again = sub.add_parser("replay")
    again.add_argument("--session", type=Path, required=True)
    external = sub.add_parser("command")
    external.add_argument("--session", type=Path, required=True)
    external.add_argument("--command", required=True)
    external.add_argument("--provider", default="external_command")
    args = parser.parse_args()
    if args.mode == "start":
        result = start(args.session, representation=args.representation, assessment=args.assessment,
                       days=args.days, agent_id=args.agent_id, provider=args.provider)
    elif args.mode == "step":
        result = step(args.session, args.decision, provider=args.provider)
    elif args.mode == "replay":
        result = replay(args.session)
    else:
        result = command(args.session, args.command, provider=args.provider)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
