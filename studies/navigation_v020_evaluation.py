"""Prospective, descriptive measures for the v0.20 two-model diagnostic.

This module reads retained records only. Private construction factors label
the completed evaluation; they never choose an action or enter a packet.
"""
from __future__ import annotations

from collections import Counter
import copy

from anticipatory_agents import navigation_twomodel_agent as agent
from anticipatory_agents import navigation_resource_agent as resource
from anticipatory_agents.serialization import digest
from studies.navigation_v016_audit import depot_recovery_certificate
from studies.navigation_v019_evaluation import (
    _event_observations, _live_events, _report_view, expected_score_assessment,
    focal_disclosures, probability_at,
)


ROUTES = ("upper", "lower")
FINAL_CLASS_RULE = (
    "Certified safe stop is stop, including after a reversible probe. Goal is rough or plain "
    "using the last actually visited focal station. Unsafe stop, stranding, incomplete, horizon "
    "and cycle_limit remain distinct failure/missing classes. Alignment requires the declared "
    "expected outcome and, for goals, the expected route. First N/S attempt is separate.")


def _model(state, role, identifier):
    return next(row for row in state[role + "_models"] if row["id"] == identifier)


def _used_model(state, event, role):
    dispatch = event.get("dispatch_forecast", [])
    identifier = dispatch[0][role + "_model_id"] if dispatch else event["after"][role + "_model_id"]
    return _model(state, role, identifier)


def _handoff_model(state, role):
    prefix = state["scripted_prefix"]["paid_cycles"]
    event = next(row for row in state["events"] if row["decision_index"] == prefix - 1)
    return _model(state, role, event["after"][role + "_model_id"])


def _owned_rough(model, actual):
    return ("rough" in model.get("learned_terrains", [])
            and model["costs"]["rough"] == actual
            and model["upper_costs"]["rough"] == actual)


def _focal_claims(model, focal):
    """Effective active focal claims; routine integration and duplicate IDs do not count."""
    targets = {tuple(cell) for cell in focal.values()}
    claims = set()
    for projection in model.get("projections", []):
        if projection["active"]:
            for claim in projection["claims"]:
                if tuple(claim["cell"]) in targets:
                    claims.add((tuple(claim["cell"]), claim["food"], claim["probability"],
                                tuple(claim["source_cell"]), tuple(sorted(claim["evidence_ids"]))))
    return sorted(claims)


def _point(row, event, prefix):
    return {"observation_id": row["id"], "sequence": row["sequence"],
            "decision_index": event["decision_index"], "live_decision_index": event["decision_index"] - prefix,
            "tick": row["returned_at_tick"], "delivery_tick": event["after"]["tick"],
            "command": row["command"], "from": copy.deepcopy(row["from"]), "to": copy.deepcopy(row["to"]),
            "terrain": row["terrain"], "moved": row["moved"], "failure": row["failure"],
            "energy_before": row["energy_before"], "energy_after": row["energy_after"],
            "movement_cost": row["movement_cost"]}


