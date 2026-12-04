#!/usr/bin/env python3
"""Prepare and evaluate the frozen V0.11 pilot; external LLM actors supply dialogue.

This program never generates conversation. `start` prepares the four prescribed
sessions; independent actors operate their role-specific bridge. `collect`
requires every session to have ended and exports only spoken text for a fresh
blinded judge. `judge` validates a separately authored judgment and computes
descriptive results. Replay injects recorded inputs; it does not rerun inference.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents import conversation_agent as domain
from anticipatory_agents import conversation_bridge as bridge
from anticipatory_agents.conversation_evaluation import blind_transcripts, evaluate_episodes
from anticipatory_agents.serialization import digest, read_json, write_json
from freeze_conversation import require_verified

LIVE = ROOT / "live-conversation-v0.11"
OUTPUT = ROOT / "results-v0.11"
BLIND = OUTPUT / "blind-judge/input.json"


def now():
    return datetime.now(timezone.utc).isoformat()


def relative(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def protocol():
    return read_json(ROOT / "experiments/conversation_protocol.json")


def start():
    frozen = require_verified()
    plan = protocol()
    prepared = []
    for item in plan["sessions"]:
        session = LIVE / item["id"]
        state_file = session / "private/state.json"
        if session.exists():
            if not state_file.is_file():
                raise ValueError("An incomplete existing session needs inspection: " + str(session))
            state = read_json(state_file)
            if state["mode"] != item["mode"] or state["case"]["scenario"] != item["scenario"]:
                raise ValueError("Existing session differs from the frozen assignment")
            checked = bridge.replay(session)
            if not checked["matched"]:
                raise ValueError("Existing session cannot be resumed: " + json.dumps(checked))
            created = False
        else:
            bridge.start(session, scenario=item["scenario"], mode=item["mode"],
                         overrides=plan["budgets"],
                         provider="Fresh separate LLM actor contexts operated through collaboration")
            for role in ("controller", "partner"):
                (session / "responses" / role).mkdir(parents=True, exist_ok=True)
                directory = "public" if role == "controller" else "partner"
                source = ROOT / ("docs/CONVERSATION_" + role.upper() + "_INSTRUCTIONS.txt")
                shutil.copyfile(source, session / directory / "actor-instructions.txt")
            created = True
        prepared.append({"session_id": item["id"], "path": relative(session), "created": created})
    return {"schema": "conversation-pilot-preparation-v0.11", "freeze": frozen,
            "sessions": prepared, "fresh_inference_performed_by_this_command": False}


def collect_data():
    frozen = require_verified()
    states, episodes, aliases = {}, {}, {}
    for item in protocol()["sessions"]:
        identifier = item["id"]
        session = LIVE / identifier
        state_path = session / "private/state.json"
        state = read_json(state_path)
        if state["mode"] != item["mode"] or state["case"]["scenario"] != item["scenario"]:
            raise ValueError("Session assignment mismatch: " + identifier)
        if not domain.done(state) or state["pending"] is not None:
            raise ValueError("Conversation has not ended: " + identifier)
        replay = bridge.replay(session)
        if not replay["matched"]:
            raise ValueError("Conversation replay failed: " + json.dumps(replay))
        states[identifier] = state
        aliases[identifier] = item["judge_id"]
        episodes[identifier] = {"scenario": item["scenario"], "mode": item["mode"],
                                "state_path": relative(state_path),
                                "summary": domain.summary(state), "replay": replay}
    return states, aliases, episodes, frozen


def collect():
    states, aliases, episodes, frozen = collect_data()
    judge_input = blind_transcripts(states, aliases)
    if BLIND.exists() and read_json(BLIND) != judge_input:
        raise ValueError("Previously exported blind transcript changed; refusing to replace it")
    if not BLIND.exists():
        write_json(BLIND, judge_input)
    result = {"schema": "conversation-pilot-collection-v0.11", "collected_at_utc": now(),
              "episodes": episodes, "freeze": frozen, "blind_input_path": relative(BLIND),
              "blind_input_sha256": digest(judge_input), "aliases": aliases,
              "blinded_judgment_required": True}
    write_json(OUTPUT / "conversation-collection.json", result)
    return {"completed_episodes": len(episodes), "blind_input_path": str(BLIND),
            "exact_replay_checks": sum(e["replay"]["exact_checks"] for e in episodes.values()),
            "completed_exchanges": sum(e["summary"]["completed_exchanges"] for e in episodes.values()),
            "freeze_matched": frozen["matched"]}


def judge(response_path):
    states, aliases, episodes, frozen = collect_data()
    judge_input = blind_transcripts(states, aliases)
    if not BLIND.exists() or read_json(BLIND) != judge_input:
        raise ValueError("Run collect before handing the transcript to the judge")
    source = Path(response_path).resolve()
    raw = source.read_bytes()
    judgment = json.loads(raw)
    evaluation = evaluate_episodes(states, aliases, judgment)
    target = OUTPUT / "blind-judge/judgment.json"
    if target.exists() and target.read_bytes() != raw:
        raise ValueError("A different accepted judgment already exists; refusing replacement")
    if not target.exists():
        target.write_bytes(raw)
    result = {"schema": "conversation-pilot-results-v0.11", "evaluated_at_utc": now(),
              "protocol_path": "experiments/conversation_protocol.json", "freeze": frozen,
              "episodes": episodes, "evaluations": evaluation,
              "blind_input_path": relative(BLIND), "blind_input_sha256": digest(judge_input),
              "judgment_path": relative(target),
              "judgment_raw_sha256": hashlib.sha256(raw).hexdigest(),
              "all_replays_matched": all(e["replay"]["matched"] for e in episodes.values()),
              "total_exchanges": sum(e["summary"]["completed_exchanges"] for e in episodes.values()),
              "total_rejected_submissions": sum(e["replay"]["rejected_submissions"] for e in episodes.values()),
              "exact_replay_checks": sum(e["replay"]["exact_checks"] for e in episodes.values())}
    write_json(OUTPUT / "conversation-pilot.json", result)
    return {key: result[key] for key in ("schema", "total_exchanges", "total_rejected_submissions",
                                         "all_replays_matched", "exact_replay_checks")}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("start")
    sub.add_parser("collect")
    evaluate = sub.add_parser("judge")
    evaluate.add_argument("--response", type=Path, required=True)
    args = parser.parse_args(argv)
    result = start() if args.command == "start" else collect() if args.command == "collect" else judge(args.response)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
