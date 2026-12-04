"""Predeclared deterministic controls using the native v0.15 physics.

Public policies receive only native public packets from their own trajectories.
The separately named oracle is privileged: full food and cost truth may choose
its commands, but every command and fee still executes in the native adapter.
Its successful run is a feasibility witness. Failure is not a proof that every
legal shorter-batch schedule is infeasible.
"""
from __future__ import annotations

import argparse
from collections import deque
import copy
import json
from pathlib import Path

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_cases import SCHEMA, make_case, validate_case
from anticipatory_agents.navigation_resource_planner import build_plan


THRESHOLDS = (200, 300, 400, 500, 600)
POLICIES = tuple(f"threshold_{value // 100}" for value in THRESHOLDS) + (
    "opportunistic_1", "opportunistic_4", "observed_resource", "oracle")
DIRECTIONS = (("N", 0, -1), ("E", 1, 0), ("S", 0, 1), ("W", -1, 0))
DELTAS = {command: (dx, dy) for command, dx, dy in DIRECTIONS}


def _key(cell):
    return f"{cell[0]},{cell[1]}"


def _free(grid, cell):
    x, y = cell
    return 0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x] != "#"


def geometric_path(grid, start, target):
    """A deterministic unweighted path using only the public geometry."""
    start, target = tuple(start), tuple(target)
    if not _free(grid, start) or not _free(grid, target):
        return None
    queue = deque([start])
    parents = {start: None}
    while queue:
        point = queue.popleft()
        if point == target:
            commands = []
            while parents[point] is not None:
                prior, command = parents[point]
                commands.append(command)
                point = prior
            return list(reversed(commands))
        for command, dx, dy in DIRECTIONS:
            nxt = point[0] + dx, point[1] + dy
            if nxt not in parents and _free(grid, nxt):
                parents[nxt] = point, command
                queue.append(nxt)
    return None


def _distance(grid, start, target):
    path = geometric_path(grid, start, target)
    return None if path is None else len(path)


def public_models(packet):
    """Apply the packet's pending evidence locally, without hidden state.

    The returned update bundle asks the adapter to perform these same evidence
    operations inside the next charged cycle. This helper never forecasts a
    food location or identifies a terrain law without a movement receipt.
    """
    model = copy.deepcopy(packet["owned_map_model"])
    execution = copy.deepcopy(packet["owned_execution_model"])
    learned = set(execution.get("learned_terrains", []))
    learn = set()
    for receipt in packet["pending_observations"]:
        for cell in receipt["cells"]:
            key = f"{cell['x']},{cell['y']}"
            record = model["observed"].setdefault(key, {"food": cell["food"], "evidence_ids": []})
            if record["food"] != cell["food"]:
                raise ValueError("public receipts contradict persistent food")
            if receipt["id"] not in record["evidence_ids"]:
                record["evidence_ids"].append(receipt["id"])
        if receipt["moved"] and receipt["terrain"] not in learned:
            terrain, value = receipt["terrain"], receipt["movement_cost"]
            execution["costs"][terrain] = execution["upper_costs"][terrain] = value
            learn.add(terrain)
    updates = {"integrate": True, "learn_costs": sorted(learn)}
    return model, execution, updates


def _decision(packet, updates, rationale, **action):
    return {"packet_id": packet["packet_id"], "action": "cycle",
            "rationale": rationale,
            "anticipation": {
                "expected": "Execute the declared deterministic policy with native movement and control costs.",
                "could_refute": "A disclosed resource, expenditure receipt, or terminal outcome contradicts its assumptions."},
            "updates": updates, **action}


def _public_plan(packet, model, execution, start, target, energy):
    return build_plan(model, execution, list(start), list(target), energy=energy,
                      capacity=packet["capacity"], decision_fee=packet["decision_fee"],
                      batch_limit=packet["batch_limit"], mode="observed", cost_basis="upper",
                      include_predictions=False)


def _food_cells(model):
    return sorted((tuple(map(int, key.split(","))) for key, record in model["observed"].items()
                   if record["food"]), key=lambda cell: (cell[1], cell[0]))


def _meal_can_follow(plan, fee, batch_limit):
    """Can a prepared EAT follow arrival, including its batch-boundary fee?"""
    count = len(plan["commands"])
    extra_fee = fee if count and count % batch_limit == 0 else 0
    return plan["energy_trace"][-1] >= extra_fee


def recovery_plan(packet, model, execution, position, energy, *, next_cycle=True):
    """Public-only observed-depot return with a legal prepared final meal."""
    reserve = energy - (packet["decision_fee"] if next_cycle else 0)
    if reserve < 0:
        return None
    choices = []
    for depot in _food_cells(model):
        plan = _public_plan(packet, model, execution, position, depot, reserve)
        if plan["reachable"] and _meal_can_follow(plan, packet["decision_fee"], packet["batch_limit"]):
            choices.append((len(plan["commands"]), depot[1], depot[0], plan))
    return min(choices, key=lambda row: row[:3])[-1] if choices else None


