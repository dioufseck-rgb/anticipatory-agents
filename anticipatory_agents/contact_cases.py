"""Predeclared synthetic terrain and execution perturbations for V0.8.

These records contain evaluator/physics inputs. A controller receives detached
owned-model values and observations, never the case record or scenario name.
The four conditions and their magnitudes are fixed before policy outcomes.
"""

from __future__ import annotations

import copy
import math


SCENARIOS = ("clean", "terrain", "body", "both")
HORIZON_MS = 20_000
GRID = (
    "###########",
    "###########",
    "###########",
    "#.........#",
    "#.#######.#",
    "#.........#",
    "###########",
)
REQUIRED_CASE_FIELDS = {
    "id", "scenario", "grid", "heights_mm", "start", "goal",
    "terrain_cells", "terrain_offset_mm", "body_change_move_index",
    "body_bias_mm", "horizon_ms",
}


def integer(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer at least {minimum}")
    return value


def finite_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        is_finite = math.isfinite(value)
    except (OverflowError, TypeError):
        is_finite = False
    if not is_finite:
        raise ValueError(f"{name} must be a finite number")
    return value


def coordinate(value, name, grid, *, require_free=True):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} must contain exactly x and y")
    x = integer(value[0], f"{name} x")
    y = integer(value[1], f"{name} y")
    if y >= len(grid) or x >= len(grid[0]):
        raise ValueError(f"{name} is outside the grid")
    if require_free and grid[y][x] != ".":
        raise ValueError(f"{name} must be a free cell")
    return [x, y]


def validate_case(case):
    """Return a validated detached record, including any evaluator metadata.

    Synthetic fixtures may change geometry and intervention parameters. Walls
    have ``None`` height; each free cell has one finite height in millimetres.
    """
    if not isinstance(case, dict) or not REQUIRED_CASE_FIELDS.issubset(case):
        raise ValueError("case is missing documented required fields")
    if not isinstance(case["id"], str) or not case["id"].strip():
        raise ValueError("case id must be nonempty text")
    if not isinstance(case["scenario"], str) or case["scenario"] not in SCENARIOS:
        raise ValueError("unknown contact scenario")
    grid = case["grid"]
    if (not isinstance(grid, (list, tuple)) or not grid
            or any(not isinstance(row, str) or not row for row in grid)):
        raise ValueError("grid must contain nonempty row strings")
    width = len(grid[0])
    if any(len(row) != width or set(row) - {"#", "."} for row in grid):
        raise ValueError("grid must be rectangular and contain only '#' and '.'")
    grid = list(grid)
    heights = case["heights_mm"]
    if (not isinstance(heights, (list, tuple)) or len(heights) != len(grid)
            or any(not isinstance(row, (list, tuple)) or len(row) != width for row in heights)):
        raise ValueError("heights_mm must have the grid's shape")
    heights = [list(row) for row in heights]
    for y, row in enumerate(grid):
        for x, cell in enumerate(row):
            if cell == ".":
                finite_number(heights[y][x], f"height at ({x},{y})")
            elif heights[y][x] is not None:
                raise ValueError("wall heights must be None")
    start = coordinate(case["start"], "start", grid)
    goal = coordinate(case["goal"], "goal", grid)
    if start == goal:
        raise ValueError("start and goal must differ")
    if not isinstance(case["terrain_cells"], (list, tuple)):
        raise ValueError("terrain_cells must be a coordinate sequence")
    terrain_cells = [coordinate(c, "terrain cell", grid) for c in case["terrain_cells"]]
    if len({tuple(c) for c in terrain_cells}) != len(terrain_cells):
        raise ValueError("terrain_cells must be unique")
    offset = finite_number(case["terrain_offset_mm"], "terrain_offset_mm")
    bias = finite_number(case["body_bias_mm"], "body_bias_mm")
    change = integer(case["body_change_move_index"], "body_change_move_index")
    horizon = integer(case["horizon_ms"], "horizon_ms", 1)
    for x, y in terrain_cells:
        finite_number(heights[y][x] + offset, f"perturbed height at ({x},{y})")
    result = copy.deepcopy(case)
    result.update({"grid": grid, "heights_mm": heights, "start": start, "goal": goal,
                   "terrain_cells": terrain_cells, "terrain_offset_mm": offset,
                   "body_bias_mm": bias, "body_change_move_index": change,
                   "horizon_ms": horizon})
    return result


def get_case(scenario="clean"):
    """Return one fixed case without executing a policy or a benchmark route."""
    if not isinstance(scenario, str) or scenario not in SCENARIOS:
        raise ValueError("unknown contact scenario")
    heights = [[None] * len(GRID[0]) for _ in GRID]
    heights[3][1:10] = [0, 0, 40, 80, 120, 160, 160, 160, 160]
    heights[4][1], heights[4][9] = 0, 144
    heights[5][1:10] = [0, 16, 32, 48, 64, 80, 96, 112, 128]
    return validate_case({
        "id": f"contact-{scenario}", "scenario": scenario, "grid": list(GRID),
        "heights_mm": heights, "start": [1, 3], "goal": [9, 3],
        "terrain_cells": [[4, 3], [4, 5]], "terrain_offset_mm": -8,
        "body_change_move_index": 4, "body_bias_mm": 8, "horizon_ms": HORIZON_MS,
    })


def list_cases():
    return [get_case(scenario) for scenario in SCENARIOS]
