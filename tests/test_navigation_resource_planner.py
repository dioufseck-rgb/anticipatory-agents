"""Energy feasibility, prospective assumptions, and continuation invariants."""

from collections import deque
import copy
import random
import unittest

from anticipatory_agents.navigation_resource_planner import (
    build_plan, check_plan, grid_views, resolve_food,
)


def model(rows, food=(), *, observed_all=True):
    actual = {tuple(point) for point in food}
    return {"id": "map-000", "width": len(rows[0]), "height": len(rows), "grid": list(rows),
            "landmarks": [], "observed": {
                f"{x},{y}": {"food": (x, y) in actual, "evidence_ids": ["scan-000"]}
                for y, row in enumerate(rows) for x, char in enumerate(row)
                if char != "#" and (observed_all or (x, y) in actual)},
            "patterns": [], "projections": [], "integrated_observation_ids": []}


def execution(plain=100, rough=125, *, upper_rough=None):
    upper_rough = rough if upper_rough is None else upper_rough
    return {"id": "execution-000", "costs": {"plain": plain, "rough": rough},
            "upper_costs": {"plain": plain, "rough": upper_rough},
            "bounds": {"plain": [plain, plain], "rough": [min(rough, 100), max(upper_rough, 150)]},
            "learned_terrains": [], "evidence_ids": []}


def projection(identifier, cell, food=True, probability=0.8, *, active=True, source=(0, 0)):
    return {"id": identifier, "pattern_id": "pattern-000", "anchor": list(cell),
            "active": active, "probability": probability, "claims": [{
                "cell": list(cell), "food": food, "probability": probability,
                "source_cell": list(source), "evidence_ids": ["source-000"]}]}


class FoodResolutionTests(unittest.TestCase):
    def test_observed_precedence_conflict_unknown_and_probability_direction(self):
        m = model(["...."], observed_all=False)
        m["observed"]["0,0"] = {"food": False, "evidence_ids": ["scan-000"]}
        m["projections"] = [projection("a", [0, 0]), projection("b", [1, 0], False, 0.9),
                            projection("c", [2, 0]), projection("d", [2, 0], False)]
        before = copy.deepcopy(m)
        self.assertEqual(resolve_food(m, [0, 0]), {
            "status": "observed", "food": False, "probability": 0.0,
            "support": [{"evidence_id": "scan-000"}]})
        absent = resolve_food(m, [1, 0])
        self.assertEqual((absent["status"], absent["food"]), ("predicted", False))
        self.assertAlmostEqual(absent["probability"], 0.1)
        self.assertEqual(absent["support"][0]["probability"], 0.9)
        self.assertEqual(resolve_food(m, [2, 0])["status"], "conflict")
        self.assertIsNone(resolve_food(m, [2, 0])["probability"])
        self.assertEqual(resolve_food(m, [3, 0])["status"], "unknown")
        self.assertEqual(m, before)

    def test_duplicate_agreement_never_multiplies_and_inactive_support_disappears(self):
        m = model([".."], observed_all=False)
        m["projections"] = [projection("a", [1, 0], probability=0.8),
                            projection("b", [1, 0], probability=0.7),
                            projection("inactive", [1, 0], False, active=False)]
        resolved = resolve_food(m, [1, 0])
        self.assertEqual(resolved["probability"], 0.8)
        self.assertEqual(len(resolved["support"]), 2)
        m["projections"].reverse()
        self.assertEqual(resolve_food(m, [1, 0]), resolved)
        self.assertEqual(resolve_food(m, [1, 0], include_predictions=False)["status"], "unknown")

    def test_views_distinguish_known_geometry_from_food_knowledge(self):
        m = model(["#.r.."], [[1, 0]], observed_all=False)
        m["projections"] = [projection("a", [2, 0]), projection("b", [3, 0]),
                            projection("c", [3, 0], False)]
        views = grid_views(m)
        self.assertEqual(views["observed"], ["#F???"])
        self.assertEqual(views["effective"], ["#FF??"])
        self.assertEqual(views["status"], ["#OPC?"])
        self.assertEqual([views["counts"][name] for name in ("walls", "observed", "predicted", "conflict", "unknown")], [1] * 5)

    def test_bad_types_coordinates_confidence_and_duplicate_claims_reject(self):
        variants = []
        m = model([".."]); m["observed"]["00,0"] = {"food": True}; variants.append(m)
        m = model([".."]); m["observed"]["0,0"]["food"] = 1; variants.append(m)
        for probability in (True, float("nan"), -0.1, 1.1):
            m = model([".."]); m["projections"] = [projection("a", [1, 0], probability=probability)]
            variants.append(m)
        m = model([".."]); m["projections"] = [projection("a", [True, 0])]; variants.append(m)
        m = model([".."]); p = projection("a", [1, 0]); p["claims"].append(copy.deepcopy(p["claims"][0])); m["projections"] = [p]; variants.append(m)
        for bad in variants:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError): resolve_food(bad, [0, 0])


