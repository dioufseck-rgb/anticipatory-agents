import itertools
import unittest

from anticipatory_agents.experiment import forecast_intervention, run_episode
from anticipatory_agents.policies import AnticipatoryPolicy, ReactivePolicy
from anticipatory_agents.scenarios import battery
from anticipatory_agents.world import Action, ModelSpec, Observation, transition


class PolicyTests(unittest.TestCase):
    def test_forecast_changes_present_action(self):
        intervention = forecast_intervention()
        self.assertEqual(intervention["steady_decision"]["action"], "work")
        self.assertEqual(intervention["outage_decision"]["action"], "charge")
        self.assertEqual(intervention["steady_observation"]["energy"],
                         intervention["outage_observation"]["energy"])

    def test_reactive_choice_does_not_depend_on_future_forecast(self):
        model = ModelSpec()
        policy = ReactivePolicy(model)
        a = Observation(0, 4, 8, 1, (1, 1, 1, 1))
        b = Observation(0, 4, 8, 1, (1, 0, 0, 0))
        self.assertEqual(policy.decide(a).action, policy.decide(b).action)

    def test_planner_matches_exhaustive_short_horizon_search(self):
        # Independent enumeration checks optimization, terminal accounting, and ties.
        model = ModelSpec(capacity=6, base_cost=1, work_cost=2, charge_rate=3)
        for energy in (0, 2, 6):
            for supply in ((1, 1, 1, 1), (1, 0, 0, 1), (0, 0, 0, 0)):
                best = None
                for actions in itertools.product(Action, repeat=len(supply)):
                    current, tasks, steps, failed = energy, 0, 0, False
                    for action, available in zip(actions, supply):
                        outcome = transition(current, action, available, model.work_cost, model)
                        current = outcome.energy
                        if outcome.brownout:
                            failed = True
                            break
                        tasks += outcome.tasks
                        steps += 1
                    score = (int(not failed), steps, tasks, current)
                    best = score if best is None or score > best else best
                decision = AnticipatoryPolicy(model).decide(
                    Observation(0, len(supply), energy, supply[0], supply))
                self.assertEqual(decision.score, best)

    def test_exact_model_predicts_executed_energy(self):
        scenario = next(s for s in battery() if s.family == "announced_outage")
        episode = run_episode(scenario, AnticipatoryPolicy(scenario.model))
        self.assertEqual(episode["summary"]["one_step_energy_mae"], 0)
        self.assertTrue(episode["summary"]["survived"])

    def test_battery_has_unique_fixed_cases(self):
        cases = battery()
        self.assertEqual(len(cases), 27)
        self.assertEqual(len({s.name for s in cases}), len(cases))
        payloads = [(s.initial_energy, s.actual_supply, s.forecast_supply, s.actual_work_cost)
                    for s in cases]
        self.assertEqual(len(set(payloads)), len(cases))

    def test_forecast_and_transition_errors_are_distinct(self):
        cases = battery()
        false_alarm = next(s for s in cases if s.family == "false_alarm")
        cost_shift = next(s for s in cases if s.family == "work_cost_shift")
        false_result = run_episode(false_alarm, AnticipatoryPolicy(false_alarm.model))["summary"]
        cost_result = run_episode(cost_shift, AnticipatoryPolicy(cost_shift.model))["summary"]
        self.assertGreater(false_result["initial_supply_forecast_error_rate"], 0)
        self.assertEqual(false_result["one_step_energy_mae"], 0)
        self.assertEqual(cost_result["initial_supply_forecast_error_rate"], 0)
        self.assertGreater(cost_result["one_step_energy_mae"], 0)


if __name__ == "__main__":
    unittest.main()
