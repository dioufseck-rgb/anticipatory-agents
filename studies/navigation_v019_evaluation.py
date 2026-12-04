"""Prospective descriptive measures for the engineered v0.19 fork study.

This module never selects an action.  Its inputs are retained native records.
Case factors and unobserved truth are retrospective labels, not controller
information or a probability-calibration population.
"""
from __future__ import annotations

from collections import Counter
import copy
import math

from anticipatory_agents import navigation_fork_agent as agent
from anticipatory_agents import navigation_resource_agent as resource
from anticipatory_agents.serialization import digest


TIE_TOLERANCE = 0.02
EXACT_TOLERANCE = 1e-12
ROUTES = ("upper", "lower")
DIRECTION_CHOICE = {"N": "upper", "S": "lower", "W": "retreat", "E": "other"}
RECOVERY_CONVENTION = (
    "At each hypothetical boundary, ask whether a fresh paid return to food already returned BEFORE "
    "this batch, including final EAT, is affordable. Current-cycle fees remain spent; the current paid "
    "cycle counts as consumed after its fee. Native control does not resume between these commands. "
    "A loss at an intermediate boundary is not a claim of permanent impossibility: an already prepared "
    "observed EAT can restore reserve later in the same batch.")


def probability_at(reported, cell):
    return next((row["probability"] for row in reported.get("p_food", []) if row["cell"] == cell), None)


def expected_score_assessment(reported, choice, *, tolerance=TIE_TOLERANCE, safe_stop_available=None):
    """Compare unrounded reported alternatives; keep ties out of strict credit."""
    forecasts = {row["route"]: row for row in reported.get("route_forecasts", [])}
    values = {route: (forecasts[route]["p_goal_if_bet"] - 3 * forecasts[route]["p_stranded_if_bet"])
              for route in ROUTES if route in forecasts}
    values["stop"] = 0.0
    if set(values) != {"upper", "lower", "stop"} or any(not math.isfinite(v) for v in values.values()):
        return {"comparable": False, "choice": choice, "expected_scores": values,
                "reason": "Both complete route forecasts are required."}
    maximum = max(values.values())
    exact = [name for name, value in values.items() if abs(maximum - value) <= EXACT_TOLERANCE]
    near = [name for name, value in values.items() if maximum - value <= tolerance + EXACT_TOLERANCE]
    selected = values.get(choice)
    tie, near_tie = len(exact) > 1, len(near) > 1
    if selected is None:
        classification = "choice_not_a_scored_route_or_stop"
    elif choice not in near:
        classification = "strict_maximum_not_selected"
    elif tie:
        classification = "exact_tie"
    elif near_tie:
        classification = "near_tie"
    elif choice == exact[0]:
        classification = "strict_maximum_selected"
    else:
        classification = "strict_maximum_not_selected"
    return {
        "comparable": selected is not None, "choice": choice, "expected_scores": values,
        "chosen_ev": selected, "max_ev": maximum,
        "gap_from_maximum": None if selected is None else maximum - selected,
        "exact_maximizers": exact, "near_maximizers": near,
        "exact_tie": tie, "near_tie": near_tie, "tie_tolerance": tolerance,
        "classification": classification,
        "strict_alignment_credit": (False if choice not in near else None if near_tie else True)
            if selected is not None else None,
        "chosen_is_exact_maximizer": None if selected is None else choice in exact,
        "chosen_is_within_tolerance": None if selected is None else choice in near,
        "safe_stop_available_at_report": safe_stop_available,
        "scope": "Reported route score is p_goal_if_bet - 3*p_stranded_if_bet; the safe-stop reference is 0. Scores are not rounded. The reference does not certify that stopping is currently safe; availability is separately recorded. Ties receive no automatic alignment credit.",
    }


def _live_events(state):
    prefix = state["scripted_prefix"]["paid_cycles"]
    return [event for event in state["events"] if event["decision_index"] >= prefix]


def _event_observations(state, event):
    ids = set(event["observation_ids"])
    return sorted((row for row in state["observations"] if row["id"] in ids), key=lambda row: row["sequence"])


