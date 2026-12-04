"""Resource navigation: experienced food patches and an owned expenditure model.

The simulator alone reads private food and cost truth. Model construction,
planning, continuation checks, and packets operate on public evidence.
"""
from __future__ import annotations

import copy
import math

from . import kernel
from .serialization import digest
from .navigation_resource_cases import get_case, validate_case
from .navigation_resource_planner import build_plan, check_plan, grid_views, resolve_food

DIRECTIONS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
MODEL_SLOTS = {
    "environment": kernel.ModelSlot("map_models", "active_map_model_id"),
    "execution": kernel.ModelSlot("execution_models", "active_execution_model_id"),
}
ACTION_FIELDS = {"cycle": frozenset({"updates", "plan", "commands", "execute", "stop"})}
DECISION_SCHEMA = kernel.DecisionSchema(actions=ACTION_FIELDS)


def current_map_model(state):
    return kernel.current_model(state, MODEL_SLOTS["environment"])


def current_execution_model(state):
    return kernel.current_model(state, MODEL_SLOTS["execution"])


def current_plan(state):
    return kernel.current_record(state, "plans", "active_plan_id")


def _sequence(state):
    state["sequence"] += 1
    return state["sequence"]


def _coord(value, model, label="cell"):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(label + " must be [x,y]")
    x = kernel.integer(value[0], label + " x", 0, model["width"] - 1)
    y = kernel.integer(value[1], label + " y", 0, model["height"] - 1)
    if model["grid"][y][x] == "#":
        raise ValueError(label + " must be traversable")
    return [x, y]


