"""Fixed-action correspondence, search, timing, and information-boundary tests."""

import copy
import itertools
import unittest
from unittest.mock import patch

from anticipatory_agents.thermal_cases import CONTROL_LEVELS, get_case, public_task
from anticipatory_agents.thermal_planner import plan_thermal, predict_sequence, predict_step
from anticipatory_agents.thermal_world import execute_step


class ThermalPlannerTests(unittest.TestCase):
    def test_fixed_action_predictions_match_truth_after_correct_model_update(self):
        case = get_case("both")
        task = public_task(case)
        powers = [1, .5, 0]
        corrected = predict_sequence(task, 20, .4, powers, start_step=8, loss_rate=.075, gain_c=1.05)
        old = predict_sequence(task, 20, .4, powers, start_step=8, loss_rate=.05, gain_c=1.4)
        temperature, heat = 20, .4
        old_error = 0
        for index, power in enumerate(powers):
            result = execute_step(case, step=8 + index, temperature_c=temperature, heat_c=heat, power=power)
            temperature, heat = result["temperature_c"], result["heat_c"]
            self.assertAlmostEqual(corrected[index]["expected_temperature_c"], temperature)
            self.assertAlmostEqual(corrected[index]["expected_heat_c"], heat)
            old_error += abs(old[index]["expected_temperature_c"] - temperature)
        self.assertGreater(old_error, 1)
        self.assertEqual([row["power"] for row in corrected], [row["power"] for row in old])

    def test_planning_is_independent_of_private_world_functions_and_inputs(self):
        task = public_task(get_case())
        before = copy.deepcopy(task)
        with patch("anticipatory_agents.thermal_world.execute_step", side_effect=AssertionError("private world used")), \
             patch("anticipatory_agents.thermal_world.actual_parameters", side_effect=AssertionError("truth used")):
            first = plan_thermal(task, 17, 0, start_step=0, loss_rate=.05, gain_c=1.4)
            second = plan_thermal(public_task(get_case("both")), 17, 0, start_step=0, loss_rate=.05, gain_c=1.4)
        self.assertEqual(first, second)
        self.assertEqual(task, before)
        first["commands"][0]["power"] = 0
        self.assertEqual(plan_thermal(task, 17, 0, start_step=0, loss_rate=.05, gain_c=1.4)["commands"][0]["power"], 1)

    def test_anticipation_prepares_for_future_band_before_thermostat_reacts(self):
        task = public_task(get_case())
        forward = plan_thermal(task, 17, 0, start_step=0, loss_rate=.05, gain_c=1.4)
        reactive = plan_thermal(task, 17, 0, start_step=0, loss_rate=.05, gain_c=1.4, policy="thermostat")
        self.assertFalse(task["occupied"][0])
        self.assertEqual(forward["commands"][0]["power"], 1)
        self.assertEqual(reactive["commands"][0]["power"], 0)
        self.assertGreaterEqual(forward["forecast"][3]["expected_temperature_c"], 19)
        without_occupancy = copy.deepcopy(task)
        without_occupancy["occupied"] = [False] * 24
        other = plan_thermal(without_occupancy, 17, 0, start_step=0, loss_rate=.05, gain_c=1.4)
        self.assertEqual(other["commands"][0]["power"], 0)

    def test_search_matches_exhaustive_fixed_action_comparison_and_stable_ties(self):
        task = public_task(get_case())
        expected = []
        for powers in itertools.product(CONTROL_LEVELS, repeat=3):
            rows = predict_sequence(task, 18, .3, list(powers), start_step=2, loss_rate=.05, gain_c=1.4)
            score = (sum(row["comfort_violation_degree_minutes"] for row in rows),
                     sum(row["electricity_cost"] for row in rows))
            expected.append((score, powers))
        winner = min(expected)
        plan = plan_thermal(task, 18, .3, start_step=2, loss_rate=.05, gain_c=1.4, horizon=3)
        self.assertEqual(tuple(plan["score"]), winner[0])
        self.assertEqual(tuple(row["power"] for row in plan["commands"]), winner[1])
        self.assertEqual(plan["solver_evaluations"], 27)
        self.assertEqual(plan["predicted_transitions"], 3 + 9 + 27)
        task["occupied"] = [False] * 24
        task["tariff_per_kwh"] = [0] * 24
        tied = plan_thermal(task, 17, 0, start_step=0, loss_rate=0, gain_c=0, horizon=3)
        self.assertEqual([row["power"] for row in tied["commands"]], [0, 0, 0])

    def test_thermostat_uses_current_band_but_not_future_schedule(self):
        task = public_task(get_case())
        first = plan_thermal(task, 18.5, 0, start_step=3, loss_rate=.05, gain_c=1.4, policy="thermostat")
        self.assertEqual(first["commands"][0]["power"], 1)
        changed = copy.deepcopy(task)
        changed["occupied"][4:] = [False] * 20
        changed["outdoor_forecast_c"][4:] = [-20] * 20
        changed["tariff_per_kwh"] = [5] * 24
        second = plan_thermal(changed, 18.5, 0, start_step=3, loss_rate=.05, gain_c=1.4, policy="thermostat")
        self.assertEqual(first["commands"], second["commands"])
        self.assertEqual(first["horizon"], 1)

    def test_horizon_boundary_and_invalid_model_inputs(self):
        task = public_task(get_case())
        last = plan_thermal(task, 20, .5, start_step=23, loss_rate=.05, gain_c=1.4)
        self.assertEqual(last["horizon"], 1)
        self.assertEqual(last["solver_evaluations"], 3)
        complete = plan_thermal(task, 20, .5, start_step=24, loss_rate=.05, gain_c=1.4)
        self.assertEqual(complete["commands"], [])
        self.assertEqual(complete["status"], "complete")
        with self.assertRaises(ValueError):
            predict_sequence(task, 20, .5, [0, 0], start_step=23, loss_rate=.05, gain_c=1.4)
        for field, value in (("loss_rate", -.1), ("gain_c", 4), ("rho", 1), ("outdoor_c", float("nan"))):
            kwargs = {"loss_rate": .05, "gain_c": 1.4, "rho": .5, "outdoor_c": 8}
            kwargs[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                predict_step(17, 0, 1, **kwargs)


if __name__ == "__main__":
    unittest.main()
