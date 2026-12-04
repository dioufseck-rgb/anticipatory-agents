"""Predeclared, synthetic pathfinding layouts and hidden intervention cases.

These are experiment/evaluator inputs, not controller packets. The public map
model starts with a detached copy of ``grid``; later occupancy and actuator
changes are available only through the environment's declared observations.
No case is selected or altered using controller performance.
"""

from __future__ import annotations

import copy


LAYOUT_NAMES = ("A", "B")
SCENARIOS = ("clean", "closure", "rotation", "both")
CHANGE_TICK = 4
HORIZON = 64

# Hand-authored before live operation. Tuple/string storage keeps the source
# definitions immutable; get_case returns fresh, normalized mutable records.
LAYOUTS = {
    "A": (
        "#############",
        "#S.........G#",
        "###.###.###.#",
        "#...#...#...#",
        "#.###.###.#.#",
        "#.........#.#",
        "#############",
    ),
    "B": (
        "###############",
        "#S............#",
        "###.#####.###.#",
        "#...#.....#...#",
        "#.###.#####.#.#",
        "#.....#.....#G#",
        "###############",
    ),
}

REQUIRED_CASE_FIELDS = {
    "id", "layout", "scenario", "grid", "start", "goal", "door_cell",
    "change_tick", "horizon",
}


def _integer(value, name, *, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer at least {minimum}")
    return value


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be nonempty text")
    return value


def _coordinate(value, name, grid):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} must contain exactly x and y")
    x = _integer(value[0], f"{name} x")
    y = _integer(value[1], f"{name} y")
    if y >= len(grid) or x >= len(grid[0]):
        raise ValueError(f"{name} is outside the grid")
    if grid[y][x] != ".":
        raise ValueError(f"{name} must be free in the initial grid")
    return [x, y]


def validate_case(case):
    """Return a detached normalized case; preserve detached evaluator metadata.

Custom synthetic fixtures may use any textual id/layout but the declared four
intervention semantics. Physical occupancy at a particular tick is checked by
the world. The task owner enforces the episode horizon and terminal goal.
"""
    if not isinstance(case, dict) or not REQUIRED_CASE_FIELDS.issubset(case):
        raise ValueError("case is missing documented required fields")
    _text(case["id"], "case id")
    _text(case["layout"], "layout")
    if case["scenario"] not in SCENARIOS:
        raise ValueError("unknown navigation scenario")
    grid = case["grid"]
    if (not isinstance(grid, (list, tuple)) or not grid
            or any(not isinstance(row, str) or not row for row in grid)):
        raise ValueError("grid must contain nonempty row strings")
    width = len(grid[0])
    if any(len(row) != width or set(row) - {"#", "."} for row in grid):
        raise ValueError("grid must be rectangular and contain only '#' and '.'")
    grid = list(grid)
    start = _coordinate(case["start"], "start", grid)
    goal = _coordinate(case["goal"], "goal", grid)
    door = _coordinate(case["door_cell"], "door_cell", grid)
    if start == goal:
        raise ValueError("start and goal must differ")
    if door in (start, goal):
        raise ValueError("the changing cell cannot be the start or goal")
    change = _integer(case["change_tick"], "change_tick")
    horizon = _integer(case["horizon"], "horizon", minimum=1)
    if change >= horizon:
        raise ValueError("change_tick must precede the episode horizon")
    result = copy.deepcopy(case)
    result.update({"grid": grid, "start": start, "goal": goal, "door_cell": door,
                   "change_tick": change, "horizon": horizon})
    return result


def get_case(layout="A", scenario="clean"):
    """Return one declared case, without executing or evaluating a controller."""
    if not isinstance(layout, str) or layout not in LAYOUTS:
        raise ValueError("unknown navigation layout")
    if not isinstance(scenario, str) or scenario not in SCENARIOS:
        raise ValueError("unknown navigation scenario")
    raw = LAYOUTS[layout]
    starts = [[x, y] for y, row in enumerate(raw) for x, cell in enumerate(row) if cell == "S"]
    goals = [[x, y] for y, row in enumerate(raw) for x, cell in enumerate(row) if cell == "G"]
    if len(starts) != 1 or len(goals) != 1:
        raise ValueError("a declared layout must contain one start and one goal")
    case = {"id": f"{layout}-{scenario}", "layout": layout, "scenario": scenario,
            "grid": [row.replace("S", ".").replace("G", ".") for row in raw],
            "start": starts[0], "goal": goals[0], "door_cell": [6, 1],
            "change_tick": CHANGE_TICK, "horizon": HORIZON}
    return validate_case(case)


def list_cases():
    """Stable order: layout A then B, each clean/closure/rotation/both."""
    return [get_case(layout, scenario) for layout in LAYOUT_NAMES for scenario in SCENARIOS]
