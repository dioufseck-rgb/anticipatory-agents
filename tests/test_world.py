"""Behavioral tests for the world and the agent observation boundary."""

import unittest
from dataclasses import FrozenInstanceError, fields

from anticipatory_agents.world import (
    Action,
    Environment,
    ModelSpec,
    Observation,
    Outcome,
    Scenario,
    transition,
)


def make_scenario(**overrides):
    values = {
        "name": "test",
        "family": "test",
        "initial_energy": 8,
        "actual_supply": (1, 0, 1),
        "forecast_supply": (1, 0, 1),
        "actual_work_cost": (3, 3, 3),
    }
    values.update(overrides)
    return Scenario(**values)


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.model = ModelSpec()

    def test_charging_caps_energy_before_paying_base_cost(self):
        outcome = transition(11, Action.CHARGE, 1, 3, self.model)
        self.assertEqual(outcome, Outcome(energy=11, tasks=0, brownout=False))

    def test_charging_without_supply_still_pays_base_cost(self):
        outcome = transition(5, Action.CHARGE, 0, 3, self.model)
        self.assertEqual(outcome, Outcome(energy=4, tasks=0, brownout=False))

    def test_failed_work_does_not_complete_a_task(self):
        outcome = transition(3, Action.WORK, 1, 3, self.model)
        self.assertEqual(outcome, Outcome(energy=0, tasks=0, brownout=True))

    def test_exactly_enough_energy_completes_work(self):
        outcome = transition(4, Action.WORK, 0, 3, self.model)
        self.assertEqual(outcome, Outcome(energy=0, tasks=1, brownout=False))

    def test_idle_consumes_only_base_cost(self):
        outcome = transition(5, Action.IDLE, 1, 100, self.model)
        self.assertEqual(outcome, Outcome(energy=4, tasks=0, brownout=False))

    def test_charge_can_recover_from_zero_before_base_cost(self):
        outcome = transition(0, Action.CHARGE, 1, 3, self.model)
        self.assertEqual(outcome, Outcome(energy=4, tasks=0, brownout=False))


class EnvironmentTests(unittest.TestCase):
    def test_initial_state_and_successful_step(self):
        environment = Environment(make_scenario())
        self.assertEqual((environment.t, environment.energy, environment.tasks), (0, 8, 0))
        self.assertFalse(environment.brownout)
        self.assertFalse(environment.done)

        result = environment.step(Action.WORK)
        self.assertEqual((result.t, result.energy_before, result.energy_after), (0, 8, 4))
        self.assertEqual((result.supply, result.work_cost, result.tasks), (1, 3, 1))
        self.assertFalse(result.done)
        self.assertEqual((environment.t, environment.energy, environment.tasks), (1, 4, 1))

    def test_failure_advances_time_and_is_terminal_without_phantom_task(self):
        environment = Environment(make_scenario(initial_energy=4))
        environment.step(Action.WORK)
        result = environment.step(Action.WORK)

        self.assertEqual(result.t, 1)
        self.assertEqual(result.tasks, 0)
        self.assertTrue(result.brownout)
        self.assertTrue(result.done)
        self.assertEqual((environment.t, environment.energy, environment.tasks), (2, 0, 1))
        self.assertTrue(environment.brownout)
        with self.assertRaises(ValueError):
            environment.observe()
        with self.assertRaises(ValueError):
            environment.step(Action.CHARGE)
        self.assertEqual((environment.t, environment.tasks), (2, 1))

    def test_horizon_is_terminal_even_without_failure(self):
        environment = Environment(
            make_scenario(actual_supply=(1,), forecast_supply=(1,), actual_work_cost=(3,))
        )
        result = environment.step(Action.WORK)
        self.assertTrue(result.done)
        self.assertFalse(result.brownout)
        self.assertEqual(environment.t, 1)
        with self.assertRaises(ValueError):
            environment.observe()
        with self.assertRaises(ValueError):
            environment.step(Action.IDLE)

    def test_present_supply_is_corrected_but_future_comes_from_forecast(self):
        environment = Environment(
            make_scenario(actual_supply=(1, 0, 1), forecast_supply=(0, 1, 0))
        )
        before = environment.observe()
        self.assertEqual(before.current_supply, 1)
        self.assertEqual(before.forecast_supply, (1, 1, 0))
        self.assertEqual((before.t, before.horizon), (0, 3))

        environment.step(Action.IDLE)
        after = environment.observe()
        self.assertEqual(after.current_supply, 0)
        self.assertEqual(after.forecast_supply, (0, 0))
        self.assertEqual((after.t, after.horizon), (1, 3))
        # A previously returned observation remains an immutable snapshot.
        self.assertEqual(before.forecast_supply, (1, 1, 0))
        with self.assertRaises(FrozenInstanceError):
            before.energy = 100

    def test_observations_do_not_reveal_hidden_future_or_actual_work_cost(self):
        first = Environment(
            make_scenario(actual_supply=(1, 0, 0), actual_work_cost=(9, 9, 9))
        )
        second = Environment(
            make_scenario(actual_supply=(1, 1, 1), actual_work_cost=(1, 1, 1))
        )
        self.assertEqual(first.observe(), second.observe())
        self.assertEqual(
            {item.name for item in fields(Observation)},
            {"t", "horizon", "energy", "current_supply", "forecast_supply"},
        )

    def test_environment_uses_actual_work_cost_instead_of_model_assumption(self):
        environment = Environment(make_scenario(actual_work_cost=(7, 3, 3)))
        result = environment.step(Action.WORK)
        self.assertEqual(result.work_cost, 7)
        self.assertEqual(result.energy_after, 0)
        self.assertEqual(result.tasks, 1)
        self.assertFalse(result.brownout)


class ScenarioValidationTests(unittest.TestCase):
    def test_invalid_scenarios_are_rejected(self):
        invalid = (
            {"actual_supply": (), "forecast_supply": (), "actual_work_cost": ()},
            {"forecast_supply": (1, 0)},
            {"actual_work_cost": (3,)},
            {"actual_supply": (1, 2, 0)},
            {"forecast_supply": (-1, 0, 1)},
            {"actual_work_cost": (3, -1, 3)},
            {"initial_energy": -1},
            {"initial_energy": 13},
        )
        for overrides in invalid:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                make_scenario(**overrides)

    def test_invalid_model_parameters_are_rejected(self):
        for values in (
            {"capacity": 0},
            {"capacity": -1},
            {"base_cost": -1},
            {"work_cost": -1},
            {"charge_rate": -1},
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                ModelSpec(**values)

    def test_zero_energy_and_zero_costs_are_valid(self):
        scenario = make_scenario(
            initial_energy=0,
            actual_work_cost=(0, 0, 0),
            model=ModelSpec(capacity=1, base_cost=0, work_cost=0, charge_rate=0),
        )
        self.assertEqual(scenario.horizon, 3)
        self.assertEqual(Environment(scenario).step(Action.WORK).tasks, 1)

    def test_sequence_inputs_are_copied_to_immutable_tuples(self):
        supply = [1, 0, 1]
        scenario = make_scenario(actual_supply=supply)
        supply[0] = 0
        self.assertEqual(scenario.actual_supply, (1, 0, 1))


if __name__ == "__main__":
    unittest.main()