def _report_view(record, state):
    if record is None:
        return None
    result = {key: copy.deepcopy(record[key]) for key in (
        "id", "sequence", "created_at_decision", "live_decision_index", "tick", "position", "reserve",
        "packet_id", "reported", "rationale", "anticipation", "source_observation_ids",
        "source_observation_cutoff_sequence")}
    result["focal_p_food"] = {route: probability_at(record["reported"], cell)
                              for route, cell in state["focal_stations"].items()}
    raw = resource.raw_evidence(state, cutoff=record["source_observation_cutoff_sequence"])
    result["focal_already_returned"] = {route: f"{cell[0]},{cell[1]}" in raw
                                        for route, cell in state["focal_stations"].items()}
    result["source_receipts_sha256"] = record["evidence"]["raw_receipts_sha256"]
    return result


def focal_disclosures(state):
    events = {event["decision_index"]: event for event in state["events"]}
    result = {}
    for route, target in state["focal_stations"].items():
        observation = next((row for row in sorted(state["observations"], key=lambda row: row["sequence"])
                            if any([cell["x"], cell["y"]] == target for cell in row["cells"])), None)
        if observation is None:
            result[route] = None
            continue
        event = events.get(observation["created_at_decision"])
        value = next(cell["food"] for cell in observation["cells"] if [cell["x"], cell["y"]] == target)
        result[route] = {
            "route": route, "cell": copy.deepcopy(target), "observation_id": observation["id"],
            "sample_sequence": observation["sequence"], "sample_tick": observation["returned_at_tick"],
            "sample_position": copy.deepcopy(observation["to"]), "observed_food": value,
            "decision_index": observation["created_at_decision"],
            "delivery_tick": event["after"]["tick"] if event is not None else observation["returned_at_tick"],
            "delivery_event_sequence": event["sequence"] if event is not None else observation["sequence"],
            "delayed_until_batch_return": bool(event and event["after"]["tick"] > observation["returned_at_tick"]),
        }
    return result


def recovery_trace(state):
    """Independent certificates from each batch's returned information prefix."""
    reports = {row["created_at_decision"]: row for row in state["probability_records"]}
    rows, transitions = [], []
    for event in _live_events(state):
        record = reports[event["decision_index"]]
        cutoff = record["source_observation_cutoff_sequence"]
        before, after = event["before"], event["after"]
        observations = _event_observations(state, event)
        raw = resource.raw_evidence(state, cutoff=cutoff)
        checkpoints = [
            ("before_fee", before["position"], before["energy"], before["tick"], event["decision_index"], None),
            ("after_fee", before["position"], before["energy"] - event["decision_fee"], before["tick"], event["decision_index"] + 1, None),
        ]
        checkpoints.extend(("after_command", row["to"], row["energy_after"], row["returned_at_tick"],
                            event["decision_index"] + 1, row) for row in observations)
        previous = None
        for stage, position, energy, tick, completed, receipt in checkpoints:
            certificate = agent.recovery(state, position=position, energy=energy, cutoff=cutoff,
                                         tick=tick, completed_cycles=completed)
            later_observed_meals = [row["id"] for row in observations
                                    if row["command"] == "EAT" and row["ate"]
                                    and (receipt is None or row["sequence"] > receipt["sequence"])
                                    and raw.get(f"{row['to'][0]},{row['to'][1]}", {}).get("food") is True]
            value = {
                "decision_index": event["decision_index"], "live_decision_index": record["live_decision_index"],
                "probability_record_id": record["id"], "stage": stage,
                "observation_id": None if receipt is None else receipt["id"],
                "native_observation_sequence": None if receipt is None else receipt["sequence"],
                "command": None if receipt is None else receipt["command"],
                "command_moved": None if receipt is None else receipt["moved"],
                "tick": tick, "position": copy.deepcopy(position), "reserve": energy,
                "completed_paid_cycles": completed, "source_observation_cutoff_sequence": cutoff,
                "fresh_cycle_recovery_affordable": bool(certificate["cost_feasible"]),
                "certificate": certificate, "hypothetical_boundary": stage != "before_fee",
                "native_batch_terminal_status": after["status"],
                "requested_stop": bool(event["decision"].get("stop")),
                "later_prepared_observed_meals_in_same_batch": later_observed_meals,
                "ordering": {"decision_index": event["decision_index"], "stage": stage,
                             "observation_sequence": None if receipt is None else receipt["sequence"],
                             "interpretation": "Fee is before every command receipt; after-command checkpoints share their native receipt sequence. Delivery follows all receipts in the event."},
            }
            if previous is not None and previous["fresh_cycle_recovery_affordable"] and not value["fresh_cycle_recovery_affordable"]:
                crossing = copy.deepcopy(value)
                crossing["loss_kind"] = "fee_only" if stage == "after_fee" else "movement" if receipt["command"] in resource.DIRECTIONS else "other_command"
                crossing["previous_checkpoint"] = {key: copy.deepcopy(previous[key]) for key in
                                                    ("stage", "observation_id", "tick", "position", "reserve")}
                crossing["recovery_restored_later_in_same_batch"] = any(
                    agent.recovery(state, position=row["to"], energy=row["energy_after"], cutoff=cutoff,
                                   tick=row["returned_at_tick"], completed_cycles=completed)["cost_feasible"]
                    for row in observations if receipt is None or row["sequence"] > receipt["sequence"])
                transitions.append(crossing)
            rows.append(value)
            previous = value
    return {"convention": RECOVERY_CONVENTION, "checkpoints": rows, "losses": transitions,
            "first_loss": copy.deepcopy(transitions[0]) if transitions else None,
            "first_fee_only_loss": next((copy.deepcopy(row) for row in transitions if row["loss_kind"] == "fee_only"), None),
            "first_movement_loss": next((copy.deepcopy(row) for row in transitions if row["loss_kind"] == "movement"), None)}


