"""Deterministic A* over the agent's owned map and execution model.

No physical-world case, hidden grid, scan or movement receipt enters this
module. The map describes world-coordinate adjacency; the execution model
maps each desired world step back to the cardinal command that would produce
it. Planning neither changes a model nor replaces an installed route itself.
"""

from __future__ import annotations

import hashlib
import heapq
import itertools
import json
from pathlib import Path


DIRECTIONS = ("N", "E", "S", "W")
DELTAS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def _grid(value):
    if not isinstance(value, (list, tuple)) or not value:
        raise ValueError("grid must be a nonempty sequence of row strings")
    if any(not isinstance(row, str) or not row for row in value):
        raise ValueError("grid rows must be nonempty strings")
    width = len(value[0])
    if any(len(row) != width or set(row) - {"#", "."} for row in value):
        raise ValueError("grid must be rectangular and contain only '#' and '.'")
    return list(value)


def _position(value, name, width, height):
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or any(isinstance(item, bool) or not isinstance(item, int) for item in value)):
        raise ValueError(f"{name} must contain exactly two integer coordinates")
    x, y = value
    if not 0 <= x < width or not 0 <= y < height:
        raise ValueError(f"{name} lies outside the owned map")
    return (x, y)


def _policy_identity():
    return {
        "algorithm": "A* on a four-connected unit-cost grid",
        "version": "0.7.0",
        "heuristic": "Manhattan distance in world coordinates",
        "neighbor_order": list(DIRECTIONS),
        "tie_break": "Lowest f score, then heap insertion order",
        "equal_cost_parent_rule": "Keep the first discovered parent",
        "coordinate_system": "x increases east; y increases south",
        "execution_model": "World direction is command direction rotated clockwise by quarter_turns",
        "expanded_nodes_definition": "Distinct nonstale heap pops, including the goal if reached",
        "generated_nodes_definition": "Heap pushes, including the start and improved-cost rediscoveries",
        "information_scope": "Owned map, current position, goal and owned rotation model only",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


def plan_route(grid, position, goal, *, quarter_turns=0):
    """Return a detached, deterministic model-conditioned route artifact.

    ``quarter_turns`` is an integer from 0 through 3. A rotation of 1 means
    that command N produces world step E, command E produces world step S,
    and so on. A* chooses world steps first, then applies the inverse mapping
    to produce commands. The world path is therefore independent of rotation.

    A blocked start/goal belief returns ``inconsistent_map`` without searching;
    a disconnected goal returns ``no_route``. Both retain ``[position]`` as
    their world path, with no commands, no predicted positions and a null
    route length. These are recoverable model states, not physical diagnoses.
    A free start equal to the goal returns ``at_goal`` and a zero-length path.
    Malformed maps, coordinates and rotations reject with ``ValueError``.
    """
    rows = _grid(grid)
    start = _position(position, "position", len(rows[0]), len(rows))
    target = _position(goal, "goal", len(rows[0]), len(rows))
    if isinstance(quarter_turns, bool) or not isinstance(quarter_turns, int) or not 0 <= quarter_turns <= 3:
        raise ValueError("quarter_turns must be an integer from 0 through 3")
    policy = _policy_identity()
    inputs = {"grid": rows, "position": list(start), "goal": list(target),
              "quarter_turns": quarter_turns}
    result = {
        "status": "no_route", "world_path": [list(start)], "commands": [],
        "predicted_positions": [], "route_length": None,
        "expanded_nodes": 0, "generated_nodes": 0,
        "quarter_turns": quarter_turns,
        "policy_identity": policy, "policy_hash": _digest(policy),
        "input_hash": _digest(inputs),
    }
    if rows[start[1]][start[0]] == "#" or rows[target[1]][target[0]] == "#":
        result["status"] = "inconsistent_map"
        return result

    def heuristic(point):
        return abs(point[0] - target[0]) + abs(point[1] - target[1])

    serial = itertools.count()
    frontier = [(heuristic(start), next(serial), 0, start)]
    distances = {start: 0}
    parents = {}
    closed = set()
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
        for direction in DIRECTIONS:
            dx, dy = DELTAS[direction]
            neighbor = (current[0] + dx, current[1] + dy)
            x, y = neighbor
            if (not 0 <= x < len(rows[0]) or not 0 <= y < len(rows)
                    or rows[y][x] == "#" or neighbor in closed):
                continue
            new_cost = cost + 1
            if new_cost >= distances.get(neighbor, float("inf")):
                continue
            distances[neighbor] = new_cost
            parents[neighbor] = (current, direction)
            heapq.heappush(frontier, (new_cost + heuristic(neighbor), next(serial), new_cost, neighbor))
            result["generated_nodes"] += 1

    if not reached:
        return result
    path = [target]
    world_steps = []
    current = target
    while current != start:
        parent, direction = parents[current]
        world_steps.append(direction)
        path.append(parent)
        current = parent
    path.reverse()
    world_steps.reverse()
    commands = [DIRECTIONS[(DIRECTIONS.index(direction) - quarter_turns) % 4]
                for direction in world_steps]
    result.update({"status": "at_goal" if start == target else "route",
                   "world_path": [list(point) for point in path], "commands": commands,
                   "predicted_positions": [list(point) for point in path[1:]],
                   "route_length": len(commands)})
    return result