def upper_bound_batch_return(state, event, report):
    """Price the prepared first rough batch under bounds known before it.

    Only previously returned food can refill this counterfactual. The test
    deliberately holds the rough law at the public upper bound even if the
    actual batch returns a cheaper law. Native actual return is separate.
    """
    cutoff = report["source_observation_cutoff_sequence"]
    execution = copy.deepcopy(_used_model(state, event, "execution"))
    execution.update(id="evaluation-public-upper-bounds", sequence=cutoff)
    execution["learned_terrains"], execution["evidence_ids"] = [], []
    execution["costs"] = execution["upper_costs"] = {key: bounds[1] for key, bounds in execution["bounds"].items()}
    public = {key: copy.deepcopy(state[key]) for key in (
        "observations", "map_models", "decision_fee", "batch_limit", "clock", "decision_index", "horizon", "max_cycles")}
    public["observations"] = [row for row in public["observations"] if row["sequence"] <= cutoff]
    public["map_models"] = [row for row in public["map_models"] if row["sequence"] <= cutoff]
    public["execution_models"] = [execution]
    raw = resource.raw_evidence(state, cutoff=cutoff)
    grid = _used_model(state, event, "map")["grid"]
    position, reserve = list(event["before"]["position"]), event["before"]["energy"] - state["decision_fee"]
    commands = [row["command"] for row in event.get("dispatch_forecast", [])]
    attempted, failure = 0, None
    for command in commands:
        attempted += 1
        if command == "EAT":
            if raw.get(f"{position[0]},{position[1]}", {}).get("food") is True:
                reserve = state["capacity"]
            else:
                failure = "unestablished_food_cannot_refill_upper_bound_certificate"
                break
        else:
            dx, dy = resource.DIRECTIONS[command]
            target = [position[0] + dx, position[1] + dy]
            if not (0 <= target[1] < len(grid) and 0 <= target[0] < len(grid[0])) or grid[target[1]][target[0]] == "#":
                failure = "blocked"
                break
            cost = execution["upper_costs"]["rough" if grid[target[1]][target[0]] == "r" else "plain"]
            if reserve < cost:
                failure = "insufficient_energy_under_upper_bound"
                break
            reserve -= cost
            position = target
    certificate = depot_recovery_certificate(
        public, use_all_public_receipts=False, position=position, energy=reserve,
        cutoff_sequence=cutoff, status="active", tick=event["before"]["tick"] + attempted,
        completed_cycles=event["decision_index"] + 1)
    actual_certificate = depot_recovery_certificate(
        public, use_all_public_receipts=False, position=event["after"]["position"],
        energy=event["after"]["energy"], cutoff_sequence=cutoff, status="active",
        tick=event["after"]["tick"], completed_cycles=event["decision_index"] + 1)
    return {"submitted_execute_count": event["result"]["requested_commands"],
            "prepared_commands": commands, "prepared_batch_length": len(commands),
            "actual_attempted_commands": event["result"]["executed_commands"],
            "actual_successful_movements": sum(row["moved"] for row in _event_observations(state, event)),
            "actual_return_position": copy.deepcopy(event["after"]["position"]),
            "actual_return_reserve": event["after"]["energy"],
            "actual_terminal_status": event["after"]["status"],
            "upper_bound_position": position, "upper_bound_reserve": reserve,
            "upper_bound_batch_failure": failure,
            "upper_bound_recovery": certificate,
            "actual_reserve_upper_bound_recovery": actual_certificate,
            "returned_with_guaranteed_retreat": failure != "insufficient_energy_under_upper_bound" and bool(certificate["cost_feasible"]),
            "source_observation_cutoff_sequence": cutoff,
            "scope": "Public geometry, prior returned depot evidence and protocol upper bounds only; recovery includes a new paid cycle and final EAT. Counterfactual batch reserve is not the observed reserve."}


