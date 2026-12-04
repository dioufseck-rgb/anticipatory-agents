"""Deterministic grid physics and an owned, fallible command adapter.

The world has no access to a controller's map model, execution belief, route,
or reasoning. ``move`` returns a private physical receipt. Its attempted target
and direction must not be included in ordinary public movement observations:
a collision alone does not identify which adjacent cell was attempted.
"""

from __future__ import annotations

from .navigation_cases import validate_case


DIRECTIONS = ("N", "E", "S", "W")
DELTAS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0), "WAIT": (0, 0)}


def _integer(value, name, *, minimum=0, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer at least {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be at most {maximum}")
    return value


def _command(command):
    if not isinstance(command, str) or command not in DELTAS:
        raise ValueError("command must be N, E, S, W, or WAIT")
    return command


def rotate_direction(command, quarter_turns):
    """Map a cardinal command through 0..3 clockwise quarter turns."""
    command = _command(command)
    turns = _integer(quarter_turns, "quarter_turns", maximum=3)
    return command if command == "WAIT" else DIRECTIONS[(DIRECTIONS.index(command) + turns) % 4]


def direction_delta(direction):
    """World-coordinate displacement: east is +x and south is +y."""
    return DELTAS[_command(direction)]


def _grid_at(case, tick):
    grid = list(case["grid"])
    if case["scenario"] in ("closure", "both") and tick >= case["change_tick"]:
        x, y = case["door_cell"]
        grid[y] = grid[y][:x] + "#" + grid[y][x + 1:]
    return grid


def _rotation_at(case, tick):
    return int(case["scenario"] in ("rotation", "both") and tick >= case["change_tick"])


def actual_grid(case, tick):
    """Evaluator/physical input only; return occupancy at the given boundary."""
    case = validate_case(case)
    tick = _integer(tick, "tick")
    return _grid_at(case, tick)


def actual_rotation(case, tick):
    """Evaluator/adapter input only; interventions affect actions at this tick."""
    case = validate_case(case)
    tick = _integer(tick, "tick")
    return _rotation_at(case, tick)


def _position(position, grid):
    if not isinstance(position, (list, tuple)) or len(position) != 2:
        raise ValueError("position must contain exactly x and y")
    x = _integer(position[0], "position x")
    y = _integer(position[1], "position y")
    if y >= len(grid) or x >= len(grid[0]):
        raise ValueError("position is outside the grid")
    if grid[y][x] != ".":
        raise ValueError("position must be physically free at this tick")
    return [x, y]


def move(case, position, command, tick):
    """Execute one immediate command, without mutating inputs or advancing time.

    The episode owner charges one tick, increments the route item for issued
    route commands even on failure, and terminates on actual goal arrival.
    Probes use the same physics but do not consume an installed route item.
    WAIT is a deliberate nonmove and is not counted as a blocked attempt.
    """
    case = validate_case(case)
    tick = _integer(tick, "tick")
    command = _command(command)
    grid = _grid_at(case, tick)
    start = _position(position, grid)
    if command == "WAIT":
        return {"tick": tick, "command": command, "from": start, "to": list(start),
                "moved": False, "attempted_direction": None, "attempted_target": None,
                "blocked": False}
    direction = rotate_direction(command, _rotation_at(case, tick))
    dx, dy = direction_delta(direction)
    target = [start[0] + dx, start[1] + dy]
    x, y = target
    blocked = not (0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x] == ".")
    end = list(start) if blocked else list(target)
    return {"tick": tick, "command": command, "from": start, "to": end,
            "moved": not blocked, "attempted_direction": direction,
            "attempted_target": target, "blocked": blocked}


def local_scan(case, position, tick, radius=1):
    """Return local occupancy in trusted world coordinates, without time cost.

    The caller charges the diagnostic tick and supplies its return boundary.
    Scanning does not use the movement adapter and reveals no rotation value.
    Values outside the grid are omitted; the result is sorted by y, then x.
    """
    case = validate_case(case)
    tick = _integer(tick, "tick")
    radius = _integer(radius, "radius")
    grid = _grid_at(case, tick)
    px, py = _position(position, grid)
    return [{"x": x, "y": y, "blocked": cell == "#"}
            for y, row in enumerate(grid) for x, cell in enumerate(row)
            if abs(x - px) + abs(y - py) <= radius]
