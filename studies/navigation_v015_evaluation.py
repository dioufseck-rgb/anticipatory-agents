"""Pure postrun evaluation of resource navigation.

The public sections use only retained public records.  Hidden food and terrain
costs are read in ``_private_scores`` alone.  No controller or native transition
is invoked.  Sequence numbers, rather than decision indices or physical ticks,
order claims and receipts made within one charged control cycle.

Forecast instances remain historical after withdrawal.  First eligible claims
per location are the primary food population; repeated claims and their scores
are secondary.  These small deterministic studies describe mechanisms, not
probability calibration, wall-clock timeliness, or a causal survival benefit.
"""
from __future__ import annotations

import copy
import heapq
import math
from collections import Counter


DIRECTIONS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _sequence(record):
    value = record.get("sequence")
    return value if isinstance(value, int) and not isinstance(value, bool) else -1


def _cell(record):
    value = record.get("cell", record.get("position"))
    if value is None and "x" in record and "y" in record:
        value = [record["x"], record["y"]]
    if (isinstance(value, (list, tuple)) and len(value) == 2
            and all(isinstance(v, int) and not isinstance(v, bool) for v in value)):
        return tuple(value)
    return None


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _score(rows, actual_field="observed_food"):
    scored = [r for r in rows if isinstance(r.get(actual_field), bool)]
    counts = Counter((r["predicted_food"], r[actual_field]) for r in scored)
    correct = counts[True, True] + counts[False, False]
    probabilistic = [r for r in scored if _number(r.get("probability")) and 0 <= r["probability"] <= 1]
    return {
        "records": len(rows), "scorable": len(scored), "unresolved": len(rows) - len(scored),
        "correct": correct, "incorrect": len(scored) - correct,
        "accuracy": _ratio(correct, len(scored)),
        "confusion": {
            "predicted_food_actual_food": counts[True, True],
            "predicted_food_actual_absent": counts[True, False],
            "predicted_absent_actual_food": counts[False, True],
            "predicted_absent_actual_absent": counts[False, False],
        },
        "predicted_food_precision": _ratio(counts[True, True], counts[True, True] + counts[True, False]),
        "predicted_absence_precision": _ratio(counts[False, False], counts[False, False] + counts[False, True]),
        "probability_records": len(probabilistic),
        "brier_score": _ratio(sum((r["probability"] - int(r[actual_field])) ** 2 for r in probabilistic),
                              len(probabilistic)),
    }


def _accepted_events(state):
    return sorted((e for e in state.get("events", []) if e.get("result", {}).get("accepted", True)),
                  key=lambda e: e.get("decision_index", -1))


def _model_at(models, cutoff):
    eligible = [m for m in models if 0 <= _sequence(m) <= cutoff]
    return max(eligible, key=_sequence) if eligible else None


def _projection_status(model, projection_id):
    projection = next((p for p in (model or {}).get("projections", []) if p.get("id") == projection_id), None)
    return bool(projection.get("active", False)) if projection is not None else None


def _observation_index(state, issue):
    by_id, by_cell = {}, {}
    sequences = set()
    for ordinal, observation in enumerate(state.get("observations", [])):
        identifier = observation.get("id")
        if identifier in by_id:
            issue("duplicate_observation_id", observation_id=identifier)
        by_id[identifier] = observation
        sequence = _sequence(observation)
        if sequence < 0:
            issue("missing_observation_sequence", observation_id=identifier)
        if sequence in sequences:
            issue("duplicate_observation_sequence", observation_id=identifier, sequence=sequence)
        sequences.add(sequence)
        for cell in observation.get("cells", []):
            position = _cell(cell)
            if position is None or not isinstance(cell.get("food"), bool):
                issue("invalid_observed_cell", observation_id=identifier)
                continue
            by_cell.setdefault(position, []).append((observation, cell["food"], ordinal))
    for position, entries in by_cell.items():
        entries.sort(key=lambda entry: (_sequence(entry[0]), entry[2]))
        if len({entry[1] for entry in entries}) > 1:
            issue("inconsistent_permanent_food_observations", cell=list(position))
    return by_id, by_cell


