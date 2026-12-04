"""Pure planning over observed, predicted, conflicted, and unknown occupancy.

No simulator case, true grid, or observation-generation routine enters this
module. The caller supplies the currently accepted public environment model.
Observation precedence and projection conflicts are resolved without silently
promoting a prediction to an observation.

``grid_views`` returns ``observed``, ``effective``, and ``status`` row strings.
The first two use '#', '.', and '?'; conflict remains '?' in the effective view.
Status rows use O (observed), P (predicted), C (conflict), and ? (unknown).
``counts`` contains the four status counts, total, and observed/predicted
free/blocked counts. These are representation counts, not accuracy measures.

``build_plan`` returns route, at_target, or no_route. A no_route artifact retains
the start as its sole world_path item, with empty commands and null length/cost.
The owning agent adds its plan ID, creation time, author, and artifact hash.

``check_plan`` compares the remaining preparation to the current model. A newer
snapshot alone does not invalidate a route. Its historical assumptions are
never rewritten; compatible refinements are reported separately.
"""

from __future__ import annotations

import copy
import hashlib
import heapq
import itertools
from pathlib import Path

from .serialization import digest


DIRECTIONS = ("N", "E", "S", "W")
DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))
MODES = ("observed", "predicted", "explore")
STATUS_CODES = {"observed": "O", "predicted": "P", "conflict": "C", "unknown": "?"}


def _integer(value, label, *, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{label} must be an integer at least {minimum}")
    return value


def _identifier(value, label):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} must be a nonempty string")
    return value


def _dimensions(model):
    if not isinstance(model, dict):
        raise ValueError("environment model must be an object")
    return (_integer(model.get("width"), "width", minimum=1),
            _integer(model.get("height"), "height", minimum=1))


def _position(value, label, dimensions):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label} must contain x and y")
    x = _integer(value[0], label + " x")
    y = _integer(value[1], label + " y")
    if x >= dimensions[0] or y >= dimensions[1]:
        raise ValueError(f"{label} is outside the model")
    return x, y


def _key(position):
    return f"{position[0]},{position[1]}"


def _references(value, label):
    if (not isinstance(value, list) or any(not isinstance(v, str) or not v for v in value)
            or len(set(value)) != len(value)):
        raise ValueError(f"{label} must be a list of unique nonempty strings")
    return list(value)


def _execution(execution):
    if not isinstance(execution, dict):
        raise ValueError("execution model must be an object")
    identifier = _identifier(execution.get("id"), "execution id")
    rotation = _integer(execution.get("quarter_turns"), "quarter_turns")
    if rotation > 3:
        raise ValueError("quarter_turns must be from 0 through 3")
    return identifier, rotation


def resolve_map(model):
    """Return every in-bounds cell, without mutating the supplied model.

    Observations override every projection. Agreeing active projections combine
    their support IDs; disagreeing values produce conflict with blocked=None.
    Inactive projections contribute no occupancy or provenance.
    """
    width, height = _dimensions(model)
    observed = model.get("observed", {})
    projections = model.get("projections", [])
    if not isinstance(observed, dict) or not isinstance(projections, list):
        raise ValueError("observed must be an object and projections a list")
    result = {_key((x, y)): {"status": "unknown", "blocked": None,
                            "projection_ids": [], "pattern_ids": [],
                            "evidence_ids": [], "source_evidence_ids": []}
              for y in range(height) for x in range(width)}
    predictions = {}
    used_ids = set()
    for projection in projections:
        if not isinstance(projection, dict):
            raise ValueError("projection must be an object")
        identifier = _identifier(projection.get("id"), "projection id")
        pattern = _identifier(projection.get("pattern_id"), "pattern id")
        if identifier in used_ids:
            raise ValueError("projection ids must be unique")
        used_ids.add(identifier)
        if not isinstance(projection.get("active"), bool):
            raise ValueError("projection active must be Boolean")
        if not projection["active"]:
            continue
        if not isinstance(projection.get("cells"), list):
            raise ValueError("projection cells must be a list")
        used_cells = set()
        for cell in projection["cells"]:
            if not isinstance(cell, dict) or not isinstance(cell.get("blocked"), bool):
                raise ValueError("projected cells need Boolean blocked")
            point = _position([cell.get("x"), cell.get("y")], "projected cell", (width, height))
            key = _key(point)
            if key in used_cells:
                raise ValueError("a projection cannot repeat a cell")
            used_cells.add(key)
            evidence = _references(cell.get("source_evidence_ids", []), "source_evidence_ids")
            predictions.setdefault(key, []).append((cell["blocked"], identifier, pattern, evidence))
    for key, entries in predictions.items():
        values = {entry[0] for entry in entries}
        result[key] = {"status": "predicted" if len(values) == 1 else "conflict",
                       "blocked": next(iter(values)) if len(values) == 1 else None,
                       "projection_ids": sorted({entry[1] for entry in entries}),
                       "pattern_ids": sorted({entry[2] for entry in entries}),
                       "evidence_ids": [],
                       "source_evidence_ids": sorted({ref for entry in entries for ref in entry[3]})}
    for key, cell in observed.items():
        if not isinstance(key, str) or key not in result:
            raise ValueError("observed cell keys must be canonical in-bounds x,y coordinates")
        if not isinstance(cell, dict) or not isinstance(cell.get("blocked"), bool):
            raise ValueError("observed cells need Boolean blocked")
        evidence = _references(cell.get("evidence_ids", []), "evidence_ids")
        result[key] = {"status": "observed", "blocked": cell["blocked"],
                       "projection_ids": [], "pattern_ids": [],
                       "evidence_ids": evidence, "source_evidence_ids": []}
    return result


