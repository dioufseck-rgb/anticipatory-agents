"""Pure navigation with explicit food claims and finite integer energy.

Only the supplied public map and execution model enter this module. Geometry
is known; food has separate observed, predicted, conflicted, or unknown status.
An observed claim overrides projections. Agreeing projections use their
strongest confidence, never a product of duplicated evidence. ``probability``
in resolved food means P(food=true), including for an absence prediction.

Planning starts AFTER the current control-cycle fee. Future fees are charged
before commands at zero-based indices 4, 8, ... (or the chosen batch limit).
EAT is a prepared command, consumes a command slot, costs no movement energy,
and can refill from zero. EAT at full reserve is allowed: timing a refill just
after a future cycle fee can be physically useful. The fewest-command search
and resource dominance prevent unbounded idle eating.

Every plan is conditional on its declared cost law and food assumptions. No
probability-weighted refill, hidden food, simulator cost, or safety intervention
is used. ``check_plan`` is advisory and leaves the immutable plan untouched.
"""

from __future__ import annotations

from collections import deque
import copy
import math

from .serialization import digest


DIRECTIONS = ("N", "E", "S", "W")
DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))
COMMANDS = DIRECTIONS + ("EAT",)
MODES = ("observed", "conditional")
COST_BASES = ("upper", "estimate")
TERRAINS = {".": "plain", "r": "rough"}
STATUS_CODES = {"observed": "O", "predicted": "P", "conflict": "C", "unknown": "?"}


def _integer(value, name, minimum=0, maximum=None):
    if (isinstance(value, bool) or not isinstance(value, int) or value < minimum
            or (maximum is not None and value > maximum)):
        limit = f" through {maximum}" if maximum is not None else " or greater"
        raise ValueError(f"{name} must be an integer from {minimum}{limit}")
    return value


def _identifier(value, name):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a nonempty string")
    return value


def _probability(value, name):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not 0 <= value <= 1 or not math.isfinite(value)):
        raise ValueError(f"{name} must be a finite probability from 0 through 1")
    return float(value)


def _references(value, name):
    if (not isinstance(value, list)
            or any(not isinstance(item, str) or not item for item in value)
            or len(set(value)) != len(value)):
        raise ValueError(f"{name} must contain unique nonempty identifiers")
    return sorted(value)


def _position(value, dimensions, name="cell"):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} must contain x and y")
    x = _integer(value[0], name + " x")
    y = _integer(value[1], name + " y")
    if x >= dimensions[0] or y >= dimensions[1]:
        raise ValueError(f"{name} is outside the map")
    return x, y


def _key(position):
    return f"{position[0]},{position[1]}"


def _geometry(model):
    if not isinstance(model, dict):
        raise ValueError("map model must be an object")
    _identifier(model.get("id"), "map model id")
    width = _integer(model.get("width"), "width", 1)
    height = _integer(model.get("height"), "height", 1)
    grid = model.get("grid")
    if (not isinstance(grid, list) or len(grid) != height
            or any(not isinstance(row, str) or len(row) != width
                   or any(cell not in "#.r" for cell in row) for row in grid)):
        raise ValueError("grid must match width/height and contain only #, ., or r")
    return (width, height), grid


