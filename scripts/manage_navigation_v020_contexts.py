#!/usr/bin/env python3
"""Retain launch provenance for manually dispatched fresh v0.20 controllers.

This helper never chooses a native action or calls an LLM. The supervising
operator dispatches the exact returned launch text with fork_turns='none'.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies import navigation_v020 as study

LEDGER = ROOT / "runs/v020/context_launches.json"
TEMPLATE = ROOT / "docs/V020_TWOMODEL_ACTOR_LAUNCH.txt"


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write_ledger(value):
    temporary = LEDGER.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(LEDGER)


def ledger():
    return read(LEDGER) if LEDGER.exists() else {
        "study": "twomodel", "launches": [], "project_directory": str(ROOT),
        "provider_model_id": None, "provider_sampling_settings": None,
        "cooperative_access_boundary": True,
    }


def prepare():
    frozen = study.require_freeze()
    assignments = read(study.RUN_ROOT / "study.json")["sessions"]
    record = ledger()
    if sum(row["status"] in ("prepared", "running") for row in record["launches"]) >= 3:
        raise ValueError("three contexts already reserved or running")
    assigned = {row["session"] for row in record["launches"]}
    row = next((r for r in assignments if r["session"] not in assigned), None)
    if row is None:
        raise ValueError("all assigned contexts have retained launches")
    session = ROOT / row["session"]
    task_name = f"v020_actor_{len(record['launches']) + 1:02d}"
    message = TEMPLATE.read_text().format(project=str(ROOT), session=str(session))
    entry = {
        "session": row["session"], "task_name": task_name, "project_directory": str(ROOT),
        "agent_id": None, "launched_utc": now(), "status": "prepared",
        "fork_turns": "none", "fresh_context": True,
        "model_override": None, "reasoning_effort_override": None,
        "launch_message": message, "launch_message_sha256": digest(message),
        "controller_instructions_sha256": study.sha(session / "public/CONTROLLER.txt"),
        "source_freeze_sha256": frozen["freeze_sha256"],
        "operator_followups": [],
    }
    record["launches"].append(entry)
    write_ledger(record)
    return {"task_name": task_name, "session": row["session"], "launch_message": message}


def confirm(task_name, agent_id):
    record = ledger()
    row = next(r for r in record["launches"] if r["task_name"] == task_name)
    if row["status"] != "prepared" or row["agent_id"] is not None:
        raise ValueError("launch is already confirmed or finished")
    if any(r["agent_id"] == agent_id for r in record["launches"]):
        raise ValueError("agent context has already been used")
    row.update(agent_id=agent_id, status="running", dispatch_confirmed_utc=now())
    write_ledger(record)
    return {"task_name": task_name, "agent_id": agent_id, "status": row["status"]}


def finish(task_name, note):
    record = ledger()
    row = next(r for r in record["launches"] if r["task_name"] == task_name)
    if row["status"] != "running":
        raise ValueError("only a running context can finish")
    packet = read(ROOT / row["session"] / "public/request.json")
    row.update(status="finished", completed_utc=now(), public_done=packet["done"],
               public_status=packet["status"], operator_completion_note=note)
    write_ledger(record)
    return {key: row[key] for key in ("task_name", "session", "public_done", "public_status")}


def status():
    assignments = read(study.RUN_ROOT / "study.json")["sessions"]
    launches = {row["session"]: row for row in ledger()["launches"]}
    rows = []
    for assignment in assignments:
        session = assignment["session"]
        packet = read(ROOT / session / "public/request.json")
        launch = launches.get(session, {})
        rows.append({"session": session, "task_name": launch.get("task_name"),
                     "launch_status": launch.get("status", "not_launched"),
                     "done": packet["done"], "status": packet["status"],
                     "live_cycles": packet["live_decision_index"],
                     "position": packet["position"], "energy": packet["energy"]})
    return {"assigned": len(rows), "launched": len(launches),
            "physically_done": sum(row["done"] for row in rows), "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="mode", required=True)
    subs.add_parser("prepare")
    subs.add_parser("status")
    confirm_parser = subs.add_parser("confirm")
    confirm_parser.add_argument("--task-name", required=True)
    confirm_parser.add_argument("--agent-id", required=True)
    finish_parser = subs.add_parser("finish")
    finish_parser.add_argument("--task-name", required=True)
    finish_parser.add_argument("--note", default="Actor returned its final report; native outcome retained.")
    args = parser.parse_args()
    if args.mode == "prepare":
        result = prepare()
    elif args.mode == "confirm":
        result = confirm(args.task_name, args.agent_id)
    elif args.mode == "finish":
        result = finish(args.task_name, args.note)
    else:
        result = status()
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
