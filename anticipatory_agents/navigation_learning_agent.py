"""Construct partial spatial models and make explicit, falsifiable projections.

The LLM chooses source patches, transformations, integration, and preparation.
This adapter performs bookkeeping and physical operations. It never discovers
the fixture's grammar or selects a pattern on the controller's behalf.
"""
from __future__ import annotations

import copy

from . import kernel
from .serialization import digest
from .navigation_learning_cases import get_case, validate_case, shortest_distance
from .navigation_learning_planner import resolve_map, grid_views, build_plan, check_plan

DIRECTIONS = ("N", "E", "S", "W")
DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))
MODEL_SLOTS = {
    "environment": kernel.ModelSlot("map_models", "active_map_model_id"),
    "execution": kernel.ModelSlot("execution_models", "active_execution_model_id"),
}
ACTION_FIELDS = {
    "revise_models": {"operation"},
    "replan": {"target", "mode"},
    "advance": {"steps"},
    "probe_move": {"command"},
}
DECISION_SCHEMA = kernel.DecisionSchema(actions=ACTION_FIELDS)


def current_map_model(state):
    return kernel.current_model(state, MODEL_SLOTS["environment"])


def current_execution_model(state):
    return kernel.current_model(state, MODEL_SLOTS["execution"])


def installed_plan(state):
    return kernel.current_record(state, "plans", "active_plan_id")


def _coord(value, width, height, name="position"):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(name + " must contain x and y")
    return [kernel.integer(value[0], name + " x", 0, width - 1),
            kernel.integer(value[1], name + " y", 0, height - 1)]


def _memory(state, kind, **fields):
    return kernel.append_memory(state, kind, clock_key="clock", timestamp_key="tick", **fields)


def raw_evidence(state):
    """Publicly seen occupancy, independent of explicit integration."""
    result = {}
    for observation in state["observations"]:
        for cell in observation["cells"]:
            key = f"{cell['x']},{cell['y']}"
            if key in result and result[key]["blocked"] != cell["blocked"]:
                raise ValueError("fixed-world observations contradict one another")
            result.setdefault(key, {"blocked": cell["blocked"], "evidence_ids": [],
                                   "first_decision": observation["created_at_decision"]})
            result[key]["evidence_ids"].append(observation["id"])
    return result


def _observe(state, *, source, command=None, start=None, moved=False,
             plan_id=None, route_index=None, expected_to=None, initial=False):
    """Only the physical observation boundary reads private occupancy."""
    grid = state["case"]["grid"]
    x0, y0 = state["position"]
    radius = state["case"]["sensor_radius"]
    cells = [{"x": x, "y": y, "blocked": grid[y][x] == "#"}
             for y in range(max(0, y0 - radius), min(len(grid), y0 + radius + 1))
             for x in range(max(0, x0 - radius), min(len(grid[0]), x0 + radius + 1))
             if abs(x - x0) + abs(y - y0) <= radius]
    observation = {
        "id": f"observation-{len(state['observations']):03d}",
        "created_at_decision": -1 if initial else state["decision_index"],
        "returned_at_tick": state["clock"], "source": source,
        "command": command, "from": copy.deepcopy(start or state["position"]),
        "to": copy.deepcopy(state["position"]), "moved": moved,
        "cells": cells, "plan_id": plan_id, "route_index": route_index,
        "expected_to": copy.deepcopy(expected_to),
    }
    state["observations"].append(observation)
    resolved = {r["forecast_id"] for r in state["forecast_resolutions"]}
    values = {(c["x"], c["y"]): c["blocked"] for c in cells}
    projections = {p["id"]: p for p in current_map_model(state)["projections"]}
    for forecast in state["forecasts"]:
        target = forecast["x"], forecast["y"]
        if forecast["id"] not in resolved and target in values:
            actual = values[target]
            state["forecast_resolutions"].append({
                "forecast_id": forecast["id"], "observation_id": observation["id"],
                "observed_blocked": actual, "correct": actual == forecast["blocked"],
                "returned_at_tick": state["clock"],
                "created_at_decision": observation["created_at_decision"],
                "projection_active_at_disclosure": projections.get(
                    forecast["projection_id"], {}).get("active", False),
            })
    return copy.deepcopy(observation)