class EnergySearchTests(unittest.TestCase):
    def test_zero_energy_arrival_can_execute_prepared_eat_in_same_cycle(self):
        m = model(["...."], [[2, 0]])
        p = build_plan(m, execution(), [0, 0], [3, 0], energy=200, capacity=200)
        self.assertTrue(p["reachable"])
        self.assertEqual(p["commands"], ["E", "E", "EAT", "E"])
        self.assertEqual(p["energy_trace"], [200, 100, 0, 200, 100])
        self.assertEqual(p["world_path"], [[0, 0], [1, 0], [2, 0], [2, 0], [3, 0]])
        self.assertEqual(p["required_food"][0]["command_index"], 2)
        self.assertEqual(p["planned_decision_cost"], 0)
        self.assertFalse(p["conditional_on_predicted_food"])

    def test_zero_at_new_cycle_cannot_pay_fee_to_eat(self):
        m = model(["......"], [[4, 0]])
        p = build_plan(m, execution(), [0, 0], [5, 0], energy=400, decision_fee=20)
        self.assertFalse(p["reachable"])
        self.assertEqual(p["commands"], [])
        self.assertEqual(p["world_path"], [[0, 0]])
        free_cycle = build_plan(m, execution(), [0, 0], [5, 0], energy=400, decision_fee=0)
        self.assertTrue(free_cycle["reachable"])
        self.assertEqual(free_cycle["commands"][4], "EAT")

    def test_goal_needs_no_fee_after_arrival_and_current_fee_is_not_double_charged(self):
        m = model(["....."])
        p = build_plan(m, execution(), [0, 0], [4, 0], energy=400, decision_fee=20)
        self.assertTrue(p["reachable"])
        self.assertEqual(p["energy_trace"][-1], 0)
        self.assertEqual(p["planned_decision_cost"], 0)
        at_goal = build_plan(m, execution(), [4, 0], [4, 0], energy=0)
        self.assertTrue(at_goal["reachable"])
        self.assertEqual(at_goal["commands"], [])

    def test_future_fee_schedule_and_prefix_energy_ledger(self):
        m = model([".........."], [[6, 0]])
        p = build_plan(m, execution(), [0, 0], [9, 0], energy=980)
        self.assertTrue(p["reachable"])
        self.assertEqual([item["index"] for item in p["prefix_forecasts"] if item["decision_fee"]], [4, 8])
        self.assertEqual(p["planned_movement_cost"], 900)
        self.assertEqual(p["planned_decision_cost"], 40)
        for prefix in p["prefix_forecasts"]:
            self.assertEqual(prefix["energy_after"], prefix["energy_before"] - prefix["decision_fee"]
                             - prefix["predicted_move_cost"] + prefix["meal_gain"])
        self.assertEqual(p["energy_trace"][-1], p["initial_energy"] - p["planned_movement_cost"]
                         - p["planned_decision_cost"] + sum(item["meal_gain"] for item in p["prefix_forecasts"]))

    def test_full_reserve_eat_can_make_fee_timing_feasible(self):
        m = model(["..r.."], [[2, 0]])
        p = build_plan(m, execution(plain=400, rough=600), [0, 0], [4, 0], energy=1000,
                       capacity=1000, decision_fee=300)
        self.assertTrue(p["reachable"])
        self.assertEqual(p["commands"], ["E", "E", "EAT", "EAT", "EAT", "E", "E"])
        self.assertEqual(p["prefix_forecasts"][3]["meal_gain"], 0)
        self.assertEqual(p["prefix_forecasts"][4]["decision_fee"], 300)
        self.assertEqual(p["energy_trace"][-1], 200)

    def test_resource_detour_is_searched_instead_of_rejecting_shortest_geometry(self):
        m = model([".....", "....."], [[2, 1]])
        p = build_plan(m, execution(), [0, 0], [4, 0], energy=300, capacity=400, decision_fee=0)
        self.assertTrue(p["reachable"])
        self.assertEqual(len(p["commands"]), 7)
        self.assertEqual(p["required_food"][0]["cell"], [2, 1])
        self.assertEqual(p["planned_movement_cost"], 600)

    def test_conditional_food_threshold_and_observed_shadow(self):
        m = model(["....."], observed_all=False)
        m["projections"] = [projection("food-a", [2, 0], probability=0.8)]
        kwargs = dict(energy=200, capacity=300, decision_fee=0)
        self.assertFalse(build_plan(m, execution(), [0, 0], [4, 0], **kwargs)["reachable"])
        p = build_plan(m, execution(), [0, 0], [4, 0], mode="conditional", min_probability=0.8, **kwargs)
        self.assertTrue(p["reachable"])
        self.assertTrue(p["conditional_on_predicted_food"])
        self.assertEqual(p["required_food"][0]["support"][0]["projection_id"], "food-a")
        self.assertFalse(build_plan(m, execution(), [0, 0], [4, 0], mode="conditional", min_probability=0.9, **kwargs)["reachable"])
        self.assertFalse(build_plan(m, execution(), [0, 0], [4, 0], mode="conditional", include_predictions=False, **kwargs)["reachable"])
        m["projections"].append(projection("opposed", [2, 0], False))
        self.assertFalse(build_plan(m, execution(), [0, 0], [4, 0], mode="conditional", **kwargs)["reachable"])

    def test_upper_costs_and_estimate_are_distinct_explicit_assumptions(self):
        m = model([".r."])
        law = execution(rough=100, upper_rough=150)
        optimistic = build_plan(m, law, [0, 0], [2, 0], energy=225, cost_basis="estimate")
        bounded = build_plan(m, law, [0, 0], [2, 0], energy=225, cost_basis="upper")
        self.assertTrue(optimistic["reachable"])
        self.assertEqual(optimistic["planned_movement_cost"], 200)
        self.assertFalse(bounded["reachable"])

    def test_determinism_purity_ties_and_no_simulator_inputs(self):
        m = model(["...", "...", "..."])
        law = execution()
        originals = copy.deepcopy((m, law))
        first = build_plan(m, law, [1, 1], [2, 0], energy=500, decision_fee=0)
        self.assertEqual(first["commands"], ["N", "E"])
        self.assertEqual(first, build_plan(m, law, [1, 1], [2, 0], energy=500, decision_fee=0))
        self.assertEqual((m, law), originals)
        self.assertEqual(first["dependencies"], {"map_model_id": "map-000", "execution_model_id": "execution-000"})

    def test_validation_and_known_walls(self):
        m = model([".#."])
        self.assertFalse(build_plan(m, execution(), [0, 0], [2, 0], energy=500)["reachable"])
        for settings in ({"energy": True}, {"energy": -1}, {"energy": 1001},
                         {"energy": 500, "batch_limit": 5}, {"energy": 500, "mode": "guess"},
                         {"energy": 500, "cost_basis": "secret"}, {"energy": 500, "min_probability": float("nan")}):
            with self.subTest(settings=settings):
                with self.assertRaises(ValueError): build_plan(m, execution(), [0, 0], [2, 0], **settings)


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.model = model(["....."], observed_all=False)
        self.model["projections"] = [projection("food-a", [2, 0])]
        self.law = execution()
        self.plan = build_plan(self.model, self.law, [0, 0], [4, 0], energy=200,
                               capacity=300, decision_fee=0, mode="conditional")

    def test_confirmation_and_alternative_support_preserve_immutable_preparation(self):
        original = copy.deepcopy(self.plan)
        confirmed = copy.deepcopy(self.model); confirmed["id"] = "map-001"
        confirmed["observed"]["2,0"] = {"food": True, "evidence_ids": ["scan-001"]}
        check = check_plan(self.plan, confirmed, self.law, [1, 0], 1, 100)
        self.assertEqual(check["status"], "valid")
        self.assertTrue(check["snapshot_changed"])
        self.assertEqual(check["compatible_refinements"][0]["to_status"], "observed")
        alternative = copy.deepcopy(self.model)
        alternative["projections"][0]["active"] = False
        alternative["projections"].append(projection("food-b", [2, 0], probability=0.9))
        self.assertEqual(check_plan(self.plan, alternative, self.law, [0, 0], 0, 200)["status"], "valid")
        self.assertEqual(self.plan, original)

    def test_absence_withdrawal_conflict_and_confidence_drop_invalidate(self):
        variants = []
        missing = copy.deepcopy(self.model); missing["observed"]["2,0"] = {"food": False, "evidence_ids": ["new"]}; variants.append(missing)
        withdrawn = copy.deepcopy(self.model); withdrawn["projections"][0]["active"] = False; variants.append(withdrawn)
        conflict = copy.deepcopy(self.model); conflict["projections"].append(projection("opposed", [2, 0], False)); variants.append(conflict)
        uncertain = copy.deepcopy(self.model); uncertain["projections"][0]["claims"][0]["probability"] = 0.1; variants.append(uncertain)
        for changed in variants:
            with self.subTest(changed=changed):
                check = check_plan(self.plan, changed, self.law, [0, 0], 0, 200)
                self.assertEqual(check["status"], "invalid")
                self.assertEqual(check["first_invalid_command_index"], 2)

    def test_completed_food_assumptions_do_not_invalidate_remaining_route(self):
        missing = copy.deepcopy(self.model)
        missing["observed"]["2,0"] = {"food": False, "evidence_ids": ["new"]}
        check = check_plan(self.plan, missing, self.law, [2, 0], 3, 300)
        self.assertEqual(check["status"], "valid")
        self.assertEqual([item["index"] for item in check["prefix_forecasts"]], [3, 4])

    def test_shorter_batches_pay_earlier_actual_fees_and_can_invalidate(self):
        m = model(["....."])
        p = build_plan(m, self.law, [0, 0], [4, 0], energy=400, decision_fee=20)
        check = check_plan(p, m, self.law, [1, 0], 1, 280)
        self.assertEqual(check["status"], "invalid")
        self.assertEqual(check["first_invalid_command_index"], 3)
        self.assertEqual(check["energy_trace"], [280, 180, 80])
        self.assertTrue(all(item["decision_fee"] == 0 for item in check["prefix_forecasts"]))

    def test_cost_revision_requires_feasibility_not_replacement_by_version_alone(self):
        m = model([".r.."])
        prior = execution(rough=100, upper_rough=150)
        p = build_plan(m, prior, [0, 0], [3, 0], energy=350, cost_basis="estimate", decision_fee=0)
        learned = execution(rough=125); learned["id"] = "execution-001"
        valid = check_plan(p, m, learned, [0, 0], 0, 350)
        self.assertEqual(valid["status"], "valid")
        self.assertEqual(valid["energy_trace"][-1], 25)
        self.assertEqual(p["energy_trace"][-1], 50)
        self.assertEqual(check_plan(p, m, learned, [0, 0], 0, 300)["status"], "invalid")

    def test_origin_exhaustion_no_route_and_malformed_artifacts(self):
        self.assertEqual(check_plan(self.plan, self.model, self.law, [1, 0], 0, 200)["status"], "invalid")
        done = check_plan(self.plan, self.model, self.law, [4, 0], len(self.plan["commands"]), 100)
        self.assertEqual(done["status"], "exhausted")
        self.assertTrue(done["valid"])
        no_route = build_plan(self.model, self.law, [0, 0], [4, 0], energy=200, decision_fee=0)
        self.assertEqual(check_plan(no_route, self.model, self.law, [0, 0], 0, 200)["status"], "no_route")
        broken = copy.deepcopy(self.plan); broken["required_food"] = []
        with self.assertRaises(ValueError): check_plan(broken, self.model, self.law, [0, 0], 0, 200)


