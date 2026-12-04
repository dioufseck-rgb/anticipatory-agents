import itertools
import unittest

from anticipatory_agents.energy_world import EnergyConfig, simulate_day
from anticipatory_agents.energy_planner import plan_day


class EnergyPlannerTests(unittest.TestCase):
    def test_dynamic_program_matches_exhaustive_small_world(self):
        config = EnergyConfig(capacity_kwh=1.0, initial_soc_kwh=0.5,
                              terminal_soc_kwh=0.5, state_step_kwh=0.5,
                              power_kw=0.5, charge_efficiency=1,
                              discharge_efficiency=1)
        demand = [0.2, 1.5, 0.9]
        admissible = []
        for path in itertools.product((0.0, 0.5, 1.0), repeat=3):
            actions = [path[0] - 0.5] + [path[i] - path[i - 1] for i in range(1, 3)]
            actual = simulate_day(demand, actions, 0.5, config, start_hour=16)
            if actual["clipped_actions"] == 0 and actual["end_soc_kwh"] >= 0.5:
                admissible.append(actual["total_cost"])
        plan = plan_day(demand, 0.5, config, start_hour=16)
        self.assertAlmostEqual(plan["predicted_cost"], min(admissible))
        execution = simulate_day(demand, plan["actions_delta_kwh"], 0.5,
                                 config, start_hour=16)
        self.assertAlmostEqual(execution["total_cost"], plan["predicted_cost"])
        self.assertEqual(execution["clipped_actions"], 0)

    def test_exact_off_grid_initial_state(self):
        config = EnergyConfig(capacity_kwh=1, initial_soc_kwh=0.5,
                              terminal_soc_kwh=0.5, state_step_kwh=0.1)
        plan = plan_day([0.7, 1.6, 1.0], 0.373, config, start_hour=16)
        self.assertEqual(plan["predicted_soc_kwh"][0], 0.373)
        actual = simulate_day(plan["forecast"], plan["actions_delta_kwh"],
                              0.373, config, start_hour=16)
        self.assertAlmostEqual(actual["total_cost"], plan["predicted_cost"])
        self.assertGreaterEqual(actual["end_soc_kwh"] + 1e-9, 0.5)
        self.assertEqual(actual["clipped_actions"], 0)

    def test_matching_forecast_executes_day_without_clipping(self):
        demand = [0.6] * 6 + [1.1] * 11 + [2.0] * 4 + [0.7] * 3
        plan = plan_day(demand, 2.0)
        actual = simulate_day(demand, plan["actions_delta_kwh"], 2.0)
        self.assertAlmostEqual(actual["total_cost"], plan["predicted_cost"])
        self.assertAlmostEqual(actual["end_soc_kwh"], plan["predicted_end_soc_kwh"])
        self.assertLessEqual(actual["terminal_shortfall_kwh"], 1e-9)
        self.assertEqual(actual["clipped_actions"], 0)
        self.assertLess(actual["total_cost"], simulate_day(demand, [0] * 24, 2)["total_cost"])

    def test_zero_demand_cannot_be_used_to_export_energy(self):
        plan = plan_day([0.0] * 24, 2.0)
        self.assertTrue(all(abs(a) < 1e-9 for a in plan["actions_delta_kwh"]))
        self.assertAlmostEqual(plan["predicted_cost"], 0.0)
        self.assertAlmostEqual(plan["predicted_end_soc_kwh"], 2.0)

    def test_actual_mismatch_does_not_rewrite_frozen_plan(self):
        plan = plan_day([2.0, 0.0, 0.0], 3.0, terminal_soc=2, start_hour=20)
        original_actions = list(plan["actions_delta_kwh"])
        self.assertLess(original_actions[0], 0)
        actual = simulate_day([0.0, 0.0, 0.0], original_actions, 3.0, start_hour=20)
        self.assertTrue(actual["hourly"][0]["action_clipped"])
        self.assertGreater(actual["end_soc_kwh"], plan["predicted_end_soc_kwh"])
        self.assertEqual(plan["actions_delta_kwh"], original_actions)
        self.assertEqual(plan["forecast"], [2.0, 0.0, 0.0])

    def test_terminal_constraint_prevents_free_initial_energy(self):
        unconstrained = plan_day([1.0], 2.0, terminal_soc=0, start_hour=17)
        cyclic = plan_day([1.0], 2.0, terminal_soc=2, start_hour=17)
        self.assertLess(unconstrained["predicted_cost"], cyclic["predicted_cost"])
        self.assertAlmostEqual(cyclic["actions_delta_kwh"][0], 0)

    def test_unreachable_target_and_invalid_inputs_fail_explicitly(self):
        with self.assertRaisesRegex(ValueError, "unreachable"):
            plan_day([0.0], 0.0, terminal_soc=2.0)
        for forecast, start, target in (([], 2, None), ([1] * 25, 2, None),
                                        ([-1], 2, None), ([float("nan")], 2, None),
                                        ([1], 5, None), ([1], 2, 5)):
            with self.subTest(forecast=forecast, start=start, target=target), self.assertRaises(ValueError):
                plan_day(forecast, start, terminal_soc=target)

    def test_non_divisible_capacity_is_still_reachable(self):
        config = EnergyConfig(capacity_kwh=1.05, initial_soc_kwh=0.5,
                              terminal_soc_kwh=1.05, state_step_kwh=0.1)
        plan = plan_day([0.1] * 3, 0.5, config)
        self.assertAlmostEqual(plan["predicted_end_soc_kwh"], 1.05)
        actual = simulate_day(plan["forecast"], plan["actions_delta_kwh"], 0.5, config)
        self.assertAlmostEqual(actual["end_soc_kwh"], 1.05)
        self.assertAlmostEqual(actual["total_cost"], plan["predicted_cost"])


if __name__ == "__main__":
    unittest.main()
