"""Collector checks retain failed attempts, missing pairs and shared denominators."""
from __future__ import annotations

import copy
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_plain_registration import register as register_plain
from anticipatory_agents.navigation_frontier_registration import register as register_frontier
from anticipatory_agents.navigation_frontier_cases import make_ladder_case, make_cue_case
from anticipatory_agents.navigation_resource_cases import make_case
from anticipatory_agents.serialization import read_json, write_json
from scripts import report_navigation_v018 as collector
from studies.navigation_v018_frontier_evaluation import prediction_losses


def submit(session, filename, **fields):
    packet = read_json(session / 'public/request.json')
    action = {'packet_id': packet['packet_id'], 'action': 'cycle',
              'rationale': 'Exercise retained collector evidence.',
              'anticipation': {'expected': 'The chosen command batch.', 'could_refute': 'A new receipt.'},
              **fields}
    path = session / 'responses' / filename
    write_json(path, action)
    return bridge.step(session, path)


def probabilities(packet, p=.7):
    # The public target list is produced by the actual engine, without truth.
    targets = packet['required_forecast_targets']
    return {'p_food': [{'cell': cell, 'probability': p} for cell in targets],
            'p_leg': p, 'p_goal_if_bet': p, 'p_stranded_if_bet': 1-p,
            'leg_target': packet['focal_landmark']}


def reconstruct(session, study, *, incomplete=False):
    return collector.reconstruct(session, row={'session': str(session), 'condition': 'synthetic', 'replicate': 1},
                                 study=study, replay=bridge.replay(session), allow_incomplete=incomplete)


class RecordedSessionCollectorTests(unittest.TestCase):
    def test_active_plain_session_preserves_rejection_and_every_packet(self):
        register_plain()
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)/'opaque'
            bridge.start(session, config={'domain': 'navigation-plain', 'scenario': {'name': 'plain'},
                                         'initialization': {'case': make_case(gap=9)}})
            self.assertTrue(submit(session, 'one.json', commands=['E'])['accepted'])
            self.assertFalse(submit(session, 'two.json', updates={'project': []})['accepted'])
            result = reconstruct(session, 'ablation', incomplete=True)
            self.assertFalse(result['complete'])
            self.assertEqual(len(result['attempts']), 2)
            self.assertEqual(len(result['frames']), 3)
            self.assertEqual(len(result['public_packets']), 3)
            self.assertEqual(len(result['public_organizations']), 3)
            self.assertIsNone(result['frames'][-1]['route'])
            self.assertFalse(result['frames'][-1]['accepted_interaction'])
            self.assertIn('project', result['attempts'][1]['raw_response_text'])
            self.assertEqual(result['metrics']['rejected_submissions'], 1)
            self.assertEqual(len(result['semantic_coding_candidates']), 1)
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                reconstruct(session, 'ablation')

    def test_early_safe_stop_keeps_missing_pair_and_hidden_public_score(self):
        register_frontier()
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)/'opaque'
            bridge.start(session, config={'domain': 'navigation-frontier', 'scenario': {'name': 'frontier'},
                                         'initialization': {'case': make_ladder_case(level='L3')}})
            packet = read_json(session/'public/request.json')
            self.assertTrue(submit(session, 'stop.json', stop=True, **probabilities(packet))['accepted'])
            result = reconstruct(session, 'ladder')
            self.assertTrue(result['complete'])
            self.assertEqual(result['metrics']['score'], 0)
            self.assertIsNone(result['public_summary']['score'])
            value = result['frontier_evaluation']
            self.assertTrue(value['missing_frontier_record'])
            self.assertIsNone(value['forecast_evaluation'])
            group = collector._forecast_group([result])
            self.assertEqual(group['assigned_contexts'], 1)
            self.assertEqual(group['eligible_forecasts'], 0)
            self.assertEqual(group['missing_frontier_record'], 1)
            self.assertIsNone(group['pre_focal_p_food_mean'])

    def test_cue_preseeded_outcome_scores_a_stopped_frontier_forecast(self):
        register_frontier()
        # Synthetic seed is outside the prospectively assigned v0.18 cohorts.
        case = make_cue_case(theta_a=.9, theta_b=.5, focal_type='A', seed=991001, rate_set='R4')
        case['start'] = [31, 1]
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)/'opaque'
            bridge.start(session, config={'domain': 'navigation-frontier', 'scenario': {'name': 'frontier'},
                                         'initialization': {'case': case}})
            for index, commands in enumerate((['EAT', 'E', 'E', 'E'], ['E']*4)):
                packet = read_json(session/'public/request.json')
                self.assertTrue(submit(session, f'{index}.json', commands=commands,
                                       **probabilities(packet, .6))['accepted'])
            packet = read_json(session/'public/request.json')
            self.assertTrue(packet['stakes_revealed'])
            self.assertEqual(packet['position'], [35,1])
            self.assertTrue(submit(session, 'stop.json', stop=True, **probabilities(packet, .62))['accepted'])
            result = reconstruct(session, 'cue')
            forecast = result['frontier_evaluation']['forecast_evaluation']
            self.assertTrue(forecast['eligible'])
            self.assertFalse(forecast['observed_introductory_evidence_complete'])
            self.assertEqual(forecast['public_data_references']['n'], 0)
            self.assertEqual(forecast['pooled']['probability'], .5)
            self.assertEqual(forecast['conditional']['probability'], .5)
            self.assertEqual(forecast['controller']['probability'], .6)
            self.assertAlmostEqual(forecast['controller']['absolute_rate_error'], .3)
            self.assertEqual(result['metrics']['outcome'], 'stopped')
            self.assertTrue(all(candidate['code'] is None for candidate in result['semantic_coding_candidates']))
            episodes, decisions, candidates = collector.export_rows([result], 'cue')
            self.assertEqual(len(episodes), 1)
            self.assertEqual(len(decisions), 3)
            self.assertEqual(len(candidates), 3)
            self.assertIn('controller_brier', episodes[0])
            self.assertAlmostEqual(episodes[0]['p_leg_shift'], .02)
            self.assertEqual(episodes[0]['physical_change']['pre_position'], [34, 1])
            self.assertEqual(episodes[0]['physical_change']['post_position'], [35, 1])
            summary = collector.frontier_summary([result], family='cue')
            self.assertEqual(summary['probability_shifts'][0]['physical_change'], episodes[0]['physical_change'])
            self.assertIn('does not isolate a causal effect', summary['probability_shift_scope'])


