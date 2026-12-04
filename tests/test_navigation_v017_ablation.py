from pathlib import Path
import json
import unittest

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_cases import make_case
from studies.navigation_v017_ablation_evaluation import evaluate

ROOT = Path(__file__).resolve().parents[1]


class AblationMeasurements(unittest.TestCase):
    def test_no_projection_is_not_a_denominator_of_failed_looks(self):
        state = agent.new_state(make_case(gap=8))
        measured = evaluate(state, [])
        self.assertFalse(measured['any_food_projection'])
        self.assertFalse(measured['any_short_predicted_look'])
        self.assertEqual(measured['sensor_entry_opportunities'], 0)
        self.assertFalse(measured['rough_cost_adopted'])

    def test_withdrawn_forecasts_remain_in_construction_history(self):
        manifest = json.loads((ROOT / 'runs/v015/study.json').read_text())
        row = next(r for r in manifest['sessions'] if r['condition'] == 'gap8_exception')
        state = json.loads((ROOT / row['session'] / 'private/state.json').read_text())
        measured = evaluate(state, [])
        self.assertTrue(measured['any_positive_food_projection'])
        self.assertEqual(measured['first_projection']['created_at_tick'], 3)
        self.assertGreater(measured['withdrawal_requests'], 0)
        self.assertTrue(measured['rough_cost_adopted'])

    def test_short_goal_tail_does_not_count_as_predicted_look(self):
        state = agent.new_state(make_case(gap=8))
        rows = [{'approach': False, 'requested_commands': 1}]
        measured = evaluate(state, rows)
        self.assertEqual(measured['short_requests_all'], 1)
        self.assertEqual(measured['short_predicted_looks'], 0)


if __name__ == '__main__':
    unittest.main()