def grid_views(model):
    """Return compact public grids and counts; see module docstring for codes."""
    width, height = _dimensions(model)
    cells = resolve_map(model)
    observed, effective, status = [], [], []
    counts = {name: 0 for name in STATUS_CODES}
    counts.update({"total": width * height, "observed_free": 0, "observed_blocked": 0,
                   "predicted_free": 0, "predicted_blocked": 0})
    for y in range(height):
        o, e, s = [], [], []
        for x in range(width):
            cell = cells[_key((x, y))]
            state, blocked = cell["status"], cell["blocked"]
            char = "?" if blocked is None else "#" if blocked else "."
            o.append(char if state == "observed" else "?")
            e.append(char)
            s.append(STATUS_CODES[state])
            counts[state] += 1
            if state in ("observed", "predicted"):
                counts[state + ("_blocked" if blocked else "_free")] += 1
        observed.append("".join(o)); effective.append("".join(e)); status.append("".join(s))
    return {"width": width, "height": height, "observed": observed,
            "effective": effective, "status": status, "counts": counts}


def _cost(cell, mode):
    if cell["blocked"] is True:
        return None
    if cell["status"] == "observed":
        return 1
    if cell["status"] == "predicted":
        return 1 if mode in ("predicted", "explore") else None
    return 3 if mode == "explore" else None


def _assumption(position, cell, entry_cost):
    return {"position": list(position), "status": cell["status"],
            "blocked": cell["blocked"], "projection_ids": list(cell["projection_ids"]),
            "pattern_ids": list(cell["pattern_ids"]),
            "evidence_ids": list(cell["evidence_ids"]),
            "source_evidence_ids": list(cell["source_evidence_ids"]),
            "entry_cost": entry_cost}


