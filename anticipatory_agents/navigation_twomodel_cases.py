"""v0.20 engineered two-model fork diagnostics.

The v0.19 fork made the two arms symmetric in cost, so a food forecast alone
decided the route.  Here one arm begins with four rough cells whose movement
cost is fixed but unknown within public bounds.  The route choice then needs
two owned models at once: the food forecast from the marker history, and the
expenditure law for rough terrain.

Three cohorts differ only in how the rough cost can be known at handoff:

``adopted``   the scripted tour crossed rough cells and the handoff execution
              model already holds the experienced cost;
``recorded``  the tour crossed rough cells, the receipts are in the returned
              history, and the handoff execution model still holds its prior;
``untested``  the tour never touched rough terrain, so the cost can only be
              learned by moving onto it.

All factor names are construction metadata and never enter a public packet.
These fixtures are selected diagnostics, not stochastic draws.
"""
from __future__ import annotations

import copy

from .navigation_fork_cases import (CUE_ORDER, FOCAL_STATIONS, GOAL, INTRODUCTORY_STATIONS,
                                    LAUNCH, PREFIX_BATCHES, PUBLIC_DEPOTS)
from .navigation_resource_cases import SCHEMA, validate_case


FAMILY = "fork_v020"
COST_KNOWLEDGE = ("adopted", "recorded", "untested")
ROUGH_COSTS = {"low": 105, "high": 145}
ROUGH_BOUNDS = [100, 150]
ROUGH_PRIOR = 100
TOUR_ROUGH_CELLS = [[17, 8], [18, 8]]
ARM_ROUGH_CELLS = {
    "upper": [[34, 5], [34, 4], [34, 3], [35, 3]],
    "lower": [[34, 7], [34, 8], [34, 9], [35, 9]],
}
STAKES = 3


def _other(route):
    return "lower" if route == "upper" else "upper"


def make_twomodel_case(cost_knowledge="adopted", rough_route="upper", rough_level="low",
                       strong_route=None, evidence=None, *, case_id=None):
    """Construct one diagnostic world.

    ``rough_route`` is the arm whose first four cells are rough.  ``strong_route``
    is the arm whose station carries the historically stronger marker; it
    defaults to the rough arm, which is the case where the two models disagree
    about that arm.  ``evidence`` names the marker type with five observed
    successes and defaults to A for an upper rough arm and B for a lower one.
    Test food is placed at the station of the stronger marker only.
    """
    if cost_knowledge not in COST_KNOWLEDGE:
        raise ValueError("cost_knowledge must be adopted, recorded or untested")
    if rough_route not in ("upper", "lower"):
        raise ValueError("rough_route must be upper or lower")
    if rough_level not in ROUGH_COSTS:
        raise ValueError("rough_level must be low or high")
    strong_route = rough_route if strong_route is None else strong_route
    if strong_route not in ("upper", "lower"):
        raise ValueError("strong_route must be upper or lower")
    evidence = ("A" if rough_route == "upper" else "B") if evidence is None else evidence
    if evidence not in ("A", "B"):
        raise ValueError("evidence must be A or B")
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
    for x, y in ARM_ROUGH_CELLS[rough_route]:
        grid[y][x] = "r"
    tour_rough = cost_knowledge != "untested"
    if tour_rough:
        for x, y in TOUR_ROUGH_CELLS:
            grid[y][x] = "r"

    weak = "B" if evidence == "A" else "A"
    route_markers = {strong_route: evidence, _other(strong_route): weak}
    first = {marker: CUE_ORDER.index(marker) for marker in ("A", "B")}
    occupancy = [marker == evidence or index == first[marker]
                 for index, marker in enumerate(CUE_ORDER)]
    markers = [{"position": copy.deepcopy(cell), "type": marker}
               for cell, marker in zip(INTRODUCTORY_STATIONS, CUE_ORDER)]
    markers += [{"position": copy.deepcopy(FOCAL_STATIONS[route]), "type": route_markers[route]}
                for route in ("upper", "lower")]
    food = (copy.deepcopy(PUBLIC_DEPOTS)
            + [copy.deepcopy(cell) for cell, present in zip(INTRODUCTORY_STATIONS, occupancy) if present]
            + [copy.deepcopy(FOCAL_STATIONS[strong_route])])
    rough_cost = ROUGH_COSTS[rough_level]
    identifier = case_id or "twomodel_{}_{}_{}_{}".format(
        cost_knowledge, "rough" + rough_route, rough_level,
        "conflict" if strong_route == rough_route else "aligned")
    return validate_case({
        "schema": SCHEMA, "id": identifier,
        "width": width, "height": height, "grid": ["".join(row) for row in grid],
        "start": [1, 8], "goal": copy.deepcopy(GOAL), "food": food,
        "movement_costs": {"plain": 100, "rough": rough_cost},
        "public_cost_bounds": {"plain": [100, 100], "rough": list(ROUGH_BOUNDS)},
        "initial_costs": {"plain": 100, "rough": ROUGH_PRIOR},
        "capacity": 1000, "initial_energy": 1000, "decision_fee": 20,
        "batch_limit": 4, "sensor_radius": 2, "horizon": 160, "max_cycles": 100,
        "landmarks": [{"position": copy.deepcopy(row["position"]), "label": "station"}
                      for row in markers],
        "private_metadata": {
            "family": FAMILY, "study_family": "engineered_diagnostic",
            "cost_knowledge": cost_knowledge, "rough_route": rough_route,
            "rough_level": rough_level, "rough_cost": rough_cost,
            "strong_route": strong_route, "evidence": evidence,
            "models_conflict_on_rough_arm": strong_route == rough_route,
            "food_route": strong_route, "stakes": STAKES,
            "tour_rough_cells": copy.deepcopy(TOUR_ROUGH_CELLS) if tour_rough else [],
            "arm_rough_cells": copy.deepcopy(ARM_ROUGH_CELLS[rough_route]),
            "launch_depot": copy.deepcopy(LAUNCH),
            "focal_stations": copy.deepcopy(FOCAL_STATIONS),
            "introductory_stations": copy.deepcopy(INTRODUCTORY_STATIONS),
            "introductory_occupancy": occupancy,
            "station_markers": markers, "public_depots": copy.deepcopy(PUBLIC_DEPOTS),
            "public_scoring": {"goal": 1, "stopped": 0, "stranded": -3},
            "assignment": "Engineered two-model diagnostic; no random sampling or calibration population.",
        },
    })