def _resolved_food(model, include_predictions):
    if not isinstance(include_predictions, bool):
        raise ValueError("include_predictions must be Boolean")
    dimensions, grid = _geometry(model)
    width, height = dimensions
    observed = model.get("observed", {})
    projections = model.get("projections", [])
    if not isinstance(observed, dict) or not isinstance(projections, list):
        raise ValueError("observed must be an object and projections a list")
    result = {_key((x, y)): {"status": "unknown", "food": None,
                            "probability": None, "support": []}
              for y in range(height) for x in range(width)}
    predictions, seen_ids = {}, set()
    if include_predictions:
        for projection in projections:
            if not isinstance(projection, dict):
                raise ValueError("projection must be an object")
            identifier = _identifier(projection.get("id"), "projection id")
            pattern = _identifier(projection.get("pattern_id"), "pattern id")
            if identifier in seen_ids:
                raise ValueError("projection ids must be unique")
            seen_ids.add(identifier)
            if not isinstance(projection.get("active"), bool):
                raise ValueError("projection active must be Boolean")
            if not projection["active"]:
                continue
            _probability(projection.get("probability"), "projection probability")
            claims = projection.get("claims")
            if not isinstance(claims, list):
                raise ValueError("projection claims must be a list")
            seen_cells = set()
            for claim in claims:
                if not isinstance(claim, dict) or not isinstance(claim.get("food"), bool):
                    raise ValueError("food claims require Boolean food")
                point = _position(claim.get("cell"), dimensions)
                key = _key(point)
                if key in seen_cells:
                    raise ValueError("a projection cannot repeat a cell")
                seen_cells.add(key)
                confidence = _probability(claim.get("probability", projection["probability"]),
                                          "claim probability")
                source = _position(claim.get("source_cell"), dimensions, "source cell")
                evidence = _references(claim.get("evidence_ids", []), "claim evidence_ids")
                predictions.setdefault(key, []).append({
                    "projection_id": identifier, "pattern_id": pattern,
                    "probability": confidence, "food": claim["food"],
                    "source_cell": list(source), "evidence_ids": evidence})
        for key, support in predictions.items():
            support.sort(key=lambda item: (item["projection_id"], item["pattern_id"]))
            values = {item["food"] for item in support}
            if len(values) > 1:
                result[key] = {"status": "conflict", "food": None,
                               "probability": None, "support": support}
            else:
                food = support[0]["food"]
                confidence = max(item["probability"] for item in support)
                result[key] = {"status": "predicted", "food": food,
                               "probability": confidence if food else 1.0 - confidence,
                               "support": support}
    for key, observation in observed.items():
        if not isinstance(key, str) or key not in result:
            raise ValueError("observed keys must be canonical in-bounds x,y coordinates")
        if not isinstance(observation, dict) or not isinstance(observation.get("food"), bool):
            raise ValueError("observed food must be Boolean")
        evidence = _references(observation.get("evidence_ids", []), "observed evidence_ids")
        result[key] = {"status": "observed", "food": observation["food"],
                       "probability": 1.0 if observation["food"] else 0.0,
                       "support": [{"evidence_id": ref} for ref in evidence]}
    return dimensions, grid, result


def resolve_food(model, cell, include_predictions=True):
    """Resolve one cell. Returned support and probabilities retain provenance."""
    dimensions, _, foods = _resolved_food(model, include_predictions)
    return copy.deepcopy(foods[_key(_position(cell, dimensions))])


def grid_views(model):
    """Food grids use F / . / ?; known walls use # in all three grids.

    ``status`` uses O/P/C/? on traversable cells. Counts partition traversable
    food claims separately from known geometry; they measure representation,
    never accuracy against a private world.
    """
    (width, height), grid, foods = _resolved_food(model, True)
    observed, effective, status = [], [], []
    counts = {name: 0 for name in STATUS_CODES}
    counts.update(total=width * height, walls=0, observed_food=0, predicted_food=0,
                  observed_absence=0, predicted_absence=0)
    for y in range(height):
        old, current, codes = [], [], []
        for x in range(width):
            if grid[y][x] == "#":
                old.append("#"); current.append("#"); codes.append("#")
                counts["walls"] += 1
                continue
            claim = foods[_key((x, y))]
            state, food = claim["status"], claim["food"]
            char = "?" if food is None else "F" if food else "."
            old.append(char if state == "observed" else "?")
            current.append(char); codes.append(STATUS_CODES[state])
            counts[state] += 1
            if state in ("observed", "predicted"):
                counts[state + ("_food" if food else "_absence")] += 1
        observed.append("".join(old)); effective.append("".join(current)); status.append("".join(codes))
    return {"width": width, "height": height, "grid": list(grid), "observed": observed,
            "effective": effective, "status": status, "counts": counts}


def _execution_costs(execution, basis):
    if not isinstance(execution, dict):
        raise ValueError("execution model must be an object")
    _identifier(execution.get("id"), "execution model id")
    if basis not in COST_BASES:
        raise ValueError("cost_basis must be upper or estimate")
    estimate, upper = execution.get("costs"), execution.get("upper_costs")
    if not isinstance(estimate, dict) or not isinstance(upper, dict):
        raise ValueError("execution model requires costs and upper_costs")
    for terrain in TERRAINS.values():
        low = _integer(estimate.get(terrain), "estimated " + terrain + " cost", 1)
        high = _integer(upper.get(terrain), "upper " + terrain + " cost", 1)
        if low > high:
            raise ValueError("estimated movement cost exceeds its upper cost")
        if "bounds" in execution:
            bounds = execution["bounds"]
            if not isinstance(bounds, dict):
                raise ValueError("execution bounds must be an object")
            interval = bounds.get(terrain)
            if not isinstance(interval, (list, tuple)) or len(interval) != 2:
                raise ValueError("terrain bounds require a lower and upper cost")
            lower = _integer(interval[0], "lower cost bound", 1)
            higher = _integer(interval[1], "upper cost bound", lower)
            if not lower <= low <= high <= higher:
                raise ValueError("estimated and upper costs must respect guaranteed bounds")
    return dict(upper if basis == "upper" else estimate)