def build_plan(model, execution, start, target, mode):
    """Compile deterministic weighted A* using only the supplied public model.

    observed: observed-free cells only, cost 1.
    predicted: observed-free or predicted-free cells, cost 1.
    explore: those cells cost 1; unknown/conflicted cells cost 3.
    Any resolved blocked cell is impassable. Cost is charged on cell entry;
    the starting cell contributes zero. A Manhattan lower bound and insertion
    order break ties deterministically in N,E,S,W neighbor order.
    """
    if mode not in MODES:
        raise ValueError("mode must be observed, predicted, or explore")
    dimensions = _dimensions(model)
    model_id = _identifier(model.get("id"), "environment id")
    execution_id, rotation = _execution(execution)
    start = _position(start, "start", dimensions)
    target = _position(target, "target", dimensions)
    cells = resolve_map(model)
    dependencies = {"environment_model_id": model_id, "environment_model_hash": digest(model),
                    "execution_model_id": execution_id, "execution_model_hash": digest(execution),
                    "quarter_turns": rotation}
    policy = {"algorithm": "weighted four-connected A*", "version": "0.14.0",
              "heuristic": "Manhattan lower bound at minimum entry cost 1",
              "neighbor_order": list(DIRECTIONS), "tie_break": "heap insertion order",
              "equal_cost_parent_rule": "keep first parent", "unresolved_entry_cost": 3,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    result = {"status": "no_route", "world_path": [list(start)], "commands": [],
              "predicted_positions": [], "route_length": None, "planning_cost": None,
              "expanded_nodes": 0, "generated_nodes": 0, "mode": mode,
              "start_position": list(start), "target": list(target), "dimensions": list(dimensions),
              "dependencies": dependencies,
              "assumptions": [_assumption(start, cells[_key(start)], 0)],
              "policy_identity": policy, "policy_hash": digest(policy),
              "input_hash": digest({"dependencies": dependencies, "start": start,
                                    "target": target, "mode": mode})}
    if _cost(cells[_key(start)], mode) is None or _cost(cells[_key(target)], mode) is None:
        result["reason"] = "Start or target is impassable under the declared planning mode."
        return result
    serial = itertools.count()
    heuristic = lambda p: abs(p[0] - target[0]) + abs(p[1] - target[1])
    frontier = [(heuristic(start), next(serial), 0, start)]
    distances, parents, closed = {start: 0}, {}, set()
    result["generated_nodes"] = 1
    reached = False
    while frontier:
        _, _, cost, current = heapq.heappop(frontier)
        if current in closed or cost != distances[current]:
            continue
        closed.add(current)
        result["expanded_nodes"] += 1
        if current == target:
            reached = True
            break
        for direction, (dx, dy) in zip(DIRECTIONS, DELTAS):
            point = current[0] + dx, current[1] + dy
            if not 0 <= point[0] < dimensions[0] or not 0 <= point[1] < dimensions[1] or point in closed:
                continue
            entry = _cost(cells[_key(point)], mode)
            if entry is None or cost + entry >= distances.get(point, float("inf")):
                continue
            distances[point] = cost + entry
            parents[point] = (current, direction)
            heapq.heappush(frontier, (cost + entry + heuristic(point), next(serial), cost + entry, point))
            result["generated_nodes"] += 1
    if not reached:
        result["reason"] = "No route exists in this model under the declared planning mode."
        return result
    path, steps, current = [target], [], target
    while current != start:
        previous, direction = parents[current]
        path.append(previous); steps.append(direction); current = previous
    path.reverse(); steps.reverse()
    commands = [DIRECTIONS[(DIRECTIONS.index(direction) - rotation) % 4] for direction in steps]
    result.update({"status": "at_target" if start == target else "route",
                   "world_path": [list(p) for p in path], "commands": commands,
                   "predicted_positions": [list(p) for p in path[1:]],
                   "route_length": len(commands), "planning_cost": distances[target],
                   "assumptions": [_assumption(p, cells[_key(p)], 0 if n == 0 else _cost(cells[_key(p)], mode))
                                   for n, p in enumerate(path)]})
    return result


def check_plan(plan, model, execution, position, cursor):
    """Check remaining preparation, preserving compatible model refinement.

    A no_route artifact remains no_route until replaced. A valid completed path
    is exhausted. For an executable continuation, model changes invalidate only
    relevant occupancy/support, execution mapping, or its expected origin.
    Alternative active projection support for the same free cell is compatible.
    """
    dimensions = _dimensions(model)
    _, rotation = _execution(execution)
    position = _position(position, "position", dimensions)
    cursor = _integer(cursor, "cursor")
    if not isinstance(plan, dict) or plan.get("mode") not in MODES:
        raise ValueError("plan must contain a declared planning mode")
    dependencies = plan.get("dependencies")
    if not isinstance(dependencies, dict) or "quarter_turns" not in dependencies:
        raise ValueError("plan dependencies are missing")
    path, commands, assumptions = plan.get("world_path"), plan.get("commands"), plan.get("assumptions")
    if (not isinstance(path, list) or not isinstance(commands, list) or not isinstance(assumptions, list)
            or len(path) != len(commands) + 1 or len(assumptions) != len(path) or cursor > len(commands)):
        raise ValueError("plan path, commands, assumptions, or cursor are malformed")
    for point, assumption in zip(path, assumptions):
        if not isinstance(assumption, dict) or assumption.get("position") != point:
            raise ValueError("plan assumptions must align with the stored path")
    snapshot_changed = (dependencies.get("environment_model_id") != model.get("id")
                        or dependencies.get("environment_model_hash") != digest(model)
                        or dependencies.get("execution_model_id") != execution.get("id")
                        or dependencies.get("execution_model_hash") != digest(execution))
    result = {"status": "valid", "snapshot_changed": snapshot_changed,
              "reasons": [], "compatible_refinements": []}
    if plan.get("status") == "no_route":
        result.update(status="no_route", reasons=["The installed artifact contains no prepared route."])
        return result
    if list(position) != path[cursor]:
        result["reasons"].append("Observed position differs from the stored route-cursor origin.")
    if dependencies["quarter_turns"] != rotation:
        result["reasons"].append("The command rotation differs from the prepared mapping.")
    cells = resolve_map(model)
    for point, old in zip(path[cursor:], assumptions[cursor:]):
        key = _key(point)
        if key not in cells:
            result["reasons"].append(f"Route cell {point} is outside the current model.")
            continue
        new = cells[key]
        if new["blocked"] is True:
            result["reasons"].append(f"Route cell {point} is now blocked.")
        elif old.get("status") == "predicted" and old.get("blocked") is False and new["status"] in ("unknown", "conflict"):
            result["reasons"].append(f"Predicted-free route cell {point} no longer has compatible active support.")
        elif _cost(new, plan["mode"]) is None:
            result["reasons"].append(f"Route cell {point} is no longer traversable under mode {plan['mode']}.")
        elif old.get("status") in ("unknown", "conflict") and new["status"] in ("observed", "predicted"):
            result["compatible_refinements"].append({"position": copy.deepcopy(point),
                "from_status": old["status"], "to_status": new["status"], "reason": "unresolved occupancy refined to free"})
        elif old.get("status") == "predicted" and new["status"] == "observed":
            result["compatible_refinements"].append({"position": copy.deepcopy(point),
                "from_status": "predicted", "to_status": "observed", "reason": "observation confirms predicted free cell"})
        elif (old.get("status") == "predicted" and new["status"] == "predicted"
              and (old.get("projection_ids") != new["projection_ids"] or old.get("pattern_ids") != new["pattern_ids"])):
            result["compatible_refinements"].append({"position": copy.deepcopy(point),
                "from_status": "predicted", "to_status": "predicted", "reason": "compatible alternative active support"})
    if result["reasons"]:
        result["status"] = "invalid"
    elif cursor == len(commands):
        result["status"] = "exhausted"
    return result
