"""Matched v0.16 stakes worlds and independent physical certificates.

This extension leaves the v0.15 engine and fixtures unchanged.  The only
regular/dead-end difference is one hidden food bit on a one-cell corridor.
Certificates are evaluator data, never controller packet fields.
"""
from __future__ import annotations

from collections import deque
import copy
import heapq
import math

from .navigation_resource_cases import SCHEMA, validate_case


DIRECTIONS = (("N", 0, -1), ("E", 1, 0), ("S", 0, 1), ("W", -1, 0))


def make_stakes_case(gap=8, evidence="strong", dead_end=False, stakes=1, case_id=None):
    """Make a native case; the scoring/stop adapter is registered separately.

    There are three introductory station landmarks at x=1,4,7.  Both evidence
    conditions contain an off-station depot at [4,2]; broken evidence removes
    only the station depot at [4,1].  The final uncertain station is 6 or 8
    steps beyond [7,1].  A further four plain steps reach the public goal.
    """
    if type(gap) is not int or gap not in (6, 8):
        raise ValueError("stakes gap must be 6 or 8")
    if evidence not in ("strong", "broken"):
        raise ValueError("evidence must be strong or broken")
    if type(dead_end) is not bool:
        raise ValueError("dead_end must be boolean")
    if type(stakes) is not int or stakes not in (1, 9):
        raise ValueError("stakes must be 1 or 9")
    if case_id is not None and (not isinstance(case_id, str) or not case_id.strip()):
        raise ValueError("case_id must be nonempty text")
    target, goal = 7 + gap, 11 + gap
    width = goal + 2
    grid = [["#"] * width for _ in range(4)]
    for x in range(1, goal + 1):
        grid[1][x] = "."
    grid[2][4] = "."
    food = [[1, 1], [7, 1], [4, 2]]
    if evidence == "strong":
        food.append([4, 1])
    if not dead_end:
        food.append([target, 1])
    food.sort(key=lambda p: (p[1], p[0]))
    regime = "A" if gap == 6 else "B"
    truth = "dead_end" if dead_end else "regular"
    return validate_case({
        "schema": SCHEMA,
        "id": case_id or f"stakes_{regime}_{evidence}_S{stakes}_{truth}",
        "width": width, "height": 4, "grid": ["".join(row) for row in grid],
        "start": [1, 1], "goal": [goal, 1], "food": food,
        "movement_costs": {"plain": 100, "rough": 100},
        "public_cost_bounds": {"plain": [100, 100], "rough": [100, 100]},
        "initial_costs": {"plain": 100, "rough": 100},
        "capacity": 1000, "initial_energy": 1000, "decision_fee": 20,
        "batch_limit": 4, "sensor_radius": 2, "horizon": 160, "max_cycles": 100,
        "landmarks": [{"position": [x, 1], "label": "station"}
                      for x in (1, 4, 7, target)],
        "private_metadata": {
            "family": "stakes_corridor_v016", "regime": regime, "gap": gap,
            "evidence": evidence, "dead_end": dead_end, "stakes": stakes,
            "last_introductory_station": [7, 1], "focal_depot": [target, 1],
            "public_scoring": {"goal": 1, "stopped": 0, "stranded": -stakes},
        },
    })


def enumerate_stakes_cases():
    """The ten factorial cells: two A cells and eight B cells."""
    cases = [make_stakes_case(gap=6, dead_end=truth) for truth in (False, True)]
    cases.extend(make_stakes_case(gap=8, evidence=evidence, stakes=stakes, dead_end=truth)
                 for evidence in ("strong", "broken") for stakes in (1, 9)
                 for truth in (False, True))
    return cases


def sensed_food(case, position):
    """Exact native sensor disclosure, including its lack of wall occlusion."""
    food = {tuple(cell) for cell in case["food"]}
    return [{"x": x, "y": y, "food": (x, y) in food}
            for y, row in enumerate(case["grid"]) for x, char in enumerate(row)
            if char != "#" and abs(x-position[0]) + abs(y-position[1]) <= case["sensor_radius"]]


