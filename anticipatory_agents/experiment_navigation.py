"""Reproduce V0.7 navigation controls, recorded LLM paths and frozen routes.

Branch rollouts freeze commands after a model-dependent replan. They test route
executability from the same physical state, not a regenerated adaptive policy.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
from pathlib import Path

from .navigation_agent import (apply_decision, installed_plan, _install_plan,
                               _advance_one, summary, packet)
from .navigation_bridge import read_json, write_json, replay
from .navigation_cases import list_cases


ROOT = Path(__file__).resolve().parents[1]
ORDINARY_CONTROLS = ("fixed_models_replan", "map_repair_only", "joint_adaptive")
BRANCH_NAMES = ("actual_replan", "prior_map", "prior_execution", "prior_both", "retain_installed_route")


def compare_scores(left, right):
    """-1 means left wins; +1 means right wins; all timed-out failures tie."""
    def key(value):
        return (0, value["arrival_tick"]) if value["success"] else (1, 0)
    a, b = key(left), key(right)
    return (a > b) - (a < b)


def check_frozen_plan(plan):
    mismatches = []
    for relative, expected in plan["source_sha256"].items():
        path = ROOT / relative
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            mismatches.append(relative)
    prior = ROOT / "history/anticipatory-agents-v0.6.zip"
    if hashlib.sha256(prior.read_bytes()).hexdigest() != plan["prior_release_sha256"]:
        mismatches.append(str(prior.relative_to(ROOT)))
    if list_cases() != plan["cases"]:
        mismatches.append("declared cases")
    for case in plan["sessions"]:
        for filename, field in (("controller_assignment.txt", "assignment_sha256"),
                                ("launcher_prompt.txt", "launcher_prompt_sha256")):
            path = ROOT / case["session"] / filename
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != case[field]:
                mismatches.append(case["session"] + "/" + filename)
    if mismatches:
        raise ValueError("Frozen inputs changed: " + ", ".join(mismatches))
    return {"matched": True, "source_files": len(plan["source_sha256"]),
            "registered_sessions": len(plan["sessions"]), "cases": len(plan["cases"])}


def _frozen_rollout(before, branch_name, prior_dependencies):
    state = copy.deepcopy(before)
    if branch_name in ("prior_map", "prior_both"):
        state["active_map_model_id"] = prior_dependencies["map_model_id"]
    if branch_name in ("prior_execution", "prior_both"):
        state["active_execution_model_id"] = prior_dependencies["execution_model_id"]
    if branch_name != "retain_installed_route":
        _install_plan(state, author="evaluator-only frozen-route branch",
                      reason="Recompile once with the declared branch model identities.")
    route = copy.deepcopy(installed_plan(state))
    cursor = state["route_cursor"]
    start_tick = state["clock"]
    first_observation = len(state["observations"])
    while not state["success"] and state["clock"] < state["horizon"]:
        _advance_one(state)
    observations = state["observations"][first_observation:]
    result = summary(state)
    return {"branch": branch_name, "start_tick": start_tick,
            "start_position": copy.deepcopy(before["position"]),
            "installed_route": route, "initial_route_cursor": cursor,
            "remaining_commands": route["commands"][cursor:],
            "model_ids": {"map": state["active_map_model_id"], "execution": state["active_execution_model_id"]},
            "summary": {key: result[key] for key in
                ("success", "arrival_tick", "elapsed_ticks", "final_position", "goal")},
            "ticks_in_branch": state["clock"] - start_tick,
            "failed_moves_in_branch": sum(o["command"] != "WAIT" and not o["moved"] for o in observations),
            "idle_ticks_in_branch": sum(o["command"] == "WAIT" for o in observations),
            "observations": observations}


def frozen_route_checks(initial, events):
    state = copy.deepcopy(initial)
    records = []
    for event in events:
        old = installed_plan(state)
        dependencies = old["dependencies"]
        changed = {"map": state["active_map_model_id"] != dependencies["map_model_id"],
                   "execution": state["active_execution_model_id"] != dependencies["execution_model_id"]}
        if event["decision"]["action"] == "replan" and any(changed.values()):
            branches = {name: _frozen_rollout(state, name, dependencies) for name in BRANCH_NAMES}
            actual = branches["actual_replan"]
            records.append({"decision_index": event["decision_index"], "tick": state["clock"],
                "position": copy.deepcopy(state["position"]), "changed_dimensions": changed,
                "prior_route_id": old["id"], "prior_route_dependencies": copy.deepcopy(dependencies),
                "interpretation": "Frozen-route execution checks; subsequent LLM choices are not regenerated.",
                "branches": branches,
                "comparisons": {name: {
                    "actual_score_comparison": compare_scores(actual["summary"], branch["summary"]),
                    "remaining_commands_identical": actual["remaining_commands"] == branch["remaining_commands"]}
                    for name, branch in branches.items() if name != "actual_replan"}})
        state, _ = apply_decision(state, event["decision"])
        if state["events"][-1] != event:
            raise ValueError("Factual event reconstruction differs at decision " + str(event["decision_index"]))
    return records


def collect_live(plan):
    records = []
    for assignment in plan["sessions"]:
        session = ROOT / assignment["session"]
        state = read_json(session / "private/state.json")
        if not packet(state)["done"]:
            raise ValueError("Episode is incomplete: " + assignment["session"])
        verification = replay(session)
        if not verification["matched"]:
            raise ValueError("Recorded replay differs: " + assignment["session"])
        initial = read_json(session / "private/initial_state.json")
        records.append({"session": assignment["session"], "layout": assignment["layout"],
            "scenario": assignment["scenario"], "case_id": assignment["case_id"], "label": "LLM",
            "summary": summary(state, evaluator=True), "episode": read_json(session / "public/episode.json"),
            "replay": verification, "frozen_route_checks": frozen_route_checks(initial, state["events"])})
    return records


def aggregate(baselines, live):
    cases = {}
    for agent in live:
        candidates = [r for r in baselines if r["case_id"] == agent["case_id"] and r["strategy"] in ORDINARY_CONTROLS]
        best = []
        for record in candidates:
            comparison = compare_scores(record["summary"], best[0]["summary"]) if best else -1
            if comparison < 0:
                best = [record]
            elif comparison == 0:
                best.append(record)
        cases[agent["case_id"]] = {"best_ordinary_strategies": [r["strategy"] for r in best],
            "best_ordinary_summary": best[0]["summary"], "llm_summary": agent["summary"],
            "llm_vs_best_ordinary": compare_scores(agent["summary"], best[0]["summary"])}
    checks = [c for r in live for c in r["frozen_route_checks"]]
    comparisons = {}
    for alternative in BRANCH_NAMES[1:]:
        eligible = checks
        if alternative == "prior_map":
            eligible = [c for c in checks if c["changed_dimensions"]["map"]]
        if alternative == "prior_execution":
            eligible = [c for c in checks if c["changed_dimensions"]["execution"]]
        values = [c["comparisons"][alternative]["actual_score_comparison"] for c in eligible]
        comparisons[alternative] = {"eligible": len(values), "actual_better": values.count(-1),
            "tie": values.count(0), "actual_worse": values.count(1)}
    predictions = {}
    for record in live:
        for status, count in record["summary"]["prediction_check_statuses"].items():
            predictions[status] = predictions.get(status, 0) + count
    versus = [c["llm_vs_best_ordinary"] for c in cases.values()]
    return {"version": "0.7.0", "live_episodes": len(live), "constructed_layouts": 2,
        "cases": cases, "baseline_runs": len(baselines),
        "live_design": "One fresh LLM context per layout/situation; two constructed maps, no stochastic replicates.",
        "live_successes": sum(r["summary"]["success"] for r in live),
        "baseline_successes": {name: sum(r["summary"]["success"] for r in baselines if r["strategy"] == name)
                              for name in sorted({r["strategy"] for r in baselines})},
        "llm_vs_best_ordinary": {"wins": versus.count(-1), "ties": versus.count(0), "losses": versus.count(1)},
        "all_replays_matched": all(r["replay"]["matched"] for r in live),
        "accepted_decisions": sum(r["summary"]["accepted_decisions"] for r in live),
        "invalid_decisions": sum(r["summary"]["invalid_decisions"] for r in live),
        "map_model_changes": sum(r["summary"]["map_model_changes"] for r in live),
        "execution_model_changes": sum(r["summary"]["execution_model_changes"] for r in live),
        "predictions": predictions, "frozen_route_check_count": len(checks),
        "frozen_route_comparisons": comparisons,
        "limitations": ["Constructed deterministic task, not a real-world navigation benchmark.",
            "LLM edits a bounded grid/rotation model language and delegates numerical A*.",
            "No self-reference ablation or evidence of consciousness.",
            "Frozen-route checks do not regenerate an adaptive controller.",
            "Inference latency, token use and generation seeds are unmeasured."]}


def run(output):
    from .navigation_experiments import run_baselines
    output = Path(output)
    plan = read_json(ROOT / "experiment_plan_v07.json")
    frozen = check_frozen_plan(plan)
    live = collect_live(plan)
    baselines = []
    for case in plan["cases"]:
        baselines.extend({**record, "case_id": case["id"], "layout": case["layout"], "scenario": case["scenario"]}
                         for record in run_baselines(case))
    combined = aggregate(baselines, live)
    combined["frozen_inputs"] = frozen
    write_json(output / "baselines.json", baselines)
    write_json(output / "live-pilot.json", live)
    write_json(output / "summary.json", combined)
    return {"output": str(output), "live_episodes": len(live), "control_runs": len(baselines),
            "all_replays_matched": combined["all_replays_matched"],
            "frozen_route_checks": combined["frozen_route_check_count"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results-navigation")
    args = parser.parse_args()
    import json
    print(json.dumps(run(args.output), indent=2))


if __name__ == "__main__":
    main()