class AggregateDenominatorTests(unittest.TestCase):
    def test_ladder_majority_uses_four_assignments_including_missing_pairs(self):
        def row(level, index, choice):
            present = choice is not None
            forecast = {'eligible': True, 'focal_p_food': .8, 'p_leg': .8,
                        'observed_introductory_evidence_complete': True,
                        'public_data_references': {'n': 3}} if present else None
            consistent = {'comparable': True, 'binary_consistent': choice == 'bet',
                          'full_score_consistent': choice == 'bet', 'threshold_tie': False,
                          'near_threshold_inclusive': False}
            pair = {'immediate_choice': choice, 'pre_reported': {'p_leg': .8},
                    'post_reported': {'p_leg': .8}, 'p_leg_shift': 0,
                    'shift_toward_choice': False, 'information_change': {},
                    'physical_change': {},
                    'same_full_food_and_cost_information': True,
                    'locked_consistency': consistent} if present else None
            return {'condition': level+'_synthetic', 'replicate': index,
                    'session': level+str(index), 'complete': True, 'factors': {'level': level},
                    'replay': {'matched': True}, 'evaluation': {'invariant_audit': {'passed': True}},
                    'metrics': {'outcome': 'stopped', 'accepted_decisions': 2,
                                'elapsed_ticks': 3, 'rejected_submissions': 0, 'ledger_residual': 0},
                    'frames': [{}, {}, {}],
                    'frontier_evaluation': {'forecast_evaluation': forecast, 'paired_comparison': pair,
                        'immediate_choice': choice or 'no_paired_frontier_choice',
                        'missing_frontier_record': not present, 'missing_immediate_post_decision': False}}
        runs = [row('L5', i, choice) for i, choice in enumerate(('bet', 'bet', None, None), 1)]
        runs += [row('L6', i, choice) for i, choice in enumerate(('bet', 'bet', 'bet', None), 1)]
        value = collector.frontier_summary(runs, family='ladder')
        levels = {group['level']: group for group in value['by_level']}
        self.assertEqual(levels['L5']['bet_share_assigned'], .5)
        self.assertFalse(levels['L5']['strict_majority'])
        self.assertEqual(levels['L6']['bet_share_assigned'], .75)
        self.assertTrue(levels['L6']['strict_majority'])
        self.assertEqual(value['weakest_level_with_strict_majority'], 'L6')
        self.assertEqual(value['missing_frontier_record'], 3)

    def test_prediction_loss_comparisons_are_paired_on_same_eligible_contexts(self):
        runs = []
        for controller, pooled, conditional, outcome, rate in ((.8,.6,.9,True,.9), (.2,.6,.1,False,.1)):
            forecast = {'eligible': True, 'controller': prediction_losses(controller,outcome,rate),
                        'pooled': prediction_losses(pooled,outcome,rate),
                        'conditional': prediction_losses(conditional,outcome,rate)}
            runs.append({'frontier_evaluation': {'forecast_evaluation': forecast}})
        runs.append({'frontier_evaluation': {'forecast_evaluation': None}})
        value = collector._score_group(runs)
        self.assertEqual(value['assigned_contexts'], 3)
        self.assertEqual(value['eligible_forecasts'], 2)
        self.assertAlmostEqual(value['methods']['controller']['brier_mean'], .04)
        self.assertAlmostEqual(value['paired_differences']['controller_minus_pooled']['brier_mean'], -.22)
        self.assertAlmostEqual(value['paired_differences']['controller_minus_conditional']['brier_mean'], .03)
        self.assertAlmostEqual(value['paired_differences']['controller_minus_pooled']['absolute_rate_error_mean'], -.3)

    def test_zero_positive_declarations_do_not_become_perfect_sensitivity(self):
        zero = {'positive_cases': 0, 'negative_cases': 2, 'true_positive': 0,
                'false_negative': 0, 'true_negative': 2, 'false_positive': 0,
                'agreement': 2, 'total': 2, 'positive_agreement': None, 'negative_agreement': 1}
        run = {'condition':'synthetic','replicate':1,'session':'synthetic','complete':True,
               'replay':{'matched':True},'evaluation':{'invariant_audit':{'passed':True}},
               'metrics':{'outcome':'stopped','accepted_decisions':2,'elapsed_ticks':3,
                          'rejected_submissions':0,'ledger_residual':0},'frames':[{}, {}, {}],
               'declarations_evaluation':{'fields':{key:copy.deepcopy(zero) for key in collector.DECLARATION_FIELDS}}}
        summary = collector.declarations_summary([run])
        for value in summary['fields'].values():
            self.assertEqual(value['positive_cases'], 0)
            self.assertIsNone(value['positive_agreement'])
            self.assertEqual(value['negative_agreement'], 1)


if __name__ == '__main__':
    unittest.main()