def _install_plan(state, target, mode, reason, *, author="controller"):
    model, execution = current_map_model(state), current_execution_model(state)
    target = _coord(target, model["width"], model["height"], "target")
    kernel.require_budget(state, "plan")
    plan = build_plan(model, execution, state["position"], target, mode)
    shadow_model = copy.deepcopy(model)
    for projection in shadow_model["projections"]:
        projection["active"] = False
    shadow = build_plan(shadow_model, execution, state["position"], target, mode)
    plan.update({
        "id": f"plan-{len(state['plans']):03d}",
        "created_at_tick": state["clock"],
        "created_at_decision": -1 if author == "setup" else state["decision_index"],
        "author": author, "reason": reason,
        "shadow": {k: copy.deepcopy(shadow[k]) for k in
                   ("status", "world_path", "commands", "planning_cost", "route_length")},
        "shadow_path_differs": plan["world_path"] != shadow["world_path"],
        "shadow_reachability_differs": (plan["status"] == "no_route") != (shadow["status"] == "no_route"),
    })
    plan["artifact_hash"] = digest(plan)
    kernel.install_plan_artifact(state, plan, reset_cursor=True)
    _memory(state, "plan_installed", plan_id=plan["id"], dependencies=plan["dependencies"],
            mode=mode, target=target)
    return copy.deepcopy(plan)


def new_state(case=None, *, scenario="regular_upper", agent_id="navigator",
              diagnostic_budget=16, revision_budget=100, plan_budget=100):
    case = validate_case(get_case(scenario) if case is None else case)
    kernel.nonempty_text(agent_id, "agent_id")
    for name, value, minimum in (("diagnostic", diagnostic_budget, 0),
                                  ("revision", revision_budget, 0), ("plan", plan_budget, 1)):
        kernel.integer(value, name + " budget", minimum, 100)
    x, y = case["start"]
    model = {"id": "map-000", "width": len(case["grid"][0]), "height": len(case["grid"]),
             "observed": {f"{x},{y}": {"blocked": False, "evidence_ids": ["setup-000"]}},
             "patterns": [], "projections": [], "integrated_observation_ids": [],
             "created_at_tick": 0, "created_at_decision": -1, "author": "setup",
             "reason": "Only the occupied starting cell is initially accepted as free."}
    execution = {"id": "execution-000", "quarter_turns": 0, "calibrated": True,
                 "reason": "The command adapter and exact localization are supplied as reliable in this study."}
    state = {
        "schema": "navigation-learning-v0.14", "agent_id": agent_id,
        "case": case, "clock": 0, "horizon": case["horizon"],
        "start": copy.deepcopy(case["start"]), "position": copy.deepcopy(case["start"]),
        "goal": copy.deepcopy(case["goal"]), "success": False, "arrival_tick": None,
        "map_models": [model], "active_map_model_id": model["id"],
        "execution_models": [execution], "active_execution_model_id": execution["id"],
        "plans": [], "active_plan_id": None, "route_cursor": 0,
        "diagnostic_budget": diagnostic_budget, "diagnostic_used": 0,
        "revision_budget": revision_budget, "revision_used": 0,
        "plan_budget": plan_budget, "plan_used": 0,
        "observations": [], "forecasts": [], "forecast_resolutions": [],
        "anticipations": [], "events": [], "memory": [], "invalid_decisions": [],
        "decision_index": 0,
    }
    _observe(state, source="initial", initial=True)
    _install_plan(state, state["position"], "observed",
                  "No initial territory model or goal-directed route is supplied.", author="setup")
    return state