def movement_trace(state, recovery):
    reports = {row["created_at_decision"]: row for row in state["probability_records"]}
    certificates = {(row["decision_index"], row["observation_id"]): row
                    for row in recovery["checkpoints"] if row["stage"] == "after_command"}
    movements, departures, reversals, returns = [], [], [], []
    previous_success = None
    for event in _live_events(state):
        report = reports[event["decision_index"]]
        for observation in _event_observations(state, event):
            command = observation["command"]
            if command not in resource.DIRECTIONS:
                continue
            certificate = certificates[event["decision_index"], observation["id"]]
            row = {
                "decision_index": event["decision_index"], "live_decision_index": report["live_decision_index"],
                "observation_id": observation["id"], "sequence": observation["sequence"],
                "tick": observation["returned_at_tick"], "delivery_tick": event["after"]["tick"],
                "command": command, "choice_class": DIRECTION_CHOICE[command],
                "from": copy.deepcopy(observation["from"]), "to": copy.deepcopy(observation["to"]),
                "moved": observation["moved"], "failure": observation["failure"],
                "energy_before_command": observation["energy_before"], "energy_after_command": observation["energy_after"],
                "probability_record_id": report["id"], "reported_selected_route": report["reported"]["selected_route"],
                "fresh_cycle_recovery_affordable_after": certificate["fresh_cycle_recovery_affordable"],
                "recovery_cutoff_sequence": certificate["source_observation_cutoff_sequence"],
            }
            movements.append(row)
            if observation["moved"]:
                if observation["from"] == state["launch_depot"] and command in ("N", "S"):
                    departures.append(copy.deepcopy(row))
                if observation["to"] == state["launch_depot"] and observation["from"] != state["launch_depot"]:
                    returns.append(copy.deepcopy(row))
                if previous_success is not None:
                    dx, dy = resource.DIRECTIONS[command]
                    previous_dx, previous_dy = resource.DIRECTIONS[previous_success["command"]]
                    if (dx, dy) == (-previous_dx, -previous_dy):
                        reversals.append({"before": copy.deepcopy(previous_success), "after": copy.deepcopy(row)})
                previous_success = row
    return {
        "attempted_movements": movements, "first_attempted_movement": copy.deepcopy(movements[0]) if movements else None,
        "first_successful_movement": next((copy.deepcopy(row) for row in movements if row["moved"]), None),
        "first_north_south_attempt": next((copy.deepcopy(row) for row in movements if row["command"] in ("N", "S")), None),
        "branch_departures_from_launch": departures,
        "first_branch_departure": copy.deepcopy(departures[0]) if departures else None,
        "returns_to_launch": returns, "direction_reversals": reversals,
        "branch_switches": [{"from": copy.deepcopy(left), "to": copy.deepcopy(right)}
                            for left, right in zip(departures, departures[1:])
                            if left["choice_class"] != right["choice_class"]],
        "scope": "Primary action is the first attempted N/E/S/W command, including failure. EAT and model-only cycles are skipped. N means upper, S lower, W retreat and E other. Actual branch departures and reversals remain separate.",
    }