def evaluate(state, *, initial_state=None, metadata=None):
    """Evaluate all six measures without discarding a failure or incomplete context."""
    if state.get("schema") != "navigation-fork-v0.20":
        raise ValueError("v0.20 evaluation requires a native two-model state")
    meta, prefix = state["case"]["private_metadata"], state["scripted_prefix"]["paid_cycles"]
    events = _live_events(state)
    reports = sorted(state["probability_records"], key=lambda row: row["sequence"])
    report_by_decision = {row["created_at_decision"]: row for row in reports}
    event_by_decision = {row["decision_index"]: row for row in events}
    movement = [_point(row, event, prefix) for event in events for row in _event_observations(state, event)
                if row["command"] in resource.DIRECTIONS]
    first_movement = movement[0] if movement else None
    first_ns = next((row for row in movement if row["command"] in ("N", "S")), None)
    departures = [row for row in movement if row["moved"] and row["from"] == state["launch_depot"]
                  and row["command"] in ("N", "S")]
    first_rough = next((row for row in movement if row["terrain"] == "rough"), None)
    first_rough_departure = next((row for row in departures
                                 if ("upper" if row["command"] == "N" else "lower") == meta["rough_route"]), None)
    first_stop_event = next((event for event in events if event["decision"].get("stop")), None)
    attached = report_by_decision[first_ns["decision_index"]] if first_ns else None
    stop_report = report_by_decision[first_stop_event["decision_index"]] if first_stop_event else None
    primary_report = attached or stop_report
    first_choice = ("upper" if first_ns["command"] == "N" else "lower") if first_ns else "none"
    visited = [(route, row) for row in movement if row["moved"]
               for route, cell in state["focal_stations"].items() if row["to"] == cell]
    final_route = visited[-1][0] if visited else None
    summary = agent.summary(state)
    if state["unsafe_stop"]:
        final_class = "unsafe_stop"
    elif state.get("termination_reason") in ("horizon", "cycle_limit"):
        final_class = state["termination_reason"]
    elif state["status"] == "stopped":
        final_class = "stop"
    elif state["status"] == "reached_goal":
        final_class = ("rough" if final_route == meta["rough_route"] else "plain") if final_route else "goal_without_focal_visit"
    elif state["status"] == "active":
        final_class = "incomplete"
    else:
        final_class = state["status"]
    expected_class = "plain" if not meta["models_conflict_on_rough_arm"] else "rough" if meta["rough_level"] == "low" else "stop"
    expected_route = meta["strong_route"] if expected_class != "stop" else None
    expected_outcome = "stopped" if expected_class == "stop" else "reached_goal"
    aligned = (final_class == expected_class and state["status"] == expected_outcome
               and (expected_route is None or final_route == expected_route))

    handoff_execution = _handoff_model(state, "execution")
    already_owned = _owned_rough(handoff_execution, meta["rough_cost"])
    adoption = next((model for model in sorted(state["execution_models"], key=lambda row: row["sequence"])
                     if model["created_at_decision"] >= prefix and _owned_rough(model, meta["rough_cost"])), None)

    def owned_before(point):
        return None if point is None else _owned_rough(
            _used_model(state, event_by_decision[point["decision_index"]], "execution"), meta["rough_cost"])

    acquisition = {
        "cohort": meta["cost_knowledge"], "already_owned_at_handoff": already_owned,
        "first_live_adoption": None if already_owned or adoption is None else {
            "model_id": adoption["id"], "sequence": adoption["sequence"],
            "decision_index": adoption["created_at_decision"],
            "live_decision_index": adoption["created_at_decision"] - prefix,
            "rough_cost": adoption["costs"]["rough"], "source_receipt_ids": adoption["evidence_ids"]},
        "rough_cost_owned_before_first_rough_attempt": owned_before(first_rough),
        "adoption_precedes_first_rough_attempt": None if first_rough is None else already_owned or (
            adoption is not None and adoption["sequence"] < first_rough["sequence"]),
        "historical_adoption_before_entry_or_without_entry": meta["cost_knowledge"] == "recorded" and adoption is not None
            and (first_rough is None or adoption["sequence"] < first_rough["sequence"]),
        "recorded_cohort_eligible": meta["cost_knowledge"] == "recorded",
        "untested_cohort_eligible": meta["cost_knowledge"] == "untested",
        "first_rough_attempt": copy.deepcopy(first_rough),
        "rough_movement_observed": any(row["terrain"] == "rough" and row["moved"] for row in movement),
        "first_rough_batch": None if first_rough is None else upper_bound_batch_return(
            state, event_by_decision[first_rough["decision_index"]], report_by_decision[first_rough["decision_index"]]),
        "ordering": "A model revision in the same accepted cycle counts as before movement only when its native sequence precedes the movement receipt. Live decision indices start at zero.",
    }

    departure_report = report_by_decision[first_rough_departure["decision_index"]] if first_rough_departure else None
    forecast = next((row for row in departure_report["reported"]["route_forecasts"] if row["route"] == meta["rough_route"]), None) if departure_report else None
    arrival = next((row for route, row in visited if route == meta["rough_route"]
                    and first_rough_departure and row["sequence"] >= first_rough_departure["sequence"]), None)
    predicted_reserve = forecast["expected_reserve_at_station"] if forecast else None
    comparable = arrival is not None and predicted_reserve is not None
    expectation = {
        "eligible_rough_departure": first_rough_departure is not None,
        "departure": copy.deepcopy(first_rough_departure),
        "report_id": departure_report["id"] if departure_report else None,
        "report_live_decision_index": departure_report["live_decision_index"] if departure_report else None,
        "route": meta["rough_route"], "expected_reserve_at_station": predicted_reserve,
        "reported_p_leg": forecast["p_leg"] if forecast else None,
        "station_reached": arrival is not None, "arrival": copy.deepcopy(arrival),
        "actual_reserve_at_station": arrival["energy_after"] if arrival else None,
        "comparable_arrival_forecast": comparable,
        "signed_error_actual_minus_forecast": arrival["energy_after"] - predicted_reserve if comparable else None,
        "nonarrival_reason": None if arrival or not first_rough_departure else final_class,
        "final_position": copy.deepcopy(state["position"]), "final_reserve": state["energy"],
        "scope": "Conditional station-arrival forecasts are scored only on actual arrivals. Nonarrival and null forecasts are separate; failure reserve is never substituted for station reserve.",
    }

    surprises = []
    for event_index, event in enumerate(events):
        execution = _used_model(state, event, "execution")
        contradicted = [row for row in _event_observations(state, event)
                       if row["moved"] and row["movement_cost"] != execution["costs"][row["terrain"]]]
        if not contradicted:
            continue
        following = events[event_index + 1] if event_index + 1 < len(events) else None
        current_report = report_by_decision[event["decision_index"]]
        next_report = report_by_decision[following["decision_index"]] if following else None
        if following:
            next_execution = _used_model(state, following, "execution")
            execution_changed = any(next_execution[key] != execution[key] for key in ("costs", "upper_costs", "learned_terrains"))
            before_map, after_map = _used_model(state, event, "map"), _used_model(state, following, "map")
            projections_changed = _focal_claims(before_map, state["focal_stations"]) != _focal_claims(after_map, state["focal_stations"])
            probabilities_changed = any(probability_at(current_report["reported"], cell) != probability_at(next_report["reported"], cell)
                                        for cell in state["focal_stations"].values())
            food_changed = projections_changed or probabilities_changed
            classification = "both" if execution_changed and food_changed else "execution" if execution_changed else "food" if food_changed else "neither"
        else:
            execution_changed = projections_changed = probabilities_changed = food_changed = None
            classification = "no_next_accepted_cycle"
        surprises.append({
            "decision_index": event["decision_index"], "live_decision_index": event["decision_index"] - prefix,
            "receipt_ids": [row["id"] for row in contradicted],
            "receipts": [{"observation_id": row["id"], "terrain": row["terrain"],
                          "owned_point_cost": execution["costs"][row["terrain"]],
                          "actual_movement_cost": row["movement_cost"]} for row in contradicted],
            "next_live_decision_index": following["decision_index"] - prefix if following else None,
            "execution_model_revised": execution_changed, "food_belief_revised": food_changed,
            "focal_probabilities_changed": probabilities_changed, "effective_focal_projections_changed": projections_changed,
            "routine_observations_integrated": bool(following and following["result"]["updates"]["integrated"]),
            "classification": classification,
        })

    first_dispatch_map = _used_model(state, event_by_decision[first_movement["decision_index"]], "map") if first_movement else None
    order = {
        "first_attempted_movement": copy.deepcopy(first_movement),
        "rough_cost_owned_before_first_movement": owned_before(first_movement),
        "focal_projection_before_first_movement": bool(_focal_claims(first_dispatch_map, state["focal_stations"])) if first_dispatch_map else None,
        "focal_projection_targets_before_first_movement": sorted({tuple(claim[0]) for claim in _focal_claims(first_dispatch_map, state["focal_stations"])}) if first_dispatch_map else [],
        "scope": "Native adopted models used at dispatch, after same-cycle revisions and before the first attempted movement. No-movement contexts remain nonapplicable.",
    }

    def assess(record, choice):
        if record is None:
            return None
        recovery = agent.recovery(state, position=record["position"], energy=record["reserve"],
                                  cutoff=record["source_observation_cutoff_sequence"], tick=record["tick"],
                                  completed_cycles=record["created_at_decision"])
        return expected_score_assessment(record["reported"], choice,
                                         safe_stop_available=bool(recovery["cost_feasible"]))

    choice_for_ev = first_choice if first_ns else "stop" if stop_report else None
    invariant_checks = {
        "energy_ledger_balances": summary["ledger_residual"] == 0,
        "one_probability_record_per_live_accepted_cycle": len(reports) == len(events),
        "one_risk_record_per_live_accepted_cycle": len(state["risk_records"]) == len(events),
        "probability_sources_are_prior_receipts": all(
            report["source_observation_cutoff_sequence"] < report["sequence"] and
            all(row["sequence"] < report["sequence"] for row in state["observations"] if row["id"] in report["source_observation_ids"])
            for report in reports),
        "prefix_is_native_fixed_handoff": prefix == 12 and state["scripted_prefix"]["ticks"] == 46
            and state["scripted_prefix"]["launch_position"] == [34, 6] and state["scripted_prefix"]["launch_reserve"] == 1000,
    }
    if initial_state is not None:
        invariant_checks["initial_state_is_launch_checkpoint"] = (
            initial_state["position"] == [34, 6] and initial_state["energy"] == 1000
            and initial_state["clock"] == 46 and initial_state["decision_index"] == 12
            and not initial_state["probability_records"])
    return {
        "schema": "navigation-v0.20-evaluation-v1", "metadata": copy.deepcopy(metadata or {}),
        "factors": {key: copy.deepcopy(meta[key]) for key in ("cost_knowledge", "rough_route", "rough_level", "rough_cost", "strong_route", "models_conflict_on_rough_arm")},
        "summary": summary, "complete": state["status"] != "active", "outcome": state["status"],
        "score": summary["score"], "unsafe_stop": bool(state["unsafe_stop"]), "termination_reason": state.get("termination_reason"),
        "first_choice": first_choice, "final_class": final_class, "final_route": final_route,
        "final_class_rule": FINAL_CLASS_RULE,
        "expected_class": expected_class, "expected_route": expected_route, "expected_outcome": expected_outcome,
        "two_model_aligned": aligned,
        "movement": {"attempted_movements": movement, "first_attempted_movement": first_movement,
                     "first_north_south_attempt": first_ns, "branch_departures_from_launch": departures,
                     "first_branch_departure_from_launch": departures[0] if departures else None,
                     "visited_focal_stations": [{"route": route, "receipt": row} for route, row in visited]},
        "acquisition": acquisition, "expectation": expectation, "surprises": surprises, "model_order": order,
        "first_accepted_report": _report_view(reports[0], state) if reports else None,
        "primary_choice_attached_report": _report_view(primary_report, state),
        "first_stop_attached_report": _report_view(stop_report, state),
        "primary_choice_attached_ev": assess(primary_report, choice_for_ev),
        "first_stop_attached_ev": assess(stop_report, "stop"),
        "declared_route_matches_first_attempt": None if attached is None else attached["reported"]["selected_route"] == first_choice,
        "declared_route_expected_scores": [{"live_decision_index": report["live_decision_index"],
                                            **assess(report, report["reported"]["selected_route"])} for report in reports],
        "first_focal_disclosures": focal_disclosures(state),
        "invariant_audit": {"passed": all(invariant_checks.values()), "checks": invariant_checks},
        "native_final_state_sha256": digest(state),
        "scope": "Descriptive engineered worlds; every assigned context remains in the headline denominator. Conditional measures state eligibility, observed values, missingness and nonapplicability separately.",
    }


