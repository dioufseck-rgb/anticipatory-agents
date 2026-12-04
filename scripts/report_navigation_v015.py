"""Postrun-only evidence and presentation; never selects a controller action."""
from __future__ import annotations

import argparse
import copy
import html
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies import navigation_v015 as study
from studies.navigation_v015_baselines import run_policy, POLICIES
from anticipatory_agents import bridge
from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_cases import CASES
from anticipatory_agents.navigation_resource_planner import resolve_food
from anticipatory_agents.serialization import read_json, write_json, digest

LABELS = {"gap6_regular": "6-step gaps · regular", "gap6_exception": "6-step gaps · exception",
          "gap8_regular": "8-step gaps · regular", "gap8_exception": "8-step gaps · exception"}


def frame(state, decision=None, before=None):
    packet = agent.packet(state)
    model, execution, plan = agent.current_map_model(state), agent.current_execution_model(state), agent.current_plan(state)
    raw = agent.raw_evidence(state)
    cells = []
    for y, row in enumerate(model["grid"]):
        for x, tile in enumerate(row):
            if tile == "#":
                continue
            claim = resolve_food(model, [x, y])
            disclosed = raw.get(f"{x},{y}")
            cells.append({"cell": [x, y], "status": claim["status"], "food": claim["food"],
                          "probability": claim["probability"], "support": claim["support"],
                          "raw_food": disclosed["food"] if disclosed else None,
                          "pending": disclosed is not None and f"{x},{y}" not in model["observed"]})
    resolutions = {r["forecast_id"]: r for r in state["forecast_resolutions"]}
    first = {}
    for forecast in state["forecasts"]:
        first.setdefault(tuple(forecast["cell"]), forecast)
    tested = [resolutions[f["id"]] for f in first.values() if f["id"] in resolutions]
    event = state["events"][-1] if decision is not None else None
    observation_ids = set(event["observation_ids"]) if event else set()
    new_resolutions = [r for r in state["forecast_resolutions"] if r["observation_id"] in observation_ids]
    forecasts = {f["id"]: f for f in state["forecasts"]}
    bad = [forecasts[r["forecast_id"]]["cell"] for r in new_resolutions if not r["correct"]]
    valid = packet["route_validity"]
    values = valid.get("energy_trace", [])
    updates = (decision or {}).get("updates", {})
    stage = []
    if updates.get("capture"): stage.append("Capture")
    if updates.get("project"): stage.append("Project")
    if updates.get("learn_costs"): stage.append("Learn cost")
    if updates.get("withdraw"): stage.append("Withdraw")
    if event and event["observation_ids"]: stage.append("Move / eat")
    if (decision or {}).get("stop"): stage.append("Stop")
    if bad: stage.append("Prediction refuted")
    return {
        "index": len(state["events"]), "tick": state["clock"], "position": copy.deepcopy(state["position"]),
        "energy": state["energy"], "status": state["status"], "stage": " + ".join(stage) or "Initial evidence",
        "cells": cells, "counts": packet["map_views"]["counts"], "bad": bad,
        "map_model_id": model["id"], "execution_model_id": execution["id"],
        "costs": copy.deepcopy(execution["costs"]), "upper_costs": copy.deepcopy(execution["upper_costs"]),
        "learned_terrains": copy.deepcopy(execution["learned_terrains"]),
        "route": {"id": plan["id"], "target": plan["target"], "mode": plan["mode"], "cost_basis": plan["cost_basis"],
                  "preparation": plan["preparation"], "remaining_path": plan["world_path"][state["route_cursor"]:],
                  "remaining_commands": plan["commands"][state["route_cursor"]:], "required_food": plan["required_food"],
                  "forecast_when_installed": plan["energy_trace"], "cursor": state["route_cursor"],
                  "validity": valid, "next_cycle_minimum": min(values) if valid.get("valid") and values else None,
                  "shadow_path_differs": plan["projection_influenced_path"],
                  "shadow_feasibility_differs": plan["projection_influenced_feasibility"]},
        "pattern_count": len(model["patterns"]), "projection_count": len(model["projections"]),
        "active_projection_count": sum(p["active"] for p in model["projections"]),
        "forecast_progress": {"targets": len(first), "tested": len(tested), "correct": sum(r["correct"] for r in tested)},
        "trail": [copy.deepcopy(o["to"]) for o in state["observations"]],
        "decision": copy.deepcopy(decision), "last_event": copy.deepcopy(event),
        "pending_receipts": len(packet["pending_observations"]), "summary": agent.summary(state),
    }


