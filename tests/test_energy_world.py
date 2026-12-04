import math
import unittest

from anticipatory_agents.energy_world import EnergyConfig, simulate_day, tariff


class EnergyWorldTests(unittest.TestCase):
    def test_round_trip_losses_and_energy_conservation(self):
        result = simulate_day([0.0, 2.0], [0.95, -0.95], 0.0, start_hour=5)
        first, second = result["hourly"]
        self.assertAlmostEqual(first["ac_charge_kwh"], 1.0)
        self.assertAlmostEqual(second["ac_discharge_kwh"], 0.9025)
        self.assertAlmostEqual(second["grid_import_kwh"], 1.0975)
        self.assertAlmostEqual(result["end_soc_kwh"], 0.0)
        for row in result["hourly"]:
            self.assertAlmostEqual(row["grid_import_kwh"] + row["ac_discharge_kwh"],
                                   row["load_kwh"] + row["ac_charge_kwh"])
            self.assertAlmostEqual(row["energy_balance_residual_kwh"], 0.0)

    def test_requested_action_and_executed_action_are_both_retained(self):
        result = simulate_day([0.2, 2.0], [100.0, -100.0], 3.9)
        charge, discharge = result["hourly"]
        self.assertEqual(charge["requested_delta_kwh"], 100.0)
        self.assertAlmostEqual(charge["executed_delta_kwh"], 0.1)
        self.assertEqual(charge["soc_after"], 4.0)
        self.assertAlmostEqual(discharge["ac_discharge_kwh"], 1.0)
        self.assertEqual(result["clipped_actions"], 2)

    def test_no_export_when_actual_demand_is_smaller_than_request(self):
        result = simulate_day([0.2], [-1.0], 2.0)
        row = result["hourly"][0]
        self.assertAlmostEqual(row["ac_discharge_kwh"], 0.2)
        self.assertAlmostEqual(row["grid_import_kwh"], 0.0)
        self.assertAlmostEqual(row["soc_after"], 2.0 - 0.2 / 0.95)
        self.assertTrue(row["action_clipped"])

    def test_no_energy_created_by_empty_battery(self):
        result = simulate_day([3.0], [-5.0], 0.0)
        self.assertEqual(result["hourly"][0]["executed_delta_kwh"], 0.0)
        self.assertEqual(result["grid_import_kwh"], 3.0)

    def test_import_limit_is_soft_and_all_load_is_served(self):
        result = simulate_day([2.0], [0.0], 2.0, start_hour=17)
        self.assertEqual(result["grid_import_kwh"], 2.0)
        self.assertAlmostEqual(result["energy_cost"], 0.6)
        self.assertAlmostEqual(result["exceedance_cost"], 0.6)
        self.assertAlmostEqual(result["total_cost"], 1.2)

    def test_terminal_shortfall_is_reported_without_hidden_correction(self):
        result = simulate_day([1.0], [-1.0], 2.0)
        self.assertAlmostEqual(result["end_soc_kwh"], 1.0)
        self.assertAlmostEqual(result["terminal_shortfall_kwh"], 1.0)
        self.assertEqual(len(result["hourly"]), 1)

    def test_tariff_boundaries_and_clock_wrap(self):
        self.assertEqual([tariff(h) for h in (5, 6, 16, 17, 20, 21)],
                         [0.10, 0.18, 0.18, 0.30, 0.30, 0.18])
        result = simulate_day([1, 1], [0, 0], 2, start_hour=23)
        self.assertEqual([r["hour"] for r in result["hourly"]], [23, 0])
        self.assertAlmostEqual(result["energy_cost"], 0.28)

    def test_inputs_are_not_modified_and_config_round_trips(self):
        loads, actions = [1, 2], [0.5, -0.5]
        config = EnergyConfig()
        simulate_day(loads, actions, 2, config)
        self.assertEqual(loads, [1, 2])
        self.assertEqual(actions, [0.5, -0.5])
        self.assertEqual(config, EnergyConfig(**config.to_dict()))

    def test_invalid_data_and_physics_are_rejected(self):
        for kwargs in ({"capacity_kwh": 0}, {"power_kw": 0},
                       {"charge_efficiency": 1.1}, {"discharge_efficiency": 0},
                       {"initial_soc_kwh": 5}, {"state_step_kwh": 1e-6},
                       {"exceedance_price": -1}, {"power_kw": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                EnergyConfig(**kwargs)
        for loads, actions, soc in (([-1], [0], 2), ([math.nan], [0], 2),
                                     ([1], [math.inf], 2), ([1], [0], -1),
                                     ([True], [0], 2), ([], [], 2),
                                     ([1, 2], [0], 2)):
            with self.subTest(loads=loads, actions=actions, soc=soc), self.assertRaises(ValueError):
                simulate_day(loads, actions, soc)


if __name__ == "__main__":
    unittest.main()
