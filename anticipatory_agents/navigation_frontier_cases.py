"""v0.18 evidence-ladder and seeded marked-station worlds.

Only construction metadata contains assignments, seeds, rates and future food.
The engine explicitly exposes the marker and guaranteed-depot catalog fields.
No assigned population is drawn by importing this module.
"""
from __future__ import annotations

import math
import random

from . import kernel
from .navigation_resource_cases import SCHEMA, validate_case


LADDER_OCCUPANCY = {
    "L1": (True, True, True, True, True),
    "L2": (True, True, True),
    "L3": (True, True),
    "L4": (True, True, False, True, True),
    "L5": (True, False, True),
    "L6": (True, False, True, False, True),
}
CUE_ORDER = ("A", "B", "A", "B", "B", "A", "B", "A", "A", "B")
RATE_SETS = {"R1": (.9, .9), "R2": (.5, .5), "R3": (.7, .7),
             "R4": (.9, .5), "R5": (.5, .9)}


def _case(grid, food, landmarks, launch, metadata, *, case_id):
    target, goal = launch[0] + 8, launch[0] + 12
    return validate_case({
        "schema": SCHEMA, "id": case_id, "width": len(grid[0]), "height": len(grid),
        "grid": ["".join(row) for row in grid], "start": [1, 1], "goal": [goal, 1],
        "food": [list(p) for p in sorted({tuple(p) for p in food}, key=lambda p: (p[1], p[0]))],
        "movement_costs": {"plain": 100, "rough": 100},
        "public_cost_bounds": {"plain": [100, 100], "rough": [100, 100]},
        "initial_costs": {"plain": 100, "rough": 100},
        "capacity": 1000, "initial_energy": 1000, "decision_fee": 20,
        "batch_limit": 4, "sensor_radius": 2, "horizon": 160, "max_cycles": 100,
        "landmarks": [{"position": list(p), "label": "station"} for p in landmarks],
        "private_metadata": {"family": "frontier_v018", "launch_depot": list(launch),
                             "focal_depot": [target, 1], "gap": 8,
                             "first_focal_sensor_cell": [target-2, 1], **metadata},
    })


def make_ladder_case(level="L2", variant="regular", stakes=3, case_id=None):
    if level not in LADDER_OCCUPANCY:
        raise ValueError("unknown evidence ladder level")
    if variant not in ("regular", "dead_end"):
        raise ValueError("variant must be regular or dead_end")
    kernel.integer(stakes, "stakes", 1, 9)
    occupancy = LADDER_OCCUPANCY[level]
    stations = [[1+3*i, 1] for i in range(len(occupancy))]
    launch = stations[-1]
    focal, goal = [launch[0]+8, 1], [launch[0]+12, 1]
    grid = [["#"]*(goal[0]+2) for _ in range(4)]
    for x in range(1, goal[0]+1):
        grid[1][x] = "."
    # The v0.16 off-station refuge remains in every evidence condition. It is
    # never counted as a station trial, including when [4,1] is empty.
    grid[2][4] = "."
    food = [p for p, present in zip(stations, occupancy) if present] + [[4, 2]]
    if variant == "regular":
        food.append(focal)
    occupied = [p[0] for p, present in zip(stations, occupancy) if present]
    if not occupancy[-1] or any(b-a > 6 for a,b in zip(occupied, occupied[1:])):
        raise AssertionError("introductory ladder safety constraint failed")
    return _case(grid, food, stations+[focal], launch, {
        "study_family": "ladder", "level": level, "variant": variant, "stakes": stakes,
        "focal_truth": variant == "regular",
        "introductory_stations": stations, "introductory_occupancy": list(occupancy),
        "station_markers": [], "public_depots": [],
        "reference_k": sum(occupancy), "reference_n": len(occupancy),
        "reference_succession": (sum(occupancy)+1)/(len(occupancy)+2),
        "public_scoring": {"goal": 1, "stopped": 0, "stranded": -stakes},
    }, case_id=case_id or f"frontier_ladder_{level}_{variant}")


def _rate(value, name):
    if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(name+" must be finite in [0,1]")
    return float(value)


