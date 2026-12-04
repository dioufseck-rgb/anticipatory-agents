"""Reproduce V0.6 controls, recorded LLM trajectories and local plan branches.

Local branches are evaluator-only, fixed-interval interventions. They do not
estimate how an LLM would react to counterfactual observations.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

from .facility_agent import (apply_decision, installed_plan, _install_plan,
                             _advance_one, summary, digest)
from .facility_bridge import read_json, write_json, replay
from .facility_data import load_trace
from .facility_experiments import run_baselines


ROOT = Path(__file__).resolve().parents[1]
METRICS = ("background_unserved_kwh", "deadline_shortfall_kwh",
           "late_backlog_kwh_hours", "end_backlog_kwh", "adjusted_objective")
SCORE_TOLERANCE = 1e-6


def check_frozen_plan(plan):
    mismatches = []
    for relative, expected in plan["source_sha256"].items():
        if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != expected:
            mismatches.append(relative)
    if hashlib.sha256((ROOT / "data/facility/trace.csv").read_bytes()).hexdigest() != plan["trace_sha256"]:
        mismatches.append("data/facility/trace.csv")
    for case in plan["sessions"]:
        for filename, field in (("controller_assignment.txt", "assignment_sha256"),
                                ("launcher_prompt.txt", "launcher_prompt_sha256")):
            if hashlib.sha256((ROOT / case["session"] / filename).read_bytes()).hexdigest() != case[field]:
                mismatches.append(case["session"] + "/" + filename)
    if mismatches:
        raise ValueError("Frozen inputs changed: " + ", ".join(mismatches))
    return {"matched": True, "source_files": len(plan["source_sha256"]),
            "controller_assignments": len(plan["sessions"]), "trace_matched": True}


def compare_scores(left, right, tolerance=SCORE_TOLERANCE):
    """-1 means left wins; tiny physical LP residue is not a substantive rank."""
    for name in METRICS:
        difference = left[name] - right[name]
        if abs(difference) > tolerance:
            return -1 if difference < 0 else 1
    return 0


def best_records(records):
    best = []
    for record in records:
        comparison = compare_scores(record["summary"], best[0]["summary"]) if best else -1
        if comparison < 0:
            best = [record]
        elif comparison == 0:
            best.append(record)
    return best


def local_plan_branches(initial_state, events):
    """Compare each model-dependent replan with retaining/rebuilding old beliefs.