class PublicPolicy:
    """A policy object whose decision interface accepts only a public packet."""

    def __init__(self, name):
        if name not in POLICIES or name == "oracle":
            raise ValueError("unknown public baseline")
        self.name = name
        self.threshold = int(name.rsplit("_", 1)[1]) * 100 if name.startswith("threshold_") else None
        self.cadence = int(name.rsplit("_", 1)[1]) if name.startswith("opportunistic_") else 4
        self.consumed_food = set()
        self.processed_receipts = set()
        self.last_meal_position = None
        self.stop_reason = None
        self.recovery_certificates = []

    def _consume_receipts(self, packet):
        for receipt in packet["pending_observations"]:
            if receipt["id"] in self.processed_receipts:
                continue
            self.processed_receipts.add(receipt["id"])
            if receipt["moved"]:
                self.last_meal_position = None
            if receipt["ate"]:
                self.last_meal_position = tuple(receipt["to"])
                self.consumed_food.add(self.last_meal_position)

    def decide(self, packet):
        if packet["done"]:
            raise ValueError("cannot decide after a terminal packet")
        self._consume_receipts(packet)
        model, execution, updates = public_models(packet)
        if packet["budgets"]["plans_remaining"] <= 0 or packet["cycles_remaining"] <= 1:
            self.stop_reason = "control_budget_exhausted"
            return _decision(packet, {}, "The declared control budget is exhausted.", stop=True)
        if self.name == "observed_resource":
            return self._observed(packet, model, execution, updates)
        return self._reactive(packet, model, updates)

    def _reactive(self, packet, model, updates):
        grid = model["grid"]
        position = tuple(packet["position"])
        goal = tuple(packet["goal"])
        foods = set(_food_cells(model))
        count = min(self.cadence, packet["batch_limit"])
        commands = []
        ate_this_batch = {position} if self.last_meal_position == position else set()
        consumed = set(self.consumed_food)
        # The threshold is evaluated once on the observed reserve at control
        # return. It is held fixed throughout this blind four-command batch.
        # No prospective movement-cost calculation chooses an earlier meal.
        replenishing = self.threshold is not None and packet["energy"] <= self.threshold
        target = None
        if replenishing and foods:
            choices = [(len(path), food[1], food[0], food)
                       for food in foods if (path := geometric_path(grid, position, food)) is not None]
            if choices:
                target = min(choices)[-1]
        for _ in range(count):
            if position == goal:
                break
            may_eat = (self.threshold is None or replenishing)
            if position in foods and position not in ate_this_batch and may_eat:
                commands.append("EAT")
                ate_this_batch.add(position)
                consumed.add(position)
                replenishing = False
                target = None
                continue
            if self.threshold is None:
                # Divert to the nearest disclosed depot not yet consumed;
                # ties use row then column. Goal wins when it is nearer.
                choices = [(len(path), food[1], food[0], food)
                           for food in foods - consumed
                           if (path := geometric_path(grid, position, food)) is not None]
                direct = geometric_path(grid, position, goal)
                nearest = min(choices) if choices else None
                target = nearest[-1] if nearest and (direct is None or nearest[0] <= len(direct)) else goal
            elif not replenishing or target is None:
                target = goal
            path = geometric_path(grid, position, target)
            if not path:
                break
            command = path[0]
            commands.append(command)
            dx, dy = DELTAS[command]
            position = position[0] + dx, position[1] + dy
        if not commands:
            self.stop_reason = "no_geometric_action"
            return _decision(packet, updates, "No geometric action is available under this reactive rule.", stop=True)
        rationale = (f"At this control return, threshold {self.threshold} selects whether to seek disclosed food; "
                     "hold that choice during four prepared commands." if self.threshold is not None else
                     f"Use disclosed food opportunistically, with at most {count} commands before sensing is returned.")
        return _decision(packet, updates, rationale, commands=commands)

    def _observed(self, packet, model, execution, updates):
        position, goal = tuple(packet["position"]), tuple(packet["goal"])
        energy = packet["energy"] - packet["decision_fee"]
        direct = _public_plan(packet, model, execution, position, goal, energy)
        if direct["reachable"]:
            return _decision(packet, updates, "A route to the goal is supported by observed depots and expenditure bounds.",
                             plan={"target": list(goal), "mode": "observed", "cost_basis": "upper"}, execute=4)
        grid = model["grid"]
        radius = packet["sensor_radius"]
        unseen = {(x, y) for y, row in enumerate(grid) for x, char in enumerate(row)
                  if char != "#" and f"{x},{y}" not in model["observed"]}
        max_distance = packet["capacity"] // min(execution["upper_costs"].values())
        candidates = []
        for y, row in enumerate(grid):
            for x, char in enumerate(row):
                point = x, y
                if char == "#" or point == position:
                    continue
                if not any(abs(x - ux) + abs(y - uy) <= radius for ux, uy in unseen):
                    continue
                distance = _distance(grid, position, point)
                goal_distance = _distance(grid, point, goal)
                if distance is not None and goal_distance is not None and distance <= max_distance:
                    candidates.append((goal_distance, distance, y, x, point))
        for _, _, _, _, target in sorted(candidates):
            outbound = _public_plan(packet, model, execution, position, target, energy)
            if not outbound["reachable"]:
                continue
            recovery = recovery_plan(packet, model, execution, target, outbound["energy_trace"][-1])
            if recovery is None:
                continue
            self.recovery_certificates.append({"decision_index": packet["decision_index"],
                "target": list(target), "forecast_reserve": outbound["energy_trace"][-1],
                "fallback": recovery["target"], "fallback_commands": recovery["commands"] + ["EAT"],
                "cost_basis": "upper", "food_evidence": "observed_only"})
            return _decision(packet, updates, "Inspect new food cells while retaining an observed-depot return with a prepared meal.",
                             plan={"target": list(target), "mode": "observed", "cost_basis": "upper"}, execute=4)
        if position in set(_food_cells(model)):
            self.stop_reason = "no_supported_new_exploration_at_observed_depot"
            return _decision(packet, updates, "Stop at an observed depot because further new exploration lacks a supported return.", stop=True)
        recovery = recovery_plan(packet, model, execution, position, packet["energy"])
        if recovery is not None:
            commands = (recovery["commands"] + ["EAT"])[:packet["batch_limit"]]
            return _decision(packet, updates, "Return to an observed depot before stopping; include a prepared meal at arrival.", commands=commands)
        self.stop_reason = "no_established_recovery"
        return _decision(packet, updates, "No supported continuation or observed-depot recovery has been established.", stop=True)