def contract(sensor_radius=2):
    return {
        "mission": "Reach the public goal within the movement horizon. Construct and test spatial models from experience; reusable patterns may be useful but are not guaranteed. Success first, then earlier arrival. There is no supplied full map.",
        "coordinates": "[x,y]; east increases x and south increases y. Exact localization. Fixed grid dimensions; outside the rectangle is blocked. The geometry remains fixed for the whole episode.",
        "execution": "Calibrated N,E,S,W moves one cell in that world direction if free. A blocked attempt costs a tick and stays in place. The command model is reliable and cannot be revised in this study.",
        "perception": f"At setup and after each movement attempt, a passive exact sensor returns every in-bounds cell within Manhattan radius {sensor_radius}. This costs no extra tick. It is not occluded by walls. All returned cells are already observed evidence even before explicit integration.",
        "model_layers": "The native environment model separates observed occupancy, partial patterns captured from integrated observations, and transformed projections. Projections never become observations. Unknown cells and conflicting predictions remain explicit. Integrating contrary evidence overrides the current prediction while retaining its history.",
        "pattern_scope": "You choose whether a pattern is useful, its source rectangle, and its proposed location/rotation elsewhere. Capturing a patch only records observed source cells; it does not discover a recurrence. Projecting it makes a hypothesis. No recurrence, displacement, patch size, or template is supplied.",
        "planning": "Deterministic weighted Manhattan A* uses only the accepted model, the calibrated execution model, position, chosen target, and mode. observed: only observed-free cells. predicted: observed-free or consistently predicted-free. explore: also unknown/conflict cells at cost 3. Observed/predicted-free cells cost 1; blocked cells are impassable. These costs are planning preferences; every physical movement attempt costs one tick.",
        "preparation": "Replan installs a fixed command sequence and per-cell assumptions. A model version change alone need not invalidate it. Compatible free-space observations preserve it. A blocked remaining route cell, withdrawal of a needed free-space prediction, or a route-origin mismatch invalidates it. advance still executes its exact stored commands; do not mistake validity for automatic replacement.",
        "timing": "Model operations and replanning consume their count budgets but no simulated ticks. advance executes 1..4 stored commands; each costs one tick and returns local evidence. It stops on a failed move, goal, horizon, or exhausted route. The controller does not inspect intermediate observations inside a batch. probe_move costs one diagnostic and one tick and does not consume route items.",
        "actions": {
            "revise_models": {
                "operation": {
                    "integrate": '{"kind":"integrate"} accepts all pending sensor receipts into observed occupancy.',
                    "capture_patch": '{"kind":"capture_patch","bounds":[x,y,width,height],"name":"..."} records observed source cells in that rectangle. At least 4 source cells; area at most 200. Unknown cells are omitted.',
                    "project": '{"kind":"project","pattern_id":"pattern-000","target_anchor":[x,y],"quarter_turns":0,"refuting_observation":"..."} maps source-relative offsets clockwise around the target anchor. All transformed cells must be in bounds. Unseen target cells become predictions.',
                    "withdraw": '{"kind":"withdraw","projection_ids":["projection-000"]} withdraws those complete projected instances; historical forecasts remain.'
                }
            },
            "replan": '{"target":[x,y],"mode":"observed|predicted|explore"} chooses a waypoint or the public goal.',
            "advance": '{"steps":1} executes 1..4 installed commands.',
            "probe_move": '{"command":"N|E|S|W"} tries one direction without consuming the route.',
        },
        "decision": "Every JSON decision requires current packet_id, action, rationale, and anticipation:{expected:nonempty text,could_refute:nonempty text}. Use only the fields of the selected action. Submit one decision, inspect its result, then decide again.",
        "evidence": "The receipt IDs and captured source cells establish provenance, not universal validity of an analogy. A projected cell already seen in raw receipts is not a fresh forecast. New forecasts are immutable and are scored on later disclosure, including after withdrawal. Shadow plans remove projections from the same accepted state and policy; a route difference shows influence, not a causal performance benefit.",
    }


def _projection_audit(state, model):
    evidence = raw_evidence(state)
    values = []
    for projection in model["projections"]:
        matches, contradictions = [], []
        for cell in projection["cells"]:
            known = evidence.get(f"{cell['x']},{cell['y']}")
            if known is not None:
                item = {"x": cell["x"], "y": cell["y"],
                        "predicted_blocked": cell["blocked"], "observed_blocked": known["blocked"],
                        "evidence_ids": known["evidence_ids"]}
                (matches if cell["blocked"] == known["blocked"] else contradictions).append(item)
        values.append({"projection_id": projection["id"], "active": projection["active"],
                       "matching_disclosed_cells": len(matches), "contradictions": contradictions})
    return values