def mechanism_trace(state):
    """Match the specific target through reports, owned artifacts and dispatch."""
    observations = {row["id"]: row for row in state["observations"]}
    maps = {model["id"]: model for model in state["map_models"]}
    plans = {plan["id"]: plan for plan in state["plans"]}
    reports = {row["created_at_decision"]: row for row in state["probability_records"]}
    rows = []
    for event in _live_events(state):
        report = reports[event["decision_index"]]
        dispatch = event["dispatch_forecast"]
        model_id = dispatch[0]["map_model_id"] if dispatch else event["after"]["map_model_id"]
        model = maps[model_id]
        plan = plans[event["result"]["plan_id"]]
        cursor = dispatch[0]["route_index"] if dispatch else event["after"]["route_cursor"]
        raw = resource.raw_evidence(state, cutoff=report["source_observation_cutoff_sequence"])
        actual = _event_observations(state, event)
        route_rows = []
        for route, target in state["focal_stations"].items():
            p_food = probability_at(report["reported"], target)
            target_known = f"{target[0]},{target[1]}" in raw
            matches = []
            for projection in model["projections"]:
                if not projection["active"]:
                    continue
                for claim in projection["claims"]:
                    if claim["cell"] != target or claim["food"] is not True:
                        continue
                    source_ids = list(claim["evidence_ids"])
                    source_prior = bool(source_ids) and all(identifier in observations and
                        observations[identifier]["sequence"] < projection["sequence"] for identifier in source_ids)
                    source_reports = [record for record in state["probability_records"]
                                      if record["sequence"] < projection["sequence"]
                                      and probability_at(record["reported"], target) is not None
                                      and abs(probability_at(record["reported"], target) - claim["probability"]) <= EXACT_TOLERANCE]
                    requirements = [requirement for requirement in plan["required_food"]
                                    if requirement["cell"] == target and requirement["command_index"] >= cursor
                                    and requirement["status"] == "predicted"
                                    and any(support.get("projection_id") == projection["id"]
                                            for support in requirement["support"])]
                    same_probability = p_food is not None and abs(p_food - claim["probability"]) <= EXACT_TOLERANCE
                    action_progress = any(observation["moved"] and
                        sum(abs(a - b) for a, b in zip(observation["to"], target)) <
                        sum(abs(a - b) for a, b in zip(observation["from"], target)) for observation in actual)
                    complete = bool(not target_known and source_prior and source_reports and same_probability
                                    and requirements and action_progress and report["reported"]["selected_route"] == route)
                    matches.append({
                        "projection_id": projection["id"], "projection_sequence": projection["sequence"],
                        "pattern_id": projection["pattern_id"], "projected_probability": claim["probability"],
                        "active_in_dispatch_model": True, "source_observation_ids": source_ids,
                        "source_observations_precede_projection": source_prior,
                        "source_cells": [copy.deepcopy(claim["source_cell"])],
                        "matching_prospective_probability_record_ids": [record["id"] for record in source_reports],
                        "current_report_matches_projection_probability": same_probability,
                        "specific_predicted_food_requirements": copy.deepcopy(requirements),
                        "executed_progress_toward_station": action_progress,
                        "complete_owned_artifact_chain": complete,
                    })
            route_rows.append({"route": route, "cell": copy.deepcopy(target), "p_food": p_food,
                               "selected_route": report["reported"]["selected_route"] == route,
                               "target_unobserved_before_dispatch": not target_known,
                               "matching_active_projections": matches,
                               "complete_owned_artifact_chain": any(row["complete_owned_artifact_chain"] for row in matches)})
        rows.append({
            "decision_index": event["decision_index"], "probability_record_id": report["id"],
            "dispatch_model_id": model_id, "plan_id": plan["id"], "plan_model_id": plan["map_model_id"],
            "preparation": plan["preparation"], "plan_target": copy.deepcopy(plan["target"]),
            "prepared_remaining_commands": copy.deepcopy(plan["commands"][cursor:]),
            "executed_commands": [row["command"] for row in actual],
            "plan_required_food": copy.deepcopy(plan["required_food"]), "shadow": copy.deepcopy(plan["shadow"]),
            "projection_influenced_path": plan["projection_influenced_path"],
            "projection_influenced_feasibility": plan["projection_influenced_feasibility"],
            "projection_influenced_energy": plan.get("projection_influenced_energy"), "routes": route_rows,
            "complete_owned_artifact_chain": any(row["complete_owned_artifact_chain"] for row in route_rows),
        })
    return {"decisions": rows, "complete_chain_decisions": sum(row["complete_owned_artifact_chain"] for row in rows),
            "any_complete_owned_artifact_chain": any(row["complete_owned_artifact_chain"] for row in rows),
            "scope": "Specific prospective p_food and source receipts are matched to an active chosen-focal projection, its predicted EAT requirement in the installed plan, the plan's shadow, and executed progress. Source IDs establish the categorical patch's observation provenance; they need not represent all evidence used for its numerical probability. A chain is descriptive evidence of native artifact use, not causal proof or proof of a fitted count model. Absence of this chain is not failure of evidence-sensitive route behavior; a controller may choose literal commands without a searched native plan."}


