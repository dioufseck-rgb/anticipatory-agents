"""Frozen constructive navigation study on the unchanged common file bridge."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import secrets

from anticipatory_agents.navigation_learning_registration import register
register()
from anticipatory_agents import bridge
from anticipatory_agents.serialization import read_json, write_json, digest
from anticipatory_agents.navigation_learning_cases import SCENARIOS

ROOT = Path(__file__).resolve().parents[1]
STUDY_ROOT = ROOT / "runs/v014"
FREEZE = ROOT / "experiments/navigation_v014_freeze.json"
PRESERVED = (
    "anticipatory_agents/kernel.py", "anticipatory_agents/runtime.py",
    "anticipatory_agents/bridge.py", "anticipatory_agents/serialization.py",
    "anticipatory_agents/domain_registry.py", "anticipatory_agents/__main__.py",
    "anticipatory_agents/navigation_agent.py", "anticipatory_agents/navigation_world.py",
    "anticipatory_agents/navigation_planner.py", "anticipatory_agents/navigation_cases.py",
    "anticipatory_agents/navigation_bridge.py",
)
ADDED = (
    "anticipatory_agents/navigation_learning_cases.py",
    "anticipatory_agents/navigation_learning_planner.py",
    "anticipatory_agents/navigation_learning_agent.py",
    "anticipatory_agents/navigation_learning_registration.py",
    "configs/navigation-learning.json",
    "studies/navigation_v014.py", "studies/navigation_v014_evaluation.py",
    "docs/V014_PROTOCOL.md", "docs/V014_CONTROLLER.txt",
    "tests/test_navigation_learning_planner.py", "tests/test_navigation_learning_agent.py",
    "tests/test_navigation_v014_evaluation.py",
)
MAX_SUBMISSIONS = 240


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def freeze():
    if FREEZE.exists():
        raise ValueError("study source is already frozen")
    record = {"study": "navigation-v0.14", "protocol": "construction-from-experience",
              "files": {path: sha(ROOT / path) for path in PRESERVED + ADDED},
              "preserved_files": list(PRESERVED), "new_frozen_files": list(ADDED)}
    write_json(FREEZE, record)
    return verify_freeze()


def verify_freeze():
    record = read_json(FREEZE)
    mismatches = [path for path, expected in record["files"].items()
                  if not (ROOT / path).is_file() or sha(ROOT / path) != expected]
    return {"matched": not mismatches, "mismatches": mismatches, "freeze_sha256": sha(FREEZE)}


def _require_freeze():
    check = verify_freeze()
    if not check["matched"]:
        raise ValueError("frozen source changed: " + ", ".join(check["mismatches"]))
    return check


def initialize():
    frozen = _require_freeze()
    if (STUDY_ROOT / "study.json").exists():
        raise ValueError("study population already initialized")
    rows = []
    for scenario in SCENARIOS:
        session = STUDY_ROOT / ("session-" + secrets.token_hex(5))
        config = read_json(ROOT / "configs/navigation-learning.json")
        config["scenario"]["name"] = scenario
        bridge.start(session, config=config, provider="fresh_live_llm_context")
        instruction = (ROOT / "docs/V014_CONTROLLER.txt").read_text(encoding="utf-8")
        (session / "public/CONTROLLER.txt").write_text(instruction, encoding="utf-8")
        write_json(session / "private/study_metadata.json", {
            "study": "navigation-v0.14", "condition": scenario,
            "source_freeze_sha256": frozen["freeze_sha256"],
            "controller_instructions_sha256": sha(session / "public/CONTROLLER.txt"),
            "cooperative_access_boundary": True, "fresh_context_required": True,
        })
        rows.append({"condition": scenario, "session": str(session.relative_to(ROOT))})
    # The private differences cannot be read out of the initial public packet.
    initial = [read_json(ROOT / row["session"] / "public/request.json") for row in rows]
    if not all(p == initial[0] for p in initial):
        raise ValueError("initial public packets unexpectedly distinguish hidden cases")
    manifest = {"study": "navigation-v0.14", "sessions": rows,
                "source_freeze_sha256": frozen["freeze_sha256"],
                "fresh_live_contexts": 4, "initial_public_packets_identical": True,
                "scope": "Four descriptive trajectories; no reliability or causal efficiency estimate."}
    write_json(STUDY_ROOT / "study.json", manifest)
    return manifest


def step(session, decision):
    _require_freeze()
    session = Path(session)
    if len(list((session / "transcript").glob("attempt-*"))) >= MAX_SUBMISSIONS:
        raise ValueError("submission limit reached; retain this episode as unfinished")
    return bridge.step(session, decision, provider="fresh_live_llm_context")


def view(session):
    """Condense only the already public request; never select an action."""
    p = read_json(Path(session) / "public/request.json")
    m, route = p["owned_map_model"], p["installed_route"]
    return {
        **{k: p[k] for k in ("done", "tick", "position", "goal", "ticks_remaining", "decision_index")},
        "packet_id": p.get("packet_id"), "map_model_id": m["id"],
        "map_views": p["map_views"], "route_validity": p["route_validity"],
        "route": {k: route[k] for k in ("id", "target", "mode", "route_cursor", "remaining_commands")},
        "patterns": [{"id": x["id"], "name": x["name"], "source_bounds": x["source_bounds"],
                      "captured_cells": len(x["cells"])} for x in m["patterns"]],
        "projections": [{"id": x["id"], "pattern_id": x["pattern_id"], "active": x["active"],
                         "target_anchor": x["target_anchor"], "quarter_turns": x["quarter_turns"]}
                        for x in m["projections"]],
        "projection_audit": p["projection_audit"],
        "pending_observations": p["pending_observations"],
        "budgets": p["budgets"], "summary": p.get("summary"),
    }


def replay(session):
    session = Path(session)
    result = bridge.replay(session)
    source = verify_freeze()
    metadata = read_json(session / "private/study_metadata.json")
    instructions_match = ((session / "public/CONTROLLER.txt").read_bytes()
                          == (ROOT / "docs/V014_CONTROLLER.txt").read_bytes()
                          and sha(session / "public/CONTROLLER.txt") == metadata["controller_instructions_sha256"])
    study_match = metadata["source_freeze_sha256"] == source["freeze_sha256"]
    result.update({"source_freeze": source, "controller_instructions_match": instructions_match,
                   "study_identity_matches": study_match})
    result["matched"] = result["matched"] and source["matched"] and instructions_match and study_match
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("freeze", "verify", "initialize"):
        sub.add_parser(mode)
    for mode in ("step", "view", "replay"):
        cmd = sub.add_parser(mode)
        cmd.add_argument("--session", type=Path, required=True)
        if mode == "step":
            cmd.add_argument("--decision", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "freeze": result = freeze()
    elif args.mode == "verify": result = verify_freeze()
    elif args.mode == "initialize": result = initialize()
    elif args.mode == "step": result = step(args.session, args.decision)
    elif args.mode == "view": result = view(args.session)
    else: result = replay(args.session)
    import json
    print(json.dumps(result, indent=2, allow_nan=False))
    if args.mode in ("verify", "replay") and not result["matched"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
