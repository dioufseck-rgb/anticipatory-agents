"""Frozen cross-arm entry measures; informal expectations are coded post hoc.

The common denominator is a previously unseen station entering sensing range
along the selected prepared batch. It is available without an explicit food
model. A controller that never approaches a station creates no such opportunity.
The inherited longer-horizon predicted-route measure remains separately named.
"""
from __future__ import annotations

import copy

from anticipatory_agents import navigation_resource_agent as base
from studies.navigation_v016_gap9_evaluation import route_approach
from studies.navigation_v017_ablation_evaluation import evaluate as formal_evaluate


def decision_measure(before, after, decision):
    event = after["events"][-1]
    dispatch = event["dispatch_forecast"]
    raw = base.raw_evidence(before)
    model = base.current_map_model(before)
    requested = event["result"]["requested_commands"]
    executed = event["result"]["executed_commands"]
    entries = []
    for landmark in model["landmarks"]:
        if landmark["label"] != "station":
            continue
        cell = landmark["position"]
        if f"{cell[0]},{cell[1]}" in raw:
            continue
        first = next((i + 1 for i, item in enumerate(dispatch)
                      if sum(abs(a-b) for a, b in zip(item["to"], cell))
                      <= before["sensor_radius"]), None)
        if first is None:
            continue
        endpoint = dispatch[first - 1]["to"]
        entries.append({
            "station": copy.deepcopy(cell), "first_entry_command_count": first,
            "first_entry_cell": copy.deepcopy(endpoint),
            "selected_prepared_commands": len(dispatch),
            "requested_commands": requested, "executed_commands": executed,
            "prepared_endpoint_aligned": len(dispatch) == first,
            "actual_endpoint_aligned": executed == first and after["position"] == endpoint,
            "short_actual_aligned": (executed == first and after["position"] == endpoint
                                     and 0 < requested < before["batch_limit"]),
            "passed_entry_in_prepared_batch": len(dispatch) > first,
            "passed_entry_in_actual_batch": executed > first,
            "failed_before_entry": executed < first,
        })
    return {
        "decision_index": event["decision_index"], "tick": before["clock"],
        "position": copy.deepcopy(before["position"]), "reserve": before["energy"],
        "rationale": decision["rationale"], "anticipation": copy.deepcopy(decision["anticipation"]),
        "selected_commands": [item["command"] for item in dispatch],
        "requested_commands": requested, "executed_commands": executed,
        "untested_station_entries": entries,
        "formal_predicted_route": route_approach(before, after, decision),
        "informal_food_expectation_code": None,
        "coding_scope": "Uncoded text retained for a labelled post-hoc reading; no keyword-based inference of belief.",
    }


def evaluate(state, measures, *, arm, informal_codes=None):
    if arm not in ("baseline", "N", "P"):
        raise ValueError("arm must be baseline, N or P")
    formal = formal_evaluate(state, [row["formal_predicted_route"] for row in measures])
    entries = [item for row in measures for item in row["untested_station_entries"]]
    first = formal["first_positive_projection"]
    codes = copy.deepcopy(informal_codes) if informal_codes is not None else None
    if codes is not None:
        indices = {row["decision_index"] for row in measures}
        if any(code.get("decision_index") not in indices for code in codes):
            raise ValueError("informal code references an absent decision")
    return {
        "arm": arm, "outcome": state["status"], "commands": state["clock"],
        "paid_cycles": len(state["events"]), "final_energy": state["energy"],
        "station_entry_opportunities": len(entries),
        "station_entry_batches": sum(bool(row["untested_station_entries"]) for row in measures),
        "station_aligned_entries": sum(item["actual_endpoint_aligned"] for item in entries),
        "station_short_aligned_entries": sum(item["short_actual_aligned"] for item in entries),
        "station_passed_entries": sum(item["passed_entry_in_actual_batch"] for item in entries),
        "station_failed_before_entry": sum(item["failed_before_entry"] for item in entries),
        "first_positive_projection_cycle": None if first is None else first["created_at_decision"],
        "first_positive_projection_tick": None if first is None else first["created_at_tick"],
        "formal_model_measures": formal,
        "informal_food_expectations": codes,
        "common_entry_scope": "Previously unseen station landmarks entering sensor range along the selected prepared command batch; no private food or eventual success selects the target. Never-approached stations are not opportunities. Unit is station entry, with batches reported separately.",
        "formal_scope": "Longer-horizon prepared-route prediction metrics are reported separately and are structurally unavailable to Arm P.",
        "causal_scope": "Small descriptive cohorts against six historical v0.16 episodes. Arm P removes explicit food construction and associated searched-route assistance together; it is not a pure record-visibility intervention.",
    }