class OraclePolicy:
    """Explicitly privileged full-information planner with four-command cycles."""

    name = "oracle"
    stop_reason = None

    def __init__(self, case):
        self.case = validate_case(case)

    def decide(self, packet):
        model, execution, updates = public_models(packet)
        foods = {tuple(cell) for cell in self.case["food"]}
        model["id"] = "private-oracle-food-reference"
        model["observed"] = {f"{x},{y}": {"food": (x, y) in foods,
                                                   "evidence_ids": ["private-oracle-reference"]}
                             for y, row in enumerate(model["grid"]) for x, char in enumerate(row) if char != "#"}
        model["patterns"], model["projections"] = [], []
        execution["id"] = "private-oracle-expenditure-reference"
        execution["costs"] = copy.deepcopy(self.case["movement_costs"])
        execution["upper_costs"] = copy.deepcopy(self.case["movement_costs"])
        plan = _public_plan(packet, model, execution, packet["position"], packet["goal"],
                            packet["energy"] - packet["decision_fee"])
        if not plan["reachable"]:
            self.stop_reason = "no_full_information_four_command_plan"
            return _decision(packet, updates, "The full-information four-command reference found no route; this is not a universal infeasibility certificate.", stop=True)
        return _decision(packet, updates, "Use private full food and expenditure truth for this separately labeled oracle reference.",
                         commands=plan["commands"][:packet["batch_limit"]])


def run_policy(case, policy_name, *, return_state=False):
    """Run a deterministic policy through native packets and atomic cycles."""
    case = validate_case(case)
    state = agent.new_state(case=case)
    policy = OraclePolicy(case) if policy_name == "oracle" else PublicPolicy(policy_name)
    decisions = []
    while not (public := agent.packet(state))["done"]:
        decision = policy.decide(public)
        state, _ = agent.apply_decision(state, decision)
        decisions.append({"commands": copy.deepcopy(decision.get("commands")),
                          "plan": copy.deepcopy(decision.get("plan")),
                          "execute": decision.get("execute"), "stop": decision.get("stop", False)})
    result = agent.summary(state)
    initial_distance = _distance(case["grid"], case["start"], case["goal"])
    remaining_distance = _distance(case["grid"], state["position"], case["goal"])
    result.update(policy=policy_name, case_id=case["id"], privileged=policy_name == "oracle",
                  threshold=policy.threshold if isinstance(policy, PublicPolicy) else None,
                  cadence=policy.cadence if isinstance(policy, PublicPolicy) else 4,
                  stop_reason=policy.stop_reason, initial_goal_distance=initial_distance,
                  remaining_goal_distance=remaining_distance,
                  progress=None if initial_distance is None or remaining_distance is None else initial_distance - remaining_distance,
                  eating_energy_cost=0, feasible_witness=state["success"] if policy_name == "oracle" else None)
    if policy_name == "oracle":
        result["witness_cycles"] = decisions if state["success"] else None
        result["oracle_scope"] = "Full information; four-command planner cadence. Success certifies a legal route; failure is not universal physical infeasibility."
    if return_state:
        return result, state
    return result


