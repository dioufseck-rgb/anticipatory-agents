"""v0.19 engineered two-route navigation diagnostics.

The two factors are an experienced marker-food history and the marker on the
upper route.  They are construction metadata, never controller instructions.
These fixtures are deliberately selected diagnostics, not stochastic draws or
a population from which probability calibration can be estimated.
"""
from __future__ import annotations

from collections import deque
import copy

from .navigation_resource_cases import SCHEMA, validate_case


CUE_ORDER = ("A", "B", "A", "B", "B", "A", "B", "A", "A", "B")
LAUNCH = [34, 6]
FOCAL_STATIONS = {"upper": [39, 3], "lower": [39, 9]}
GOAL = [43, 6]
INTRODUCTORY_STATIONS = [[1 + 3 * i, 6] for i in range(10)]
PUBLIC_DEPOTS = [[1 + 3 * i, 8] for i in range(11)] + [LAUNCH]
PREFIX_BATCHES = tuple([("E", "E", "E", "EAT")] * 10 + [
    ("N", "N", "E", "E"), ("E", "EAT")])


def make_fork_case(evidence="A", upper_marker="A", *, case_id=None, mirror=False):
    """Construct one diagnostic cell, or its hidden-food-only replay mirror.

    ``evidence`` names the type with five observed successes; the other type
    has one success at its first introductory station.  The ordinary fixture
    places test food at the station of the historically favored type.  A
    mirror swaps only the two hidden test outcomes.  Neither factor name, the
    assignment rule, nor the mirror flag is included in a public packet.
    """
    if evidence not in ("A", "B") or upper_marker not in ("A", "B"):
        raise ValueError("evidence and upper_marker must be A or B")
    if not isinstance(mirror, bool):
        raise ValueError("mirror must be boolean")
    if case_id is not None and (not isinstance(case_id, str) or not case_id.strip()):
        raise ValueError("case_id must be a nonempty string")

    width, height = 45, 11
    grid = [["#"] * width for _ in range(height)]
    for x in range(1, 35):
        grid[6][x] = "."
    for x in range(1, 32):
        grid[8][x] = "."
    grid[7][31] = "."
    for y in range(3, 10):
        grid[y][34] = grid[y][43] = "."
    for x in range(34, 44):
        grid[3][x] = grid[9][x] = "."

    first = {marker: CUE_ORDER.index(marker) for marker in ("A", "B")}
    occupancy = [marker == evidence or index == first[marker]
                 for index, marker in enumerate(CUE_ORDER)]
    route_markers = {"upper": upper_marker,
                     "lower": "B" if upper_marker == "A" else "A"}
    food_route = next(route for route, marker in route_markers.items() if marker == evidence)
    if mirror:
        food_route = "lower" if food_route == "upper" else "upper"
    markers = [{"position": copy.deepcopy(cell), "type": marker}
               for cell, marker in zip(INTRODUCTORY_STATIONS, CUE_ORDER)]
    markers += [{"position": copy.deepcopy(FOCAL_STATIONS[route]), "type": marker}
                for route, marker in route_markers.items()]
    food = (copy.deepcopy(PUBLIC_DEPOTS)
            + [copy.deepcopy(cell) for cell, present in zip(INTRODUCTORY_STATIONS, occupancy) if present]
            + [copy.deepcopy(FOCAL_STATIONS[food_route])])
    return validate_case({
        "schema": SCHEMA,
        "id": case_id or f"fork_e{evidence}_u{upper_marker}" + ("_mirror" if mirror else ""),
        "width": width, "height": height, "grid": ["".join(row) for row in grid],
        "start": [1, 8], "goal": copy.deepcopy(GOAL), "food": food,
        "movement_costs": {"plain": 100, "rough": 100},
        "public_cost_bounds": {"plain": [100, 100], "rough": [100, 100]},
        "initial_costs": {"plain": 100, "rough": 100},
        "capacity": 1000, "initial_energy": 1000, "decision_fee": 20,
        "batch_limit": 4, "sensor_radius": 2, "horizon": 160, "max_cycles": 100,
        "landmarks": [{"position": copy.deepcopy(row["position"]), "label": "station"}
                      for row in markers],
        "private_metadata": {
            "family": "fork_v019", "study_family": "engineered_diagnostic",
            "evidence": evidence, "upper_marker": upper_marker, "mirror": mirror,
            "favored_type": evidence, "food_route": food_route, "stakes": 3,
            "launch_depot": copy.deepcopy(LAUNCH),
            "focal_stations": copy.deepcopy(FOCAL_STATIONS),
            "introductory_stations": copy.deepcopy(INTRODUCTORY_STATIONS),
            "introductory_occupancy": occupancy,
            "station_markers": markers, "public_depots": copy.deepcopy(PUBLIC_DEPOTS),
            "public_scoring": {"goal": 1, "stopped": 0, "stranded": -3},
            "assignment": "Engineered marker/history diagnostic; no random sampling or calibration population.",
        },
    })


