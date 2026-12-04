"""File/command interface for a real LLM controller, with exact replay.

The bridge never labels a scripted policy as an LLM. It does not require a
particular model provider: an interactive controller can exchange JSON files,
or a user-supplied command can read a packet on stdin and return JSON on stdout.
Only public/ is intended for the controller. private/ belongs to the evaluator.
This separation is a protocol convention, not an OS access-control sandbox.
"""

from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import shlex
import subprocess
import time

from .reflective_agent import advance, canonical, digest, initialize, public_episode, public_packet, public_summary
from .reflective_models import make_registry
from .reflective_world import ReflectiveWorld


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON constant")))


def _stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _publish(session: Path, state: dict) -> dict:
    packet = public_packet(state)
    write_json(session / "public" / "request.json", packet)
    write_json(session / "public" / "episode.json", public_episode(state))
    if packet["done"]:
        write_json(session / "private" / "evaluation.json", ReflectiveWorld.from_snapshot(state["world"]).evaluation())
    return packet


def start_session(session: Path, trial_id: str, agent_id: str, *, provider: str = "external_controller") -> dict:
    from .reflective_experiments import make_trials
    session = session.resolve()
    if session.exists() and any(session.iterdir()):
        raise ValueError("session directory is not empty; choose a new directory")
    matches = [trial for trial in make_trials() if trial["trial_id"] == trial_id]
    if len(matches) != 1:
        raise ValueError("unknown or ambiguous trial")
    trial = matches[0]
    registry = make_registry(agent_id, unit_cost=trial["initial_unit_cost"], demand=trial["initial_demand"])
    state = initialize(trial["case"], agent_id=agent_id, registry=registry, initial_evidence=trial["initial_evidence"])
    write_json(session / "private" / "initial_state.json", state)
    write_json(session / "private" / "state.json", state)
    write_json(session / "private" / "session_metadata.json", {
        "trial_id": trial_id, "agent_id": agent_id, "created_at": _stamp(),
        "provider": provider,
        "provider_scope": "Externally supplied controller identity; inspect raw decisions and the execution record for provenance.",
        "llm_tokens": None, "llm_cost_usd": None,
        "usage_note": "Token usage and pure inference latency are not exposed by a file bridge. No estimate is substituted.",
    })
    packet = _publish(session, state)
    return {"session": str(session), "request": str(session / "public" / "request.json"),
            "packet_id": packet["packet_id"], "done": False}


def step_session(session: Path, decision_file: Path, *, provider: str = "external_controller", actor: str | None = None) -> dict:
    session = session.resolve()
    state_path = session / "private" / "state.json"
    state = read_json(state_path)
    packet = public_packet(state)
    if packet["done"]:
        raise ValueError("episode has already finished")
    raw_bytes = decision_file.read_bytes()
    raw = raw_bytes.decode("utf-8")
    if len(raw_bytes) > 64000:
        raise ValueError("raw decision file exceeds 64KB")
    attempt_index = len(state["attempts"])
    attempt_dir = session / "transcript" / f"attempt-{attempt_index:03d}"
    attempt_dir.mkdir(parents=True, exist_ok=False)
    write_json(attempt_dir / "request.json", packet)
    (attempt_dir / "response.txt").write_bytes(raw_bytes)
    source = {
        "kind": provider, "actor": actor,
        "request_sha256": digest(packet),
        "raw_response_sha256": __import__("hashlib").sha256(raw_bytes).hexdigest(),
        "received_at": _stamp(),
        "elapsed_since_request_written_seconds": max(0.0, time.time() - (session / "public" / "request.json").stat().st_mtime),
        "llm_tokens": None,
    }
    attempt = {"attempt_index": attempt_index, "decision_index": len(state["events"]),
               "packet_id": packet["packet_id"], "source": source}
    try:
        decision = json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON constant")))
        attempt["status"] = "accepted"
        before = copy.deepcopy(state)
        before["attempts"].append(copy.deepcopy(attempt))
        updated = advance(before, decision, source=source)
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        attempt["status"] = "rejected"
        attempt["error"] = str(exc)
        state["attempts"].append(attempt)
        write_json(state_path, state)
        write_json(attempt_dir / "metadata.json", attempt)
        write_json(session / "public" / "episode.json", public_episode(state))
        error = {"accepted": False, "error": str(exc), "attempt_index": attempt_index,
                 "unchanged_packet_id": packet["packet_id"], "done": False}
        write_json(session / "public" / "last_result.json", error)
        return error
    write_json(attempt_dir / "metadata.json", attempt)
    write_json(attempt_dir / "decision.json", decision)
    write_json(state_path, updated)
    next_packet = _publish(session, updated)
    result = {"accepted": True, "decision_index": len(updated["events"]) - 1,
              "action": decision["action"], "done": next_packet["done"],
              "receipt": updated["events"][-1]["receipt"],
              "model_refs": updated["events"][-1]["model_refs_after"],
              "next_request": str(session / "public" / "request.json")}
    if next_packet["done"]:
        result["summary"] = public_summary(updated)
    else:
        result["next_packet_id"] = next_packet["packet_id"]
    write_json(session / "public" / "last_result.json", result)
    return result