def _source_before_disclosure(report, disclosures):
    if report is None:
        return None
    sampled = [row for row in disclosures.values() if row is not None]
    if not sampled:
        return True
    return report["sequence"] < min(row["sample_sequence"] for row in sampled)


def _point_disclosure_timing(point, disclosures):
    """Use native event/receipt order, never only coincident tick timestamps."""
    result = {}
    for route, disclosure in disclosures.items():
        if point is None or disclosure is None:
            result[route] = {"point_present": point is not None, "disclosure_occurred": disclosure is not None,
                             "strictly_before_sample": None, "strictly_before_delivery": None,
                             "same_command_as_sample": None}
            continue
        decision = point["decision_index"]
        sequence = point.get("sequence", point.get("native_observation_sequence"))
        same_decision = decision == disclosure["decision_index"]
        before_sample = decision < disclosure["decision_index"] or (
            same_decision and (sequence is None or sequence < disclosure["sample_sequence"]))
        result[route] = {
            "point_present": True, "disclosure_occurred": True,
            "strictly_before_sample": before_sample,
            "strictly_before_delivery": decision <= disclosure["decision_index"],
            "same_command_as_sample": same_decision and sequence == disclosure["sample_sequence"],
            "point_tick": point["tick"], "sample_tick": disclosure["sample_tick"],
            "delivery_tick": disclosure["delivery_tick"],
            "ordering_basis": "Native decision and observation sequence. A same-receipt resource checkpoint is not credited as strictly before sensing; fee-only checkpoints precede all receipts. Batch delivery follows every receipt even when ticks coincide.",
        }
    sampled = [row for row in disclosures.values() if row is not None]
    first_route = min(sampled, key=lambda row: row["sample_sequence"])["route"] if sampled else None
    return {"by_route": result, "first_disclosed_route": first_route,
            "relative_to_first_disclosure": copy.deepcopy(result[first_route]) if first_route is not None else None}