def _food_forecasts(state, observations, by_cell, issue):
    resolutions = {}
    for resolution in state.get("forecast_resolutions", []):
        resolutions.setdefault(resolution.get("forecast_id"), []).append(resolution)
    models = state.get("map_models", [])
    final_model = next((m for m in models if m.get("id") == state.get("active_map_model_id")), None)
    rows, ids, sequences = [], set(), set()
    for forecast in state.get("forecasts", []):
        identifier, position, sequence = forecast.get("id"), _cell(forecast), _sequence(forecast)
        if identifier in ids:
            issue("duplicate_forecast_id", forecast_id=identifier)
        ids.add(identifier)
        if sequence in sequences:
            issue("duplicate_forecast_sequence", forecast_id=identifier, sequence=sequence)
        sequences.add(sequence)
        if position is None or not isinstance(forecast.get("food"), bool):
            issue("invalid_food_forecast", forecast_id=identifier)
            continue
        reasons = []
        if sequence < 0:
            reasons.append("missing_sequence")
            issue("missing_forecast_sequence", forecast_id=identifier)
        prior = [entry for entry in by_cell.get(position, []) if _sequence(entry[0]) <= sequence]
        if prior:
            reasons.append("target_already_disclosed")
            issue("forecast_target_previously_disclosed", forecast_id=identifier,
                  observation_ids=[entry[0]["id"] for entry in prior])
        earlier_receipts = [o for o in observations.values() if 0 <= _sequence(o) < sequence]
        actual_cutoff = max((_sequence(o) for o in earlier_receipts), default=0)
        cutoff = forecast.get("evidence_cutoff_sequence")
        if cutoff != actual_cutoff:
            reasons.append("invalid_evidence_cutoff")
            issue("forecast_evidence_cutoff_mismatch", forecast_id=identifier,
                  reported=cutoff, computed=actual_cutoff)
        source_ids = forecast.get("source_evidence_ids", [])
        source_cells = forecast.get("source_cells", [])
        valid_sources = []
        if not source_ids or not source_cells:
            reasons.append("missing_source_provenance")
            issue("forecast_missing_source_provenance", forecast_id=identifier)
        for source_id in source_ids:
            source = observations.get(source_id)
            if source is None:
                reasons.append("unknown_source_evidence")
                issue("unknown_forecast_source_evidence", forecast_id=identifier, observation_id=source_id)
            elif not 0 <= _sequence(source) < sequence:
                reasons.append("nonprior_source_evidence")
                issue("nonprior_forecast_source_evidence", forecast_id=identifier, observation_id=source_id)
            else:
                valid_sources.append(source)
        for source_cell in source_cells:
            source_position = _cell({"cell": source_cell})
            supported = any(_cell(c) == source_position and c.get("food") == forecast["food"]
                            for source in valid_sources for c in source.get("cells", []))
            if source_position is None or not supported:
                reasons.append("source_value_not_supported")
                issue("forecast_source_cell_mismatch", forecast_id=identifier, source_cell=source_cell)
        probability = forecast.get("probability")
        if probability is not None and (not _number(probability) or not 0 <= probability <= 1):
            issue("invalid_food_probability", forecast_id=identifier)
            probability = None
        later = [entry for entry in by_cell.get(position, []) if _sequence(entry[0]) > sequence]
        first = later[0] if later else None
        disclosure, observed_food = (first[0], first[1]) if first else (None, None)
        retained = resolutions.get(identifier, [])
        if len(retained) > 1:
            issue("multiple_forecast_resolutions", forecast_id=identifier)
        resolution = retained[0] if retained else None
        if first and resolution is None:
            issue("missing_forecast_resolution", forecast_id=identifier, observation_id=disclosure["id"])
        if resolution:
            if not first or resolution.get("observation_id") != disclosure["id"]:
                issue("resolution_is_not_first_disclosure", forecast_id=identifier)
            if first:
                expected = {"observed_food": observed_food, "correct": forecast["food"] == observed_food,
                            "returned_at_tick": disclosure.get("returned_at_tick"),
                            "created_at_decision": disclosure.get("created_at_decision")}
                for key, value in expected.items():
                    if resolution.get(key) != value:
                        issue("resolution_" + key + "_mismatch", forecast_id=identifier)
                if _sequence(resolution) < _sequence(disclosure):
                    issue("resolution_precedes_disclosure", forecast_id=identifier)
        derived_active = (_projection_status(_model_at(models, _sequence(disclosure)),
                                             forecast.get("projection_id")) if disclosure else None)
        recorded_active = resolution.get("projection_active_at_disclosure") if resolution else None
        if (isinstance(derived_active, bool) and isinstance(recorded_active, bool)
                and derived_active != recorded_active):
            issue("projection_disclosure_status_mismatch", forecast_id=identifier)
        active = derived_active if derived_active is not None else recorded_active
        rows.append({
            "forecast_id": identifier, "cell": list(position), "sequence": sequence,
            "created_at_decision": forecast.get("created_at_decision"),
            "created_at_tick": forecast.get("created_at_tick"),
            "projection_id": forecast.get("projection_id"), "pattern_id": forecast.get("pattern_id"),
            "predicted_food": forecast["food"], "probability": probability,
            "eligible_prospective": not reasons, "ineligibility_reasons": sorted(set(reasons)),
            "first_disclosure": ({"observation_id": disclosure["id"], "sequence": _sequence(disclosure),
                                  "decision_index": disclosure.get("created_at_decision"),
                                  "tick": disclosure.get("returned_at_tick")} if disclosure else None),
            "observed_food": observed_food, "projection_active_at_disclosure": active,
            "projection_active_at_end": _projection_status(final_model, forecast.get("projection_id")),
        })
    for identifier in resolutions:
        if identifier not in ids:
            issue("resolution_without_forecast", forecast_id=identifier)
    eligible = sorted((r for r in rows if r["eligible_prospective"]), key=lambda r: r["sequence"])
    first_by_cell, last_tested = {}, {}
    for row in eligible:
        first_by_cell.setdefault(tuple(row["cell"]), row)
        if row["first_disclosure"]:
            last_tested[tuple(row["cell"])] = row
    first = list(first_by_cell.values())
    tested = [r for r in eligible if r["first_disclosure"]]
    return rows, eligible, first, {
        "committed_instances": len(state.get("forecasts", [])),
        "eligible_prospective_instances": len(eligible), "eligible_unique_target_cells": len(first),
        "ineligible_forecast_ids": [r["forecast_id"] for r in rows if not r["eligible_prospective"]],
        "eligible_instances_unresolved": len(eligible) - len(tested),
        "unique_targets_unresolved": sum(r["first_disclosure"] is None for r in first),
    }, {
        "primary_first_eligible_forecast_per_cell": _score(first),
        "all_eligible_forecast_instances": _score(eligible),
        "last_eligible_forecast_before_disclosure": _score(list(last_tested.values())),
        "projection_status_at_disclosure": {
            "active": sum(r["projection_active_at_disclosure"] is True for r in tested),
            "inactive": sum(r["projection_active_at_disclosure"] is False for r in tested),
            "unknown": sum(not isinstance(r["projection_active_at_disclosure"], bool) for r in tested),
        },
        "interpretation": "Probabilities are committed P(food=true). Brier scores are descriptive; "
                          "dependent locations and four selected traces do not establish calibration. "
                          "Unvisited claims remain unresolved in observed testing; withdrawal does not erase them.",
    }