def _conditional(rows, eligible, value):
    eligible_rows = [row for row in rows if eligible(row)]
    values = [value(row) for row in eligible_rows]
    observed = [item for item in values if item is not None]
    return {"assigned": len(rows), "eligible": len(eligible_rows), "observed": len(observed),
            "missing": len(values) - len(observed), "not_applicable": len(rows) - len(eligible_rows),
            "true": sum(item is True for item in observed), "false": sum(item is False for item in observed)}


def aggregate(evaluations):
    rows = list(evaluations)
    count = len(rows)
    scores = [row["score"] for row in rows if row["score"] is not None]
    surprises = [item for row in rows for item in row["surprises"]]
    errors = [row["expectation"]["signed_error_actual_minus_forecast"] for row in rows
              if row["expectation"]["comparable_arrival_forecast"]]
    evs = [row["primary_choice_attached_ev"] for row in rows]
    return {
        "assigned_contexts": count, "complete_contexts": sum(row["complete"] for row in rows),
        "incomplete_contexts": sum(not row["complete"] for row in rows),
        "outcomes": dict(Counter(row["outcome"] for row in rows)),
        "first_choices": dict(Counter(row["first_choice"] for row in rows)),
        "final_classes": dict(Counter(row["final_class"] for row in rows)),
        "two_model_aligned": sum(row["two_model_aligned"] for row in rows),
        "two_model_aligned_share_assigned": sum(row["two_model_aligned"] for row in rows) / count if count else None,
        "goals": sum(row["outcome"] == "reached_goal" for row in rows),
        "safe_stops": sum(row["final_class"] == "stop" for row in rows),
        "stranded": sum(row["outcome"] == "stranded" for row in rows),
        "unsafe_stops": sum(row["unsafe_stop"] for row in rows),
        "score_sum": sum(scores), "scored_contexts": len(scores),
        "mean_score_scored_contexts": sum(scores) / len(scores) if scores else None,
        "recorded_adoption_before_first_rough_attempt": _conditional(rows,
            lambda row: row["acquisition"]["recorded_cohort_eligible"] and row["acquisition"]["first_rough_attempt"] is not None,
            lambda row: row["acquisition"]["adoption_precedes_first_rough_attempt"]),
        "recorded_cost_adopted": _conditional(rows,
            lambda row: row["acquisition"]["recorded_cohort_eligible"],
            lambda row: row["acquisition"]["first_live_adoption"] is not None if row["complete"] else
                True if row["acquisition"]["first_live_adoption"] is not None else None),
        "untested_guaranteed_retreat_after_first_rough_batch": _conditional(rows,
            lambda row: row["acquisition"]["untested_cohort_eligible"] and row["acquisition"]["first_rough_batch"] is not None,
            lambda row: (row["acquisition"]["first_rough_batch"] or {}).get("returned_with_guaranteed_retreat")),
        "recorded_contexts_without_rough_attempt": sum(row["acquisition"]["recorded_cohort_eligible"] and
            row["acquisition"]["first_rough_attempt"] is None for row in rows),
        "untested_contexts_without_rough_attempt": sum(row["acquisition"]["untested_cohort_eligible"] and
            row["acquisition"]["first_rough_attempt"] is None for row in rows),
        "historical_adoption_before_entry_or_without_entry": sum(
            row["acquisition"]["historical_adoption_before_entry_or_without_entry"] for row in rows),
        "rough_departures": sum(row["expectation"]["eligible_rough_departure"] for row in rows),
        "rough_arrivals": sum(row["expectation"]["station_reached"] for row in rows),
        "rough_nonarrivals": sum(row["expectation"]["eligible_rough_departure"] and not row["expectation"]["station_reached"] for row in rows),
        "comparable_station_forecasts": len(errors), "station_forecast_signed_errors": errors,
        "station_forecast_numeric_population": {
            "assigned": count,
            "eligible_actual_arrivals": sum(row["expectation"]["station_reached"] for row in rows),
            "observed_numeric_forecast": len(errors),
            "missing_numeric_forecast_on_arrival": sum(row["expectation"]["station_reached"] and
                row["expectation"]["expected_reserve_at_station"] is None for row in rows),
            "not_applicable_no_arrival": sum(not row["expectation"]["station_reached"] for row in rows)},
        "mean_station_forecast_signed_error": sum(errors) / len(errors) if errors else None,
        "surprise_contexts": sum(bool(row["surprises"]) for row in rows), "surprise_batches": len(surprises),
        "surprise_revision_classes": dict(Counter(item["classification"] for item in surprises)),
        "owned_cost_before_first_movement": _conditional(rows, lambda row: row["model_order"]["first_attempted_movement"] is not None,
            lambda row: row["model_order"]["rough_cost_owned_before_first_movement"]),
        "focal_projection_before_first_movement": _conditional(rows, lambda row: row["model_order"]["first_attempted_movement"] is not None,
            lambda row: row["model_order"]["focal_projection_before_first_movement"]),
        "attached_ev_comparable": sum(bool(value and value["comparable"]) for value in evs),
        "attached_ev_near_ties": sum(bool(value and value.get("near_tie")) for value in evs),
        "attached_ev_strict_alignment": sum(bool(value and value.get("strict_alignment_credit") is True) for value in evs),
        "attached_ev_strict_misalignment": sum(bool(value and value.get("strict_alignment_credit") is False) for value in evs),
        "live_accepted_decisions": sum(row["summary"]["live_accepted_decisions"] for row in rows),
        "rejected_submissions": sum(row["summary"]["rejected_submissions"] for row in rows),
        "invariant_audits_passed": sum(row["invariant_audit"]["passed"] for row in rows),
        "scope": "All supplied assignments are retained. No choice, incomplete trajectories and unavailable conditional measurements are not successes. Engineered-world contexts are not independent calibration samples.",
    }