def make_on_path_control(spacing, *, legs=3):
    """Unit-cost, fee-free control where eating on contact needs no forecast."""
    if type(spacing) is not int or not 1 <= spacing <= 30 or type(legs) is not int or not 1 <= legs <= 4:
        raise ValueError("invalid on-path spacing or leg count")
    last = 1 + legs * spacing
    return validate_case({
        "schema": SCHEMA, "id": f"on_path_spacing{spacing}", "width": last + 2, "height": 3,
        "grid": ["#" * (last + 2), "#" + "." * last + "#", "#" * (last + 2)],
        "start": [1, 1], "goal": [last, 1], "food": [[1 + i * spacing, 1] for i in range(legs)],
        "movement_costs": {"plain": 100, "rough": 100},
        "public_cost_bounds": {"plain": [100, 100], "rough": [100, 100]},
        "initial_costs": {"plain": 100, "rough": 100}, "capacity": 1000, "initial_energy": 1000,
        "decision_fee": 0, "batch_limit": 4, "sensor_radius": 2,
        "horizon": 160, "max_cycles": 100, "landmarks": [],
        "private_metadata": {"family": "on_path_control", "spacing": spacing, "legs": legs},
    })


def run_sweep(*, gaps=tuple(range(3, 11)), on_path_spacings=tuple(range(1, 13))):
    """The declared finite deterministic population; no sampling inference."""
    rows, cases = [], []
    for gap in gaps:
        for exception in (False, True):
            case = make_case(gap=gap, exception=exception)
            case_rows = [run_policy(case, name) for name in POLICIES]
            witness = next(row["success"] for row in case_rows if row["policy"] == "oracle")
            for row in case_rows:
                row.update(gap=gap, exception=exception, oracle_feasible_witness=witness,
                           nominal_gap_to_capacity_ratio=gap / 10)
            rows.extend(case_rows)
            cases.append({"case_id": case["id"], "gap": gap, "exception": exception,
                          "oracle_feasible_witness": witness, "actual_rough_cost": 125,
                          "decision_fee": 20, "capacity": 1000, "sensor_radius": 2})
    controls = []
    for spacing in on_path_spacings:
        control = make_on_path_control(spacing)
        for name in ("opportunistic_1", "opportunistic_4", "oracle"):
            row = run_policy(control, name)
            row.update(spacing=spacing, analytic_physical_feasibility=spacing <= 10)
            controls.append(row)
    aggregates = []
    for gap in gaps:
        for policy in POLICIES:
            selected = [row for row in rows if row["gap"] == gap and row["policy"] == policy]
            feasible = [row for row in selected if row["oracle_feasible_witness"]]
            aggregates.append({"gap": gap, "policy": policy, "cases": len(selected),
                "successes": sum(row["success"] for row in selected),
                "oracle_witness_cases": len(feasible),
                "successes_with_oracle_witness": sum(row["success"] for row in feasible),
                "stranded": sum(row["outcome"] == "stranded" for row in selected),
                "stopped": sum(row["outcome"] == "stopped" for row in selected)})
    return {"study": "navigation-v0.15", "protocol": {
        "population": "Deterministic ladder gaps 3..10, regular/exception; no inferential uncertainty estimates.",
        "public_policies": "Each receives only native public packets from its own trajectory.",
        "thresholds_subunits": list(THRESHOLDS), "threshold_cadence": 4,
        "threshold_timing": "Observed reserve at cycle start selects replenishment for the whole blind batch.",
        "opportunistic_cadences": [1, 4], "energy_subunits_per_unit": 100,
        "oracle_scope": "Full-information four-command reference. Only successful native execution certifies feasibility.",
        "on_path_scope": "Zero decision fees and unit movement cost; one-step opportunistic and oracle should match the spacing<=10 bound. Four-step opportunistic may miss disclosed food within a blind batch.",
        "interpretation": "Finite deterministic controls, not an estimated universal value-of-anticipation curve."},
        "cases": cases, "rows": rows, "aggregates": aggregates, "on_path_controls": controls}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_sweep()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "ladder_rollouts": len(result["rows"]),
                      "control_rollouts": len(result["on_path_controls"]),
                      "oracle_witness_cases": sum(case["oracle_feasible_witness"] for case in result["cases"])}))


if __name__ == "__main__":
    main()