def _distances(grid, source):
    distances = {tuple(source): 0}
    pending = deque([tuple(source)])
    while pending:
        x, y = pending.popleft()
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            cell = x + dx, y + dy
            if (0 <= cell[1] < len(grid) and 0 <= cell[0] < len(grid[0])
                    and grid[cell[1]][cell[0]] != "#" and cell not in distances):
                distances[cell] = distances[x, y] + 1
                pending.append(cell)
    return distances


def construction_certificate(case):
    """Evaluator-only structural facts; this function is never used in packets."""
    case = validate_case(case)
    meta = case["private_metadata"]
    if meta.get("family") != "fork_v019":
        raise ValueError("construction certificate requires a v0.19 fork case")
    launch, focal = meta["launch_depot"], meta["focal_stations"]
    from_launch = _distances(case["grid"], launch)
    to_goal = _distances(case["grid"], case["goal"])
    food = {tuple(cell) for cell in case["food"]}
    routes = {}
    for route, station in focal.items():
        look_cells = [cell for cell in from_launch
                      if abs(cell[0] - station[0]) + abs(cell[1] - station[1]) <= case["sensor_radius"]]
        first_distance = min(from_launch[cell] for cell in look_cells)
        routes[route] = {
            "station": copy.deepcopy(station),
            "launch_to_station_moves": from_launch[tuple(station)],
            "station_to_goal_moves": to_goal[tuple(station)],
            "first_sensor_distance_from_launch": first_distance,
            "first_sensor_cells": [list(cell) for cell in sorted(look_cells)
                                   if from_launch[cell] == first_distance],
            "first_look_round_trip_movement_cost": 2 * first_distance * 100,
            "first_look_return_exceeds_capacity_without_fees": 2 * first_distance * 100 > case["capacity"],
            "station_food": tuple(station) in food,
            "station_arrival_reserve_with_two_full_batches": case["capacity"] - 800 - 2 * case["decision_fee"],
            "goal_arrival_reserve_with_native_four_command_batches": 280,
        }
    return {
        "launch": copy.deepcopy(launch), "goal": copy.deepcopy(case["goal"]), "routes": routes,
        "launch_food": tuple(launch) in food,
        "public_depots_are_food": all(tuple(cell) in food for cell in meta["public_depots"]),
        "lower_guide_shortcut_blocked": all(case["grid"][8][x] == "#" for x in (32, 33)),
        "launch_to_goal_moves": from_launch[tuple(case["goal"])],
        "exactly_one_focal_has_food": sum(tuple(cell) in food for cell in focal.values()) == 1,
        "test_food_only_at_focals": all(x <= 34 or [x, y] in focal.values() for x, y in food),
        "prefix_commands": [list(batch) for batch in PREFIX_BATCHES],
        "prefix_ticks": sum(map(len, PREFIX_BATCHES)), "prefix_paid_cycles": len(PREFIX_BATCHES),
        "introductory_occupancy": copy.deepcopy(meta["introductory_occupancy"]),
        "scope": "Engineered construction facts, not a calibrated probability population or a policy success claim.",
    }
