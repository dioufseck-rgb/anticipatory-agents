"""Evaluator preparation/status for fresh-context Feasibility 2 collection.

This helper prepares one position across three arms and records actual agent
launch identities. It cannot call a language model or synthesize a decision.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from anticipatory_agents.serialization import digest, read_json, write_json
from studies.repo_v021_feasibility2 import initialize_task, load_config, load_state, validate_freeze

ROOT = Path(__file__).resolve().parents[1]
ARMS = ("amnesic", "notes", "two_models")


def session_path(runs_root, arm, position):
    if arm not in ARMS or not 1 <= position <= 8:
        raise ValueError("invalid arm or position")
    return Path(runs_root).resolve() / arm / f"task-{position:02d}"


def prepare_wave(freeze_path, runs_root, upstream, position, season_id):
    freeze = read_json(freeze_path)
    validate_freeze(freeze)
    task = freeze["tasks"][position - 1]
    schedule_path = freeze["collection_schedule_artifact"]
    if hashlib.sha256((ROOT / schedule_path).read_bytes()).hexdigest() != freeze["artifacts"][schedule_path]:
        raise ValueError("frozen launch schedule changed")
    schedule = read_json(ROOT / schedule_path)
    wave = next(row for row in schedule["waves"] if row["position"] == position)
    if position > 1:
        for arm in ARMS:
            previous, _ = load_state(session_path(runs_root, arm, position - 1))
            if previous["phase"] not in ("done", "void"):
                raise ValueError("every preceding arm must finish before the next wave")
    configuration_path = freeze["controller"]["configuration_artifact"]
    configuration = read_json(ROOT / configuration_path)
    if digest(configuration) != freeze["controller"]["configuration_sha256"]:
        raise ValueError("controller configuration differs from the freeze")
    template_path = ROOT / configuration["launch_template"]
    template = template_path.read_bytes().decode("utf-8")
    if hashlib.sha256(template.encode()).hexdigest() != configuration["launch_template_sha256"]:
        raise ValueError("frozen launch template changed")
    prepared = []
    for arm in wave["launch_order"]:
        session = session_path(runs_root, arm, position)
        previous = session_path(runs_root, arm, position - 1) if position > 1 else None
        if (session / "initial.json").exists():
            state, _ = load_state(session)
            config = load_config(session)
            if (state["arm"] != arm or state["task"]["task_id"] != task["task_id"]
                    or config["freeze_sha256"] != digest(freeze) or config["season_id"] != season_id):
                raise ValueError("existing session belongs to another assignment")
        else:
            initialize_task(freeze_path, session, arm, position, season_id, upstream, previous)
        prompt = template.format(PROJECT=ROOT.as_posix(), SESSION=session.as_posix())
        launch = {"schema": "steward-launch-request-v1", "arm": arm, "position": position,
            "task_id": task["task_id"], "season_id": season_id, "session": session.as_posix(),
            "task_name": f"live_f2_{arm}_{position:02d}", "fork_turns": "none",
            "model_override": None, "reasoning_override": None,
            "configuration_sha256": freeze["controller"]["configuration_sha256"],
            "freeze_sha256": digest(freeze), "launch_template_sha256": configuration["launch_template_sha256"],
            "rendered_prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(), "prompt": prompt}
        request_path = session / "controller_launch_request.json"
        if request_path.exists() and read_json(request_path) != launch:
            raise ValueError("launch request changed after preparation")
        write_json(request_path, launch)
        prepared.append({key: launch[key] for key in ("arm", "position", "task_id", "session", "task_name", "rendered_prompt_sha256")})
    return {"prepared": prepared, "controllers_started_by_helper": 0}


def record_launch(session, context_id):
    session = Path(session).resolve()
    request = read_json(session / "controller_launch_request.json")
    expected = "/root/" + request["task_name"]
    if context_id != expected:
        raise ValueError("actual spawned context differs from the prepared task name")
    path = session / "controller_launch.json"
    if path.exists():
        if read_json(path)["context_id"] != context_id:
            raise ValueError("a different context already owns this task")
        return read_json(path)
    result = {key: value for key, value in request.items() if key != "prompt"}
    result.update(schema="steward-controller-launch-v1", context_id=context_id,
                  recorded_utc=datetime.now(timezone.utc).isoformat(),
                  dispatch_evidence="Actual collaboration.spawn_agent returned this canonical task name; parent records the request's fork_turns and inherited selectors.",
                  resumed_context=False)
    write_json(path, result)
    return result


def status(runs_root):
    rows = []
    for position in range(1, 9):
        for arm in ARMS:
            session = session_path(runs_root, arm, position)
            if not (session / "initial.json").exists():
                continue
            state, _ = load_state(session)
            rows.append({"arm": arm, "position": position, "task_id": state["task"]["task_id"],
                "phase": state["phase"], "work": state["work"]["spent"],
                "precheck_work": state["precheck_work"], "outcome": state["outcome"],
                "rejected_memory_batches": state["rejected_memory_batches"]})
    return {"sessions": rows, "complete": sum(r["phase"] in ("done", "void") for r in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare-wave")
    p.add_argument("--freeze", required=True, type=Path)
    p.add_argument("--runs-root", required=True, type=Path)
    p.add_argument("--upstream", required=True, type=Path)
    p.add_argument("--position", required=True, type=int, choices=range(1, 9))
    p.add_argument("--season-id", default="feasibility2-v1")
    p = sub.add_parser("record-launch")
    p.add_argument("--session", required=True, type=Path)
    p.add_argument("--context-id", required=True)
    p = sub.add_parser("status")
    p.add_argument("--runs-root", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "prepare-wave":
        result = prepare_wave(args.freeze, args.runs_root, args.upstream, args.position, args.season_id)
    elif args.command == "record-launch":
        result = record_launch(args.session, args.context_id)
    else:
        result = status(args.runs_root)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