def packet(state):
    done = state["success"] or state["clock"] >= state["horizon"]
    model, execution = current_map_model(state), current_execution_model(state)
    plan = copy.deepcopy(installed_plan(state))
    plan["route_cursor"] = state["route_cursor"]
    plan["remaining_commands"] = plan["commands"][state["route_cursor"]:]
    validity = check_plan(plan, model, execution, state["position"], state["route_cursor"])
    integrated = set(model["integrated_observation_ids"])
    result = {
        "done": done, "agent_id": state["agent_id"],
        "decision_index": state["decision_index"], "tick": state["clock"],
        "ticks_remaining": state["horizon"] - state["clock"],
        "position": copy.deepcopy(state["position"]), "goal": copy.deepcopy(state["goal"]),
        "owned_map_model": copy.deepcopy(model), "owned_execution_model": copy.deepcopy(execution),
        "map_views": grid_views(model), "installed_route": plan, "route_validity": validity,
        "pending_observations": [copy.deepcopy(o) for o in state["observations"] if o["id"] not in integrated],
        "projection_audit": _projection_audit(state, model),
        "model_history": [{"id": m["id"], "created_at_tick": m["created_at_tick"],
                          "created_at_decision": m["created_at_decision"], "reason": m["reason"]}
                         for m in state["map_models"]],
        "budgets": {k: {"used": state[k + "_used"], "limit": state[k + "_budget"]}
                    for k in ("diagnostic", "revision", "plan")},
        "contract": contract(state["case"]["sensor_radius"]),
        "self_model": kernel.self_reference(state, {
            "environment_model": model["id"], "execution_model": execution["id"],
            "prepared_route": plan["id"], "controller": state["agent_id"] + "/controller",
            "planner": state["agent_id"] + "/planner"},
            scope="Explicit owned representations; no claim to expose neural internals."),
    }
    if done:
        result["summary"] = summary(state)
    else:
        result["packet_id"] = digest(result)
    return result


def _operation_fields(operation, kind, allowed):
    if set(operation) != {"kind"} | set(allowed):
        raise ValueError(kind + " operation requires exactly " + ", ".join(sorted({"kind"} | set(allowed))))


