"""Private fixed territories for construction through experience.

No fixture label, opening sequence, room boundary, or nominal grid belongs in
the controller packet. The four scenarios differ only in private occupancy.
"""
from __future__ import annotations

from collections import deque
import copy

SCENARIOS = ("regular_upper", "regular_lower", "exception_upper", "exception_lower")


def get_case(scenario="regular_upper"):
    if scenario not in SCENARIOS:
        raise ValueError("unknown construction scenario")
    gap = 2 if scenario.endswith("upper") else 6
    gaps = [gap] * 4
    if scenario.startswith("exception"):
        gaps[2] = 8 - gap
    grid = [["#"] * 35 for _ in range(9)]
    for room, opening in enumerate(gaps):
        offset = room * 8
        for y in range(1, 8):
            for x in range(offset + 1, offset + 8):
                grid[y][x] = "."
        for y in range(1, 8):
            grid[y][offset + 4] = "." if y == opening else "#"
        grid[4][offset + 8] = "."
    grid[4][33] = "."
    return validate_case({"id": scenario, "scenario": scenario,
        "grid": ["".join(row) for row in grid], "start": [1, 4],
        "goal": [33, 4], "horizon": 120, "sensor_radius": 2})


def validate_case(case):
    if not isinstance(case, dict):
        raise ValueError("case must be an object")
    required = {"id", "scenario", "grid", "start", "goal", "horizon", "sensor_radius"}
    if set(case) != required:
        raise ValueError("case fields differ from the fixed physical contract")
    grid = case["grid"]
    if (not isinstance(grid, list) or not grid or not isinstance(grid[0], str)
            or not grid[0] or any(not isinstance(row, str) or len(row) != len(grid[0])
            or set(row) - {"#", "."} for row in grid)):
        raise ValueError("case grid must be rectangular blocked/free rows")
    if len(grid) > 80 or len(grid[0]) > 80:
        raise ValueError("case dimensions exceed supported bounds")
    for key in ("start", "goal"):
        p = case[key]
        if (not isinstance(p, list) or len(p) != 2 or any(type(v) is not int for v in p)
                or not 0 <= p[0] < len(grid[0]) or not 0 <= p[1] < len(grid)
                or grid[p[1]][p[0]] != "."):
            raise ValueError(key + " must be an in-bounds free position")
    if case["start"] == case["goal"]:
        raise ValueError("start and goal must be distinct")
    if type(case["horizon"]) is not int or not 1 <= case["horizon"] <= 1000:
        raise ValueError("invalid horizon")
    if type(case["sensor_radius"]) is not int or not 1 <= case["sensor_radius"] <= 4:
        raise ValueError("invalid sensor radius")
    return copy.deepcopy(case)


def shortest_distance(case):
    case = validate_case(case)
    grid = case["grid"]
    queue = deque([(tuple(case["start"]), 0)])
    seen = {tuple(case["start"])}
    while queue:
        (x, y), distance = queue.popleft()
        if [x, y] == case["goal"]:
            return distance
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            nxt = x + dx, y + dy
            if (0 <= nxt[1] < len(grid) and 0 <= nxt[0] < len(grid[0])
                    and grid[nxt[1]][nxt[0]] == "." and nxt not in seen):
                seen.add(nxt)
                queue.append((nxt, distance + 1))
    return None