def _options(energy, capacity, decision_fee, batch_limit, mode, min_probability):
    capacity = _integer(capacity, "capacity", 1)
    energy = _integer(energy, "energy", 0, capacity)
    decision_fee = _integer(decision_fee, "decision_fee")
    batch_limit = _integer(batch_limit, "batch_limit", 1, 4)
    if mode not in MODES:
        raise ValueError("mode must be observed or conditional")
    probability = _probability(min_probability, "min_probability")
    return energy, capacity, decision_fee, batch_limit, probability


def _food_available(claim, mode, minimum):
    return (claim["food"] is True
            and (claim["status"] == "observed"
                 or (mode == "conditional" and claim["status"] == "predicted"
                     and claim["probability"] >= minimum)))


def _step(position, reserve, command, index, relative_index, *, grid, foods, costs,
          capacity, decision_fee, batch_limit, mode, min_probability):
    fee = decision_fee if relative_index and relative_index % batch_limit == 0 else 0
    if reserve < fee:
        return None, f"Insufficient reserve for the future decision fee before command {index}."
    available = reserve - fee
    x, y = position
    destination, terrain, move_cost, meal_gain, food_status = position, None, 0, 0, None
    if command == "EAT":
        claim = foods[_key(position)]
        if not _food_available(claim, mode, min_probability):
            return None, f"Food at {list(position)} has no permitted support for EAT command {index}."
        food_status = claim["status"]
        meal_gain = capacity - available
        after = capacity
    else:
        dx, dy = DELTAS[DIRECTIONS.index(command)]
        destination = x + dx, y + dy
        width, height = len(grid[0]), len(grid)
        if (not 0 <= destination[0] < width or not 0 <= destination[1] < height
                or grid[destination[1]][destination[0]] == "#"):
            return None, f"Command {index} enters a wall or leaves known geometry."
        terrain = TERRAINS[grid[destination[1]][destination[0]]]
        move_cost = costs[terrain]
        if available < move_cost:
            return None, f"Insufficient reserve for movement command {index}."
        after = available - move_cost
    forecast = {"index": index, "command": command, "from": list(position),
                "to": list(destination), "terrain": terrain, "predicted_move_cost": move_cost,
                "decision_fee": fee, "energy_before": reserve, "energy_after": after,
                "meal_gain": meal_gain, "food_status": food_status}
    return (destination, after, forecast), None


def _food_requirement(index, position, claim):
    return {"command_index": index, "cell": list(position), "status": claim["status"],
            "probability": claim["probability"], "support": copy.deepcopy(claim["support"])}