def _action_revise(state, decision):
    kernel.require_budget(state, "revision")
    operation = decision.get("operation")
    if not isinstance(operation, dict):
        raise ValueError("operation must be an object")
    model = copy.deepcopy(current_map_model(state))
    kind = operation.get("kind")
    details = {"kind": kind}
    if kind == "integrate":
        _operation_fields(operation, kind, ())
        pending = [o for o in state["observations"] if o["id"] not in model["integrated_observation_ids"]]
        if not pending:
            raise ValueError("no pending observations to integrate")
        for observation in pending:
            for cell in observation["cells"]:
                key = f"{cell['x']},{cell['y']}"
                existing = model["observed"].get(key)
                if existing is not None and existing["blocked"] != cell["blocked"]:
                    raise ValueError("fixed observations conflict")
                model["observed"].setdefault(key, {"blocked": cell["blocked"], "evidence_ids": []})
                if observation["id"] not in model["observed"][key]["evidence_ids"]:
                    model["observed"][key]["evidence_ids"].append(observation["id"])
            model["integrated_observation_ids"].append(observation["id"])
        details["observation_ids"] = [o["id"] for o in pending]
    elif kind == "capture_patch":
        _operation_fields(operation, kind, ("bounds", "name"))
        bounds = operation["bounds"]
        if not isinstance(bounds, list) or len(bounds) != 4:
            raise ValueError("bounds must be [x,y,width,height]")
        x0, y0 = _coord(bounds[:2], model["width"], model["height"], "source origin")
        width = kernel.integer(bounds[2], "patch width", 1, model["width"] - x0)
        height = kernel.integer(bounds[3], "patch height", 1, model["height"] - y0)
        if width * height > 200:
            raise ValueError("patch area exceeds 200 cells")
        name = kernel.nonempty_text(operation["name"], "pattern name")
        cells = []
        for y in range(y0, y0 + height):
            for x in range(x0, x0 + width):
                value = model["observed"].get(f"{x},{y}")
                if value is not None:
                    cells.append({"dx": x - x0, "dy": y - y0, "blocked": value["blocked"],
                                  "source_position": [x, y], "source_evidence_ids": copy.deepcopy(value["evidence_ids"])})
        if len(cells) < 4:
            raise ValueError("capture requires at least four integrated source cells")
        pattern = {"id": f"pattern-{len(model['patterns']):03d}", "name": name,
                   "source_bounds": bounds, "source_map_model_id": model["id"],
                   "cells": cells, "created_at_tick": state["clock"],
                   "created_at_decision": state["decision_index"], "reason": decision["rationale"]}
        model["patterns"].append(pattern)
        details.update({"pattern_id": pattern["id"], "captured_cells": len(cells)})
    elif kind == "project":
        _operation_fields(operation, kind, ("pattern_id", "target_anchor", "quarter_turns", "refuting_observation"))
        pattern = next((p for p in model["patterns"] if p["id"] == operation["pattern_id"]), None)
        if pattern is None:
            raise ValueError("unknown pattern_id")
        anchor = _coord(operation["target_anchor"], model["width"], model["height"], "target anchor")
        rotation = kernel.integer(operation["quarter_turns"], "quarter_turns", 0, 3)
        refutation = kernel.nonempty_text(operation["refuting_observation"], "refuting_observation")
        projection_id = f"projection-{len(model['projections']):03d}"
        seen = raw_evidence(state)
        cells = []
        for source in pattern["cells"]:
            dx, dy = source["dx"], source["dy"]
            for _ in range(rotation):
                dx, dy = -dy, dx
            x, y = _coord([anchor[0] + dx, anchor[1] + dy], model["width"], model["height"], "projected target")
            cell = {"x": x, "y": y, "blocked": source["blocked"],
                    "source_position": copy.deepcopy(source["source_position"]),
                    "source_evidence_ids": copy.deepcopy(source["source_evidence_ids"])}
            cell["previously_disclosed"] = f"{x},{y}" in seen
            if not cell["previously_disclosed"]:
                forecast = {"id": f"forecast-{len(state['forecasts']):04d}",
                            "projection_id": projection_id, "pattern_id": pattern["id"],
                            "x": x, "y": y, "blocked": cell["blocked"],
                            "source_evidence_ids": copy.deepcopy(cell["source_evidence_ids"]),
                            "source_position": copy.deepcopy(cell["source_position"]),
                            "created_at_tick": state["clock"], "created_at_decision": state["decision_index"]}
                state["forecasts"].append(forecast)
                cell["forecast_id"] = forecast["id"]
            cells.append(cell)
        projection = {"id": projection_id, "pattern_id": pattern["id"], "active": True,
                      "target_anchor": anchor, "quarter_turns": rotation, "cells": cells,
                      "created_at_tick": state["clock"], "created_at_decision": state["decision_index"],
                      "reason": decision["rationale"], "refuting_observation": refutation}
        model["projections"].append(projection)
        details.update({"projection_id": projection_id, "projected_cells": len(cells),
                        "fresh_forecasts": sum("forecast_id" in c for c in cells)})
    elif kind == "withdraw":
        _operation_fields(operation, kind, ("projection_ids",))
        ids = operation["projection_ids"]
        known = {p["id"] for p in model["projections"] if p["active"]}
        kernel.validate_evidence(ids, known, require_nonempty=True,
                                 error="projection_ids must uniquely name active projections")
        for projection in model["projections"]:
            if projection["id"] in ids:
                projection["active"] = False
                projection["withdrawn_at_decision"] = state["decision_index"]
                projection["withdrawn_at_tick"] = state["clock"]
                projection["withdrawal_reason"] = decision["rationale"]
        details["projection_ids"] = ids
    else:
        raise ValueError("unknown model operation")
    previous = model["id"]
    model.update({"id": f"map-{len(state['map_models']):03d}",
                  "created_at_tick": state["clock"], "created_at_decision": state["decision_index"],
                  "author": "controller", "reason": decision["rationale"]})
    kernel.register_model(state, MODEL_SLOTS["environment"], model)
    kernel.adopt_model(state, MODEL_SLOTS["environment"], model)
    kernel.spend_budget(state, "revision")
    _memory(state, "model_adopted", previous_model_id=previous, model_id=model["id"], operation=details)
    return {"action": "revise_models", "operation": details, "map_model_id": model["id"],
            "installed_plan_id": state["active_plan_id"]}


def _action_replan(state, decision):
    plan = _install_plan(state, decision.get("target"), decision.get("mode"), decision["rationale"])
    return {"action": "replan", "plan": plan}


def _tick(state, command, source, *, plan_id=None, route_index=None, expected_to=None):
    if command not in DIRECTIONS:
        raise ValueError("invalid cardinal command")
    x, y = start = copy.deepcopy(state["position"])
    dx, dy = DELTAS[DIRECTIONS.index(command)]
    target = x + dx, y + dy
    grid = state["case"]["grid"]
    moved = 0 <= target[1] < len(grid) and 0 <= target[0] < len(grid[0]) and grid[target[1]][target[0]] == "."
    if moved:
        state["position"] = list(target)
    state["clock"] += 1
    observation = _observe(state, source=source, command=command, start=start, moved=moved,
                           plan_id=plan_id, route_index=route_index, expected_to=expected_to)
    if state["position"] == state["goal"]:
        state["success"] = True
        state["arrival_tick"] = state["clock"]
    return observation


