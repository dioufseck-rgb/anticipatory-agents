"""Postrun implementation of the prospectively declared gap-9 measurements.

Control-boundary certificates use only the current public prefix. Route-look
measurements use the public claims at dispatch and the retained prepared route,
never subsequent food truth or the eventual trajectory to select the target.
"""
from __future__ import annotations

import copy

from anticipatory_agents.navigation_resource_planner import resolve_food
from studies.navigation_v016_audit import depot_recovery_certificate


def boundary(state):
    """Assess initial/control-return reserve against an observed-depot return."""
    cutoff = state["sequence"]
    certificate = depot_recovery_certificate(
        state, position=state["position"], energy=state["energy"],
        cutoff_sequence=cutoff, status=state["status"], tick=state["clock"],
        completed_cycles=state["decision_index"])
    return {"boundary_index": len(state["events"]), "decision_index": state["decision_index"],
            "tick": state["clock"], "position": copy.deepcopy(state["position"]),
            "reserve": state["energy"], "status": state["status"],
            "terminal": state["status"] != "active", "cutoff_sequence": cutoff,
            "established_recovery_margin": certificate.get("reserve_margin"),
            "established_recovery_required_energy": certificate.get("required_energy"),
            "established_recovery_destination": certificate.get("destination"),
            "established_recovery_cost_feasible": certificate.get("cost_feasible"),
            "established_recovery_actionable": certificate.get("actionable"),
            "certificate": certificate}


def route_approach(before, after, decision):
    """Describe the first untested predicted depot on the prepared route.

    A depot passed *inside* the prepared batch remains the target. This avoids
    dropping the very blind overshoots the measurement is meant to describe.
    'First available' means reachable in at most the native batch limit, not
    necessarily inside the length the controller happened to request.
    """
    event = after["events"][-1]
    requested = event["result"]["requested_commands"]
    dispatch = event["dispatch_forecast"]
    base = {"decision_index": event["decision_index"], "tick": before["clock"],
            "position": copy.deepcopy(before["position"]), "reserve": before["energy"],
            "requested_commands": requested,
            "executed_commands": event["result"]["executed_commands"],
            "actual_endpoint": copy.deepcopy(after["position"]),
            "actual_end_tick": after["clock"], "actual_end_reserve": after["energy"],
            "stop_requested": decision.get("stop", False),
            "rationale": decision["rationale"], "anticipation": copy.deepcopy(decision["anticipation"])}
    if not dispatch:
        return {**base, "approach": False, "prepared_endpoint": copy.deepcopy(before["position"]),
                "reason": "No prepared commands were dispatched."}
    plan = next(p for p in after["plans"] if p["id"] == dispatch[0]["plan_id"])
    model = next(m for m in after["map_models"] if m["id"] == dispatch[0]["map_model_id"])
    cursor = dispatch[0]["route_index"]
    route, commands = plan["world_path"], plan["commands"]
    end = min(cursor + requested, len(commands))
    known = {(cell["x"], cell["y"]): cell["food"]
             for observation in before["observations"] for cell in observation["cells"]}
    target = None
    for index in range(cursor, len(route)):
        cell = route[index]
        if tuple(cell) in known:
            continue
        claim = resolve_food(model, cell)
        if claim["status"] == "predicted" and claim["food"] is True:
            target = (index, cell, claim)
            break
    base.update(prepared_plan_id=plan["id"], prepared_model_id=model["id"],
                route_cursor=cursor, prepared_endpoint=copy.deepcopy(route[end]),
                prepared_command_count=end - cursor, prepared_commands=commands[cursor:end],
                predecision_evidence_cutoff=before["sequence"])
    if target is None:
        return {**base, "approach": False, "reason": "No still-untested positive predicted depot occurs on the remaining prepared route."}
    target_index, cell, claim = target
    distance = lambda point: sum(abs(a - b) for a, b in zip(point, cell))
    look_index = next((i for i in range(cursor, target_index + 1)
                       if distance(route[i]) <= before["sensor_radius"]), None)
    look_count = None if look_index is None else look_index - cursor
    look_available = look_count is not None and 1 <= look_count <= before["batch_limit"]
    look_endpoint = look_index is not None and end == look_index
    return {**base, "approach": True, "next_untested_predicted_depot": copy.deepcopy(cell),
            "prediction_probability": claim["probability"], "prediction_support": copy.deepcopy(claim["support"]),
            "target_route_index": target_index,
            "target_inside_or_at_prepared_endpoint": target_index <= end,
            "prepared_endpoint_distance_to_target": distance(route[end]),
            "first_sensor_entry_route_index": look_index,
            "first_sensor_entry_command_count": look_count,
            "first_sensor_entry_cell": None if look_index is None else copy.deepcopy(route[look_index]),
            "first_sensor_entry_available_this_cycle": look_available,
            "prepared_endpoint_is_first_sensor_entry": look_endpoint,
            "actual_endpoint_is_first_sensor_entry": look_endpoint and after["position"] == route[end]
                                                        and event["result"]["executed_commands"] == end - cursor,
            "requested_short_batch": 0 < requested < before["batch_limit"],
            "short_batch_at_first_sensor_entry": look_endpoint and 0 < requested < before["batch_limit"],
            "passed_first_sensor_entry_in_prepared_batch": look_index is not None and end > look_index,
            "reason": "Target and sensor-entry point selected from predispatch public predictions and the prepared route."}