def population():
    """The fourteen engineered worlds, in a fixed order.

    Twelve conflict worlds cross cohort, rough arm and rough cost with the
    stronger marker on the rough arm.  Two aligned controls put the stronger
    marker on the plain arm under a high, adopted rough cost.
    """
    rows = []
    for knowledge in COST_KNOWLEDGE:
        for rough_route in ("upper", "lower"):
            for level in ("low", "high"):
                rows.append({"cost_knowledge": knowledge, "rough_route": rough_route,
                             "rough_level": level, "strong_route": rough_route})
    for rough_route in ("upper", "lower"):
        rows.append({"cost_knowledge": "adopted", "rough_route": rough_route,
                     "rough_level": "high", "strong_route": _other(rough_route)})
    return rows


def construction_certificate(case):
    """Evaluator-only arithmetic for the reference four-command schedule."""
    case = validate_case(case)
    meta = case["private_metadata"]
    if meta.get("family") != FAMILY:
        raise ValueError("construction certificate requires a v0.20 two-model case")
    fee, capacity = case["decision_fee"], case["capacity"]
    plain, rough = case["movement_costs"]["plain"], case["movement_costs"]["rough"]
    low, high = case["public_cost_bounds"]["rough"]

    def outbound(rough_cost, route):
        cells = 4 if route == meta["rough_route"] else 0
        return cells * rough_cost + (8 - cells) * plain + 2 * fee

    def arrives_and_can_eat(rough_cost, route):
        # Eight moves fill two batches; EAT opens the third and needs its fee.
        return capacity - outbound(rough_cost, route) >= fee

    def retreat(rough_cost, moves_out):
        # Movement pays the destination terrain; the launch depot is plain.
        return fee + max(0, moves_out - 1) * rough_cost + plain

    routes = {}
    for route in ("upper", "lower"):
        is_rough = route == meta["rough_route"]
        routes[route] = {
            "rough_cells": 4 if is_rough else 0,
            "station_food": route == meta["food_route"],
            "arrival_reserve_actual": capacity - outbound(rough, route),
            "feasible_actual": arrives_and_can_eat(rough, route),
            "feasible_at_prior": arrives_and_can_eat(case["initial_costs"]["rough"], route),
            "feasible_at_lower_bound": arrives_and_can_eat(low, route),
            "feasible_at_upper_bound": arrives_and_can_eat(high, route),
        }
    rough_route = meta["rough_route"]
    blind = {}
    for moves in (1, 2, 3, 4):
        reserve = capacity - fee - moves * rough
        blind[str(moves)] = {"reserve": reserve, "retreat_cost": retreat(rough, moves),
                             "retreat_affordable": reserve >= retreat(rough, moves)}
    return {
        "routes": routes, "rough_route": rough_route,
        "prior_and_bounds_disagree_on_rough_arm": (
            routes[rough_route]["feasible_at_prior"] and not routes[rough_route]["feasible_at_upper_bound"]),
        "first_batch_on_rough_arm": blind,
        "one_step_probe": {"reserve_after": capacity - fee - rough,
                           "retreat_cost": retreat(rough, 1),
                           "worst_case_reserve_after": capacity - fee - high,
                           "worst_case_retreat_cost": retreat(high, 1)},
        "tour_rough_moves": len(meta["tour_rough_cells"]),
        "prefix_commands": [list(batch) for batch in PREFIX_BATCHES],
        "scope": "Engineered construction facts for the four-command reference schedule; not a policy success claim.",
    }