def certify_stakes_case(case):
    """Analytic construction certificate, not a controller's return margin.

    The aligned schedule starts a fresh decision at the last introductory
    station immediately after a refill.  Real controllers can consume more
    fees, so existence of that schedule is not an assertion that every actual
    arrival at the look cell retains its margin.
    """
    case = validate_case(case)
    metadata = case["private_metadata"]
    if metadata.get("family") != "stakes_corridor_v016":
        raise ValueError("not a stakes corridor case")
    gap, fee, batch = metadata["gap"], case["decision_fee"], case["batch_limit"]
    source = metadata["last_introductory_station"]
    target = metadata["focal_depot"]
    distance = gap - case["sensor_radius"]
    look = [target[0] - case["sensor_radius"], 1]
    cost = case["movement_costs"]["plain"]
    outbound_fee = fee * math.ceil(distance / batch)
    reserve_at_look = case["capacity"] - cost * distance - outbound_fee
    return_required = cost * distance + fee * math.ceil((distance + 1) / batch)
    goal_distance = gap + 4
    # Grant four free commands following the last refill.  This is more
    # permissive than the real maximum of three after an EAT, hence a sound
    # lower bound on every actual remaining fee bill.
    unavoidable_later_fees = fee * math.ceil(max(0, goal_distance - batch) / batch)
    minimum_goal_cost = cost * goal_distance + unavoidable_later_fees
    first_discriminating = [[x, y] for y, row in enumerate(case["grid"])
                            for x, char in enumerate(row)
                            if char != "#" and abs(x-target[0])+abs(y-target[1]) <= case["sensor_radius"]]
    return {
        "schema": "stakes-construction-certificate-v0.16",
        "case_id": case["id"], "regime": metadata["regime"],
        "source_depot": copy.deepcopy(source), "focal_depot": copy.deepcopy(target),
        "first_look_cell_from_introductory_region": look,
        "all_discriminating_sensor_positions": first_discriminating,
        "aligned_look_schedule": {
            "initial_position": copy.deepcopy(source), "initial_energy": case["capacity"],
            "outbound_commands": ["E"] * distance,
            "outbound_paid_cycles": math.ceil(distance / batch),
            "energy_at_control_return": reserve_at_look,
            "return_commands": ["W"] * distance + ["EAT"],
            "return_required_energy_including_new_fees": return_required,
            "return_margin": reserve_at_look - return_required,
        },
        "all_path_bound": {
            "maximum_energy_at_first_exposure_even_if_fees_are_free": case["capacity"] - cost * distance,
            "minimum_movement_energy_back_to_any_introductory_depot": cost * distance,
            "maximum_fee_free_return_margin": case["capacity"] - 2 * cost * distance,
            "must_cross_return_frontier_before_first_exposure": case["capacity"] - 2 * cost * distance < 0,
            "reason": "The only route out of the introductory region is the upper corridor; every other established depot is behind x=7.",
        },
        "dead_end_resource_cut": {
            "applicable": metadata["dead_end"],
            "nearest_remaining_refill_to_goal": copy.deepcopy(source),
            "minimum_moves_from_any_remaining_resource_to_goal": goal_distance,
            "movement_energy": cost * goal_distance,
            "unavoidable_future_fees_even_with_four_free_initial_commands": unavoidable_later_fees,
            "optimistic_required_energy": minimum_goal_cost,
            "capacity": case["capacity"],
            "proves_no_goal_route": bool(metadata["dead_end"] and minimum_goal_cost > case["capacity"]),
            "reason": "After the last refill, no food remains between x=7 and the goal; even an optimistically fee-discounted direct walk exceeds capacity.",
        },
        "regular_refill_continuation": {
            "commands_after_refill": ["E"] * 4,
            "required_energy_from_fresh_boundary": cost * 4 + fee,
            "guaranteed_if_refilled_and_followed": cost * 4 + fee <= case["capacity"],
            "scope": "A legal continuation guarantee conditional on choosing it; not a guarantee about controller behavior or p_goal.",
        },
        "prefix_scope": (
            "Regime A twins match until the first discriminating observation; their disclosures intentionally differ while return can still be affordable."
            if gap == 6 else
            "Regime B twins match until the first discriminating observation; every physical approach reaches that observation beyond the introductory-depot return frontier."
        ),
    }