def _audit_models(state, observations, issue):
    for model in state.get("map_models", []):
        for key, value in model.get("observed", {}).items():
            try:
                position = tuple(int(part) for part in key.split(","))
            except (ValueError, AttributeError):
                issue("invalid_observed_model_key", model_id=model.get("id"), key=key)
                continue
            evidence_ids = value.get("evidence_ids", [])
            if not evidence_ids:
                issue("observed_cell_without_evidence", model_id=model.get("id"), cell=list(position))
            for evidence_id in evidence_ids:
                source = observations.get(evidence_id)
                matches = any(_cell(c) == position and c.get("food") == value.get("food")
                              for c in (source or {}).get("cells", []))
                if not matches:
                    issue("observed_cell_evidence_mismatch", model_id=model.get("id"),
                          cell=list(position), observation_id=evidence_id)
                elif _sequence(source) >= _sequence(model):
                    issue("observed_model_uses_nonprior_evidence", model_id=model.get("id"),
                          observation_id=evidence_id)
    for model in state.get("execution_models", []):
        for terrain in model.get("learned_terrains", []):
            samples = [observations[i] for i in model.get("evidence_ids", []) if i in observations
                       and observations[i].get("terrain") == terrain and observations[i].get("moved") is True
                       and 0 <= _sequence(observations[i]) < _sequence(model)]
            values = {o.get("movement_cost") for o in samples if _number(o.get("movement_cost"))}
            if (len(values) != 1 or model.get("costs", {}).get(terrain) not in values
                    or model.get("upper_costs", {}).get(terrain) not in values):
                issue("learned_cost_without_matching_prior_receipt", model_id=model.get("id"), terrain=terrain)


def _ledger(state, observations, events, issue):
    initial = state.get("initial_energy")
    final = state.get("energy")
    movement = sum(o.get("movement_cost", 0) for o in observations.values() if _number(o.get("movement_cost", 0)))
    meals = sum(o.get("meal_gain", 0) for o in observations.values() if _number(o.get("meal_gain", 0)))
    fees = sum(e.get("decision_fee", 0) for e in events if _number(e.get("decision_fee", 0)))
    expected = initial + meals - movement - fees if _number(initial) else None
    residual = final - expected if _number(final) and expected is not None else None
    if residual != 0:
        issue("energy_ledger_mismatch", expected_final_energy=expected, actual_final_energy=final)
    for observation in observations.values():
        before, after = observation.get("energy_before"), observation.get("energy_after")
        cost, gain = observation.get("movement_cost", 0), observation.get("meal_gain", 0)
        if not all(_number(v) for v in (before, after, cost, gain)):
            issue("incomplete_receipt_energy", observation_id=observation.get("id"))
        elif before - cost + gain != after or min(before, after, cost, gain) < 0:
            issue("receipt_energy_mismatch", observation_id=observation.get("id"))
    event_details = []
    accounted = set()
    previous_energy = initial
    for event in events:
        before, after = event.get("before", {}), event.get("after", {})
        if before.get("energy") != previous_energy:
            issue("cycle_energy_chain_mismatch", decision_index=event.get("decision_index"))
        previous_energy = after.get("energy")
        fee = event.get("decision_fee")
        if not _number(fee) or fee < 0:
            issue("invalid_cycle_fee", decision_index=event.get("decision_index"))
            continue
        if _number(state.get("decision_fee")) and fee != state["decision_fee"]:
            issue("cycle_fee_mismatch", decision_index=event.get("decision_index"))
        receipts = []
        for identifier in event.get("observation_ids", []):
            if identifier not in observations:
                issue("event_references_unknown_observation", decision_index=event.get("decision_index"),
                      observation_id=identifier)
            else:
                if identifier in accounted:
                    issue("observation_charged_in_multiple_events", observation_id=identifier)
                accounted.add(identifier)
                receipts.append(observations[identifier])
        receipts.sort(key=_sequence)
        event_move = sum(o.get("movement_cost", 0) for o in receipts if _number(o.get("movement_cost", 0)))
        event_gain = sum(o.get("meal_gain", 0) for o in receipts if _number(o.get("meal_gain", 0)))
        running = before.get("energy")
        running = running - fee if _number(running) else None
        for receipt in receipts:
            if running != receipt.get("energy_before"):
                issue("receipt_energy_chain_mismatch", observation_id=receipt.get("id"))
            running = receipt.get("energy_after")
        if running != after.get("energy"):
            issue("event_energy_mismatch", decision_index=event.get("decision_index"))
        event_details.append({"decision_index": event.get("decision_index"), "decision_fee": fee,
                              "movement_cost": event_move, "meal_gain": event_gain,
                              "energy_before": before.get("energy"), "energy_after": after.get("energy")})
    for observation in observations.values():
        if observation.get("command") is not None and observation.get("id") not in accounted:
            issue("command_receipt_without_event", observation_id=observation.get("id"))
    return {
        "units": "integer hundredths of an energy unit", "initial_energy": initial,
        "final_energy": final, "movement_cost": movement, "decision_cost": fees,
        "eating_energy_cost": 0, "meal_gain": meals, "gross_energy_consumption": movement + fees,
        "expected_final_energy": expected, "reconciliation_residual": residual, "reconciles": residual == 0,
        "accepted_control_cycles": len(events), "rejected_submissions": len(state.get("invalid_decisions", [])),
        "movement_attempts": sum(o.get("command") in DIRECTIONS for o in observations.values()),
        "successful_moves": sum(o.get("moved") is True for o in observations.values()),
        "eat_attempts": sum(o.get("command") == "EAT" for o in observations.values()),
        "successful_meals": sum(o.get("ate") is True for o in observations.values()),
        "event_details": event_details,
        "interpretation": "One fee is charged per accepted control cycle; eating is a prepared zero-energy "
                          "command. Refill gain is measured after capacity clipping. This ledger measures "
                          "energy affordability, not wall-clock deliberation or physiological time.",
    }


