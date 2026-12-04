"""Private, postrun evaluation of constructive-navigation records.

evaluate(state) is pure: it reads no files, calls no planner, and changes no
state. Hidden occupancy is used only in explicitly named retrospective scores
and receipt-integrity checks. Observed-test scores and shadow comparisons use
the retained public records.

Decision indices determine ordering. Physical ticks cannot order zero-time
integration, projection, withdrawal, and preparation operations. Forecasts are
immutable historical claims: retiring a projection never removes its score.
"""
from __future__ import annotations

from collections import Counter


def _position(record):
    return int(record["x"]), int(record["y"])


def _decision_index(record):
    return int(record.get("created_at_decision", -1))


def _tick(record):
    return int(record.get("returned_at_tick", record.get("created_at_tick", 0)))


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _score(rows, actual_field):
    """Rows are forecast details; missing truth is explicitly unscorable."""
    scored = [row for row in rows if isinstance(row.get(actual_field), bool)]
    counts = Counter(
        ("blocked" if row["predicted_blocked"] else "free",
         "blocked" if row[actual_field] else "free")
        for row in scored
    )
    correct = counts["free", "free"] + counts["blocked", "blocked"]
    actual_free = counts["free", "free"] + counts["blocked", "free"]
    actual_blocked = counts["free", "blocked"] + counts["blocked", "blocked"]
    predicted_free = counts["free", "free"] + counts["free", "blocked"]
    predicted_blocked = counts["blocked", "free"] + counts["blocked", "blocked"]
    return {
        "records": len(rows), "scorable": len(scored),
        "correct": correct, "incorrect": len(scored) - correct,
        "accuracy": _ratio(correct, len(scored)),
        "confusion": {
            "predicted_free_actual_free": counts["free", "free"],
            "predicted_free_actual_blocked": counts["free", "blocked"],
            "predicted_blocked_actual_free": counts["blocked", "free"],
            "predicted_blocked_actual_blocked": counts["blocked", "blocked"],
        },
        "actual_free": {
            "total": actual_free, "correct": counts["free", "free"],
            "accuracy": _ratio(counts["free", "free"], actual_free),
        },
        "actual_blocked": {
            "total": actual_blocked, "correct": counts["blocked", "blocked"],
            "accuracy": _ratio(counts["blocked", "blocked"], actual_blocked),
        },
        "predicted_free": {
            "total": predicted_free, "correct": counts["free", "free"],
            "precision": _ratio(counts["free", "free"], predicted_free),
        },
        "predicted_blocked": {
            "total": predicted_blocked, "correct": counts["blocked", "blocked"],
            "precision": _ratio(counts["blocked", "blocked"], predicted_blocked),
        },
    }


def _projections(model):
    return {p["id"]: p for p in model.get("projections", [])} if model else {}


def _projection_status(model, projection_id):
    projection = _projections(model).get(projection_id)
    return bool(projection.get("active", False)) if projection is not None else None


def _assumption_projections(plan):
    return {
        projection
        for assumption in (plan or {}).get("assumptions", [])
        for projection in assumption.get("projection_ids", [])
    }


def _accepted_events(state):
    return sorted(
        [event for event in state.get("events", [])
         if event.get("result", {}).get("accepted", True)],
        key=lambda event: event["decision_index"],
    )


def _delay(event, disclosure, control_return_tick=None):
    if event is None:
        return None
    return {
        "decision_index": event["decision_index"],
        "decisions_after_disclosure": event["decision_index"] - disclosure["created_at_decision"],
        "tick": event["after"]["tick"],
        "physical_ticks_after_disclosure": event["after"]["tick"] - disclosure["returned_at_tick"],
        "physical_ticks_after_control_return": (
            event["after"]["tick"] - control_return_tick
            if control_return_tick is not None else None
        ),
    }