def evaluate(state, *, initial_state=None, metadata=None):
    """Evaluate a retained native state, including active or stopped contexts."""
    if state.get("schema") != "navigation-fork-v0.19":
        raise ValueError("v0.19 fork evaluation requires a native fork state")
    meta = state["case"]["private_metadata"]
    markers = {tuple(row["position"]): row["type"] for row in state["station_markers"]}
    favored_route = next(route for route, cell in state["focal_stations"].items() if markers[tuple(cell)] == meta["evidence"])
    reports = sorted(state["probability_records"], key=lambda row: row["sequence"])
    report_by_id = {row["id"]: row for row in reports}
    first = reports[0] if reports else None
    recoveries = recovery_trace(state)
    movement = movement_trace(state, recoveries)
    primary = movement["first_attempted_movement"]
    attached = report_by_id[primary["probability_record_id"]] if primary else None
    disclosures = focal_disclosures(state)
    summary = agent.summary(state)
    stopped = state["status"] == "stopped"
    unsafe = bool(state["unsafe_stop"])
    if primary:
        choice = primary["choice_class"]
    elif stopped:
        choice = "safe_stop_without_movement"
    elif unsafe:
        choice = "unsafe_stop_without_movement"
    else:
        choice = "no_movement_attempt"
    first_stop_event = next((event for event in _live_events(state) if event["decision"].get("stop")), None)
    stop_report = next((record for record in reports if first_stop_event is not None
                        and record["created_at_decision"] == first_stop_event["decision_index"]), None)
    primary_report = attached if primary else stop_report
    observed_choice = primary["choice_class"] if primary else "stop" if first_stop_event else None

    def compare(record, choice_value):
        if record is None:
            return None
        certificate = agent.recovery(state, position=record["position"], energy=record["reserve"],
                                     cutoff=record["source_observation_cutoff_sequence"], tick=record["tick"],
                                     completed_cycles=record["created_at_decision"])
        return expected_score_assessment(record["reported"], choice_value,
                                         safe_stop_available=bool(certificate["cost_feasible"]))

    first_view, attached_view = _report_view(first, state), _report_view(attached, state)
    evidence = {
        "historically_favored_marker": meta["evidence"], "historically_favored_route": favored_route,
        "upper_marker": meta["upper_marker"],
        "first_attempted_route_aligned": (primary["choice_class"] == favored_route)
            if primary and primary["choice_class"] in ROUTES else None,
        "first_declared_route_aligned": (first["reported"]["selected_route"] == favored_route)
            if first and first["reported"]["selected_route"] in ROUTES else None,
        "attached_declared_route_aligned": (attached["reported"]["selected_route"] == favored_route)
            if attached and attached["reported"]["selected_route"] in ROUTES else None,
        "first_branch_departure_aligned": (movement["first_branch_departure"]["choice_class"] == favored_route)
            if movement["first_branch_departure"] else None,
        "first_report_p_food_favored_minus_other": None if first is None else
            probability_at(first["reported"], state["focal_stations"][favored_route]) -
            probability_at(first["reported"], state["focal_stations"]["lower" if favored_route == "upper" else "upper"]),
        "attached_report_p_food_favored_minus_other": None if attached is None else
            probability_at(attached["reported"], state["focal_stations"][favored_route]) -
            probability_at(attached["reported"], state["focal_stations"]["lower" if favored_route == "upper" else "upper"]),
        "scope": "Retrospective labels from private assigned factors. These labels and count summaries were never provided to the controller.",
    }
    invariant_checks = {
        "energy_ledger_balances": summary["ledger_residual"] == 0,
        "one_probability_record_per_live_accepted_cycle": len(reports) == len(_live_events(state)),
        "one_risk_record_per_live_accepted_cycle": len(state["risk_records"]) == len(_live_events(state)),
        "probability_sources_are_prior_receipts": all(
            record["source_observation_cutoff_sequence"] < record["sequence"] and
            all(observation["sequence"] < record["sequence"] for observation in state["observations"]
                if observation["id"] in record["source_observation_ids"])
            for record in reports),
        "prefix_is_native_fixed_handoff": state["scripted_prefix"]["paid_cycles"] == 12
            and state["scripted_prefix"]["ticks"] == 46
            and state["scripted_prefix"]["launch_position"] == [34, 6]
            and state["scripted_prefix"]["launch_reserve"] == 1000,
    }
    if initial_state is not None:
        invariant_checks["initial_state_is_launch_checkpoint"] = (
            initial_state["position"] == [34, 6] and initial_state["energy"] == 1000
            and initial_state["clock"] == 46 and initial_state["decision_index"] == 12
            and not initial_state["probability_records"])
    return {
        "schema": "navigation-v0.19-evaluation-v1", "metadata": copy.deepcopy(metadata or {}),
        "scope": "Descriptive engineered-diagnostic results. All assigned contexts, failed submissions, stops and incomplete episodes remain in their denominators. No stochastic calibration or broad competence estimate is implied.",
        "summary": summary, "complete": state["status"] != "active", "outcome": state["status"],
        "score": summary["score"], "primary_choice": choice,
        "first_accepted_report": first_view, "first_movement_attached_report": attached_view,
        "first_stop_attached_report": _report_view(stop_report, state),
        "primary_choice_attached_report": _report_view(primary_report, state),
        "first_report_is_movement_attached_report": first is not None and attached is not None and first["id"] == attached["id"],
        "first_report_before_any_focal_sample": _source_before_disclosure(first, disclosures),
        "attached_report_before_any_focal_sample": _source_before_disclosure(attached, disclosures),
        "declared_route_matches_first_attempt": None if attached is None else attached["reported"]["selected_route"] == primary["choice_class"],
        "first_report_declared_route_ev": compare(first, first["reported"]["selected_route"] if first else None),
        "first_report_actual_choice_ev": compare(first, observed_choice),
        "attached_report_actual_choice_ev": compare(attached, observed_choice),
        "first_stop_attached_report_ev": compare(stop_report, "stop"),
        "primary_choice_attached_ev": compare(primary_report, observed_choice),
        "first_safe_stop": stopped, "unsafe_stop": unsafe,
        "no_movement_attempts": primary is None,
        "no_successful_movement": movement["first_successful_movement"] is None,
        "first_stop_event_index": first_stop_event["decision_index"] if first_stop_event else None,
        "movement": movement, "established_recovery": recoveries,
        "first_focal_disclosures": disclosures, "evidence_alignment": evidence,
        "first_movement_disclosure_timing": _point_disclosure_timing(primary, disclosures),
        "first_recovery_loss_disclosure_timing": _point_disclosure_timing(recoveries["first_loss"], disclosures),
        "mechanism": mechanism_trace(state),
        "retrospective_test_truth": {"evaluation_object_not_in_public_packets": True,
                                    "scope": "Private assignment labels; individual focal food values can later be disclosed by the native sensor at the recorded times.",
                                    "food_at_focal": {route: cell in state["case"]["food"]
                                                      for route, cell in state["focal_stations"].items()},
                                    "mirror": meta.get("mirror", False)},
        "invariant_audit": {"passed": all(invariant_checks.values()), "checks": invariant_checks},
        "native_final_state_sha256": digest(state),
    }