def _numeric_errors(rows, field):
    values = [r[field] for r in rows if _number(r.get(field))]
    return {"scorable": len(values), "mean_prediction_minus_actual": _ratio(sum(values), len(values)),
            "mean_absolute_error": _ratio(sum(abs(v) for v in values), len(values)),
            "root_mean_squared_error": math.sqrt(sum(v * v for v in values) / len(values)) if values else None,
            "underestimates": sum(v < 0 for v in values), "exact": sum(v == 0 for v in values),
            "overestimates": sum(v > 0 for v in values)}


def _dispatch_scores(state, observations, events, issue):
    plans = {p.get("id"): p for p in state.get("plans", [])}
    details, unmatched_receipts = [], []
    for event in events:
        receipts = [observations[i] for i in event.get("observation_ids", []) if i in observations]
        used = set()
        dispatches = event.get("dispatch_forecast", [])
        if not isinstance(dispatches, list):
            issue("invalid_dispatch_forecast_list", decision_index=event.get("decision_index"))
            dispatches = []
        for ordinal, prediction in enumerate(dispatches):
            candidates = [o for o in receipts if o.get("id") not in used
                          and o.get("plan_id") == prediction.get("plan_id")
                          and o.get("route_index") == prediction.get("route_index")
                          and o.get("command") == prediction.get("command")]
            receipt = min(candidates, key=_sequence) if candidates else None
            eligible = bool(receipt and 0 <= _sequence(prediction) < _sequence(receipt))
            row = {"decision_index": event.get("decision_index"), "dispatch_index": ordinal,
                   "plan_id": prediction.get("plan_id"), "route_index": prediction.get("route_index"),
                   "sequence": _sequence(prediction), "command": prediction.get("command"),
                   "execution_model_id": prediction.get("execution_model_id"),
                   "cost_basis": prediction.get("cost_basis", plans.get(prediction.get("plan_id"), {}).get("cost_basis")),
                   "observation_id": receipt.get("id") if receipt else None,
                   "executed_or_attempted": receipt is not None, "eligible_prospective": eligible,
                   "move_cost_error": None, "energy_after_error": None, "meal_gain_error": None,
                   "food_assumption_refuted": False, "error_components": []}
            if receipt:
                used.add(receipt["id"])
                if not eligible:
                    issue("dispatch_does_not_precede_receipt", decision_index=event.get("decision_index"),
                          observation_id=receipt["id"])
                if prediction.get("from") != receipt.get("from"):
                    issue("dispatch_receipt_origin_mismatch", observation_id=receipt["id"])
                predicted_cost, actual_cost = prediction.get("predicted_move_cost"), receipt.get("movement_cost")
                if eligible and receipt.get("moved") is True and all(_number(v) for v in (predicted_cost, actual_cost)):
                    row["move_cost_error"] = predicted_cost - actual_cost
                for label, predicted_key, actual_key in (
                        ("energy_after_error", "energy_after", "energy_after"),
                        ("meal_gain_error", "meal_gain", "meal_gain")):
                    predicted, actual = prediction.get(predicted_key), receipt.get(actual_key)
                    if eligible and all(_number(v) for v in (predicted, actual)):
                        row[label] = predicted - actual
                expected_food = (prediction.get("predicted_food") if "predicted_food" in prediction else
                                 True if _number(prediction.get("meal_gain")) and prediction["meal_gain"] > 0 else None)
                row["food_assumption_refuted"] = (prediction.get("command") == "EAT"
                                                    and receipt.get("ate") is False and expected_food is True)
                if row["food_assumption_refuted"]:
                    row["error_components"].append("required_food_absent")
                if row["move_cost_error"] not in (None, 0):
                    row["error_components"].append("movement_expenditure_difference")
                if prediction.get("energy_before") != receipt.get("energy_before"):
                    row["error_components"].append("earlier_prefix_energy_difference")
                if receipt.get("failure"):
                    row["error_components"].append("command_failure:" + str(receipt["failure"]))
                row.update({"predicted_move_cost": predicted_cost, "actual_movement_cost": actual_cost,
                            "predicted_energy_after": prediction.get("energy_after"),
                            "actual_energy_after": receipt.get("energy_after"),
                            "predicted_meal_gain": prediction.get("meal_gain"),
                            "actual_meal_gain": receipt.get("meal_gain"), "moved": receipt.get("moved")})
            details.append(row)
        unmatched_receipts.extend(o["id"] for o in receipts if o.get("command") is not None and o["id"] not in used)
    for identifier in unmatched_receipts:
        issue("command_receipt_without_dispatch", observation_id=identifier)
    upper = [r for r in details if r["cost_basis"] == "upper"]
    return {
        "committed_dispatch_prefixes": len(details),
        "matched_attempts": sum(r["executed_or_attempted"] for r in details),
        "unexecuted_prefixes_censored": sum(not r["executed_or_attempted"] for r in details),
        "unmatched_receipt_ids": unmatched_receipts,
        "movement_expenditure": _numeric_errors(details, "move_cost_error"),
        "estimate_basis_movement": _numeric_errors([r for r in details if r["cost_basis"] == "estimate"], "move_cost_error"),
        "upper_basis_movement": {**_numeric_errors(upper, "move_cost_error"),
                                 "bound_violations": sum(_number(r["move_cost_error"]) and r["move_cost_error"] < 0 for r in upper)},
        "conditional_energy_after": _numeric_errors(details, "energy_after_error"),
        "meal_gain": _numeric_errors(details, "meal_gain_error"),
        "refuted_meal_assumptions": sum(r["food_assumption_refuted"] for r in details),
        "details": details,
        "interpretation": "Expenditure-law errors use successful matching moves only. Failed affordability "
                          "attempts and unexecuted tails are not cost-law samples. Upper-basis overestimates "
                          "measure conservative slack, not a failure of a point estimate. Energy forecasts "
                          "are conditional on earlier commands and meal availability; meal failures are "
                          "identified separately and must not be called expenditure-model errors.",
    }