def _planning_influence(state, issue):
    details = []
    for plan in state.get("plans", []):
        assumptions = plan.get("assumptions", [])
        predicted = [
            a for a in assumptions
            if a.get("projection_ids") or str(a.get("status", "")).startswith("predicted")
        ]
        shadow = plan.get("shadow")
        comparable = isinstance(shadow, dict) and "world_path" in shadow
        path = plan.get("world_path", [])
        shadow_path = shadow.get("world_path", []) if comparable else None
        differs = path != shadow_path if comparable else None
        reported = plan.get("shadow_path_differs")
        flag_matches = reported == differs if comparable and isinstance(reported, bool) else None
        if flag_matches is False:
            issue("shadow_flag_mismatch", plan_id=plan.get("id"), reported=reported, computed=differs)
        own_cost = plan.get("planning_cost")
        shadow_cost = shadow.get("planning_cost") if comparable else None
        cost_differs = own_cost != shadow_cost if own_cost is not None and shadow_cost is not None else None
        statuses = {"route", "at_target", "no_route"}
        reachability_differs = (
            (plan["status"] == "no_route") != (shadow["status"] == "no_route")
            if comparable and plan.get("status") in statuses and shadow.get("status") in statuses
            else None
        )
        reported_reachability = plan.get("shadow_reachability_differs")
        if (isinstance(reported_reachability, bool) and reachability_differs is not None
                and reported_reachability != reachability_differs):
            issue("shadow_reachability_flag_mismatch", plan_id=plan.get("id"))
        details.append({
            "plan_id": plan.get("id"),
            "created_at_decision": plan.get("created_at_decision"),
            "mode": plan.get("mode"),
            "uses_predicted_cells": bool(predicted),
            "predicted_cell_count": len(predicted),
            "predicted_positions": [a.get("position") for a in predicted if "position" in a],
            "projection_ids": sorted(_assumption_projections(plan)),
            "shadow_available": comparable,
            "path_differs": differs,
            "reachability_differs": reachability_differs,
            "estimated_cost_differs": cost_differs,
            "reported_shadow_flag_matches": flag_matches,
        })
    return {
        "scope": (
            "Comparison of retained preparation/shadow records. The native planner must "
            "compute both from the same state and policy, removing only projections for "
            "the shadow. This evaluator does not call the planner or establish a causal "
            "episode-level performance benefit."
        ),
        "plans": len(details),
        "plans_using_predicted_cells": sum(d["uses_predicted_cells"] for d in details),
        "plans_with_shadow": sum(d["shadow_available"] for d in details),
        "plans_differing_from_shadow": sum(d["path_differs"] is True for d in details),
        "plans_with_changed_reachability": sum(d["reachability_differs"] is True for d in details),
        "plans_with_changed_estimated_cost": sum(d["estimated_cost_differs"] is True for d in details),
        "details": details,
    }


