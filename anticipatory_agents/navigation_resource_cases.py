"""Deterministic, private food layouts for the v0.15 energy study.

Geometry and terrain labels are public. Food locations, actual terrain costs,
fixture names, and generator metadata must not be copied into public packets.
The validator is shared with custom deterministic control fixtures; it does
not require every accepted world to be solvable.
"""
from __future__ import annotations

import copy
import math


SCHEMA = "navigation-resource-case-v0.15"
CASES = ("gap6_regular", "gap6_exception", "gap8_regular", "gap8_exception")
_FIELDS = {
    "schema", "id", "width", "height", "grid", "start", "goal", "food",
    "movement_costs", "public_cost_bounds", "initial_costs", "capacity",
    "initial_energy", "decision_fee", "batch_limit", "sensor_radius",
    "horizon", "max_cycles", "landmarks", "private_metadata",
}


def _integer(value, label, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer in [{low}, {high}]")
    return value


def _json_value(value):
    if value is None or type(value) in (str, bool, int):
        return True
    if type(value) is float:
        return math.isfinite(value)
    if isinstance(value, list):
        return all(_json_value(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(key, str) and _json_value(item)
                   for key, item in value.items())
    return False


def validate_case(case):
    """Validate the complete physical contract and return an isolated copy."""
    if not isinstance(case, dict) or set(case) != _FIELDS:
        raise ValueError("case fields differ from the resource physical contract")
    if case["schema"] != SCHEMA:
        raise ValueError("unknown resource case schema")
    if not isinstance(case["id"], str) or not case["id"].strip():
        raise ValueError("case id must be a nonempty string")
    width = _integer(case["width"], "width", 1, 160)
    height = _integer(case["height"], "height", 1, 160)
    grid = case["grid"]
    if (not isinstance(grid, list) or len(grid) != height
            or any(not isinstance(row, str) or len(row) != width
                   or set(row) - {"#", ".", "r"} for row in grid)):
        raise ValueError("grid must match dimensions and contain only #, ., or r")

    def position(value, label):
        if (not isinstance(value, list) or len(value) != 2
                or any(type(v) is not int for v in value)
                or not 0 <= value[0] < width or not 0 <= value[1] < height
                or grid[value[1]][value[0]] == "#"):
            raise ValueError(label + " must be an in-bounds free coordinate")

    position(case["start"], "start")
    position(case["goal"], "goal")
    if case["start"] == case["goal"]:
        raise ValueError("start and goal must differ")
    food = case["food"]
    if not isinstance(food, list):
        raise ValueError("food must be a list of coordinates")
    for cell in food:
        position(cell, "food")
    if len({tuple(cell) for cell in food}) != len(food):
        raise ValueError("food coordinates must be unique")

    names = {"plain", "rough"}
    for key in ("movement_costs", "public_cost_bounds", "initial_costs"):
        if not isinstance(case[key], dict) or set(case[key]) != names:
            raise ValueError(key + " must specify exactly plain and rough")
    for terrain in sorted(names):
        cost = _integer(case["movement_costs"][terrain], terrain + " actual cost", 1, 100000)
        initial = _integer(case["initial_costs"][terrain], terrain + " initial cost", 1, 100000)
        bounds = case["public_cost_bounds"][terrain]
        if not isinstance(bounds, list) or len(bounds) != 2:
            raise ValueError(terrain + " bounds must be [lower, upper]")
        low = _integer(bounds[0], terrain + " lower bound", 1, 100000)
        high = _integer(bounds[1], terrain + " upper bound", low, 100000)
        if not low <= cost <= high or not low <= initial <= high:
            raise ValueError(terrain + " actual and initial costs must satisfy public bounds")

    capacity = _integer(case["capacity"], "capacity", 1, 100000)
    _integer(case["initial_energy"], "initial_energy", 0, capacity)
    _integer(case["decision_fee"], "decision_fee", 0, capacity)
    _integer(case["batch_limit"], "batch_limit", 1, 4)
    _integer(case["sensor_radius"], "sensor_radius", 1, 4)
    _integer(case["horizon"], "horizon", 1, 10000)
    _integer(case["max_cycles"], "max_cycles", 1, 1000)
    landmarks = case["landmarks"]
    if not isinstance(landmarks, list):
        raise ValueError("landmarks must be a list")
    for landmark in landmarks:
        if (not isinstance(landmark, dict) or set(landmark) != {"position", "label"}
                or landmark["label"] != "station"):
            raise ValueError("landmarks must have a position and the label station")
        position(landmark["position"], "landmark")
    if len({tuple(item["position"]) for item in landmarks}) != len(landmarks):
        raise ValueError("landmark coordinates must be unique")
    if not isinstance(case["private_metadata"], dict) or not _json_value(case["private_metadata"]):
        raise ValueError("private metadata must be a finite JSON object")
    return copy.deepcopy(case)


def make_case(gap=6, exception=False, rough_cost=125, decision_fee=20, case_id=None):
    """Construct a repeated ladder with one short introductory food leg."""
    gap = _integer(gap, "gap", 3, 20)
    if type(exception) is not bool:
        raise ValueError("exception must be a boolean")
    rough_cost = _integer(rough_cost, "rough_cost", 100, 150)
    decision_fee = _integer(decision_fee, "decision_fee", 0, 1000)
    if case_id is not None and (not isinstance(case_id, str) or not case_id.strip()):
        raise ValueError("case_id must be a nonempty string")
    stations = [1, 5, 5 + gap, 5 + 2 * gap, 5 + 3 * gap]
    last = stations[-1]
    grid = [["#"] * (last + 2) for _ in range(5)]
    for x in range(1, last + 1):
        grid[1][x] = grid[3][x] = "."
    for station in stations:
        grid[2][station] = "."
        if station - 2 >= 1:
            grid[2][station - 2] = "."
    for left, right in zip(stations, stations[1:]):
        for x in range(left + 1, min(left + 3, right)):
            grid[1][x] = "r"
    food = [[x, 1] for x in stations]
    if exception:
        food[3] = [stations[3] - 2, 3]
    food.append([last - 4, 3])
    identifier = case_id or f"gap{gap}_{'exception' if exception else 'regular'}"
    return validate_case({
        "schema": SCHEMA, "id": identifier, "width": last + 2, "height": 5,
        "grid": ["".join(row) for row in grid], "start": [1, 1], "goal": [last, 3],
        "food": food, "movement_costs": {"plain": 100, "rough": rough_cost},
        "public_cost_bounds": {"plain": [100, 100], "rough": [100, 150]},
        "initial_costs": {"plain": 100, "rough": 100},
        "capacity": 1000, "initial_energy": 1000, "decision_fee": decision_fee,
        "batch_limit": 4, "sensor_radius": 2, "horizon": 160, "max_cycles": 100,
        "landmarks": [{"position": [x, 1], "label": "station"} for x in stations],
        "private_metadata": {"family": "repeated_ladder", "gap": gap,
                             "exception": exception, "station_columns": stations},
    })


def get_case(name="gap6_regular"):
    if name not in CASES:
        raise ValueError("unknown resource navigation case")
    gap, condition = name.split("_", 1)
    return make_case(gap=int(gap[3:]), exception=condition == "exception", case_id=name)