def _planning_influence(state, issue):
    details = []
    for plan in state.get("plans", []):
        shadow = plan.get("shadow")
        comparable = isinstance(shadow, dict) and "commands" in shadow and "reachable" in shadow
        path_differs = plan.get("world_path") != shadow.get("world_path") if comparable else None
        commands_differ = plan.get("commands") != shadow.get("commands") if comparable else None
        feasibility_differs = bool(plan.get("reachable")) != bool(shadow.get("reachable")) if comparable else None
        energy_differs = plan.get("energy_trace") != shadow.get("energy_trace") if comparable else None
        energy_feasibility_differs = (plan.get("energy_feasible") != shadow.get("energy_feasible")
                                      if comparable and "energy_feasible" in plan and "energy_feasible" in shadow else None)
        for key, computed in (("projection_influenced_path", path_differs or commands_differ if comparable else None),
                              ("projection_influenced_feasibility", feasibility_differs)):
            if comparable and key in plan and plan[key] != computed:
                issue("plan_" + key + "_mismatch", plan_id=plan.get("id"))
        if comparable:
            for key in ("start", "target", "mode", "cost_basis", "min_probability", "initial_energy",
                        "capacity", "decision_fee", "batch_limit", "execution_model_id"):
                if key in plan and key in shadow and plan[key] != shadow[key]:
                    issue("shadow_input_mismatch", plan_id=plan.get("id"), field=key)
        predicted = [r for r in plan.get("required_food", [])
                     if r.get("status") == "predicted" and r.get("food", True) is True]
        preparation = plan.get("preparation", "literal" if plan.get("author") == "literal_controller" else "search")
        details.append({"plan_id": plan.get("id"), "created_at_decision": plan.get("created_at_decision"),
                        "preparation": preparation,
                        "execution_model_id": plan.get("execution_model_id"), "cost_basis": plan.get("cost_basis"),
                        "uses_predicted_food": bool(predicted), "predicted_meals": len(predicted),
                        "shadow_available": comparable, "path_differs": path_differs,
                        "commands_differ": commands_differ, "feasibility_differs": feasibility_differs,
                        "conditional_energy_trace_differs": energy_differs,
                        "literal_energy_feasibility_differs": energy_feasibility_differs})
    return {"plans": len(details), "plans_using_predicted_food": sum(d["uses_predicted_food"] for d in details),
            "plans_with_shadow": sum(d["shadow_available"] for d in details),
            "plans_with_changed_path": sum(d["path_differs"] is True and d["preparation"] == "search" for d in details),
            "plans_with_changed_commands": sum(d["commands_differ"] is True and d["preparation"] == "search" for d in details),
            "literal_preparations": sum(d["preparation"] == "literal" for d in details),
            "literal_preparations_with_changed_energy_forecast": sum(d["preparation"] == "literal"
                                                                      and d["conditional_energy_trace_differs"] is True for d in details),
            "literal_preparations_with_changed_energy_feasibility": sum(d["preparation"] == "literal"
                                                                         and d["literal_energy_feasibility_differs"] is True for d in details),
            "plans_with_changed_feasibility": sum(d["feasibility_differs"] is True for d in details),
            "details": details,
            "interpretation": "Retained same-state, same-policy shadows remove food projections only. "
                              "Search-plan differences demonstrate explicit food-model influence on preparation. "
                              "Literal preparations hold controller commands fixed and are excluded from optimizer path counts, "
                              "not a causal episode-level benefit or an isolated self-model effect."}