def _repair_details(rows, observations_by_id, models, plans, events):
    details = []
    for row in rows:
        if (not row["eligible_prospective"] or not row["first_disclosure"]
                or row["observed_blocked"] == row["predicted_blocked"]):
            continue
        disclosure = observations_by_id[row["first_disclosure"]["observation_id"]]
        after = [e for e in events if e["decision_index"] > _decision_index(disclosure)]
        key = f'{row["position"][0]},{row["position"][1]}'
        integrated = withdrawn = replanned = replanned_after_integration = None
        for event in after:
            after_model = models.get(event.get("after", {}).get("map_model_id"))
            observed = (after_model or {}).get("observed", {}).get(key)
            if (integrated is None and observed is not None
                    and observed.get("blocked") == row["observed_blocked"]):
                integrated = event
            before_model = models.get(event.get("before", {}).get("map_model_id"))
            before_active = _projection_status(before_model, row["projection_id"])
            after_active = _projection_status(after_model, row["projection_id"])
            if withdrawn is None and before_active is True and after_active is not True:
                withdrawn = event
            if event.get("decision", {}).get("action") == "replan":
                if replanned is None:
                    replanned = event
                if (integrated is not None and replanned_after_integration is None
                        and event["decision_index"] > integrated["decision_index"]):
                    replanned_after_integration = event
        at_disclosure = next(
            (e for e in events if e["decision_index"] == _decision_index(disclosure)), None
        )
        installed_plan = (
            plans.get(at_disclosure.get("before", {}).get("plan_id")) if at_disclosure else None
        )
        control_return_tick = at_disclosure["after"]["tick"] if at_disclosure else None
        dependent_projection = (
            row["projection_id"] in _assumption_projections(installed_plan) if installed_plan else None
        )
        dependent_cell = (
            any(
                a.get("position") == row["position"]
                and row["projection_id"] in a.get("projection_ids", [])
                for a in installed_plan.get("assumptions", [])
            ) if installed_plan else None
        )
        physical_before_integration = [
            e for e in after
            if (integrated is None or e["decision_index"] < integrated["decision_index"])
            and e.get("after", {}).get("tick", 0) > e.get("before", {}).get("tick", 0)
        ]
        details.append({
            "forecast_id": row["forecast_id"],
            "projection_id": row["projection_id"],
            "position": row["position"],
            "first_disclosure": row["first_disclosure"],
            "projection_active_at_disclosure": row["projection_active_at_disclosure"],
            "control_return_tick": control_return_tick,
            "ticks_remaining_in_disclosing_action": (
                control_return_tick - _tick(disclosure)
                if control_return_tick is not None else None
            ),
            "installed_plan_id_at_disclosure": installed_plan.get("id") if installed_plan else None,
            "installed_plan_depended_on_projection": dependent_projection,
            "installed_plan_depended_on_cell": dependent_cell,
            "first_integration": _delay(integrated, disclosure, control_return_tick),
            "first_projection_withdrawal": _delay(withdrawn, disclosure, control_return_tick),
            "first_replan": _delay(replanned, disclosure, control_return_tick),
            "first_replan_after_integration": _delay(
                replanned_after_integration, disclosure, control_return_tick
            ),
            "physical_actions_before_integration": len(physical_before_integration),
            "interpretation": (
                "Observation can override one predicted cell without requiring withdrawal "
                "of the whole structural hypothesis. Delays are descriptive; action "
                "rationale requires separate review. The controller cannot inspect "
                "intermediate receipts until a batched action returns."
            ),
        })
    return {
        "contradicted_eligible_forecast_instances": len(details),
        "active_at_disclosure": sum(r["projection_active_at_disclosure"] is True for r in details),
        "inactive_at_disclosure": sum(r["projection_active_at_disclosure"] is False for r in details),
        "details": details,
    }