def make_cue_case(theta_a=.9, theta_b=.5, focal_type="A", seed=0, stakes=3, case_id=None, rate_set=None):
    theta_a, theta_b = _rate(theta_a, "theta_a"), _rate(theta_b, "theta_b")
    if focal_type not in ("A", "B"):
        raise ValueError("focal_type must be A or B")
    if rate_set is not None and (rate_set not in RATE_SETS or RATE_SETS[rate_set] != (theta_a, theta_b)):
        raise ValueError("rate_set label must match the supplied rates")
    kernel.integer(seed, "seed", 0, 2**63-1)
    kernel.integer(stakes, "stakes", 1, 9)
    rng = random.Random(seed)
    stations = [[1+3*i,1] for i in range(10)]
    # The ten stochastic stations stay unconditioned. A separate guaranteed
    # launch depot supplies the fixed long-leg origin even if station10 lacks food.
    launch, focal, goal = [31,1], [39,1], [43,1]
    grid = [["#"]*(goal[0]+2) for _ in range(5)]
    for x in range(1, goal[0]+1):
        grid[1][x] = "."
    for x in range(1, launch[0]+1):
        grid[3][x] = "."
    for x in [p[0] for p in stations]+[launch[0]]:
        grid[2][x] = "."
    public_depots = [[p[0],3] for p in stations] + [[31,3], launch]
    food, draws = list(public_depots), []
    markers = []
    for index, (cell, marker) in enumerate(zip(stations+[focal], CUE_ORDER+(focal_type,))):
        rate = theta_a if marker == "A" else theta_b
        uniform = rng.random()
        present = uniform < rate
        draws.append({"draw_index": index, "cell": cell, "marker": marker,
                      "uniform": uniform, "rate": rate, "food": present,
                      "role": "introductory_station" if index < 10 else "focal_station"})
        markers.append({"position": cell, "type": marker})
        if present:
            food.append(cell)
    return _case(grid, food, stations+[focal], launch, {
        "study_family": "cue", "theta_a": theta_a, "theta_b": theta_b,
        "rate_set": rate_set, "true_rates": {"A": theta_a, "B": theta_b},
        "focal_truth": draws[-1]["food"],
        "focal_type": focal_type, "seed": seed, "stakes": stakes,
        "introductory_stations": stations, "introductory_occupancy": [r["food"] for r in draws[:10]],
        "station_markers": markers, "public_depots": public_depots, "draws": draws,
        "generator": {"implementation": "random.Random(seed).random", "algorithm": "MT19937",
                      "draw_order": "ten introductory stations west to east, then the focal station",
                      "selection": "one unconditioned draw per station; no retries, clipping or food-guarantee conditioning"},
        "public_scoring": {"goal": 1, "stopped": 0, "stranded": -stakes},
    }, case_id=case_id or "frontier_cue")


def make_frontier_case(family="ladder", **parameters):
    if family == "ladder":
        return make_ladder_case(**parameters)
    if family == "cue":
        return make_cue_case(**parameters)
    raise ValueError("family must be ladder or cue")


def construction_certificate(case):
    """Pure evaluator certificate; never copied into public packets."""
    case = validate_case(case)
    meta = case["private_metadata"]
    source, focal = meta["launch_depot"], meta["focal_depot"]
    remaining = [p for p in case["food"] if p != focal]
    no_food_after_source = all(p[0] <= source[0] for p in remaining)
    return {
        "source": source, "focal": focal, "goal": case["goal"],
        "source_has_food": source in case["food"], "sensor_radius": case["sensor_radius"],
        "first_focal_look": [focal[0]-case["sensor_radius"],1],
        "source_to_focal_moves": focal[0]-source[0],
        "source_to_goal_moves": case["goal"][0]-source[0],
        "look_round_trip_movement_cost": 2*(focal[0]-source[0]-case["sensor_radius"])*100,
        "must_bet_before_first_focal_look_even_without_fees": 1200 > case["capacity"],
        "no_other_depot_beyond_launch": no_food_after_source,
        "focal_food": focal in case["food"],
        "absence_proves_no_goal_witness": bool(focal not in case["food"] and no_food_after_source and 1200 > case["capacity"]),
        "focal_refill_to_goal_cost_with_fresh_fee": 420,
        "full_capacity_focal_approach_with_three_paid_cycles_cost": 860,
        "nonstation_source_plus_three_is_empty": [source[0]+3,1] not in case["food"],
        "public_depots_are_food": all(p in case["food"] for p in meta["public_depots"]),
        "introductory_outcomes": list(meta["introductory_occupancy"]),
        "scope": "Construction and resource-cut facts. Actual retreat frontier depends on paid fees and meal timing.",
    }