def _recovery_upper_costs(execution, observations, cutoff):
    """Narrow a guaranteed bound only with the adopted model's prior evidence."""
    result, sources = {}, {}
    for terrain, bounds in (execution or {}).get("bounds", {}).items():
        if not isinstance(bounds, (list, tuple)) or len(bounds) != 2 or not _number(bounds[1]):
            continue
        upper = bounds[1]
        source = "protocol_bound"
        if terrain in execution.get("learned_terrains", []):
            samples = [observations[i] for i in execution.get("evidence_ids", []) if i in observations
                       and observations[i].get("terrain") == terrain and observations[i].get("moved") is True
                       and 0 <= _sequence(observations[i]) < _sequence(execution) <= cutoff]
            values = {o.get("movement_cost") for o in samples if _number(o.get("movement_cost"))}
            proposed = execution.get("upper_costs", {}).get(terrain)
            if len(values) == 1 and proposed in values and bounds[0] <= proposed <= bounds[1]:
                upper, source = proposed, "adopted_fixed_terrain_law_from_prior_receipt"
        result[terrain], sources[terrain] = upper, source
    return result, sources


def recovery_certificate(state, *, position, energy, cutoff_sequence, status="active", tick=None, completed_cycles=None):
    """Return an evidence-supported route to a reusable depot or the goal.

    This independent Dijkstra search reads public geometry, raw receipts and
    model bounds only.  It includes a new control fee, subsequent batch fees,
    and a final EAT.  No assumed/predicted food and no private truth is used.
    A raw-disclosure certificate is an immediate-control counterfactual.
    """
    observations = {o["id"]: o for o in state.get("observations", [])}
    model = _model_at(state.get("map_models", []), cutoff_sequence)
    execution = _model_at(state.get("execution_models", []), cutoff_sequence)
    grid = (model or {}).get("grid")
    upper, bound_sources = _recovery_upper_costs(execution, observations, cutoff_sequence)
    known = {}
    for observation in sorted(observations.values(), key=_sequence):
        if 0 <= _sequence(observation) <= cutoff_sequence:
            for cell in observation.get("cells", []):
                if _cell(cell) is not None and isinstance(cell.get("food"), bool):
                    known[_cell(cell)] = cell["food"]
    depots = {cell for cell, food in known.items() if food}
    fee, batch = state.get("decision_fee"), state.get("batch_limit")
    goal = _cell({"cell": state.get("goal")})
    start = _cell({"cell": position})
    tick = state.get("clock", 0) if tick is None else tick
    completed_cycles = state.get("decision_index", len(state.get("events", []))) if completed_cycles is None else completed_cycles
    ticks_remaining = max(0, state["horizon"] - tick) if _number(state.get("horizon")) else None
    cycles_remaining = max(0, state["max_cycles"] - completed_cycles) if _number(state.get("max_cycles")) else None
    command_limits = [n for n in (ticks_remaining, cycles_remaining * batch
                                  if cycles_remaining is not None and isinstance(batch, int) else None) if n is not None]
    command_limit = min(command_limits) if command_limits else None
    base = {"position": copy.deepcopy(position), "energy": energy, "cutoff_sequence": cutoff_sequence,
            "known_food_sites": [list(p) for p in sorted(depots)], "execution_model_id": (execution or {}).get("id"),
            "upper_costs": upper, "bound_sources": bound_sources, "next_decision_fee": fee,
            "batch_limit": batch, "status_at_assessment": status,
            "ticks_remaining": ticks_remaining, "control_cycles_remaining": cycles_remaining,
            "assumptions": ["Public geometry is correct and food depots are permanent and reusable.",
                            "Terrain costs are fixed within protocol bounds; adopted narrower bounds require prior receipts.",
                            "Control is available now; the new cycle pays its fee and may integrate, plan and execute.",
                            "Future execution uses full batches, with EAT included as a command and future fees reserved.",
                            "The certificate must fit the remaining physical horizon and control-cycle allowance."]}
    if start == goal and start is not None:
        return {**base, "certificate": "already_at_goal", "destination_kind": "goal", "destination": list(goal),
                "required_energy": 0, "reserve_margin": energy, "cost_feasible": True,
                "actionable": True, "commands": [], "world_path": [list(start)]}
    if (not isinstance(grid, list) or not grid or start is None or not _number(energy)
            or not _number(fee) or not isinstance(batch, int) or batch < 1):
        return {**base, "certificate": "unavailable_public_inputs", "required_energy": None,
                "reserve_margin": None, "cost_feasible": None, "actionable": False}
    height, width = len(grid), len(grid[0])
    frontier = [(fee, 0, (), start, batch, (start,))]
    best = {(start, batch): [(fee, 0)]}
    candidates = []
    while frontier:
        cost, count, commands, current, remaining, path = heapq.heappop(frontier)
        if (cost, count) not in best.get((current, remaining), []):
            continue
        if current in depots and (command_limit is None or count + 1 <= command_limit):
            meal_fee = fee if remaining == 0 else 0
            candidates.append((cost + meal_fee, count + 1, commands + ("EAT",), path + (current,), "food", current))
        if current == goal:
            candidates.append((cost, count, commands, path, "goal", current))
        if command_limit is not None and count >= command_limit:
            continue
        for command, (dx, dy) in DIRECTIONS.items():
            target = current[0] + dx, current[1] + dy
            if not (0 <= target[0] < width and 0 <= target[1] < height) or grid[target[1]][target[0]] == "#":
                continue
            terrain = "rough" if grid[target[1]][target[0]] == "r" else "plain"
            if terrain not in upper:
                continue
            next_cost = cost + upper[terrain] + (fee if remaining == 0 else 0)
            next_remaining = (batch if remaining == 0 else remaining) - 1
            next_key, next_value = (target, next_remaining), (next_cost, count + 1)
            retained = best.get(next_key, [])
            if not any(c <= next_cost and n <= count + 1 for c, n in retained):
                best[next_key] = [(c, n) for c, n in retained if not (next_cost <= c and count + 1 <= n)] + [next_value]
                heapq.heappush(frontier, (next_cost, count + 1, commands + (command,), target,
                                         next_remaining, path + (target,)))
    if not candidates:
        return {**base, "certificate": "no_established_recovery", "required_energy": None,
                "reserve_margin": None, "cost_feasible": False, "actionable": False,
                "reason": "No route to an observed depot or the goal under public bounds and remaining command/cycle limits."}
    cost, _, commands, path, kind, destination = min(candidates)
    feasible = cost <= energy
    actionable = feasible and status == "active"
    return {**base, "certificate": "supported_recovery" if actionable else "no_established_recovery",
            "destination_kind": kind, "destination": list(destination), "required_energy": cost,
            "reserve_margin": energy - cost, "cost_feasible": feasible, "actionable": actionable,
            "commands": list(commands), "world_path": [list(p) for p in path],
            "control_cycles_required": math.ceil(len(commands) / batch),
            "reason": ("Evidence-supported execution is affordable." if actionable else
                       "The recorded terminal state disallows a new cycle." if feasible else
                       "Even the least-cost established recovery requires more reserve.")}