def collect(session, condition):
    session = Path(session)
    replay = study.replay(session)
    if not replay["matched"]:
        raise ValueError("Exact replay failed for " + session.name)
    runtime, metadata = bridge._load_runtime(session)
    state = read_json(session / "private/initial_state.json")
    frames, attempts = [frame(state)], []
    for directory in bridge._attempts(session):
        request = runtime.packet(state)
        if request != read_json(directory / "request.json"):
            raise ValueError("Retained request changed")
        before = state
        state, result, decision = bridge._apply_raw(runtime, state, (directory / "response.txt").read_bytes())
        if result != read_json(directory / "result.json"):
            raise ValueError("Retained result changed")
        attempts.append({"attempt": directory.name, "accepted": result["accepted"], "error": result.get("error"),
                         "before_tick": before["clock"], "after_tick": state["clock"], "decision": decision})
        if result["accepted"]:
            frames.append(frame(state, decision, before))
    if state != read_json(session / "private/state.json"):
        raise ValueError("Reconstructed final state differs")
    if not agent.packet(state)["done"]:
        raise ValueError("Final report requires a complete episode")
    private = agent.summary(state, evaluator=True)
    if private != read_json(session / "private/evaluation.json"):
        raise ValueError("Saved evaluation differs")
    evaluation = private["evaluation"]
    if not evaluation["invariant_audit"]["passed"]:
        raise ValueError("Invariant audit failed: " + json.dumps(evaluation["invariant_audit"]))
    controls = []
    for name in POLICIES:
        row = run_policy(state["case"], name)
        controls.append(row)
    return {"condition": condition, "label": LABELS[condition], "session": str(session.relative_to(ROOT)),
            "metadata": metadata, "metrics": agent.summary(state), "evaluation": evaluation, "replay": replay,
            "frames": frames, "attempts": attempts, "baseline_comparison": controls,
            "observations": state["observations"], "events": state["events"],
            "forecast_history": state["forecasts"], "forecast_resolutions": state["forecast_resolutions"],
            "model_history": state["map_models"], "self_model_history": state["execution_models"], "plans": state["plans"],
            "retrospective_truth": {"grid": state["case"]["grid"], "food": state["case"]["food"],
                                    "movement_costs": state["case"]["movement_costs"],
                                    "start": state["start"], "goal": state["goal"],
                                    "landmarks": state["case"]["landmarks"],
                                    "never_shown_to_controller": True}}


def build(output):
    freeze = study.verify_freeze()
    if not freeze["matched"]:
        raise ValueError("Source freeze differs")
    manifest = read_json(study.STUDY_ROOT / "study.json")
    if len(manifest["sessions"]) != 4 or {s["condition"] for s in manifest["sessions"]} != set(CASES):
        raise ValueError("Declared population differs")
    for row in manifest["sessions"]:
        if not agent.packet(read_json(ROOT / row["session"] / "private/state.json"))["done"]:
            raise ValueError("Population unfinished: " + row["session"])
    runs = [collect(ROOT / row["session"], row["condition"]) for row in manifest["sessions"]]
    summary = {"live_runs": 4, "completed_runs": sum(r["metrics"]["completed"] for r in runs),
               "goals_reached": sum(r["metrics"]["success"] for r in runs),
               "exact_replays": sum(r["replay"]["matched"] for r in runs),
               "invariant_audits_passed": sum(r["evaluation"]["invariant_audit"]["passed"] for r in runs),
               "accepted_decisions": sum(r["metrics"]["accepted_decisions"] for r in runs),
               "rejected_submissions": sum(r["metrics"]["rejected_submissions"] for r in runs),
               "forecast_instances": sum(r["metrics"]["forecast_instances"] for r in runs),
               "captured_patterns": sum(r["metrics"]["captured_patterns"] for r in runs),
               "projected_instances": sum(r["metrics"]["projected_instances"] for r in runs),
               "ledger_residuals": [r["metrics"]["ledger_residual"] for r in runs]}
    data = {"study": "navigation-v0.15", "source_freeze": freeze, "study_manifest": manifest,
            "summary": summary, "runs": runs, "baseline_sweep": read_json(ROOT / "results/v015/navigation-v0.15-baselines.json"),
            "scope": "Postrun derived views of frozen native recordings. No new controller decisions or selective reruns."}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "navigation-v0.15-evidence.json", data)
    return {"output": str(output), "summary": summary, "evidence_sha256": digest(data)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v015")
    args = parser.parse_args()
    print(json.dumps(build(args.output), indent=2))
