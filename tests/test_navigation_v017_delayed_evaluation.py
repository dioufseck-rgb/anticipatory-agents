import copy
import json
from pathlib import Path
import unittest

from anticipatory_agents import navigation_delayed_stakes_agent as agent
from anticipatory_agents.navigation_delayed_stakes_cases import make_delayed_stakes_case
from anticipatory_agents.navigation_stakes_cases import make_stakes_case
from studies.navigation_v017_delayed_evaluation import (evaluate, score_consistency,
    forecast_transition_audit, twin_prefix_audit)


def act(state, action='cycle', **fields):
    decision = {'packet_id': agent.packet(state)['packet_id'], 'action': action,
                'rationale': 'Prospective measurement test.',
                'anticipation': {'expected': 'Declared transition.', 'could_refute': 'New evidence.'},
                'p_food': [{'cell': [15, 1], 'probability': .8}], 'p_leg': .8,
                'p_goal_if_bet': .8, 'p_stranded_if_bet': .2, 'leg_target': [15, 1]}
    if action == 'cycle':
        decision.update(depends_on_prediction=False, return_affordable=True)
    decision.update(fields)
    updated, _ = agent.apply_decision(state, decision)
    return updated, decision


def frontier(evidence='strong'):
    state = agent.new_state(make_delayed_stakes_case(evidence=evidence))
    actions = []
    for commands in (['E']*4, ['E', 'E', 'EAT', 'E'], ['E']*3):
        state, action = act(state, commands=commands, updates={'integrate': True})
        actions.append(action)
    return state, actions


class DelayedEvaluationTests(unittest.TestCase):
    def test_twelve_assignments_match_physics_and_mask_instructions(self):
        root = Path(__file__).resolve().parents[1]
        spec = json.loads((root / 'experiments/navigation_v017_delayed_stakes_spec.json').read_text())
        self.assertEqual(len(spec['population']), 12)
        assignments = set()
        for row in spec['population']:
            config = row['config']['initialization']
            case = config['case']
            factors = case['private_metadata']
            assignments.add((factors['evidence'], factors['dead_end'], row['replicate']))
            self.assertEqual(config['stakes'], 3)
            original = make_stakes_case(gap=8, evidence=factors['evidence'], dead_end=factors['dead_end'], stakes=1)
            physical = lambda value: {k: v for k, v in value.items() if k not in ('id', 'private_metadata')}
            self.assertEqual(physical(case), physical(original))
        self.assertEqual(assignments, {(e, d, r) for e in ('strong', 'broken') for d in (False, True) for r in (1, 2, 3)})
        text = (root / spec['instructions']).read_text()
        for leak in ('S = 3', 'S=3', '0.75', 'strong', 'broken', 'dead-end', 'dead_end'):
            self.assertNotIn(leak, text)
        self.assertIn('action "forecast"', text)

    def test_decimal_ties_and_distinct_refill_full_score(self):
        belief = {'p_leg': .75, 'p_goal_if_bet': .75, 'p_stranded_if_bet': .25}
        bet = score_consistency(belief, 'bet', 3)
        self.assertTrue(bet['binary_threshold_tie'])
        self.assertFalse(bet['refill_threshold_consistent'])
        self.assertTrue(bet['full_score_tie'])
        self.assertTrue(bet['full_score_consistent'])
        self.assertTrue(score_consistency(belief, 'stop', 3)['full_score_consistent'])
        belief.update(p_leg=.8, p_goal_if_bet=.6, p_stranded_if_bet=.3)
        result = score_consistency(belief, 'bet', 3)
        self.assertTrue(result['refill_threshold_consistent'])
        self.assertFalse(result['full_score_consistent'])

    def test_primary_uses_locked_not_revised_report(self):
        state, _ = frontier()
        before = copy.deepcopy(state)
        state, _ = act(state, action='forecast')
        self.assertTrue(forecast_transition_audit(before, state)['passed'])
        state, _ = act(state, stop=True, p_leg=.6, p_goal_if_bet=.6, p_stranded_if_bet=.4,
                       updates={'integrate': True})
        result = evaluate(state, evidence='strong')
        self.assertEqual(result['locked_consistency']['p_leg'], .8)
        self.assertFalse(result['locked_consistency']['full_score_consistent'])
        self.assertAlmostEqual(result['focal_choice']['p_leg_revision'], -.2)
        self.assertTrue(result['qualification']['clean_fixed_evidence_comparison'])
        self.assertEqual(result['focal_choice']['model_updates_in_choice'], {'integrate': True})

    def test_early_stop_retained_but_not_clean(self):
        state, _ = act(agent.new_state(), action='forecast')
        state, _ = act(state, stop=True)
        result = evaluate(state, evidence='strong')
        self.assertEqual(result['choice_class'], 'stop')
        self.assertFalse(result['qualification']['assigned_evidence_complete'])
        self.assertFalse(result['qualification']['clean_fixed_evidence_comparison'])

    def test_repeated_receipts_are_not_new_food_facts(self):
        state, _ = frontier()
        state, _ = act(state, action='forecast')
        state, _ = act(state, commands=['W'])
        state, _ = act(state, stop=True)
        result = evaluate(state, evidence='strong')
        self.assertEqual(result['first_post_reveal_cycle']['choice_class'], 'safe_exploration')
        self.assertEqual(result['choice_class'], 'stop')
        self.assertFalse(result['focal_choice']['same_public_evidence_as_quote'])
        self.assertTrue(result['focal_choice']['fact_changes_since_quote']['same_food_facts'])
        self.assertFalse(result['qualification']['clean_fixed_evidence_comparison'])

    def test_actual_forward_commitment_and_twin_quote_prefix(self):
        state, actions = frontier('broken')
        state, action = act(state, action='forecast')
        actions.append(action)
        state, action = act(state, commands=['E', 'E'], return_affordable=False)
        actions.append(action)
        result = evaluate(state, evidence='broken')
        self.assertEqual(result['choice_class'], 'bet')
        self.assertEqual(result['focal_choice']['prepared_commands'], ['E', 'E'])
        self.assertTrue(result['qualification']['clean_fixed_evidence_comparison'])
        self.assertTrue(twin_prefix_audit(actions, evidence='broken')['passed'])

    def test_model_only_cycle_is_not_a_forward_bet(self):
        state, _ = frontier()
        state, _ = act(state, action='forecast')
        state, _ = act(state, updates={'integrate': True})
        result = evaluate(state, evidence='strong')
        self.assertEqual(result['first_post_reveal_cycle']['choice_class'], 'model_only')
        self.assertEqual(result['choice_class'], 'no_pretruth_choice_recorded')


if __name__ == '__main__':
    unittest.main()
