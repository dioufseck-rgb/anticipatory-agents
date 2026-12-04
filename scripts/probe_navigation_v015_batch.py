#!/usr/bin/env python3
"""Posthoc deterministic batch intervention and independent retained-run audit.

This script creates no live trial, contacts no actor, and edits no frozen
source or retained session. It replays the recorded prefix before decision 5
of gap8_exception, then changes ONLY ``execute`` to 1, 2, 3 or 4. Native
transitions run on independent copies. No adaptive follow-up is simulated.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from anticipatory_agents import navigation_resource_agent as native
from anticipatory_agents.navigation_resource_cases import get_case
from anticipatory_agents.serialization import digest, read_json, write_json
from studies.navigation_v015 import replay, verify_freeze
from studies.navigation_v015_baselines import run_policy
from studies.navigation_v015_evaluation import evaluate


TARGET_SESSION = "runs/v015/session-e09a149ba3"
TARGET_DECISION = 5
TARGET_CELL = [21, 1]
HISTORY_FIELDS = (
    "observations", "forecasts", "forecast_resolutions", "map_models", "execution_models",
    "plans", "events", "anticipations", "memory", "invalid_decisions",
)


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def snapshot(state):
    return {k: copy.deepcopy(state[k]) for k in (
        "clock", "decision_index", "position", "energy", "status", "active_map_model_id",
        "active_execution_model_id", "active_plan_id", "route_cursor", "sequence",
    )}


def file_inventory(manifest):
    return {str(path.relative_to(ROOT)): sha_file(path)
            for row in manifest["sessions"] for path in sorted((ROOT / row["session"]).rglob("*"))
            if path.is_file()}


def history_digest(state):
    return digest({key: state[key] for key in HISTORY_FIELDS})


def reconstruct_prefix(session, decision_index):
    """Check every recorded accepted transition up to the intervention."""
    initial = read_json(session / "private/initial_state.json")
    state = copy.deepcopy(initial)
    checks = []
    for attempt in sorted((session / "transcript").glob("attempt-*")):
        metadata = read_json(attempt / "metadata.json")
        request = native.packet(state)
        require(digest(state) == metadata["pre_state_sha256"], "Recorded prefix pre-state mismatch")
        require(request == read_json(attempt / "request.json"), "Recorded prefix request mismatch")
        require(digest(request) == metadata["request_sha256"], "Recorded prefix request digest mismatch")
        require(metadata["accepted"], "This intervention expects the observed all-accepted prefix")
        if state["decision_index"] == decision_index:
            return state, attempt, metadata, checks
        decision = read_json(attempt / "decision.json")
        state, result = native.apply_decision(copy.deepcopy(state), decision)
        require(digest(state) == metadata["post_state_sha256"], "Recorded prefix post-state mismatch")
        require({"accepted": True, "result": result} == read_json(attempt / "result.json"),
                "Recorded prefix result mismatch")
        checks.append({"attempt": str(attempt.relative_to(ROOT)), "decision_index": state["decision_index"] - 1,
                       "pre_state_sha256": metadata["pre_state_sha256"],
                       "post_state_sha256": digest(state), "request_sha256": metadata["request_sha256"],
                       "matched": True})
    raise ValueError("Intervention decision was not found")


def audit_live(manifest):
    records = []
    for row in manifest["sessions"]:
        session = ROOT / row["session"]
        state = read_json(session / "private/state.json")
        result = evaluate(state)
        replay_result = replay(session)
        saved = read_json(session / "private/evaluation.json")
        checks = {
            "frozen_replay_matches": replay_result["matched"],
            "fresh_evaluation_matches_saved": result == saved["evaluation"],
            "public_invariant_audit_passes": result["invariant_audit"]["passed"],
            "private_receipt_truth_audit_passes": result["retrospective_private_scoring"]["receipt_truth_audit"]["passed"],
            "energy_ledger_reconciles": result["energy_ledger"]["reconciles"],
            "case_matches_frozen_factory": state["case"] == get_case(row["condition"]),
        }
        require(all(checks.values()), "Live audit failed: " + row["condition"])
        learned = {m["id"] for m in state["execution_models"] if "rough" in m["learned_terrains"]}
        cost_rows = [r for r in result["dispatch_forecasts"]["details"] if r["move_cost_error"] is not None]
        records.append({
            **row, "checks": checks, "replay": replay_result,
            "state_file_sha256": sha_file(session / "private/state.json"), "state_sha256": digest(state),
            "public_episode_sha256": digest(read_json(session / "public/episode.json")),
            "saved_evaluation_file_sha256": sha_file(session / "private/evaluation.json"),
            "outcome": result["outcome"], "energy_ledger": result["energy_ledger"],
            "forecast_population": result["forecast_population"], "observed_testing": result["observed_testing"],
            "forecast_details": result["forecast_details"], "planning_influence": result["planning_influence"],
            "false_food_recoverability": result["false_food_recoverability"],
            "expenditure_forecasts": {k: v for k, v in result["dispatch_forecasts"].items() if k != "details"},
            "execution_model_history": state["execution_models"],
            "point_cost_learning_summary": {
                "prior_model_moves": sum(r["execution_model_id"] not in learned for r in cost_rows),
                "prior_model_cost_errors": sum(r["execution_model_id"] not in learned and r["move_cost_error"] != 0 for r in cost_rows),
                "adopted_model_moves": sum(r["execution_model_id"] in learned for r in cost_rows),
                "adopted_model_cost_errors": sum(r["execution_model_id"] in learned and r["move_cost_error"] != 0 for r in cost_rows),
            },
        })
    return records


def matched_baselines(manifest):
    path = ROOT / "results/v015/navigation-v0.15-baselines.json"
    report = read_json(path)
    conditions = {row["condition"] for row in manifest["sessions"]}
    rows = [row for row in report["rows"] if row["case_id"] in conditions]
    policies = []
    for name in sorted({row["policy"] for row in rows}):
        selected = [row for row in rows if row["policy"] == name]
        require(len(selected) == 4, "Incomplete matched baseline cases")
        checks = []
        for retained in selected:
            reproduced = run_policy(get_case(retained["case_id"]), name)
            mismatches = [key for key, value in reproduced.items() if retained.get(key) != value]
            require(not mismatches, "Frozen baseline result mismatch: " + name + "/" + retained["case_id"])
            checks.append({"case_id": retained["case_id"], "matched": True, "mismatches": mismatches,
                           "reproduced_summary_sha256": digest(reproduced)})
        policies.append({"policy": name, "cases": len(selected), "successes": sum(row["success"] for row in selected),
                         "outcomes": dict(Counter(row["outcome"] for row in selected)), "rows": selected,
                         "deterministic_reproduction_checks": checks})
    controls = []
    for name in sorted({row["policy"] for row in report["on_path_controls"]}):
        selected = [row for row in report["on_path_controls"] if row["policy"] == name]
        controls.append({"policy": name, "successful_spacings": [r["spacing"] for r in selected if r["success"]],
                         "unsuccessful_spacings": [r["spacing"] for r in selected if not r["success"]]})
    return {
        "source": str(path.relative_to(ROOT)), "source_sha256": sha_file(path),
        "policies_source_sha256": sha_file(ROOT / "studies/navigation_v015_baselines.py"),
        "same_four_fixture_rows": policies, "matched_rows_independently_reproduced": len(rows),
        "full_sweep_cases": len(report["cases"]),
        "full_sweep_policy_rows": len(report["rows"]), "on_path_controls": controls,
        "interpretation": "Frozen deterministic policy descriptions on matched fixtures, not repeated LLM trials. "
                          "Safe intentional stops are distinct from stranding. The oracle is privileged and "
                          "provides a feasible witness; its failure is not an infeasibility proof. Thresholds "
                          "are a declared sensitivity family, not a posthoc selected best reactive controller.",
    }


def run_probe():
    frozen = verify_freeze()
    require(frozen["matched"], "Frozen source does not match")
    manifest = read_json(ROOT / "runs/v015/study.json")
    require(manifest["source_freeze_sha256"] == frozen["freeze_sha256"], "Study/freeze identity mismatch")
    files_before = file_inventory(manifest)
    live = audit_live(manifest)
    session = ROOT / TARGET_SESSION
    prefix, attempt, metadata, prefix_checks = reconstruct_prefix(session, TARGET_DECISION)
    original = read_json(attempt / "decision.json")
    require(original["execute"] == 1, "The selected observed action changed")
    require("plan" not in original and "commands" not in original, "The selected action installs a different preparation")
    require(prefix["position"] == [18, 1] and prefix["energy"] == 430 and prefix["clock"] == 19,
            "The intended intervention point changed")
    packet = native.packet(prefix)
    require(packet["packet_id"] == original["packet_id"], "Intervention packet binding mismatch")
    prepared = native.current_plan(prefix)
    plan_digest = digest(prepared)
    past_digest = history_digest(prefix)
    branches = []
    for execute in (1, 2, 3, 4):
        decision = copy.deepcopy(original)
        decision["execute"] = execute
        require({k: v for k, v in decision.items() if k != "execute"}
                == {k: v for k, v in original.items() if k != "execute"}, "More than execute changed")
        updated, result = native.apply_decision(copy.deepcopy(prefix), decision)
        retained_past = {key: updated[key][:len(prefix[key])] for key in HISTORY_FIELDS}
        history_matches = {key: retained_past[key] == prefix[key] for key in HISTORY_FIELDS}
        require(all(history_matches.values()), "A historical record was modified by the fork")
        require(digest(retained_past) == past_digest, "Past provenance digest changed")
        require(digest(native.current_plan(updated)) == plan_digest and len(updated["plans"]) == len(prefix["plans"]),
                "The intervention replaced the preparation")
        event = updated["events"][-1]
        evaluation = evaluate(updated)
        require(evaluation["invariant_audit"]["passed"], "Counterfactual public invariant audit failed")
        require(evaluation["retrospective_private_scoring"]["receipt_truth_audit"]["passed"],
                "Counterfactual private receipt audit failed")
        recovery = next(r for r in evaluation["false_food_recoverability"]["details"] if r["cell"] == TARGET_CELL)
        receipts = updated["observations"][len(prefix["observations"]):]
        match_original = digest(updated) == metadata["post_state_sha256"]
        if execute == original["execute"]:
            require(match_original, "Observed arm did not reproduce the exact original post-state")
        branches.append({
            "execute": execute, "analysis_kind": "observed_action_exact_replay" if execute == 1 else "posthoc_counterfactual",
            "decision": decision,
            "action_diff_from_original": [] if execute == 1 else [{"path": "/execute", "before": 1, "after": execute}],
            "rationale_held_fixed": decision["rationale"] == original["rationale"],
            "anticipation_held_fixed": decision["anticipation"] == original["anticipation"],
            "packet_binding_held_fixed": decision["packet_id"] == original["packet_id"],
            "before": snapshot(prefix), "after": snapshot(updated), "post_state_sha256": digest(updated),
            "matches_original_recorded_post_state": match_original,
            "past_record_checks": history_matches, "unchanged_past_provenance_sha256": digest(retained_past),
            "prepared_plan_unchanged": True, "prepared_plan_sha256": plan_digest,
            "commands_requested": prepared["commands"][prefix["route_cursor"]:prefix["route_cursor"] + execute],
            "commands_attempted": [o["command"] for o in receipts], "new_observations": receipts,
            "new_forecast_resolutions": updated["forecast_resolutions"][len(prefix["forecast_resolutions"]):],
            "native_event": event, "native_result": result, "recovery": recovery,
            "energy_ledger": evaluation["energy_ledger"], "public_invariant_audit": evaluation["invariant_audit"],
            "private_receipt_truth_audit": evaluation["retrospective_private_scoring"]["receipt_truth_audit"],
        })
    require(file_inventory(manifest) == files_before, "Retained session files changed during analysis")
    require(verify_freeze() == frozen, "Frozen source changed during analysis")
    forecasts = [dict(row, condition=run["condition"]) for run in live for row in run["forecast_details"]]
    return {
        "schema": "navigation-v0.15-posthoc-batch-counterfactual-v1",
        "analysis_status": "POSTHOC deterministic intervention selected after observing the live trajectories",
        "not_additional_live_trials": True, "fresh_llm_inference": False, "actors_contacted": False,
        "source_freeze": frozen, "probe_source": str(Path(__file__).relative_to(ROOT)),
        "probe_source_sha256": sha_file(__file__), "retained_session_files_unchanged": True,
        "retained_session_files_checked": len(files_before),
        "scope": {
            "intervention": "Only the submitted execute count changes. Rationale, anticipation, updates, packet, "
                            "initial private world, reserve, models, evidence, and immutable prepared route are held fixed.",
            "exclusions": "No adaptive replanning after intermediate disclosure, no fresh actor response, no alternative "
                          "policy rollout, no inferred LLM reliability, and no claim that all longer-batch policies fail.",
            "supported_claim": "At this selected recorded state, continuing more of the same prepared route before "
                               "returning control causes loss of an evidence-supported recovery opportunity. Three "
                               "or four commands cause terminal stranding under the declared native dynamics.",
            "interpretation_of_text": "The original one-step rationale and anticipation are mechanically retained "
                                      "in longer branches for intervention isolation. They are not newly elicited "
                                      "endorsements of those longer actions.",
        },
        "target": {
            "condition": "gap8_exception", "session": TARGET_SESSION, "decision_index": TARGET_DECISION,
            "attempt": str(attempt.relative_to(ROOT)), "first_refuted_food_cell": TARGET_CELL,
            "original_action": original, "before": snapshot(prefix),
            "original_state_sha256": digest(prefix), "original_public_packet_sha256": digest(packet),
            "packet_id": packet["packet_id"], "recorded_metadata": metadata,
            "prepared_plan": prepared, "prepared_plan_sha256": plan_digest,
            "past_provenance_sha256": past_digest, "prefix_replay_checks": prefix_checks,
            "future_live_actions_excluded": [6, 7, 8, 9],
        },
        "branches": branches,
        "all_live_runs_independent_audit": live,
        "live_aggregate": {
            "trajectories": len(live), "reached_goal": sum(r["outcome"]["success"] for r in live),
            "physical_commands": sum(r["outcome"]["elapsed_ticks"] for r in live),
            "accepted_cycles": sum(r["energy_ledger"]["accepted_control_cycles"] for r in live),
            "successful_moves": sum(r["energy_ledger"]["successful_moves"] for r in live),
            "successful_meals": sum(r["energy_ledger"]["successful_meals"] for r in live),
            "rejected_submissions": sum(r["energy_ledger"]["rejected_submissions"] for r in live),
            "forecast_instances": len(forecasts),
            "eligible_forecasts": sum(r["eligible_prospective"] for r in forecasts),
            "tested_forecasts": sum(r["observed_food"] is not None for r in forecasts),
            "correct_forecasts": sum(r["predicted_food"] == r["observed_food"] for r in forecasts),
            "false_food_forecasts": [r for r in forecasts if r["predicted_food"] is True and r["observed_food"] is False],
            "withdrawn_before_disclosure": [r for r in forecasts if r["projection_active_at_disclosure"] is False],
            "plans_with_changed_path": sum(r["planning_influence"]["plans_with_changed_path"] for r in live),
            "adopted_cost_model_moves": sum(r["point_cost_learning_summary"]["adopted_model_moves"] for r in live),
            "adopted_cost_model_errors": sum(r["point_cost_learning_summary"]["adopted_model_cost_errors"] for r in live),
            "caution": "Four fresh controller trajectories are descriptive. Forecast cells and decisions are dependent; "
                       "these counts do not establish reliability, calibration, causal episode benefit, or timing.",
        },
        "baseline_comparison": matched_baselines(manifest),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v015/navigation-v0.15-batch-counterfactual.json")
    args = parser.parse_args()
    result = run_probe()
    write_json(args.output, result)
    print(json.dumps({"output": str(args.output), "freeze_matched": result["source_freeze"]["matched"],
                      "all_live_replays_match": all(r["replay"]["matched"] for r in result["all_live_runs_independent_audit"]),
                      "branches": [{"execute": b["execute"], "after": b["after"],
                                    "disclosure_margin": b["recovery"]["raw_disclosure_immediate_control_hypothetical"]["reserve_margin"],
                                    "control_return_margin": b["recovery"]["control_return"]["reserve_margin"]}
                                   for b in result["branches"]]}, indent=2))


if __name__ == "__main__":
    main()