def _action_advance(state, decision):
    steps = kernel.integer(decision.get("steps"), "steps", 1, 4)
    plan = installed_plan(state)
    if state["route_cursor"] >= len(plan["commands"]):
        raise ValueError("installed route has no remaining commands; choose a target and replan or probe")
    observations = []
    initial_validity = check_plan(plan, current_map_model(state), current_execution_model(state),
                                  state["position"], state["route_cursor"])
    for _ in range(steps):
        cursor = state["route_cursor"]
        if cursor >= len(plan["commands"]) or state["success"] or state["clock"] >= state["horizon"]:
            break
        command = plan["commands"][cursor]
        state["route_cursor"] += 1
        observation = _tick(state, command, "route", plan_id=plan["id"], route_index=cursor,
                            expected_to=plan["world_path"][cursor + 1])
        observations.append(observation)
        if not observation["moved"]:
            break
    return {"action": "advance", "route_validity_before": initial_validity, "observations": observations}


def _action_probe(state, decision):
    if decision.get("command") not in DIRECTIONS:
        raise ValueError("command must be N, E, S, or W")
    kernel.spend_budget(state, "diagnostic")
    observation = _tick(state, decision["command"], "probe_move")
    return {"action": "probe_move", "observations": [observation]}


def _prepare(state, decision):
    anticipation = decision.get("anticipation")
    if not isinstance(anticipation, dict) or set(anticipation) != {"expected", "could_refute"}:
        raise ValueError("anticipation requires expected and could_refute")
    for key in anticipation:
        kernel.nonempty_text(anticipation[key], "anticipation." + key)
    state["anticipations"].append({"id": f"anticipation-{len(state['anticipations']):03d}",
        "created_at_decision": state["decision_index"], "created_at_tick": state["clock"],
        "action": decision["action"], **copy.deepcopy(anticipation)})


def _snapshot(state):
    return {"tick": state["clock"], "position": copy.deepcopy(state["position"]),
            "map_model_id": state["active_map_model_id"], "plan_id": state["active_plan_id"],
            "route_cursor": state["route_cursor"]}


def _finalize(state, before, decision, result, request):
    state["events"].append({"decision_index": state["decision_index"], "packet_id": request["packet_id"],
                           "decision": copy.deepcopy(decision), "before": _snapshot(before),
                           "after": _snapshot(state), "result": copy.deepcopy(result)})


def apply_decision(state, decision):
    return kernel.run_decision(state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
        handlers={"revise_models": _action_revise, "replan": _action_replan,
                  "advance": _action_advance, "probe_move": _action_probe},
        prepare=_prepare, finalize=_finalize)


def summary(state, *, evaluator=False):
    model = current_map_model(state)
    movements = [o for o in state["observations"] if o["command"] in DIRECTIONS]
    result = {
        "completed": state["success"] or state["clock"] >= state["horizon"],
        "success": state["success"], "elapsed_ticks": state["clock"],
        "arrival_tick": state["arrival_tick"], "time_limit": state["horizon"],
        "position": copy.deepcopy(state["position"]), "goal": copy.deepcopy(state["goal"]),
        "accepted_decisions": len(state["events"]), "rejected_submissions": len(state["invalid_decisions"]),
        "successful_moves": sum(o["moved"] for o in movements),
        "failed_moves": sum(not o["moved"] for o in movements),
        "diagnostics_used": state["diagnostic_used"], "model_revision_operations": state["revision_used"],
        "live_plan_installations": state["plan_used"] - 1,
        "map_counts": grid_views(model)["counts"], "raw_disclosed_cells": len(raw_evidence(state)),
        "captured_patterns": len(model["patterns"]), "projected_instances": len(model["projections"]),
        "active_projections": sum(p["active"] for p in model["projections"]),
        "forecast_instances": len(state["forecasts"]), "resolved_forecasts": len(state["forecast_resolutions"]),
        "source": "Live controller choices with deterministic physical and bookkeeping operations.",
    }
    if evaluator:
        from studies.navigation_v014_evaluation import evaluate
        result.update({"private_case": state["case"]["id"], "shortest_true_path": shortest_distance(state["case"]),
                       "evaluation": evaluate(state)})
    return result


def public_episode(state):
    return {key: copy.deepcopy(state[key]) for key in (
        "schema", "agent_id", "start", "goal", "map_models", "active_map_model_id",
        "execution_models", "active_execution_model_id", "plans", "active_plan_id",
        "route_cursor", "observations", "forecasts", "forecast_resolutions",
        "anticipations", "events", "memory", "invalid_decisions")} | {"summary": summary(state)}