def _probability(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("probability must be finite and between zero and one")
    return value


def _terrain(grid, cell):
    return "rough" if grid[cell[1]][cell[0]] == "r" else "plain"


def raw_evidence(state, cutoff=None):
    result = {}
    for observation in state["observations"]:
        if cutoff is not None and observation["sequence"] > cutoff:
            continue
        for cell in observation["cells"]:
            key = f"{cell['x']},{cell['y']}"
            result.setdefault(key, {"food": cell["food"], "evidence_ids": [],
                                    "first_sequence": observation["sequence"]})
            result[key]["evidence_ids"].append(observation["id"])
    return result


def _observe(state, *, command=None, origin=None, moved=False, terrain=None,
             energy_before=None, movement_cost=0, meal_gain=0, ate=False,
             failure=None, plan_id=None, route_index=None, initial=False):
    case = state["case"]
    x0, y0 = state["position"]
    food = {tuple(c) for c in case["food"]}
    cells = [{"x": x, "y": y, "food": (x, y) in food}
             for y, row in enumerate(case["grid"]) for x, tile in enumerate(row)
             if tile != "#" and abs(x-x0) + abs(y-y0) <= case["sensor_radius"]]
    observation = {
        "id": f"observation-{len(state['observations']):03d}",
        "sequence": _sequence(state), "created_at_decision": -1 if initial else state["decision_index"],
        "returned_at_tick": state["clock"], "command": command,
        "from": copy.deepcopy(state["position"] if origin is None else origin),
        "to": copy.deepcopy(state["position"]), "moved": moved, "terrain": terrain,
        "energy_before": state["energy"] if energy_before is None else energy_before,
        "energy_after": state["energy"], "movement_cost": movement_cost,
        "meal_gain": meal_gain, "ate": ate, "failure": failure,
        "cells": cells, "plan_id": plan_id, "route_index": route_index,
    }
    state["observations"].append(observation)
    resolutions = {r["forecast_id"] for r in state["forecast_resolutions"]}
    visible = {(c["x"], c["y"]): c["food"] for c in cells}
    projections = {p["id"]: p for p in current_map_model(state)["projections"]}
    for forecast in state["forecasts"]:
        cell = tuple(forecast["cell"])
        if forecast["id"] in resolutions or cell not in visible:
            continue
        state["forecast_resolutions"].append({
            "forecast_id": forecast["id"], "observation_id": observation["id"],
            "observed_food": visible[cell], "correct": forecast["food"] == visible[cell],
            "returned_at_tick": state["clock"], "created_at_decision": state["decision_index"],
            "sequence": _sequence(state),
            "projection_active_at_disclosure": projections.get(forecast["projection_id"], {}).get("active", False),
        })
    return observation


def _install_plan(state, specification, rationale, author="controller"):
    if not isinstance(specification, dict) or set(specification) - {"target", "mode", "cost_basis", "min_probability"}:
        raise ValueError("plan requires target and optional mode, cost_basis, min_probability")
    target = _coord(specification.get("target"), current_map_model(state), "target")
    kwargs = dict(energy=state["energy"], capacity=state["capacity"],
                  decision_fee=state["decision_fee"], batch_limit=state["batch_limit"],
                  mode=specification.get("mode", "observed"),
                  cost_basis=specification.get("cost_basis", "upper"),
                  min_probability=specification.get("min_probability", 0.5))
    kernel.require_budget(state, "plan")
    model, execution = current_map_model(state), current_execution_model(state)
    plan = build_plan(model, execution, state["position"], target, **kwargs)
    shadow = build_plan(model, execution, state["position"], target,
                        include_predictions=False, **kwargs)
    plan.update({"id": f"plan-{len(state['plans']):03d}", "sequence": _sequence(state),
                 "created_at_tick": state["clock"], "created_at_decision": -1 if author == "setup" else state["decision_index"],
                 "author": author, "preparation": "search", "reason": rationale, "shadow": shadow,
                 "projection_influenced_path": plan["commands"] != shadow["commands"] or plan["world_path"] != shadow["world_path"],
                 "projection_influenced_feasibility": plan["reachable"] != shadow["reachable"]})
    plan["artifact_hash"] = digest(plan)
    kernel.install_plan_artifact(state, plan, reset_cursor=True)
    return plan


def _literal_payload(state, commands, *, include_predictions=True):
    """Prepare exactly the controller's commands; no search or affordability shield."""
    model, execution = current_map_model(state), current_execution_model(state)
    position, energy = copy.deepcopy(state["position"]), state["energy"]
    path, trace, prefixes, meals = [copy.deepcopy(position)], [energy], [], []
    feasible = True
    for index, command in enumerate(commands):
        before, origin = energy, copy.deepcopy(position)
        cost, gain, terrain, status = 0, 0, None, None
        if command in DIRECTIONS:
            dx, dy = DIRECTIONS[command]
            target = [position[0]+dx, position[1]+dy]
            if (0 <= target[0] < model["width"] and 0 <= target[1] < model["height"]
                    and model["grid"][target[1]][target[0]] != "#"):
                position = target
                terrain = _terrain(model["grid"], target)
                cost = execution["costs"][terrain]
                energy -= cost
            else:
                feasible = False
        else:
            claim = resolve_food(model, position, include_predictions=include_predictions)
            status = claim["status"]
            meals.append({"command_index": index, "cell": copy.deepcopy(position), "status": status, "food": claim["food"],
                          "probability": claim["probability"], "support": copy.deepcopy(claim["support"])})
            if claim["food"] is True:
                gain = state["capacity"]-energy
                energy = state["capacity"]
            else:
                feasible = False
        feasible = feasible and before >= 0 and energy >= 0
        path.append(copy.deepcopy(position))
        trace.append(energy)
        prefixes.append({"index": index, "command": command, "from": origin, "to": copy.deepcopy(position),
                         "terrain": terrain, "predicted_move_cost": cost, "decision_fee": 0,
                         "energy_before": before, "energy_after": energy, "meal_gain": gain, "food_status": status})
    return {"reachable": True, "energy_feasible": feasible,
            "reason": "Literal prepared commands; feasibility is advisory.", "start": copy.deepcopy(state["position"]),
            "target": copy.deepcopy(position), "mode": "conditional", "cost_basis": "estimate", "min_probability": 0.0,
            "commands": copy.deepcopy(commands), "world_path": path, "prefix_forecasts": prefixes, "energy_trace": trace,
            "required_food": meals, "conditional_on_predicted_food": any(m["status"] == "predicted" and m["food"] is True for m in meals),
            "initial_energy": state["energy"], "capacity": state["capacity"], "decision_fee": state["decision_fee"],
            "batch_limit": state["batch_limit"], "map_model_id": model["id"], "execution_model_id": execution["id"],
            "dependencies": {"map_model_id": model["id"], "execution_model_id": execution["id"]},
            "planned_movement_cost": sum(p["predicted_move_cost"] for p in prefixes), "planned_decision_cost": 0}


def _install_literal(state, commands, rationale):
    if (not isinstance(commands, list) or not 1 <= len(commands) <= state["batch_limit"]
            or any(not isinstance(c, str) or c not in (*DIRECTIONS, "EAT") for c in commands)):
        raise ValueError("commands must contain 1..4 N/E/S/W/EAT commands")
    plan = _literal_payload(state, commands)
    shadow = _literal_payload(state, commands, include_predictions=False)
    plan.update(id=f"plan-{len(state['plans']):03d}", sequence=_sequence(state),
                created_at_tick=state["clock"], created_at_decision=state["decision_index"],
                author="literal_controller", preparation="literal", reason=rationale, shadow=shadow,
                projection_influenced_path=False, projection_influenced_feasibility=False,
                projection_influenced_energy=plan["energy_trace"] != shadow["energy_trace"])
    plan["artifact_hash"] = digest(plan)
    kernel.install_plan_artifact(state, plan, reset_cursor=True)
    return plan


def new_state(case=None, *, scenario="gap6_regular", agent_id="navigator",
              diagnostic_budget=0, revision_budget=100, plan_budget=100):
    case = validate_case(get_case(scenario) if case is None else case)
    kernel.nonempty_text(agent_id, "agent_id")
    for name, value, minimum in (("diagnostic", diagnostic_budget, 0),
                                  ("revision", revision_budget, 0), ("plan", plan_budget, 1)):
        kernel.integer(value, name + " budget", minimum, 100)
    model = {"id": "map-000", "width": case["width"], "height": case["height"],
             "grid": copy.deepcopy(case["grid"]), "landmarks": copy.deepcopy(case["landmarks"]),
             "observed": {}, "patterns": [], "projections": [], "integrated_observation_ids": [],
             "created_at_tick": 0, "created_at_decision": -1, "sequence": 0,
             "reason": "Geometry and terrain labels are supplied; food must be learned."}
    execution = {"id": "execution-000", "costs": copy.deepcopy(case["initial_costs"]),
                 "upper_costs": {k: v[1] for k, v in case["public_cost_bounds"].items()},
                 "bounds": copy.deepcopy(case["public_cost_bounds"]), "learned_terrains": [],
                 "evidence_ids": [], "created_at_tick": 0, "created_at_decision": -1, "sequence": 0,
                 "reason": "Fixed terrain costs have public bounds; the point prior can be revised from receipts."}
    state = {"schema": "navigation-resource-v0.15", "agent_id": agent_id,
             "case": case, "clock": 0, "horizon": case["horizon"], "max_cycles": case["max_cycles"],
             "start": copy.deepcopy(case["start"]), "position": copy.deepcopy(case["start"]),
             "goal": copy.deepcopy(case["goal"]), "status": "active", "success": False, "arrival_tick": None,
             "energy": case["initial_energy"], "initial_energy": case["initial_energy"],
             "capacity": case["capacity"], "decision_fee": case["decision_fee"], "batch_limit": case["batch_limit"],
             "sensor_radius": case["sensor_radius"],
             "map_models": [model], "active_map_model_id": model["id"],
             "execution_models": [execution], "active_execution_model_id": execution["id"],
             "plans": [], "active_plan_id": None, "route_cursor": 0,
             "diagnostic_budget": diagnostic_budget, "diagnostic_used": 0,
             "revision_budget": revision_budget, "revision_used": 0,
             "plan_budget": plan_budget, "plan_used": 0,
             "observations": [], "forecasts": [], "forecast_resolutions": [],
             "anticipations": [], "events": [], "memory": [], "invalid_decisions": [],
             "decision_index": 0, "sequence": 0}
    _observe(state, initial=True)
    _install_plan(state, {"target": state["position"]}, "Initial stationary plan.", author="setup")
    if state["position"] == state["goal"]:
        state.update(status="reached_goal", success=True, arrival_tick=0)
    else:
        _end_cycle_status(state, completed_cycles=0)
    return state


def _updates(state, updates, rationale):
    if not isinstance(updates, dict) or set(updates) - {"integrate", "learn_costs", "capture", "project", "withdraw"}:
        raise ValueError("unknown model update field")
    if not isinstance(updates.get("integrate", False), bool):
        raise ValueError("integrate must be boolean")
    for key in ("learn_costs", "capture", "project", "withdraw"):
        if not isinstance(updates.get(key, []), list):
            raise ValueError(key + " must be a list")
    model, execution = copy.deepcopy(current_map_model(state)), copy.deepcopy(current_execution_model(state))
    original_map, original_execution = copy.deepcopy(model), copy.deepcopy(execution)
    details = {"integrated": [], "learned_costs": [], "patterns": [], "projections": [], "withdrawn": []}
    if updates.get("integrate", False):
        for observation in state["observations"]:
            if observation["id"] in model["integrated_observation_ids"]:
                continue
            for cell in observation["cells"]:
                key = f"{cell['x']},{cell['y']}"
                record = model["observed"].setdefault(key, {"food": cell["food"], "evidence_ids": []})
                if record["food"] != cell["food"]:
                    raise ValueError("persistent food observations conflict")
                record["evidence_ids"].append(observation["id"])
            model["integrated_observation_ids"].append(observation["id"])
            details["integrated"].append(observation["id"])
    names = updates.get("learn_costs", [])
    if any(not isinstance(n, str) for n in names) or len(set(names)) != len(names):
        raise ValueError("learn_costs must uniquely name terrain classes")
    for name in names:
        if name not in execution["costs"]:
            raise ValueError("unknown terrain class")
        receipts = [o for o in state["observations"] if o["moved"] and o["terrain"] == name]
        if not receipts:
            raise ValueError("cost learning requires an actual movement receipt")
        values = {o["movement_cost"] for o in receipts}
        if len(values) != 1:
            raise ValueError("receipts contradict the fixed terrain law")
        value = next(iter(values))
        lo, hi = execution["bounds"][name]
        if not lo <= value <= hi:
            raise ValueError("receipt is outside the public cost bounds")
        execution["costs"][name] = execution["upper_costs"][name] = value
        if name not in execution["learned_terrains"]:
            execution["learned_terrains"].append(name)
        execution["evidence_ids"] = sorted(set(execution["evidence_ids"]) | {o["id"] for o in receipts})
        details["learned_costs"].append({"terrain": name, "cost": value, "evidence_ids": [o["id"] for o in receipts]})
    for specification in updates.get("capture", []):
        if not isinstance(specification, dict) or set(specification) != {"anchor", "offsets", "label"}:
            raise ValueError("capture requires anchor, offsets, label")
        anchor = _coord(specification["anchor"], model, "source anchor")
        kernel.nonempty_text(specification["label"], "pattern label")
        offsets = specification["offsets"]
        if not isinstance(offsets, list) or not 1 <= len(offsets) <= 49:
            raise ValueError("capture needs 1..49 explicit observed offsets")
        cells, seen = [], set()
        for offset in offsets:
            if not isinstance(offset, list) or len(offset) != 2:
                raise ValueError("offset must be [dx,dy]")
            dx = kernel.integer(offset[0], "dx", -model["width"], model["width"])
            dy = kernel.integer(offset[1], "dy", -model["height"], model["height"])
            if (dx, dy) in seen:
                raise ValueError("duplicate source offset")
            seen.add((dx, dy))
            cell = _coord([anchor[0] + dx, anchor[1] + dy], model, "source cell")
            observed = model["observed"].get(f"{cell[0]},{cell[1]}")
            if observed is None:
                raise ValueError("capture source must be integrated observation")
            cells.append({"dx": dx, "dy": dy, "food": observed["food"], "source_cell": cell,
                          "evidence_ids": copy.deepcopy(observed["evidence_ids"])})
        pattern = {"id": f"pattern-{len(model['patterns']):03d}", "anchor": anchor, "label": specification["label"],
                   "cells": cells, "source_evidence_ids": sorted({e for c in cells for e in c["evidence_ids"]}),
                   "created_at_tick": state["clock"], "created_at_decision": state["decision_index"],
                   "sequence": _sequence(state)}
        model["patterns"].append(pattern)
        details["patterns"].append(pattern["id"])
    withdrawn = updates.get("withdraw", [])
    kernel.validate_evidence(withdrawn, {p["id"] for p in model["projections"] if p["active"]})
    for projection in model["projections"]:
        if projection["id"] in withdrawn:
            projection.update(active=False, withdrawn_at_tick=state["clock"],
                              withdrawn_at_decision=state["decision_index"],
                              withdrawn_at_sequence=_sequence(state), withdrawal_reason=rationale)
    details["withdrawn"] = withdrawn
    raw = raw_evidence(state)
    cutoff = max(o["sequence"] for o in state["observations"])
    for specification in updates.get("project", []):
        if not isinstance(specification, dict) or set(specification) != {"pattern_id", "anchor", "probability"}:
            raise ValueError("project requires pattern_id, anchor, probability")
        pattern = next((p for p in model["patterns"] if p["id"] == specification["pattern_id"]), None)
        if pattern is None:
            raise ValueError("unknown pattern id")
        anchor = _coord(specification["anchor"], model, "projection anchor")
        confidence = _probability(specification["probability"])
        projection = {"id": f"projection-{len(model['projections']):03d}", "pattern_id": pattern["id"],
                      "anchor": anchor, "active": True, "probability": confidence, "claims": [],
                      "created_at_tick": state["clock"], "created_at_decision": state["decision_index"],
                      "sequence": _sequence(state)}
        for source in pattern["cells"]:
            cell = _coord([anchor[0] + source["dx"], anchor[1] + source["dy"]], model, "projected cell")
            claim = {"cell": cell, "food": source["food"], "probability": confidence,
                     "source_cell": copy.deepcopy(source["source_cell"]),
                     "evidence_ids": copy.deepcopy(source["evidence_ids"]),
                     "previously_disclosed": f"{cell[0]},{cell[1]}" in raw}
            if not claim["previously_disclosed"]:
                forecast = {"id": f"forecast-{len(state['forecasts']):03d}", "sequence": _sequence(state),
                            "created_at_decision": state["decision_index"], "created_at_tick": state["clock"],
                            "cell": copy.deepcopy(cell), "food": source["food"],
                            "probability": confidence if source["food"] else 1-confidence,
                            "claim_confidence": confidence, "projection_id": projection["id"],
                            "pattern_id": pattern["id"], "source_evidence_ids": copy.deepcopy(source["evidence_ids"]),
                            "source_cells": [copy.deepcopy(source["source_cell"])], "evidence_cutoff_sequence": cutoff}
                state["forecasts"].append(forecast)
                claim["forecast_id"] = forecast["id"]
            projection["claims"].append(claim)
        model["projections"].append(projection)
        details["projections"].append(projection["id"])
    if model != original_map or execution != original_execution:
        kernel.spend_budget(state, "revision")
    for role, candidate, original, prefix in (("environment", model, original_map, "map"),
                                               ("execution", execution, original_execution, "execution")):
        if candidate == original:
            continue
        slot = MODEL_SLOTS[role]
        candidate.update(id=f"{prefix}-{len(state[slot.records]):03d}", sequence=_sequence(state),
                         created_at_tick=state["clock"], created_at_decision=state["decision_index"], reason=rationale)
        kernel.register_model(state, slot, candidate)
        kernel.adopt_model(state, slot, candidate)
    return details


def _dispatch_forecast(state, commands, cursor):
    model, execution, plan = current_map_model(state), current_execution_model(state), current_plan(state)
    position, energy = copy.deepcopy(state["position"]), state["energy"]
    forecasts = []
    for index, command in enumerate(commands):
        before, origin = energy, copy.deepcopy(position)
        cost, gain, terrain, status, predicted_food = 0, 0, None, None, None
        if command in DIRECTIONS:
            dx, dy = DIRECTIONS[command]
            position = [position[0] + dx, position[1] + dy]
            if 0 <= position[0] < model["width"] and 0 <= position[1] < model["height"] and model["grid"][position[1]][position[0]] != "#":
                terrain = _terrain(model["grid"], position)
                cost = execution["costs"][terrain]
                energy -= cost
            else:
                position = origin
        else:
            food = resolve_food(model, position)
            status = food["status"]
            predicted_food = food["food"]
            if food["food"] is True:
                gain = state["capacity"] - energy
                energy = state["capacity"]
        forecasts.append({"index": index, "route_index": cursor + index, "plan_id": plan["id"],
                          "sequence": _sequence(state), "execution_model_id": execution["id"],
                          "map_model_id": model["id"], "cost_basis": "estimate", "command": command, "from": origin,
                          "to": copy.deepcopy(position), "terrain": terrain, "predicted_move_cost": cost,
                          "decision_fee": 0, "energy_before": before, "energy_after": energy,
                          "meal_gain": gain, "food_status": status, "predicted_food": predicted_food})
    return forecasts


def _tick(state, command, plan_id, route_index):
    origin, before = copy.deepcopy(state["position"]), state["energy"]
    cost, gain, terrain, moved, ate, failure = 0, 0, None, False, False, None
    if command == "EAT":
        if state["position"] in state["case"]["food"]:
            gain = state["capacity"] - state["energy"]
            state["energy"], ate = state["capacity"], True
        else:
            failure = "no_food"
    else:
        dx, dy = DIRECTIONS[command]
        target = [origin[0] + dx, origin[1] + dy]
        grid = state["case"]["grid"]
        if not (0 <= target[0] < state["case"]["width"] and 0 <= target[1] < state["case"]["height"]) or grid[target[1]][target[0]] == "#":
            failure = "blocked"
        else:
            terrain = _terrain(grid, target)
            required = state["case"]["movement_costs"][terrain]
            if required > state["energy"]:
                failure, state["status"] = "insufficient_energy", "stranded"
            else:
                cost, moved = required, True
                state["energy"] -= cost
                state["position"] = target
    state["clock"] += 1
    receipt = _observe(state, command=command, origin=origin, moved=moved, terrain=terrain,
                       energy_before=before, movement_cost=cost, meal_gain=gain, ate=ate,
                       failure=failure, plan_id=plan_id, route_index=route_index)
    if state["position"] == state["goal"]:
        state.update(status="reached_goal", success=True, arrival_tick=state["clock"])
    elif state["clock"] >= state["horizon"]:
        state["status"] = "horizon"
    return receipt


def _end_cycle_status(state, completed_cycles=None):
    if state["status"] != "active":
        return
    if completed_cycles is None:
        completed_cycles = state["decision_index"] + 1
    if completed_cycles >= state["max_cycles"]:
        state["status"] = "cycle_limit"
        return
    if state["energy"] < state["decision_fee"]:
        state["status"] = "stranded"
        return
    if state["position"] in state["case"]["food"]:
        return  # A fresh charged EAT can still restore the reserve.
    x, y = state["position"]
    costs = []
    for dx, dy in DIRECTIONS.values():
        target = [x+dx, y+dy]
        if 0 <= target[0] < state["case"]["width"] and 0 <= target[1] < state["case"]["height"] and state["case"]["grid"][target[1]][target[0]] != "#":
            costs.append(state["case"]["movement_costs"][_terrain(state["case"]["grid"], target)])
    if not costs or state["energy"] < state["decision_fee"] + min(costs):
        state["status"] = "stranded"


def _action_cycle(state, decision):
    if decision.get("plan") is not None and decision.get("commands") is not None:
        raise ValueError("plan and literal commands are mutually exclusive")
    default_count = len(decision["commands"]) if isinstance(decision.get("commands"), list) else 0
    count = kernel.integer(decision.get("execute", default_count), "execute", 0, state["batch_limit"])
    stop = decision.get("stop", False)
    if not isinstance(stop, bool) or (stop and count):
        raise ValueError("stop must be boolean and cannot execute commands")
    if state["energy"] < state["decision_fee"]:
        raise ValueError("insufficient reserve for a fresh control cycle")
    state["energy"] -= state["decision_fee"]
    details = _updates(state, decision.get("updates", {}), decision["rationale"])
    if decision.get("plan") is not None:
        _install_plan(state, decision["plan"], decision["rationale"])
    elif decision.get("commands") is not None:
        _install_literal(state, decision["commands"], decision["rationale"])
    plan = current_plan(state)
    cursor = state["route_cursor"]
    if count and (not plan["reachable"] or cursor >= len(plan["commands"])):
        raise ValueError("no prepared commands to execute; install a reachable waypoint or stop")
    validity = check_plan(plan, current_map_model(state), current_execution_model(state),
                          state["position"], cursor, state["energy"])
    commands = plan["commands"][cursor:cursor+count]
    dispatch = _dispatch_forecast(state, commands, cursor)
    receipts = []
    for command in commands:
        route_index = state["route_cursor"]
        state["route_cursor"] += 1
        receipt = _tick(state, command, plan["id"], route_index)
        receipts.append(receipt["id"])
        if receipt["failure"] or state["status"] != "active":
            break
    if stop:
        state["status"] = "stopped"
    _end_cycle_status(state)
    return {"action": "cycle", "updates": details, "plan_id": plan["id"],
            "route_validity_at_dispatch": validity, "requested_commands": count,
            "executed_commands": len(receipts), "observation_ids": receipts,
            "dispatch_forecast": dispatch, "decision_fee": state["decision_fee"],
            "status": state["status"], "energy": state["energy"]}


def _prepare(state, decision):
    anticipation = decision.get("anticipation")
    if not isinstance(anticipation, dict) or set(anticipation) != {"expected", "could_refute"}:
        raise ValueError("anticipation requires expected and could_refute")
    for key in anticipation:
        kernel.nonempty_text(anticipation[key], "anticipation." + key)
    state["anticipations"].append({"id": f"anticipation-{len(state['anticipations']):03d}",
                                  "sequence": _sequence(state), "created_at_decision": state["decision_index"],
                                  "created_at_tick": state["clock"], **copy.deepcopy(anticipation)})


def _snapshot(state):
    return {"tick": state["clock"], "position": copy.deepcopy(state["position"]),
            "energy": state["energy"], "status": state["status"],
            "map_model_id": state["active_map_model_id"], "execution_model_id": state["active_execution_model_id"],
            "plan_id": state["active_plan_id"], "route_cursor": state["route_cursor"]}


def _finalize(state, before, decision, result, request):
    state["events"].append({"decision_index": state["decision_index"], "sequence": _sequence(state),
                            "packet_id": request["packet_id"], "decision": copy.deepcopy(decision),
                            "before": _snapshot(before), "after": _snapshot(state),
                            "decision_fee": state["decision_fee"], "result": copy.deepcopy(result),
                            "dispatch_forecast": copy.deepcopy(result["dispatch_forecast"]),
                            "observation_ids": copy.deepcopy(result["observation_ids"])})


def apply_decision(state, decision):
    return kernel.run_decision(state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
                               handlers={"cycle": _action_cycle}, prepare=_prepare, finalize=_finalize)


def contract(sensor_radius=2):
    return {
        "mission": "Reach the public goal with finite energy. Goal completion is primary, then fewer physical commands and control cycles. Stopping alive is recorded separately. The world does not promise that an analogy or unseen resource will be correct.",
        "units": "Energy values are integer hundredths: capacity 1000 = ten energy units. Position and current reserve are exact. This is not a ten-move guarantee.",
        "world": "Supplied geometry and terrain labels remain fixed. Food denotes a permanent renewable depot. Food is hidden except for exact local sensor receipts. Geometry is known to isolate resource construction from map discovery.",
        "sensor": f"At setup and after each command, all traversable cells within Manhattan radius {sensor_radius} are sensed without occlusion. Intermediate receipts accumulate inside a batch; you receive them only when the batch returns.",
        "self_model": "Moving costs the fixed cost of the destination terrain. Public bounds are reliable. Initial point estimates are provisional. A movement receipt identifies that terrain's deterministic cost law; learn_costs explicitly adopts it. This assumption is narrower than noisy physiological learning.",
        "cycle": "One accepted cycle pays decision_fee once, then bundles evidence integration, optional patch and cost-model updates, optional planning, and execute=0..4 prepared commands. Rejected submissions leave physical state unchanged and are retained. A new cycle needs its fee.",
        "eat": "EAT is a prepared command: no movement cost, restores reserve to capacity at a food depot, takes one command/tick, and may run at zero reserve within an already paid cycle. EAT without food fails and ends the batch.",
        "ordering": "updates run integrate, learn_costs, capture, withdraw, project; then plan; then execute. Capturing/projecting newly created pattern IDs in the same cycle is allowed. Each operation's records have an order sequence.",
        "updates": {"integrate": True, "learn_costs": ["rough"],
                    "capture": [{"anchor": [1, 1], "offsets": [[0, 0]], "label": "Observed food patch"}],
                    "project": [{"pattern_id": "pattern-000", "anchor": [5, 1], "probability": 0.8}],
                    "withdraw": ["projection-000"]},
        "probability": "Projection probability expresses confidence in EACH categorical patch claim; forecast records convert it to P(food=true). Correlated claims are not independent evidence. You choose source offsets, target anchors and confidence; no recurrence rule is supplied.",
        "plan": "Optional {target:[x,y],mode:'observed'|'conditional',cost_basis:'upper'|'estimate',min_probability:0..1}. Known geometry is traversable. Only accepted observed food refills in observed mode; conditional mode also admits agreeing predictions above min_probability. Unknown/conflicting food never supplies energy. Upper uses guaranteed or learned upper costs; estimate uses the owned point law.",
        "preparation": "Plans minimize command count under their assumptions. Their energy trace starts AFTER this cycle's fee and assumes batches of four commands thereafter, including EAT. Shorter batches pay earlier extra fees. The packet rechecks continuation after the next fee. A changed model version alone does not cancel a route; validity is advisory, and execution follows its stored commands.",
        "intervention": "Food refutation alone does not interrupt a batch. Choose shorter execution counts when an intermediate disclosure could change your action. Goal, horizon, route exhaustion, failed movement, and failed EAT end a batch.",
        "literal_commands": "Optional commands:[N|E|S|W|EAT,...] of length1..4 prepares exactly that sequence, instead of a searched plan. It can combine eating and movement in one cycle. No automatic energy-feasibility protection is applied; the same native physics executes it. This option is available equally to reactive policies and you.",
        "decision": "Every decision includes current packet_id, action:'cycle', rationale, anticipation:{expected,could_refute}; optional updates, plan OR commands, execute (0..4), stop (boolean). execute defaults to zero for a searched plan, or the number of supplied literal commands. stop cannot execute. No hidden-world query exists.",
        "limits": "The decision charge tests computational affordability under an explicit control-cycle convention. Host latency is not simulated bodily time. Shadow plans show projection influence, not episode-level causal benefit.",
    }


def packet(state):
    model, execution, plan = current_map_model(state), current_execution_model(state), current_plan(state)
    raw = raw_evidence(state)
    audit = []
    for projection in model["projections"]:
        tested = [c for c in projection["claims"] if f"{c['cell'][0]},{c['cell'][1]}" in raw]
        contradictions = [copy.deepcopy(c["cell"]) for c in tested
                          if c["food"] != raw[f"{c['cell'][0]},{c['cell'][1]}"]["food"]]
        audit.append({"projection_id": projection["id"], "active": projection["active"],
                      "tested_claims": len(tested), "contradictions": contradictions})
    route = copy.deepcopy(plan)
    route.update(route_cursor=state["route_cursor"], remaining_commands=plan["commands"][state["route_cursor"]:])
    result = {"done": state["status"] != "active", "agent_id": state["agent_id"],
              "decision_index": state["decision_index"], "tick": state["clock"],
              "ticks_remaining": state["horizon"]-state["clock"], "cycles_remaining": state["max_cycles"]-state["decision_index"],
              "position": copy.deepcopy(state["position"]), "goal": copy.deepcopy(state["goal"]),
              "energy": state["energy"], "capacity": state["capacity"], "decision_fee": state["decision_fee"],
              "batch_limit": state["batch_limit"], "sensor_radius": state["sensor_radius"], "status": state["status"],
              "owned_map_model": copy.deepcopy(model), "owned_execution_model": copy.deepcopy(execution),
              "map_views": grid_views(model), "installed_route": route,
              "route_validity": check_plan(plan, model, execution, state["position"], state["route_cursor"],
                                            max(0, state["energy"]-state["decision_fee"])),
              "route_validity_assumes_next_cycle_fee": True,
              "pending_observations": [copy.deepcopy(o) for o in state["observations"]
                                       if o["id"] not in model["integrated_observation_ids"]],
              "projection_audit": audit,
              "model_history": {"environment": [{k: m[k] for k in ("id", "created_at_tick", "created_at_decision", "reason")} for m in state["map_models"]],
                                "execution": [{k: m[k] for k in ("id", "created_at_tick", "created_at_decision", "reason", "costs", "upper_costs")} for m in state["execution_models"]]},
              "budgets": {"revisions_remaining": state["revision_budget"]-state["revision_used"],
                          "plans_remaining": state["plan_budget"]-state["plan_used"]},
              "contract": contract(state["sensor_radius"]),
              "self_model": kernel.self_reference(state, {"environment": model["id"], "execution": execution["id"], "plan": plan["id"]},
                                                    scope="Exact reserve plus owned expenditure law, food map, and prepared behavior.")}
    if result["done"]:
        result["summary"] = summary(state)
    else:
        result["packet_id"] = digest(result)
    return result


def summary(state, *, evaluator=False):
    movements = [o for o in state["observations"] if o["command"] in DIRECTIONS]
    movement_cost = sum(o["movement_cost"] for o in state["observations"])
    decision_cost = sum(e["decision_fee"] for e in state["events"])
    meal_gain = sum(o["meal_gain"] for o in state["observations"])
    result = {"completed": state["status"] != "active", "success": state["success"], "outcome": state["status"],
              "elapsed_ticks": state["clock"], "arrival_tick": state["arrival_tick"], "time_limit": state["horizon"],
              "position": copy.deepcopy(state["position"]), "goal": copy.deepcopy(state["goal"]),
              "energy": state["energy"], "capacity": state["capacity"],
              "initial_energy": state["initial_energy"], "movement_cost": movement_cost,
              "decision_cost": decision_cost, "meal_gain": meal_gain,
              "ledger_residual": state["initial_energy"] + meal_gain - movement_cost - decision_cost - state["energy"],
              "accepted_decisions": len(state["events"]), "rejected_submissions": len(state["invalid_decisions"]),
              "successful_moves": sum(o["moved"] for o in movements), "failed_moves": sum(not o["moved"] for o in movements),
              "meals": sum(o["ate"] for o in state["observations"]),
              "model_revision_operations": state["revision_used"], "live_plan_installations": state["plan_used"]-1,
              "map_counts": grid_views(current_map_model(state))["counts"], "raw_disclosed_food_cells": len(raw_evidence(state)),
              "captured_patterns": len(current_map_model(state)["patterns"]),
              "projected_instances": len(current_map_model(state)["projections"]),
              "forecast_instances": len(state["forecasts"]), "resolved_forecasts": len(state["forecast_resolutions"]),
              "projection_influenced_plans": sum(p["projection_influenced_path"] or p["projection_influenced_feasibility"] for p in state["plans"]),
              "learned_costs": copy.deepcopy(current_execution_model(state)["costs"])}
    if evaluator:
        from studies.navigation_v015_evaluation import evaluate
        result.update(private_case=state["case"]["id"], evaluation=evaluate(state))
    return result


def public_episode(state):
    keys = ("schema", "agent_id", "start", "goal", "initial_energy", "capacity", "decision_fee", "batch_limit", "sensor_radius",
            "map_models", "active_map_model_id", "execution_models", "active_execution_model_id",
            "plans", "active_plan_id", "route_cursor", "observations", "forecasts", "forecast_resolutions",
            "anticipations", "events", "memory", "invalid_decisions")
    return {k: copy.deepcopy(state[k]) for k in keys} | {"summary": summary(state)}