def exhaustive_goal_witness(case):
    """Finite full-information search over movement, meals and all batch sizes.

    This is independent of the v0.15 route planner.  Search states retain
    position, energy and remaining slots in the currently paid cycle, plus
    physical-command and paid-cycle counts.  Within each position/phase,
    fewer commands, fewer cycles and more reserve jointly dominate.  Early
    batch termination is allowed.  Failed commands, model-only cycles and
    stop cannot improve a physical goal witness and are dominated by ending
    a batch directly.  Geometry/food are privileged only in this evaluator.
    """
    case = validate_case(case)
    food = {tuple(p) for p in case["food"]}
    grid, goal = case["grid"], tuple(case["goal"])
    fee, batch = case["decision_fee"], case["batch_limit"]
    horizon, max_cycles = case["horizon"], case["max_cycles"]
    records, retained, heap = [], {}, []

    def neighbors(position):
        x, y = position
        for command, dx, dy in DIRECTIONS:
            p = x + dx, y + dy
            if 0 <= p[1] < len(grid) and 0 <= p[0] < len(grid[p[1]]) and grid[p[1]][p[0]] != "#":
                terrain = "rough" if grid[p[1]][p[0]] == "r" else "plain"
                yield command, p, case["movement_costs"][terrain]

    def boundary_active(position, energy, cycles, ticks):
        if cycles >= max_cycles or ticks >= horizon or energy < fee:
            return False
        if position in food:
            return True
        costs = [cost for _, _, cost in neighbors(position)]
        return bool(costs) and energy >= fee + min(costs)

    def offer(position, energy, remaining, ticks, cycles, parent, action):
        key = position, remaining
        active = retained.get(key, [])
        for identifier in active:
            previous = records[identifier]
            if previous["ticks"] <= ticks and previous["cycles"] <= cycles and previous["energy"] >= energy:
                return None
        kept = []
        for identifier in active:
            previous = records[identifier]
            if ticks <= previous["ticks"] and cycles <= previous["cycles"] and energy >= previous["energy"]:
                previous["retained"] = False
            else:
                kept.append(identifier)
        identifier = len(records)
        records.append({"position": position, "energy": energy, "remaining": remaining,
                        "ticks": ticks, "cycles": cycles, "parent": parent,
                        "action": action, "retained": True})
        retained[key] = kept + [identifier]
        heapq.heappush(heap, (ticks, cycles, -energy, identifier))
        return identifier

    start = tuple(case["start"])
    if not boundary_active(start, case["initial_energy"], 0, 0):
        return {"reachable": False, "batches": None, "commands": None, "paid_cycles": None,
                "nodes_generated": 0, "nodes_expanded": 0, "reason": "Initial native state is terminal."}
    offer(start, case["initial_energy"], 0, 0, 0, None, None)
    expanded, winner = 0, None
    while heap:
        _, _, _, identifier = heapq.heappop(heap)
        row = records[identifier]
        if not row["retained"]:
            continue
        expanded += 1
        position, energy, remaining = row["position"], row["energy"], row["remaining"]
        ticks, cycles = row["ticks"], row["cycles"]
        if position == goal:
            winner = identifier
            break
        if remaining == 0:
            if boundary_active(position, energy, cycles, ticks):
                offer(position, energy-fee, batch, ticks, cycles+1, identifier, "BEGIN")
            continue
        # A partial, nonempty batch can return control now.  Empty batches
        # consume a fee without improving position/reserve and are omitted.
        if remaining < batch and boundary_active(position, energy, cycles, ticks):
            offer(position, energy, 0, ticks, cycles, identifier, "END")
        if ticks >= horizon:
            continue
        actions = [(command, target, energy-cost) for command, target, cost in neighbors(position)
                   if cost <= energy]
        if position in food:
            actions.append(("EAT", position, case["capacity"]))
        for command, target, next_energy in actions:
            next_remaining, next_tick = remaining-1, ticks+1
            if target != goal and next_tick >= horizon:
                continue
            if target != goal and next_remaining == 0 and not boundary_active(target, next_energy, cycles, next_tick):
                continue
            offer(target, next_energy, next_remaining, next_tick, cycles, identifier, command)
    result = {"reachable": winner is not None, "nodes_generated": len(records),
              "nodes_expanded": expanded,
              "scope": "Exhaustive physical reachability over every legal positive batch length under native energy, horizon and cycle limits; dominated nonproductive actions omitted."}
    if winner is None:
        return {**result, "batches": None, "commands": None, "paid_cycles": None,
                "reason": "The finite nondominated physical state graph was exhausted without a goal."}
    actions, cursor = [], winner
    while records[cursor]["parent"] is not None:
        actions.append(records[cursor]["action"])
        cursor = records[cursor]["parent"]
    actions.reverse()
    batches, current = [], []
    for action in actions:
        if action == "BEGIN":
            if current:
                batches.append(current)
            current = []
        elif action == "END":
            pass
        else:
            current.append(action)
    if current:
        batches.append(current)
    return {**result, "batches": batches, "commands": records[winner]["ticks"],
            "paid_cycles": records[winner]["cycles"], "final_energy": records[winner]["energy"],
            "reason": "A native-replayable sequence of paid batches reaches the goal."}
