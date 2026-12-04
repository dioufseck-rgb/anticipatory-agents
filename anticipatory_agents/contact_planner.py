"""Deterministic route compilation from owned terrain and execution models.

The planner receives no case, observations, diagnostics, or physical truth.
Every returned command is a prospective contact prediction plus a movement
prepared from the supplied models. Changing those models does not mutate an
already returned plan.

The declared toy stride cost is a gait-dependent base duration plus one half
the squared commanded vertical target (rounded to integer milliseconds). This
models time allocated to the commanded trajectory, not human walking energy.
"""

from __future__ import annotations

import heapq
import itertools

from .contact_world import compile_command


HORIZONTAL_DISTANCE_MM = 250
_NEIGHBORS = ((0, -1), (1, 0), (0, 1), (-1, 0))  # N, E, S, W.


def _integer(value, name, *, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be at most {maximum}")
    return value


def _models(grid, heights_mm):
    if not isinstance(grid, (list, tuple)) or not grid:
        raise ValueError("grid must be a nonempty rectangular sequence of rows")
    if not isinstance(grid[0], str) or not grid[0]:
        raise ValueError("grid rows must be nonempty strings")
    width = len(grid[0])
    for row in grid:
        if not isinstance(row, str) or len(row) != width or set(row) - {".", "#"}:
            raise ValueError("grid must be rectangular and contain only '.' and '#'")
    if not isinstance(heights_mm, (list, tuple)) or len(heights_mm) != len(grid):
        raise ValueError("heights_mm must have the same shape as grid")
    for y, row in enumerate(heights_mm):
        if not isinstance(row, (list, tuple)) or len(row) != width:
            raise ValueError("heights_mm must have the same shape as grid")
        for x, height in enumerate(row):
            if grid[y][x] == "#":
                if height is not None:
                    raise ValueError("blocked-cell heights must be None")
            else:
                _integer(height, "free-cell height_mm", minimum=-500, maximum=500)
    return width, len(grid)


def _position(value, name, width, height):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} must contain exactly x and y")
    x = _integer(value[0], f"{name} x", minimum=0, maximum=width - 1)
    y = _integer(value[1], f"{name} y", minimum=0, maximum=height - 1)
    return x, y


def _command(source, target, heights_mm, bias_mm, gait):
    x, y = source
    nx, ny = target
    delta = heights_mm[ny][nx] - heights_mm[y][x]
    command = compile_command(list(target), delta, bias_mm=bias_mm, gait=gait)
    command.update({
        "predicted_from": list(source),
        "horizontal_distance_mm": HORIZONTAL_DISTANCE_MM,
        "expected_gradient": delta / HORIZONTAL_DISTANCE_MM,
    })
    return command


def plan_route(grid, heights_mm, start, goal, *, bias_mm=0, gait="fast",
               objective="duration"):
    """Return a shortest owned-model route and immutable-by-convention commands.

    ``objective='duration'`` minimizes total declared stride duration.
    ``objective='distance'`` minimizes the number of cardinal moves while still
    compiling contact commands and predicted durations from the supplied
    heights and bias. The latter is a comparison mechanism, not a privileged
    planner. Duration depends on the compiled vertical target, so equivalent
    commands have equal cost even under different model parameterizations.

    Ties use stable N/E/S/W insertion order. ``generated_nodes`` counts all
    priority-queue insertions, including improved tentative distances;
    ``expanded_nodes`` counts finalized nodes, including start and goal.
    A blocked start/goal or disconnected goal produces an empty recoverable
    plan. Invalid model shapes, positions, and parameter types raise ValueError.
    """
    width, height = _models(grid, heights_mm)
    start = _position(start, "start", width, height)
    goal = _position(goal, "goal", width, height)
    bias_mm = _integer(bias_mm, "bias_mm", minimum=-40, maximum=40)
    if gait not in ("fast", "cautious"):
        raise ValueError("gait must be 'fast' or 'cautious'")
    if objective not in ("duration", "distance"):
        raise ValueError("objective must be 'duration' or 'distance'")

    result = {
        "status": "no_path", "world_path": [list(start)],
        "predicted_positions": [], "commands": [], "route_length": None,
        "predicted_duration_ms": None, "expanded_nodes": 0,
        "generated_nodes": 0, "objective": objective, "gait": gait,
    }
    if grid[start[1]][start[0]] == "#" or grid[goal[1]][goal[0]] == "#":
        return result

    serial = itertools.count()
    frontier = [(0, next(serial), start)]
    distances = {start: 0}
    parents = {}
    settled = set()
    result["generated_nodes"] = 1
    while frontier:
        distance, _, node = heapq.heappop(frontier)
        if node in settled or distance != distances[node]:
            continue
        settled.add(node)
        result["expanded_nodes"] += 1
        if node == goal:
            path = [goal]
            while path[-1] != start:
                path.append(parents[path[-1]])
            path.reverse()
            commands = [_command(a, b, heights_mm, bias_mm, gait)
                        for a, b in zip(path, path[1:])]
            result.update({
                "status": "planned", "world_path": [list(p) for p in path],
                "predicted_positions": [list(p) for p in path[1:]],
                "commands": commands, "route_length": len(commands),
                "predicted_duration_ms": sum(c["stride_duration_ms"] for c in commands),
            })
            return result

        x, y = node
        for dx, dy in _NEIGHBORS:
            neighbor = x + dx, y + dy
            nx, ny = neighbor
            if (not 0 <= nx < width or not 0 <= ny < height
                    or grid[ny][nx] == "#" or neighbor in settled):
                continue
            if objective == "distance":
                weight = 1
            else:
                weight = _command(node, neighbor, heights_mm, bias_mm, gait)["stride_duration_ms"]
            candidate = distance + weight
            if candidate < distances.get(neighbor, float("inf")):
                distances[neighbor] = candidate
                parents[neighbor] = node
                heapq.heappush(frontier, (candidate, next(serial), neighbor))
                result["generated_nodes"] += 1
    return result