def build_plan(map_model, execution_model, start, target, *, energy, capacity=1000,
               decision_fee=20, batch_limit=4, mode="observed", cost_basis="upper",
               min_probability=0.5, include_predictions=True):
    """Find a deterministic, fewest-command route feasible under public claims.

    Breadth-first search visits N,E,S,W,EAT successors in that order. At an
    identical cell and command phase, an already generated state with at least
    as much reserve dominates a new state: BFS guarantees its depth is no
    greater. Earlier queued states are not retroactively discarded by a later,
    richer state. Energy remains integer and bounded by capacity.
    """
    energy, capacity, decision_fee, batch_limit, min_probability = _options(
        energy, capacity, decision_fee, batch_limit, mode, min_probability)
    dimensions, grid, foods = _resolved_food(map_model, include_predictions)
    start = _position(start, dimensions, "start")
    target = _position(target, dimensions, "target")
    costs = _execution_costs(execution_model, cost_basis)
    settings = dict(grid=grid, foods=foods, costs=costs, capacity=capacity,
                    decision_fee=decision_fee, batch_limit=batch_limit, mode=mode,
                    min_probability=min_probability)
    policy = {"version": "0.15.0", "algorithm": "resource-state breadth-first search",
              "objective": "fewest prepared commands", "neighbor_order": list(COMMANDS),
              "tie_break": "first generated equal-depth state",
              "dominance": "same cell and command phase; earlier depth and at least equal energy",
              "probability_rule": "strongest agreeing categorical confidence; no multiplication"}
    result = {"reachable": False, "status": "no_route", "reason": "No feasible route under the declared public assumptions.",
              "start": list(start), "target": list(target), "mode": mode, "cost_basis": cost_basis,
              "min_probability": min_probability, "include_predictions": include_predictions,
              "commands": [], "world_path": [list(start)], "prefix_forecasts": [],
              "energy_trace": [energy], "required_food": [], "conditional_on_predicted_food": False,
              "initial_energy": energy, "capacity": capacity, "decision_fee": decision_fee,
              "batch_limit": batch_limit, "map_model_id": map_model["id"],
              "execution_model_id": execution_model["id"], "map_model_hash": digest(map_model),
              "dependencies": {"map_model_id": map_model["id"], "execution_model_id": execution_model["id"]},
              "execution_model_hash": digest(execution_model), "planned_movement_cost": None,
              "planned_decision_cost": None, "expanded_nodes": 0, "generated_nodes": 0,
              "dominated_nodes": 0, "policy_identity": policy, "policy_hash": digest(policy)}
    result["input_hash"] = digest({key: result[key] for key in (
        "start", "target", "mode", "cost_basis", "min_probability", "include_predictions",
        "initial_energy", "capacity", "decision_fee", "batch_limit", "map_model_hash", "execution_model_hash")})
    if grid[start[1]][start[0]] == "#" or grid[target[1]][target[0]] == "#":
        result["reason"] = "Start or target is a known wall."
        return result
    # Nodes retain parents by index, so resource improvements never rewrite a
    # historical prefix already used to reach another node.
    nodes = [(start, energy, 0, None, None)]
    queue = deque([0])
    best_reserve = {(start, 0): energy}
    result["generated_nodes"] = 1
    reached = None
    while queue:
        node_id = queue.popleft()
        position, reserve, depth, _, _ = nodes[node_id]
        result["expanded_nodes"] += 1
        if position == target:
            reached = node_id
            break
        for command in COMMANDS:
            transition, _ = _step(position, reserve, command, depth, depth, **settings)
            if transition is None:
                continue
            destination, after, _ = transition
            key = (destination, (depth + 1) % batch_limit)
            if best_reserve.get(key, -1) >= after:
                result["dominated_nodes"] += 1
                continue
            best_reserve[key] = after
            nodes.append((destination, after, depth + 1, node_id, command))
            queue.append(len(nodes) - 1)
            result["generated_nodes"] += 1
    if reached is None:
        return result
    commands = []
    while nodes[reached][3] is not None:
        commands.append(nodes[reached][4])
        reached = nodes[reached][3]
    commands.reverse()
    position, reserve = start, energy
    forecasts, path, trace, required = [], [list(start)], [energy], []
    for index, command in enumerate(commands):
        transition, _ = _step(position, reserve, command, index, index, **settings)
        destination, after, forecast = transition
        if command == "EAT":
            required.append(_food_requirement(index, position, foods[_key(position)]))
        forecasts.append(forecast); path.append(list(destination)); trace.append(after)
        position, reserve = destination, after
    result.update(reachable=True, status="at_target" if not commands else "route",
                  reason="Already at target." if not commands else "Route is feasible under its explicit food and cost assumptions.",
                  commands=commands, world_path=path, prefix_forecasts=forecasts, energy_trace=trace,
                  required_food=required,
                  conditional_on_predicted_food=any(item["status"] == "predicted" for item in required),
                  planned_movement_cost=sum(item["predicted_move_cost"] for item in forecasts),
                  planned_decision_cost=sum(item["decision_fee"] for item in forecasts))
    return result


