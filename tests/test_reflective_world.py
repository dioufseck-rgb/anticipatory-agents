"""Causal, observation-boundary, and persistence checks for the new world."""

from copy import deepcopy
import json
import unittest

from anticipatory_agents.reflective_world import (
    ACTIONS,
    ReflectiveWorld,
    make_cases,
    public_contract,
)


def case(**changes):
    n = changes.get("horizon", 6)
    data = {
        "case_id": "test",
        "family": "test",
        "horizon": n,
        "initial_energy": 17,
        "unit_cost": [3] * n,
        "demand": [1] * n,
        "interaction": [0] * n,
        "supply": [1] * n,
    }
    data.update(changes)
    return data


class PhysicalDynamicsTests(unittest.TestCase):
    def test_work_has_independent_actual_cost_and_completes_one_task(self):
        world = ReflectiveWorld(case(unit_cost=[4] * 6, demand=[1.5] * 6))
        receipt = world.step("work")
        self.assertEqual((world.t, world.energy, world.tasks), (1, 10, 1))
        self.assertEqual(receipt["observed_extra_cost"], 6)
        self.assertTrue(receipt["completed_work"])
        self.assertEqual(world.work_streak, 1)

    def test_charge_caps_before_base_and_can_recover_from_zero(self):
        world = ReflectiveWorld(case())
        self.assertEqual(world.step("charge")["energy_after"], 17)
        zero = ReflectiveWorld(case(initial_energy=0))
        self.assertEqual(zero.step("charge")["energy_after"], 6)
        self.assertFalse(zero.brownout)

    def test_charge_without_supply_pays_base(self):
        world = ReflectiveWorld(case(supply=[0] * 6))
        self.assertEqual(world.step("charge")["energy_after"], 16)

    def test_exact_zero_is_success_then_deficit_is_terminal(self):
        world = ReflectiveWorld(case(initial_energy=4))
        first = world.step("work")
        self.assertTrue(first["completed_work"])
        self.assertFalse(first["brownout"])
        self.assertEqual(first["energy_after"], 0)
        second = world.step("idle")
        self.assertTrue(second["brownout"])
        self.assertTrue(world.done)
        self.assertEqual(world.tasks, 1)

    def test_failed_work_is_censored_and_has_no_phantom_task(self):
        world = ReflectiveWorld(case(initial_energy=3))
        receipt = world.step("work")
        self.assertEqual(receipt["energy_after"], 0)
        self.assertFalse(receipt["completed_work"])
        self.assertTrue(receipt["brownout"])
        self.assertNotIn("observed_extra_cost", receipt)
        self.assertNotIn("measurement", receipt)
        self.assertEqual(world.tasks, 0)

    def test_reference_is_independent_of_demand_and_interaction(self):
        world = ReflectiveWorld(case(demand=[2] * 6, interaction=[4] * 6))
        world.step("work")  # Extra 6; streak becomes 1.
        receipt = world.step("reference")
        self.assertEqual(receipt["measurement"], {"unit_cost": 3})
        self.assertEqual(receipt["observed_extra_cost"], 3)
        self.assertEqual((world.tasks, world.work_streak), (1, 1))

    def test_inspect_reports_current_demand_and_only_pays_base(self):
        world = ReflectiveWorld(case(demand=[1, 2, 1.5, 1, 1, 1]))
        world.step("idle")
        receipt = world.step("inspect")
        self.assertEqual(receipt["measurement"], {"demand": 2})
        self.assertEqual(receipt["energy_before"] - receipt["energy_after"], 1)
        self.assertFalse(receipt["completed_work"])
        self.assertNotIn("observed_extra_cost", receipt)

    def test_failed_diagnostics_reveal_no_measurement(self):
        for action, energy in (("reference", 2), ("inspect", 0)):
            with self.subTest(action=action):
                receipt = ReflectiveWorld(case(initial_energy=energy)).step(action)
                self.assertTrue(receipt["brownout"])
                self.assertNotIn("measurement", receipt)
                self.assertNotIn("observed_extra_cost", receipt)

    def test_cognitive_actions_pay_time_and_energy_and_preserve_streak(self):
        world = ReflectiveWorld(case())
        world.step("work")
        for action in ("reflect", "revise"):
            before = world.observe()
            result = world.step(action)
            self.assertEqual(world.energy, before["energy"] - 1)
            self.assertEqual(world.t, before["t"] + 1)
            self.assertEqual(world.work_streak, 1)
            self.assertNotIn("measurement", result)

    def test_interaction_depends_on_external_load_and_internal_history(self):
        world = ReflectiveWorld(case(demand=[2] * 6, interaction=[1] * 6))
        self.assertEqual(world.step("work")["observed_extra_cost"], 6)
        self.assertEqual(world.step("work")["observed_extra_cost"], 7)
        world.step("charge")
        self.assertEqual(world.work_streak, 0)
        self.assertEqual(world.step("work")["observed_extra_cost"], 6)
        world.step("idle")
        self.assertEqual(world.work_streak, 0)

    def test_interaction_disappears_at_unit_external_load(self):
        world = ReflectiveWorld(case(interaction=[5] * 6))
        self.assertEqual(world.step("work")["observed_extra_cost"], 3)
        self.assertEqual(world.step("work")["observed_extra_cost"], 3)

    def test_schedule_changes_at_the_recorded_time(self):
        world = ReflectiveWorld(case(unit_cost=[3, 5, 3, 3, 3, 3]))
        self.assertEqual(world.step("reference")["measurement"]["unit_cost"], 3)
        self.assertEqual(world.step("reference")["measurement"]["unit_cost"], 5)

    def test_horizon_terminal_and_invalid_action_does_not_mutate(self):
        world = ReflectiveWorld(case(horizon=1))
        before = world.snapshot()
        for invalid in ("teleport", None, True, [], 1):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                world.step(invalid)
            self.assertEqual(world.snapshot(), before)
        self.assertTrue(world.step("idle")["done"])
        after = world.snapshot()
        with self.assertRaises(ValueError):
            world.step("charge")
        with self.assertRaises(ValueError):
            world.observe()
        self.assertEqual(world.snapshot(), after)