def evaluate(state):
    """Return JSON-compatible private evaluation, without mutating state."""
    grid = state.get("case", {}).get("grid")
    if (not isinstance(grid, list) or not grid
            or not all(isinstance(row, str) and row for row in grid)
            or any(len(row) != len(grid[0]) for row in grid)):
        raise ValueError("Private evaluation requires a rectangular case.grid")
    height, width = len(grid), len(grid[0])
    issues = []

    def issue(kind, **details):
        issues.append({"kind": kind, **details})

    observations = state.get("observations", [])
    observations_by_id = {}
    by_cell = {}
    for ordinal, observation in enumerate(observations):
        observation_id = observation["id"]
        if observation_id in observations_by_id:
            issue("duplicate_observation_id", observation_id=observation_id)
        observations_by_id[observation_id] = observation
        for cell in observation.get("cells", []):
            position = _position(cell)
            blocked = cell["blocked"]
            if not isinstance(blocked, bool):
                issue("non_boolean_observation", observation_id=observation_id, position=list(position))
                continue
            by_cell.setdefault(position, []).append((observation, blocked, ordinal))
            x, y = position
            if not (0 <= x < width and 0 <= y < height):
                issue("observation_outside_grid", observation_id=observation_id, position=list(position))
            elif blocked != (grid[y][x] == "#"):
                issue("observation_private_truth_mismatch", observation_id=observation_id,
                      position=list(position))
    for position, entries in by_cell.items():
        entries.sort(key=lambda entry: (_decision_index(entry[0]), entry[2]))
        if len({entry[1] for entry in entries}) > 1:
            issue("inconsistent_fixed_world_observations", position=list(position))

    # The native initial model cites the occupied starting position as a public
    # setup fact. It is legitimate provenance, but not a fabricated sensor
    # receipt and not an additional disclosure event.
    source_evidence_by_id = dict(observations_by_id)
    start = state.get("start")
    if isinstance(start, list) and len(start) == 2:
        source_evidence_by_id["setup-000"] = {
            "id": "setup-000", "created_at_decision": -1, "returned_at_tick": 0,
            "cells": [{"x": start[0], "y": start[1], "blocked": False}],
        }
    models = {m["id"]: m for m in state.get("map_models", [])}
    plans = {p["id"]: p for p in state.get("plans", [])}
    events = _accepted_events(state)
    final_model = models.get(state.get("active_map_model_id"))
    resolutions = {}
    for resolution in state.get("forecast_resolutions", []):
        resolutions.setdefault(resolution["forecast_id"], []).append(resolution)
    rows = []
    ids = set()
    for ordinal, forecast in enumerate(state.get("forecasts", [])):
        forecast_id = forecast["id"]
        if forecast_id in ids:
            issue("duplicate_forecast_id", forecast_id=forecast_id)
        ids.add(forecast_id)
        position = _position(forecast)
        created = _decision_index(forecast)
        blocked = forecast["blocked"]
        if not isinstance(blocked, bool):
            issue("non_boolean_forecast", forecast_id=forecast_id)
            continue
        entries = by_cell.get(position, [])
        prior = [entry for entry in entries if _decision_index(entry[0]) <= created]
        eligible = not prior
        if prior:
            issue("forecast_target_previously_disclosed", forecast_id=forecast_id,
                  observation_ids=[entry[0]["id"] for entry in prior])
        for evidence_id in forecast.get("source_evidence_ids", []):
            source = source_evidence_by_id.get(evidence_id)
            if source is None:
                issue("unknown_forecast_source_evidence", forecast_id=forecast_id, evidence_id=evidence_id)
            elif _decision_index(source) > created:
                issue("future_forecast_source_evidence", forecast_id=forecast_id, evidence_id=evidence_id)
        future = [entry for entry in entries if _decision_index(entry[0]) > created]
        first = future[0] if future else None
        disclosure = first[0] if first else None
        observed_blocked = first[1] if first else None
        retained = resolutions.get(forecast_id, [])
        if len(retained) > 1:
            issue("multiple_forecast_resolutions", forecast_id=forecast_id)
        resolution = retained[0] if retained else None
        if first and resolution is None:
            issue("missing_forecast_resolution", forecast_id=forecast_id,
                  observation_id=disclosure["id"])
        if resolution:
            if first is None or resolution.get("observation_id") != disclosure["id"]:
                issue("resolution_is_not_first_disclosure", forecast_id=forecast_id)
            if first:
                if resolution.get("observed_blocked") != observed_blocked:
                    issue("resolution_observed_value_mismatch", forecast_id=forecast_id)
                if resolution.get("correct") != (blocked == observed_blocked):
                    issue("resolution_correctness_mismatch", forecast_id=forecast_id)
                if resolution.get("created_at_decision") != _decision_index(disclosure):
                    issue("resolution_decision_index_mismatch", forecast_id=forecast_id)
                if resolution.get("returned_at_tick") != _tick(disclosure):
                    issue("resolution_tick_mismatch", forecast_id=forecast_id)
        active_at_disclosure = resolution.get("projection_active_at_disclosure") if resolution else None
        if first:
            event = next(
                (e for e in events if e["decision_index"] == _decision_index(disclosure)), None
            )
            model = models.get(event.get("before", {}).get("map_model_id")) if event else None
            derived_active = _projection_status(model, forecast["projection_id"])
            if (isinstance(derived_active, bool) and isinstance(active_at_disclosure, bool)
                    and derived_active != active_at_disclosure):
                issue("projection_disclosure_status_mismatch", forecast_id=forecast_id)
            if active_at_disclosure is None:
                active_at_disclosure = derived_active
        x, y = position
        actual = (grid[y][x] == "#") if 0 <= x < width and 0 <= y < height else None
        if actual is None:
            issue("forecast_outside_grid", forecast_id=forecast_id, position=list(position))
        rows.append({
            "forecast_id": forecast_id, "projection_id": forecast["projection_id"],
            "pattern_id": forecast.get("pattern_id"), "position": list(position),
            "predicted_blocked": blocked, "created_at_decision": created,
            "created_at_tick": forecast.get("created_at_tick"),
            "eligible_prospective": eligible,
            "first_disclosure": ({
                "observation_id": disclosure["id"], "decision_index": _decision_index(disclosure),
                "tick": _tick(disclosure),
            } if disclosure else None),
            "observed_blocked": observed_blocked,
            "projection_active_at_disclosure": active_at_disclosure,
            "projection_active_at_end": _projection_status(final_model, forecast["projection_id"]),
            "retrospective_actual_blocked": actual, "_ordinal": ordinal,
        })
    for forecast_id in resolutions:
        if forecast_id not in ids:
            issue("resolution_without_forecast", forecast_id=forecast_id)

    for model in models.values():
        for key, value in model.get("observed", {}).items():
            position = tuple(int(v) for v in key.split(","))
            evidence = value.get("evidence_ids", [])
            if not evidence:
                issue("observed_cell_without_evidence", model_id=model["id"], position=list(position))
            for evidence_id in evidence:
                observation = source_evidence_by_id.get(evidence_id)
                cells = {_position(c): c["blocked"] for c in (observation or {}).get("cells", [])}
                if position not in cells or cells[position] != value.get("blocked"):
                    issue("observed_cell_evidence_mismatch", model_id=model["id"],
                          position=list(position), evidence_id=evidence_id)

    eligible = [row for row in rows if row["eligible_prospective"]]
    tested = [row for row in eligible if row["first_disclosure"] is not None]
    first_by_cell = {}
    last_tested_by_cell = {}
    for row in sorted(eligible, key=lambda row: (row["created_at_decision"], row["_ordinal"])):
        key = tuple(row["position"])
        first_by_cell.setdefault(key, row)
        if row["first_disclosure"] is not None:
            last_tested_by_cell[key] = row
    first_unique = list(first_by_cell.values())
    first_unique_tested = [row for row in first_unique if row["first_disclosure"] is not None]
    planning = _planning_influence(state, issue)
    repairs = _repair_details(eligible, observations_by_id, models, plans, events)
    status_counts = {
        "active": sum(row["projection_active_at_disclosure"] is True for row in tested),
        "inactive": sum(row["projection_active_at_disclosure"] is False for row in tested),
        "unknown": sum(not isinstance(row["projection_active_at_disclosure"], bool) for row in tested),
    }
    for row in rows:
        row.pop("_ordinal")
    return {
        "version": "navigation-v0.14",
        "scope": (
            "Private postrun evaluation of immutable prospective claims. First-disclosure "
            "testing uses public receipts; explicitly named retrospective scores use the "
            "hidden fixed map. Freshness uses all raw disclosures, including observations "
            "not yet integrated. This is not a causal estimate of navigation benefit."
        ),
        "forecast_population": {
            "committed_instances": len(state.get("forecasts", [])),
            "eligible_prospective_instances": len(eligible),
            "ineligible_forecast_ids": [r["forecast_id"] for r in rows if not r["eligible_prospective"]],
            "eligible_unique_target_cells": len(first_unique),
            "eligible_instances_unresolved_by_observation": len(eligible) - len(tested),
            "unique_targets_unresolved_by_observation": len(first_unique) - len(first_unique_tested),
        },
        "retrospective_private_scoring": {
            "all_committed_forecast_instances": _score(rows, "retrospective_actual_blocked"),
            "eligible_forecast_instances": _score(eligible, "retrospective_actual_blocked"),
            "first_eligible_forecast_per_cell": _score(first_unique, "retrospective_actual_blocked"),
            "interpretation": (
                "All-committed scoring exposes the history, including invalidly fresh claims. "
                "Only eligible scores are prospective. First-cell scores avoid weighting a "
                "target repeatedly. Withdrawn claims remain in applicable historical scores."
            ),
        },
        "observed_testing": {
            "eligible_forecast_instances": _score(tested, "observed_blocked"),
            "first_eligible_forecast_per_cell": _score(first_unique_tested, "observed_blocked"),
            "last_eligible_forecast_before_first_disclosure": _score(
                list(last_tested_by_cell.values()), "observed_blocked"
            ),
            "projection_status_at_disclosure": status_counts,
            "interpretation": (
                "Each forecast is tested against the first later raw disclosure of its target, "
                "even if already withdrawn. Last-before-disclosure is a secondary score, "
                "not a replacement for the original forecast."
            ),
        },
        "planning_influence": planning,
        "contradiction_repairs": repairs,
        "invariant_audit": {
            "passed": not issues, "issue_count": len(issues), "issues": issues,
            "limits": (
                "A final snapshot cannot prove discarded or rewritten history never existed. "
                "Immutability, same-policy shadow construction, and public/private boundaries "
                "also require native transition tests and recorded replay."
            ),
        },
        "forecast_details": rows,
    }