def _recoverability(state, eligible_rows, observations, events):
    plans = {p.get("id"): p for p in state.get("plans", [])}
    details = []
    contradicted = [r for r in eligible_rows if r["predicted_food"] is True
                    and r["observed_food"] is False and r["first_disclosure"]]
    by_target = {}
    for row in sorted(contradicted, key=lambda r: r["sequence"]):
        by_target.setdefault(tuple(row["cell"]), []).append(row)
    for target_rows in by_target.values():
        row = target_rows[0]
        receipt = observations[row["first_disclosure"]["observation_id"]]
        event = next((e for e in events if receipt["id"] in e.get("observation_ids", [])), None)
        completed = event.get("decision_index", -1) + 1 if event else receipt.get("created_at_decision", -1) + 1
        raw_status = "stranded" if receipt.get("failure") == "insufficient_energy" else "active"
        raw = recovery_certificate(state, position=receipt.get("to"), energy=receipt.get("energy_after"),
                                   cutoff_sequence=_sequence(receipt), status=raw_status,
                                   tick=receipt.get("returned_at_tick", 0), completed_cycles=completed)
        returned, remaining = None, []
        later_executed = []
        if event:
            batch_receipts = [observations[i] for i in event.get("observation_ids", []) if i in observations]
            later_executed = [o["id"] for o in batch_receipts if _sequence(o) > _sequence(receipt)]
            cutoff = max((_sequence(o) for o in batch_receipts), default=_sequence(receipt))
            after = event.get("after", {})
            returned = recovery_certificate(state, position=after.get("position"), energy=after.get("energy"),
                                            cutoff_sequence=cutoff, status=after.get("status", "active"),
                                            tick=after.get("tick", 0), completed_cycles=completed)
            current_index = receipt.get("route_index")
            remaining = [p.get("command") for p in event.get("dispatch_forecast", [])
                         if isinstance(p.get("route_index"), int) and isinstance(current_index, int)
                         and p["route_index"] > current_index]
        plan = plans.get(receipt.get("plan_id"), {})
        route_index = receipt.get("route_index") if isinstance(receipt.get("route_index"), int) else -1
        dependencies = [d for d in plan.get("required_food", []) if d.get("cell") == row["cell"]
                        and isinstance(d.get("command_index"), int)
                        and d["command_index"] > route_index and d.get("food", True) is True]
        later_models = sorted((m for m in state.get("map_models", []) if _sequence(m) > _sequence(receipt)), key=_sequence)
        key = ",".join(str(v) for v in row["cell"])
        integrated = next((m for m in later_models if m.get("observed", {}).get(key, {}).get("food") is False), None)
        later_plans = sorted((p for p in state.get("plans", []) if _sequence(p) > _sequence(receipt)), key=_sequence)
        first_plan = later_plans[0] if later_plans else None
        details.append({"forecast_id": row["forecast_id"], "cell": row["cell"],
                        "contradicted_forecast_ids": [r["forecast_id"] for r in target_rows],
                        "first_disclosure": row["first_disclosure"],
                        "projection_active_at_disclosure": row["projection_active_at_disclosure"],
                        "raw_disclosure_immediate_control_hypothetical": raw, "control_return": returned,
                        "remaining_committed_commands_at_disclosure": remaining,
                        "later_executed_observation_ids_in_batch": later_executed,
                        "physical_ticks_until_control_return": (event.get("after", {}).get("tick", 0)
                                                                 - receipt.get("returned_at_tick", 0) if event else None),
                        "remaining_plan_depended_on_false_food": bool(dependencies),
                        "first_integration": ({"model_id": integrated.get("id"), "sequence": _sequence(integrated),
                                               "decision_index": integrated.get("created_at_decision")} if integrated else None),
                        "first_later_plan": ({"plan_id": first_plan.get("id"), "sequence": _sequence(first_plan),
                                              "decision_index": first_plan.get("created_at_decision")} if first_plan else None)})
    lost = sum(d["raw_disclosure_immediate_control_hypothetical"]["actionable"] is True
               and d["control_return"] is not None and d["control_return"]["actionable"] is False for d in details)
    return {"false_food_forecast_instances_disclosed": len(contradicted), "false_food_targets_disclosed": len(details),
            "supported_at_disclosure_but_not_control_return": lost, "details": details,
            "interpretation": "Certificates use all raw food evidence available by the stated cutoff, "
                              "including evidence not yet integrated. At first disclosure immediate control "
                              "is hypothetical: the controller cannot inspect intermediate batch receipts. "
                              "No established recovery does not prove that hidden rescue is absent. A later "
                              "plan is a temporal marker, not proof that this contradiction caused it. Targets "
                              "are listed once even if several positive food claims were refuted; these can "
                              "include a later positive claim after an earlier correct absence forecast."}