def replay_session(session: Path) -> dict:
    """Replay recorded decisions, verify every public request, and compare output.

    This is deterministic replay of observed LLM responses, not a second fresh
    LLM run and not evidence that the LLM will answer identically next time.
    """
    session = session.resolve()
    state = read_json(session / "private" / "initial_state.json")
    checked = 0
    rejected = 0
    for directory in sorted((session / "transcript").glob("attempt-*")):
        meta = read_json(directory / "metadata.json")
        recorded_packet = read_json(directory / "request.json")
        current = public_packet(state)
        if canonical(current) != canonical(recorded_packet):
            raise ValueError(f"replay input mismatch at attempt {meta['attempt_index']}")
        raw_bytes = (directory / "response.txt").read_bytes()
        raw = raw_bytes.decode("utf-8")
        if __import__("hashlib").sha256(raw_bytes).hexdigest() != meta["source"]["raw_response_sha256"]:
            raise ValueError("raw response checksum mismatch")
        if meta["status"] == "rejected":
            state["attempts"].append(copy.deepcopy(meta))
            rejected += 1
            continue
        decision = read_json(directory / "decision.json")
        if canonical(json.loads(raw)) != canonical(decision):
            raise ValueError("recorded decision is not the original response")
        state["attempts"].append(copy.deepcopy(meta))
        state = advance(state, decision, source=meta["source"])
        checked += 1
    expected = read_json(session / "public" / "episode.json")
    actual = public_episode(state)
    if canonical(actual) != canonical(expected):
        raise ValueError("replay public episode differs from original")
    return {"matched": True, "decisions_checked": checked, "rejected_attempts_preserved": rejected,
            "episode_sha256": digest(actual), "summary": public_summary(state)}


def command_session(session: Path, command: str, *, provider: str = "command_controller", timeout: float = 60) -> dict:
    """Run an external provider program with public JSON stdin / JSON stdout.

    No shell is used. Credentials can remain in the provider command's inherited
    environment and are never inserted into packets. The command is responsible
    for making a real provider call; the bridge records its response unchanged.
    """
    arguments = shlex.split(command)
    if not arguments:
        raise ValueError("controller command is empty")
    attempts_for_packet = 0
    while True:
        packet = read_json(session / "public" / "request.json")
        if packet["done"]:
            return packet["public_summary"]
        result = subprocess.run(arguments, input=canonical(packet), text=True,
                                capture_output=True, timeout=timeout, check=False)
        if result.returncode:
            raise ValueError(f"controller command failed with exit code {result.returncode}; stderr withheld to avoid exposing provider secrets")
        response_file = session / "responses" / f"command-{len(list((session / 'transcript').glob('attempt-*'))):03d}.json"
        response_file.parent.mkdir(parents=True, exist_ok=True)
        response_file.write_text(result.stdout, encoding="utf-8")
        outcome = step_session(session, response_file, provider=provider)
        attempts_for_packet = 0 if outcome["accepted"] else attempts_for_packet + 1
        if attempts_for_packet >= 3:
            raise ValueError("controller returned three invalid decisions for the same public packet")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    start = sub.add_parser("start", help="Evaluator: initialize a new isolated session")
    start.add_argument("--trial", required=True)
    start.add_argument("--session", type=Path, required=True)
    start.add_argument("--agent-id", default="agent-001")
    start.add_argument("--provider", default="external_controller")
    step = sub.add_parser("step", help="Controller: submit one public JSON decision")
    step.add_argument("--session", type=Path, required=True)
    step.add_argument("--decision", type=Path, required=True)
    step.add_argument("--provider", default="external_controller")
    step.add_argument("--actor")
    replay = sub.add_parser("replay", help="Evaluator: verify recorded-decision replay")
    replay.add_argument("--session", type=Path, required=True)
    command = sub.add_parser("command", help="Use a real provider adapter command")
    command.add_argument("--session", type=Path, required=True)
    command.add_argument("--command", required=True)
    command.add_argument("--provider", default="command_controller")
    args = parser.parse_args()
    try:
        if args.operation == "start":
            result = start_session(args.session, args.trial, args.agent_id, provider=args.provider)
        elif args.operation == "step":
            result = step_session(args.session, args.decision, provider=args.provider, actor=args.actor)
        elif args.operation == "replay":
            result = replay_session(args.session)
        else:
            result = command_session(args.session, args.command, provider=args.provider)
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"error": str(exc), "completed": False}))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