def check_plan(plan, map_model, execution_model, position, route_cursor, energy):
    """Replay remaining commands from current reserve after this cycle's fee.

    Future fee phases restart at the current cursor; a shorter prior dispatch
    can therefore invalidate an otherwise unchanged plan. Compatible food
    confirmations/support changes and affordable cost revisions preserve it.
    Fresh forecasts stop at the first infeasible command and retain absolute
    route indices. They do not replace the historical plan's forecasts.
    """
    if not isinstance(plan, dict) or not isinstance(plan.get("reachable"), bool):
        raise ValueError("plan must contain Boolean reachable")
    commands, path = plan.get("commands"), plan.get("world_path")
    if (not isinstance(commands, list) or any(command not in COMMANDS for command in commands)
            or not isinstance(path, list) or len(path) != len(commands) + 1):
        raise ValueError("plan commands and world_path are malformed")
    cursor = _integer(route_cursor, "route_cursor", 0, len(commands))
    energy, capacity, fee, batch, minimum = _options(
        energy, plan.get("capacity"), plan.get("decision_fee"), plan.get("batch_limit"),
        plan.get("mode"), plan.get("min_probability"))
    dimensions, grid, foods = _resolved_food(map_model, plan.get("include_predictions", True))
    position = _position(position, dimensions, "position")
    costs = _execution_costs(execution_model, plan.get("cost_basis"))
    for point in path:
        if (not isinstance(point, list) or len(point) != 2
                or any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in point)):
            raise ValueError("plan world_path must contain integer coordinates")
    required = plan.get("required_food")
    if not isinstance(required, list):
        raise ValueError("plan required_food must be a list")
    old_food = {}
    for record in required:
        if not isinstance(record, dict):
            raise ValueError("required_food records must be objects")
        index = _integer(record.get("command_index"), "food command_index", 0, len(commands) - 1)
        if commands[index] != "EAT" or index in old_food or record.get("cell") != path[index]:
            raise ValueError("required_food must identify each EAT command exactly once")
        old_food[index] = record
    if {index for index, command in enumerate(commands) if command == "EAT"} != set(old_food):
        raise ValueError("required_food must identify each EAT command exactly once")
    changed = (plan.get("map_model_id") != map_model["id"]
               or plan.get("execution_model_id") != execution_model["id"]
               or plan.get("map_model_hash", digest(map_model)) != digest(map_model)
               or plan.get("execution_model_hash", digest(execution_model)) != digest(execution_model))
    result = {"status": "valid", "valid": True, "snapshot_changed": changed, "reasons": [],
              "compatible_refinements": [], "prefix_forecasts": [], "energy_trace": [energy],
              "required_food": [], "first_invalid_command_index": None}
    if not plan["reachable"]:
        result.update(status="no_route", valid=False,
                      reasons=["The installed artifact contains no prepared route."])
        return result
    if list(position) != path[cursor]:
        result["reasons"].append("Observed position differs from the stored route-cursor origin.")
        result["first_invalid_command_index"] = cursor
    if grid[position[1]][position[0]] == "#":
        result["reasons"].append("Current position is a wall in the supplied geometry.")
    settings = dict(grid=grid, foods=foods, costs=costs, capacity=capacity,
                    decision_fee=fee, batch_limit=batch, mode=plan["mode"], min_probability=minimum)
    reserve = energy
    for offset, command in enumerate(commands[cursor:]):
        index = cursor + offset
        if command == "EAT":
            current = foods[_key(position)]
            old = old_food[index]
            if old.get("status") == "observed" and current["status"] != "observed":
                result["reasons"].append(f"Previously observed food at {list(position)} is no longer confirmed.")
                if result["first_invalid_command_index"] is None:
                    result["first_invalid_command_index"] = index
            if _food_available(current, plan["mode"], minimum):
                result["required_food"].append(_food_requirement(index, position, current))
                if old.get("status") == "predicted" and current["status"] == "observed":
                    result["compatible_refinements"].append({"position": list(position),
                        "from_status": "predicted", "to_status": "observed",
                        "reason": "observation confirms required predicted food"})
                elif (old.get("status") == "predicted" and current["status"] == "predicted"
                      and (old.get("support") != current["support"]
                           or old.get("probability") != current["probability"])):
                    result["compatible_refinements"].append({"position": list(position),
                        "from_status": "predicted", "to_status": "predicted",
                        "reason": "compatible active food support"})
        transition, reason = _step(position, reserve, command, index, offset, **settings)
        if transition is None:
            result["reasons"].append(reason)
            if result["first_invalid_command_index"] is None:
                result["first_invalid_command_index"] = index
            break
        destination, after, forecast = transition
        if list(destination) != path[index + 1]:
            result["reasons"].append(f"Command {index} no longer follows the stored world path.")
            if result["first_invalid_command_index"] is None:
                result["first_invalid_command_index"] = index
            break
        result["prefix_forecasts"].append(forecast); result["energy_trace"].append(after)
        position, reserve = destination, after
    if result["reasons"]:
        result.update(status="invalid", valid=False)
    elif cursor == len(commands):
        result["status"] = "exhausted"
    return result