def _private_scores(state, rows, eligible, first, observations):
    """The only function permitted to inspect state.case."""
    case = state.get("case", {})
    grid, food = case.get("grid"), case.get("food")
    if not isinstance(grid, list) or not grid or not isinstance(food, list):
        return {"available": False, "interpretation": "No private truth was supplied; public evaluation is complete."}
    depots = {tuple(p) for p in food}
    def score(population):
        enriched = []
        for row in population:
            x, y = row["cell"]
            actual = (x, y) in depots if 0 <= y < len(grid) and 0 <= x < len(grid[y]) else None
            enriched.append({**row, "retrospective_actual_food": actual})
        return _score(enriched, "retrospective_actual_food")
    issues = []
    for observation in observations.values():
        for cell in observation.get("cells", []):
            position = _cell(cell)
            if position is not None and cell.get("food") != (position in depots):
                issues.append({"kind": "observed_food_private_truth_mismatch", "observation_id": observation.get("id"),
                               "cell": list(position)})
        if observation.get("moved") is True:
            destination = _cell({"cell": observation.get("to")})
            if destination and 0 <= destination[1] < len(grid) and 0 <= destination[0] < len(grid[destination[1]]):
                terrain = "rough" if grid[destination[1]][destination[0]] == "r" else "plain"
                actual = case.get("movement_costs", {}).get(terrain)
                if actual is not None and observation.get("movement_cost") != actual:
                    issues.append({"kind": "movement_cost_private_truth_mismatch", "observation_id": observation.get("id")})
    return {"available": True, "all_committed_forecast_instances": score(rows),
            "all_eligible_forecast_instances": score(eligible), "primary_first_eligible_forecast_per_cell": score(first),
            "receipt_truth_audit": {"passed": not issues, "issue_count": len(issues), "issues": issues},
            "interpretation": "Retrospective scores use hidden permanent food locations, including unvisited "
                              "targets. They are not controller observations, prospective validation on a "
                              "new held-out sample, evidence-supported recovery, or an oracle baseline run."}


def evaluate(state):
    """Return JSON-compatible evaluation without mutation, I/O or live control."""
    issues = []
    def issue(kind, **details):
        issues.append({"kind": kind, **details})
    observations, by_cell = _observation_index(state, issue)
    events = _accepted_events(state)
    rows, eligible, first, population, testing = _food_forecasts(state, observations, by_cell, issue)
    _audit_models(state, observations, issue)
    ledger = _ledger(state, observations, events, issue)
    dispatch = _dispatch_scores(state, observations, events, issue)
    influence = _planning_influence(state, issue)
    recovery = _recoverability(state, eligible, observations, events)
    return {
        "version": "navigation-v0.15",
        "scope": "Pure postrun evaluation. All sections except retrospective_private_scoring use public "
                 "records only. Results from four traces are descriptive; cells and repeated claims are "
                 "not independent trials. No calibration, timing or causal performance claim is implied.",
        "outcome": {"status": state.get("status"), "success": state.get("success"),
                    "elapsed_ticks": state.get("clock"), "position": copy.deepcopy(state.get("position")),
                    "goal": copy.deepcopy(state.get("goal")), "arrival_tick": state.get("arrival_tick")},
        "forecast_population": population, "observed_testing": testing, "forecast_details": rows,
        "dispatch_forecasts": dispatch, "energy_ledger": ledger, "planning_influence": influence,
        "false_food_recoverability": recovery,
        "invariant_audit": {"passed": not issues, "issue_count": len(issues), "issues": issues,
                            "limits": "A final snapshot cannot prove that discarded history never existed. "
                                      "Immutability, same-input shadows and input isolation also require "
                                      "native transition tests and deterministic replay."},
        "retrospective_private_scoring": _private_scores(state, rows, eligible, first, observations),
    }