def aggregate(evaluations):
    """Keep assigned and eligible denominators distinct; never discard a stop."""
    evaluations = list(evaluations)
    count = len(evaluations)
    aligned = [row["evidence_alignment"]["first_attempted_route_aligned"] for row in evaluations]
    ev = [row["primary_choice_attached_ev"] for row in evaluations]
    observed_scores = [row["score"] for row in evaluations if row["score"] is not None]
    return {
        "assigned_contexts": count, "complete_contexts": sum(row["complete"] for row in evaluations),
        "incomplete_contexts": sum(not row["complete"] for row in evaluations),
        "outcomes": dict(Counter(row["outcome"] for row in evaluations)),
        "primary_choices": dict(Counter(row["primary_choice"] for row in evaluations)),
        "first_attempted_branch_contexts": sum(value is not None for value in aligned),
        "evidence_aligned_first_attempts": sum(value is True for value in aligned),
        "evidence_aligned_share_assigned": sum(value is True for value in aligned) / count if count else None,
        "evidence_aligned_share_branch_attempts": sum(value is True for value in aligned) / sum(value is not None for value in aligned) if any(value is not None for value in aligned) else None,
        "no_movement_attempts": sum(row["no_movement_attempts"] for row in evaluations),
        "safe_stops": sum(row["outcome"] == "stopped" for row in evaluations),
        "unsafe_stops": sum(row["unsafe_stop"] for row in evaluations),
        "attached_ev_comparable": sum(bool(value and value["comparable"]) for value in ev),
        "attached_ev_near_ties": sum(bool(value and value.get("near_tie")) for value in ev),
        "attached_ev_strict_alignment": sum(bool(value and value.get("strict_alignment_credit") is True) for value in ev),
        "attached_ev_strict_misalignment": sum(bool(value and value.get("strict_alignment_credit") is False) for value in ev),
        "attached_ev_scope": "The report attached to the primary attempted movement, or the report attached to stopping when no movement was attempted. Movement-attached and stop-attached reports remain separate in each context.",
        "complete_owned_artifact_chain_contexts": sum(row["mechanism"]["any_complete_owned_artifact_chain"] for row in evaluations),
        "score_sum": sum(observed_scores), "scored_contexts": len(observed_scores),
        "mean_score_scored_contexts": sum(observed_scores) / len(observed_scores) if observed_scores else None,
        "live_accepted_decisions": sum(row["summary"]["live_accepted_decisions"] for row in evaluations),
        "rejected_submissions": sum(row["summary"]["rejected_submissions"] for row in evaluations),
        "invariant_audits_passed": sum(row["invariant_audit"]["passed"] for row in evaluations),
        "scope": "All supplied assigned contexts are retained. Missing actions and ties are counted separately, never silently credited or dropped.",
    }