The branch starts immediately before that replan. It stops at the next recorded
replan or episode end. All branches experience identical future world/adapter
conditions and elapsed hours. No subsequent LLM choice is regenerated. A prior-
model replan still receives exactly the same available public inspection records.
"""
    state = copy.deepcopy(initial_state)
    records = []
    for index, event in enumerate(events):
        if event["decision"]["action"] == "replan":
            prior_plan = installed_plan(state)
            dependencies = prior_plan["dependencies"]
            changes = [name for name, state_key in (("world_model_id", "active_world_model_id"),
                                                    ("execution_model_id", "active_execution_model_id"))
                       if dependencies[name] != state[state_key]]
            if changes:
                end = next((e["before"]["hour"] for e in events[index + 1:]
                            if e["decision"]["action"] == "replan"), state["hours"])
                branches = {}
                factual, _ = apply_decision(state, event["decision"])
                retained = copy.deepcopy(state)
                prior_models = copy.deepcopy(state)
                prior_models["active_world_model_id"] = dependencies["world_model_id"]
                prior_models["active_execution_model_id"] = dependencies["execution_model_id"]
                _install_plan(prior_models, author="evaluator local branch",
                              reason="Replan with prior model identities at the same observed state.")
                for name, branch in (("actual_replan", factual), ("retain_installed_plan", retained),
                                     ("replan_with_prior_models", prior_models)):
                    selected = installed_plan(branch)
                    while branch["clock"] < end:
                        _advance_one(branch)
                    outcome = summary(branch)
                    branches[name] = {
                        "plan_id": selected["id"], "plan_dependencies": selected["dependencies"],
                        "issue_schedule_sha256": digest(selected["issue_schedule"]),
                        "metrics_at_interval_end": {metric: outcome[metric] for metric in METRICS},
                        "jobs_at_interval_end": outcome["jobs"],
                    }
                factual_score = branches["actual_replan"]["metrics_at_interval_end"]
                differences = {}
                for alternative in ("retain_installed_plan", "replan_with_prior_models"):
                    other = branches[alternative]["metrics_at_interval_end"]
                    differences[alternative] = {
                        "actual_minus_alternative": {metric: factual_score[metric] - other[metric]
                                                     for metric in METRICS},
                        "actual_score_comparison": compare_scores(factual_score, other),
                    }
                records.append({"decision_index": event["decision_index"],
                    "interval_start_hour": state["clock"], "interval_end_hour": end,
                    "elapsed_hours": end - state["clock"], "changed_plan_dependencies": changes,
                    "branches": branches, "comparisons": differences,
                    "interpretation": "Local fixed-interval counterfactual. Keeps public evidence, physical start and future inputs fixed; does not regenerate subsequent LLM decisions or estimate full-policy effects."})
        state, _ = apply_decision(state, event["decision"])
    return records


def collect_live(plan):
    records = []
    for case in plan["sessions"]:
        session = ROOT / case["session"]
        state = read_json(session / "private/state.json")
        if state["clock"] != state["hours"] or state["hours"] != 24:
            raise ValueError("Live episode is incomplete: " + case["session"])
        if state["scenario"] != case["scenario"] or state["start_origin"] != plan["prospective_window"][0]:
            raise ValueError("Session differs from frozen scenario or origin")
        verification = replay(session)
        if not verification["matched"]:
            raise ValueError("Recorded replay differs: " + case["session"])
        initial = read_json(session / "private/initial_state.json")
        records.append({"session": case["session"], "replicate": case["replicate"],
                        "scenario": case["scenario"], "label": case["label"],
                        "summary": read_json(session / "private/evaluation.json"),
                        "episode": read_json(session / "public/episode.json"),
                        "replay": verification,
                        "local_plan_branches": local_plan_branches(initial, state["events"])})
    return records


def aggregate(baselines, live):
    cases = {}
    for scenario in ("clean", "demand", "delay"):
        candidates = [r for r in baselines if r["scenario"] == scenario and r["strategy"] in
                      ("fixed_model_4h", "fixed_model_hourly", "receipt_residual_rule")]
        controls = best_records(candidates)
        agents = [r for r in live if r["scenario"] == scenario]
        cases[scenario] = {
            "best_causal_control_strategies": [c["strategy"] for c in controls],
            "best_causal_control_summary": controls[0]["summary"],
            "live_vs_best_causal_control": [{"label": a["label"],
                "comparison": compare_scores(a["summary"], controls[0]["summary"])} for a in agents],
            "live_no_background_or_deadline_shortfall": sum(
                a["summary"]["background_unserved_kwh"] <= SCORE_TOLERANCE and
                a["summary"]["deadline_shortfall_kwh"] <= SCORE_TOLERANCE for a in agents),
        }
    predictions = {}
    for record in live:
        for name, count in record["summary"]["prediction_check_statuses"].items():
            predictions[name] = predictions.get(name, 0) + count
    branches = [b for record in live for b in record["local_plan_branches"] if b["elapsed_hours"] > 0]
    branch_counts = {}
    for alternative in ("retain_installed_plan", "replan_with_prior_models"):
        values = [b["comparisons"][alternative]["actual_score_comparison"] for b in branches]
        branch_counts[alternative] = {"actual_better": values.count(-1), "tie": values.count(0),
                                      "actual_worse": values.count(1)}
    return {"version": "0.6.0", "live_episodes": len(live), "unique_prospective_source_hours": 24,
            "live_design": "Two fresh controller contexts per intervention; one common exogenous day.",
            "score_order": list(METRICS), "score_tolerance": SCORE_TOLERANCE,
            "scenarios": cases, "all_replays_matched": all(r["replay"]["matched"] for r in live),
            "accepted_decisions": sum(r["summary"]["accepted_decisions"] for r in live),
            "invalid_decisions": sum(r["summary"]["invalid_decisions"] for r in live),
            "world_model_changes": sum(r["summary"]["world_model_changes"] for r in live),
            "execution_model_changes": sum(r["summary"]["execution_model_changes"] for r in live),
            "predictions": predictions, "nonempty_local_plan_branches": len(branches),
            "local_branch_comparisons": branch_counts,
            "no_claim_of_independent_days_or_causal_value_of_self_reference": True}


def run(output):
    output = Path(output)
    plan = read_json(ROOT / "experiment_plan_v06.json")
    frozen = check_frozen_plan(plan)
    live = collect_live(plan)
    rows = load_trace(ROOT / "data/facility/trace.csv")
    baselines = []
    for scenario in ("clean", "demand", "delay"):
        baselines.extend({**record, "scenario": scenario}
                         for record in run_baselines(rows, scenario, start_origin=1008, hours=24))
    combined = aggregate(baselines, live)
    combined["frozen_inputs"] = frozen
    write_json(output / "baselines.json", baselines)
    write_json(output / "live-pilot.json", live)
    write_json(output / "summary.json", combined)
    return {"output": str(output), "live_episodes": len(live), "control_runs": len(baselines),
            "all_replays_matched": combined["all_replays_matched"],
            "local_plan_branches": combined["nonempty_local_plan_branches"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results-facility")
    args = parser.parse_args()
    print(json.dumps(run(args.output), indent=2))


if __name__ == "__main__":
    main()