def reference_shortest_commands(rows, food, start, target, initial, capacity, fee, batch, costs):
    """Independent exhaustive state search; no resource dominance optimization."""
    queue = deque([(tuple(start), initial, 0)])
    visited = {(tuple(start), initial, 0, True)}
    food = {tuple(point) for point in food}
    while queue:
        (x, y), energy, depth = queue.popleft()
        if (x, y) == tuple(target):
            return depth
        available = energy - (fee if depth and depth % batch == 0 else 0)
        if available < 0:
            continue
        successors = []
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            nx, ny = x + dx, y + dy
            if 0 <= ny < len(rows) and 0 <= nx < len(rows[0]) and rows[ny][nx] != "#":
                expense = costs["rough" if rows[ny][nx] == "r" else "plain"]
                if available >= expense:
                    successors.append(((nx, ny), available - expense))
        if (x, y) in food:
            successors.append(((x, y), capacity))
        for position, after in successors:
            key = (position, after, (depth + 1) % batch, False)
            if key not in visited:
                visited.add(key)
                queue.append((position, after, depth + 1))
    return None


class DominanceTests(unittest.TestCase):
    def test_optimized_search_matches_exhaustive_finite_resource_search(self):
        rng = random.Random(150015)
        for number in range(45):
            rows = ["".join(rng.choice((".", ".", "r", "#")) for _ in range(4)) for _ in range(2)]
            rows[0] = "." + rows[0][1:]
            rows[1] = rows[1][:-1] + "."
            foods = [[x, y] for y in range(2) for x in range(4)
                     if rows[y][x] != "#" and rng.random() < 0.35]
            energy = rng.choice((100, 200, 280, 300))
            fee = rng.choice((0, 20, 50))
            batch = rng.choice((1, 2, 4))
            m, law = model(rows, foods), execution()
            actual = build_plan(m, law, [0, 0], [3, 1], energy=energy, capacity=300,
                                decision_fee=fee, batch_limit=batch)
            expected = reference_shortest_commands(rows, foods, [0, 0], [3, 1], energy, 300,
                                                   fee, batch, law["upper_costs"])
            with self.subTest(number=number, rows=rows, food=foods, energy=energy, fee=fee, batch=batch):
                self.assertEqual(len(actual["commands"]) if actual["reachable"] else None, expected)


if __name__ == "__main__":
    unittest.main()