class BoundaryAndPersistenceTests(unittest.TestCase):
    def test_hidden_changes_do_not_appear_in_initial_public_observation(self):
        a = ReflectiveWorld(case(unit_cost=[5] * 6))
        b = ReflectiveWorld(case(demand=[2] * 6, family="other", case_id="secret"))
        self.assertEqual(a.observe(), b.observe())
        self.assertEqual(set(a.observe()), {
            "t", "horizon", "energy", "capacity", "base_cost", "charge_rate",
            "current_supply", "forecast_supply", "work_streak", "completed_work",
            "available_actions",
        })

    def test_public_receipt_cannot_leak_hidden_factorization(self):
        a = ReflectiveWorld(case(unit_cost=[6] * 6))
        b = ReflectiveWorld(case(demand=[2] * 6))
        self.assertEqual(a.step("work"), b.step("work"))
        for receipt in (a.step("reflect"), b.step("reflect")):
            self.assertNotIn("unit_cost", receipt)
            self.assertNotIn("demand", receipt)
            self.assertNotIn("actual_unit_cost", receipt)
            self.assertNotIn("case_id", receipt)

    def test_ambiguous_worlds_are_observationally_identical(self):
        cases = {c["case_id"]: c for c in make_cases()}
        a = ReflectiveWorld(cases["ambiguous_self"])
        b = ReflectiveWorld(cases["ambiguous_environment"])
        for action in ("work", "reflect", "charge", "revise", "work", "idle", "charge"):
            self.assertEqual(a.observe(), b.observe())
            self.assertEqual(a.step(action), b.step(action))
        for world in (a, b):
            with self.assertRaises(ValueError):
                world.step("reference")
            with self.assertRaises(ValueError):
                world.step("inspect")

    def test_case_and_return_values_are_detached(self):
        original = case()
        world = ReflectiveWorld(original)
        original["unit_cost"][0] = 12
        observation = world.observe()
        observation["forecast_supply"][0] = 0
        observation["available_actions"].clear()
        self.assertEqual(world.observe()["current_supply"], 1)
        self.assertIn("work", world.observe()["available_actions"])
        receipt = world.step("work")
        self.assertEqual(receipt["observed_extra_cost"], 3)
        receipt["energy_after"] = 999
        self.assertEqual(world.energy, 13)
        private = world.evaluation()
        private["steps"][0]["actual_unit_cost"] = 99
        self.assertEqual(world.evaluation()["steps"][0]["actual_unit_cost"], 3)

    def test_snapshot_roundtrip_replays_same_future(self):
        world = ReflectiveWorld(case(horizon=8, demand=[2] * 8, interaction=[1] * 8))
        for action in ("inspect", "reference", "charge", "work"):
            world.step(action)
        serialized = json.loads(json.dumps(world.snapshot(), allow_nan=False))
        restored = ReflectiveWorld.from_snapshot(serialized)
        self.assertEqual(world.evaluation(), restored.evaluation())
        for action in ("reflect", "charge", "work", "revise"):
            self.assertEqual(world.observe(), restored.observe())
            self.assertEqual(world.step(action), restored.step(action))
        self.assertEqual(world.evaluation(), restored.evaluation())
        self.assertTrue(restored.done)

    def test_snapshot_rejects_state_tampering_and_extra_actions_after_terminal(self):
        world = ReflectiveWorld(case(initial_energy=2))
        world.step("work")
        snapshot = world.snapshot()
        for key, replacement in (("energy", 8), ("completed_work", 1),
                                 ("brownout", False), ("work_streak", 0), ("t", True)):
            damaged = deepcopy(snapshot)
            damaged["state"][key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                ReflectiveWorld.from_snapshot(damaged)
        damaged = deepcopy(snapshot)
        damaged["actions"].append("charge")
        damaged["state"]["t"] += 1
        with self.assertRaises(ValueError):
            ReflectiveWorld.from_snapshot(damaged)

    def test_evaluator_has_hidden_dynamics_but_survival_requires_full_horizon(self):
        world = ReflectiveWorld(case(horizon=1))
        self.assertFalse(world.evaluation()["survived"])
        world.step("work")
        evaluation = world.evaluation()
        self.assertTrue(evaluation["survived"])
        self.assertEqual(evaluation["completed_work"], 1)
        self.assertEqual(evaluation["action_counts"], {"work": 1})
        self.assertEqual(evaluation["steps"][0]["actual_unit_cost"], 3)
        self.assertIn("demand", evaluation["case"])


class ValidationAndCasesTests(unittest.TestCase):
    def test_malformed_cases_are_rejected(self):
        invalid = (
            {"horizon": True}, {"horizon": 0}, {"initial_energy": True},
            {"initial_energy": float("nan")}, {"initial_energy": float("inf")},
            {"initial_energy": 19}, {"initial_energy": -1},
            {"unit_cost": [float("inf")] * 6}, {"unit_cost": [-1] * 6},
            {"unit_cost": [True] * 6}, {"unit_cost": [3] * 5},
            {"demand": [0] * 6}, {"demand": [4] * 6},
            {"interaction": [-1] * 6}, {"supply": [True] * 6},
            {"supply": [2] * 6}, {"supply": "111111"},
            {"case_id": ""}, {"family": None},
            {"allowed_actions": []}, {"allowed_actions": ["unknown"]},
            {"allowed_actions": ["work", "work"]}, {"allowed_actions": "work"},
        )
        for changes in invalid:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                ReflectiveWorld(case(**changes))
        for not_a_case in (None, [], True, {}):
            with self.subTest(case=not_a_case), self.assertRaises(ValueError):
                ReflectiveWorld(not_a_case)

    def test_snapshot_schema_is_strict_and_finite(self):
        base = ReflectiveWorld(case()).snapshot()
        for modify in (
            lambda x: x.update(schema_version="unknown"),
            lambda x: x.update(extra="unexpected"),
            lambda x: x.update(actions="work"),
            lambda x: x["state"].update(energy=float("nan")),
            lambda x: x["state"].update(brownout=0),
        ):
            data = deepcopy(base)
            modify(data)
            with self.assertRaises(ValueError):
                ReflectiveWorld.from_snapshot(data)

    def test_fixture_matrix_is_valid_and_returns_independent_data(self):
        fixtures = make_cases()
        families = {c["family"] for c in fixtures}
        self.assertTrue({"nominal", "self_change", "environment_change",
                         "both_changes", "interaction", "ambiguous"}.issubset(families))
        self.assertEqual(len({c["case_id"] for c in fixtures}), len(fixtures))
        for fixture in fixtures:
            world = ReflectiveWorld(fixture)
            self.assertEqual(world.energy, 17)
            self.assertTrue(12 <= fixture["horizon"] <= 18)
        fixtures[0]["unit_cost"][0] = 10
        self.assertEqual(make_cases()[0]["unit_cost"][0], 3)

    def test_public_contract_lists_costed_cognitive_actions_without_ground_truth(self):
        interface = public_contract()
        self.assertEqual(set(interface["actions"]), set(ACTIONS))
        self.assertEqual(interface["known_dynamics"]["base_cost_per_action"], 1)
        self.assertEqual(interface["known_dynamics"]["time_per_action"], 1)
        self.assertNotIn("case_id", interface)
        self.assertNotIn("actual_unit_cost", json.dumps(interface))
        self.assertNotIn("interaction *", json.dumps(interface))


if __name__ == "__main__":
    unittest.main()
