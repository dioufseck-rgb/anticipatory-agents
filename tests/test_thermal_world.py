"""Physical and observational contracts of the declared thermal process."""

import copy
import unittest

from anticipatory_agents.thermal_cases import (get_case, public_task, temperature_metrics,
                                              validate_case, NUMERICAL_TOLERANCE)
from anticipatory_agents.thermal_world import actual_parameters, execute_step


class ThermalWorldTests(unittest.TestCase):
    def test_inertia_persists_after_power_is_removed_and_energy_uses_input(self):
        case = get_case()
        first = execute_step(case, step=0, temperature_c=17, heat_c=0, power=1)
        self.assertAlmostEqual(first["heat_c"], .7)
        self.assertAlmostEqual(first["temperature_c"], 17.25)
        self.assertAlmostEqual(first["observation"]["energy_kwh"], 1 / 3)
        self.assertAlmostEqual(first["observation"]["electricity_cost"], .04)
        coast = execute_step(case, step=1, temperature_c=first["temperature_c"], heat_c=first["heat_c"], power=0)
        self.assertAlmostEqual(coast["heat_c"], .35)
        self.assertAlmostEqual(coast["temperature_c"], 17.1375)
        self.assertEqual(coast["observation"]["energy_kwh"], 0)
        without_retained_heat = execute_step(case, step=1, temperature_c=17.25, heat_c=0, power=0)
        self.assertAlmostEqual(coast["temperature_c"] - without_retained_heat["temperature_c"], .35)

    def test_conditions_share_public_setup_and_change_only_at_declared_boundary(self):
        expected = {"clean": (.05, 1.4), "loss": (.075, 1.4),
                    "heater": (.05, 1.05), "both": (.075, 1.05)}
        setup = public_task(get_case())
        for name, pair in expected.items():
            with self.subTest(scenario=name):
                case = get_case(name)
                self.assertEqual(public_task(case), setup)
                self.assertEqual(actual_parameters(case, 7), {"loss_rate": .05, "gain_c": 1.4})
                self.assertEqual(actual_parameters(case, 8), dict(zip(("loss_rate", "gain_c"), pair)))
        changed = get_case("both")
        changed["public"]["occupied"][0] = True
        changed["physical"]["gain_c"] = 2
        self.assertEqual(public_task(get_case()), setup)

    def test_public_receipt_does_not_reveal_heat_or_parameters(self):
        case = get_case("both")
        case["private_fixture_note"] = "must remain private"
        case["physical"]["outdoor_actual_c"][8] = 5
        result = execute_step(case, step=8, temperature_c=20, heat_c=.8, power=.5)
        public = result["observation"]
        forbidden = {"heat_before_c", "heat_after_c", "heat_c", "loss_rate", "gain_c",
                     "scenario", "physical", "change_step", "private_fixture_note"}
        self.assertTrue(forbidden.isdisjoint(public))
        self.assertEqual(public["outdoor_c"], 5)  # Current measured weather is observable.
        self.assertIn("heat_before_c", result["private"])
        task = public_task(case)
        self.assertEqual(task["outdoor_forecast_c"][8], 7)
        self.assertTrue(forbidden.isdisjoint(task))

    def test_post_interval_bands_and_total_versus_occupied_metrics(self):
        task = public_task(get_case())
        self.assertFalse(task["occupied"][2])
        self.assertTrue(task["occupied"][3])
        empty = temperature_metrics(task, 0, 15)
        occupied = temperature_metrics(task, 3, 18)
        self.assertEqual(empty["comfort_violation_degree_minutes"], 10)
        self.assertEqual(empty["occupied_violation_degree_minutes"], 0)
        self.assertEqual(empty["unoccupied_violation_degree_minutes"], 10)
        self.assertEqual(occupied["comfort_violation_degree_minutes"], 10)
        self.assertEqual(occupied["occupied_violation_degree_minutes"], 10)
        self.assertEqual(occupied["unoccupied_violation_degree_minutes"], 0)
        self.assertTrue(temperature_metrics(task, 3, 19 - NUMERICAL_TOLERANCE / 2)["within_band"])
        self.assertFalse(temperature_metrics(task, 3, 19 - 2 * NUMERICAL_TOLERANCE)["within_band"])

    def test_paid_heat_measurement_can_identify_two_parameters_for_one_interval(self):
        case = get_case("both")
        result = execute_step(case, step=8, temperature_c=20, heat_c=.8, power=.5)
        receipt, measured = result["observation"], result["private"]
        rho = case["public"]["rho"]
        gain = (measured["heat_after_c"] - rho * measured["heat_before_c"]) / ((1 - rho) * receipt["power"])
        loss = (receipt["temperature_after_c"] - receipt["temperature_before_c"] - measured["heat_after_c"]) / (receipt["outdoor_c"] - receipt["temperature_before_c"])
        self.assertAlmostEqual(gain, 1.05)
        self.assertAlmostEqual(loss, .075)

    def test_malformed_cases_or_controls_reject_without_mutating_inputs(self):
        case = get_case()
        before = copy.deepcopy(case)
        for bad in (True, .3, float("nan"), float("inf"), -1):
            with self.subTest(power=bad), self.assertRaises(ValueError):
                execute_step(case, step=0, temperature_c=17, heat_c=0, power=bad)
        for key, value in (("rho", 1), ("occupied", [True]),
                           ("outdoor_forecast_c", [float("nan")] * 24)):
            changed = copy.deepcopy(case)
            changed["public"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_case(changed)
        with self.assertRaises(ValueError):
            execute_step(case, step=24, temperature_c=17, heat_c=0, power=0)
        self.assertEqual(case, before)


if __name__ == "__main__":
    unittest.main()
