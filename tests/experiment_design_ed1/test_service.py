import ast
from copy import deepcopy
from itertools import product
from pathlib import Path
import unittest

from studies.experiment_design_ed1 import policy, service
from studies.experiment_design_ed1.service import ExperimentService, WorkBudget, make_request, native_advance, fixed_experiments
from studies.workshop_b2 import oracle, reference
from studies.workshop_b2.spec import fixture, initial, check


class ServiceTests(unittest.TestCase):
    def make(self, state=None, **kwargs):
        return ExperimentService(state or fixture(), planning_seed=991, **kwargs)

    def test_native_replay_all_outcomes_against_independent_calendar(self):
        state = fixture()
        original = deepcopy(state)
        for bits in product(('pass', 'fail'), repeat=3):
            outcomes = dict(zip('ABC', bits))
            svc = self.make(state)
            req = make_request(svc, conditions=[{'job': j, 'first_inspection': v} for j, v in outcomes.items()],
                               outputs=['event_trace', 'readiness', 'resource_occupancy', 'job_completion_times'])
            result = svc.submit(req)
            for path in result['paths']:
                previous = deepcopy(state)
                for event in path['event_trace']:
                    expected = oracle.advance(previous, event['action'], event['time'], outcomes)
                    self.assertEqual(service.observation(expected), {k: event[k] for k in service.observation(expected)})
                    check(expected)
                    previous = expected
                self.assertEqual(previous, path['end_snapshot'])
                self.assertEqual(path['status'], 'completed')
        self.assertEqual(original, state)

    def test_active_work_and_absolute_deadline_preserved(self):
        state = reference.advance(fixture(), ['start', 0, 'A'], 2, {})
        self.assertEqual(state['machines'][0]['end'], 5)
        svc = self.make(state)
        result = svc.submit(make_request(svc, roots=['start:B'], event_epochs=2, outputs=['event_trace']))
        path = result['paths'][0]
        self.assertEqual(path['event_trace'][0]['machines'][0], state['machines'][0])
        self.assertEqual(path['event_trace'][1]['machines'][0]['end'], 5)
        self.assertEqual(path['event_epochs'], 2)
        self.assertIsNone(path['terminal_cost'])
        self.assertEqual(svc.snapshot, state)

    def test_simultaneous_completion_is_one_epoch(self):
        state = fixture()
        state['now'] = 2
        state['machines'] = [dict(job=j, phase='process', end=5, inspections=0) for j in 'AB']
        svc = self.make(state, work_limit=1)
        result = svc.submit(make_request(svc, roots=['wait'], event_epochs=2, outputs=['event_trace']))
        path = result['paths'][0]
        self.assertEqual(path['event_epochs'], 1)
        self.assertEqual(path['end_snapshot']['now'], 5)
        self.assertEqual([m['phase'] for m in path['end_snapshot']['machines']], ['await_inspection'] * 2)

    def test_release_counts_as_event_epoch(self):
        state = fixture()
        state['jobs']['B']['release'] = 3
        svc = self.make(state)
        path = svc.submit(make_request(svc, roots=['start:A'], event_epochs=2, outputs=['event_trace']))['paths'][0]
        events = [e['time'] for e in path['event_trace'] if e['kind'] == 'event']
        self.assertEqual(events, [1, 2])
        self.assertEqual(path['stop_reason'], 'horizon')

    def test_budget_enforced_at_every_transition_boundary(self):
        for cap in range(1, 65):
            svc = self.make(work_limit=cap)
            result = svc.submit(make_request(svc, replications=8, outputs=['event_trace']))
            self.assertEqual(result['work_used'], cap)
            self.assertEqual(sum(len(p['event_trace']) for p in result['paths']), cap)
            self.assertEqual(svc.budget.remaining, 0)
            for p in result['paths']:
                check(p['end_snapshot'])
                if p['status'] != 'completed':
                    self.assertIsNone(p['terminal_cost'])
            for summary in result['summary'].values():
                if not summary['all_requested_paths_completed']:
                    self.assertIsNone(summary['mean_terminal_cost'])
                    self.assertIsNone(summary['sample_sd'])
        one = self.make(work_limit=1)
        path = one.submit(make_request(one, roots=['start:A']))['paths'][0]
        self.assertEqual(path['end_snapshot']['machines'][0]['phase'], 'setup')
        self.assertEqual(path['simulator_calls'], 1)

    def test_budget_shared_across_queries_and_repeats_charged(self):
        svc = self.make(work_limit=512)
        first = svc.submit(make_request(svc, roots=['start:A']))
        second = svc.submit(make_request(svc, roots=['start:A'], query_id='second'))
        self.assertEqual(first['paths'], second['paths'])
        self.assertEqual(first['work_used'], second['work_used'])
        self.assertEqual(svc.budget.used, first['work_used'] * 2)

    def test_common_random_numbers_and_condition_probability(self):
        svc = self.make(work_limit=10000)
        before = svc._outcomes(0, {})
        conditional = svc._outcomes(0, {'A': 'fail'})
        self.assertEqual({j: before[j] for j in 'BC'}, {j: conditional[j] for j in 'BC'})
        r = svc.submit(make_request(svc, conditions=[{'job': 'A', 'first_inspection': 'fail'},
                                                    {'job': 'B', 'first_inspection': 'pass'}], replications=2))
        self.assertAlmostEqual(r['condition_probability'], 0.21)
        self.assertEqual(r['sampling_scope'], 'conditional')
        self.assertEqual(len(r['paired_complete_replications']), 2)
        self.assertEqual([p['planning_replication_id'] for p in r['paths'][:3]], [r['paths'][0]['planning_replication_id']] * 3)

    def test_invalid_requests_do_not_mutate_or_spend_model_work(self):
        edits = [({'snapshot_id': 'old'}, 'stale_snapshot'),
                 ({'model_version': 'old'}, 'model_version_mismatch'),
                 ({'root_actions': ['start:C'], 'query_type': 'scenario_diagnostic'}, 'illegal_root_action'),
                 ({'conditions': [{'job': 'A', 'first_inspection': 'pass'}, {'job': 'A', 'first_inspection': 'fail'}]}, 'duplicate_or_contradictory_condition'),
                 ({'conditions': [{'job': 'D', 'first_inspection': 'pass'}]}, 'unknown_condition_job'),
                 ({'continuation_policy': 'optimal'}, 'invalid_contract'),
                 ({'seed': 1}, 'invalid_contract'),
                 ({'horizon': {'kind': 'events', 'event_epochs': 3}}, 'invalid_contract')]
        for edit, expected in edits:
            svc = self.make()
            req = make_request(svc)
            req.update(edit)
            response = svc.submit(req)
            self.assertEqual(response['error'], expected)
            self.assertEqual(response['rounds_remaining'], 2)
            self.assertEqual(svc.budget.used, 0)
            self.assertEqual(svc.snapshot, fixture())

    def test_past_outcomes_cannot_be_reconditioned(self):
        for done in (False, True):
            state = fixture()
            state['now'] = 10
            if done:
                state['done']['A'] = 9
            else:
                state['machines'][0].update(job='A', phase='rework', end=12, inspections=1)
            svc = self.make(state)
            req = make_request(svc, conditions=[{'job': 'A', 'first_inspection': 'fail'}])
            self.assertEqual(svc.submit(req)['error'], 'condition_overwrites_observation')

    def test_stale_lifecycle_and_copied_results(self):
        svc = self.make()
        result = svc.submit(make_request(svc))
        result['paths'].clear()
        self.assertTrue(svc.ledger[0]['response']['paths'])
        copy = svc.snapshot
        copy['now'] = 999
        self.assertEqual(svc.snapshot['now'], 0)
        svc.invalidate()
        self.assertTrue(svc.ledger[0]['stale'])
        self.assertEqual(svc.submit(make_request(svc, query_id='new'))['error'], 'stale_snapshot')

    def test_round_limit_duplicate_id_and_empty_budget(self):
        svc = self.make(max_rounds=2)
        svc.submit(make_request(svc))
        self.assertEqual(svc.submit(make_request(svc))['error'], 'duplicate_query_id')
        self.assertEqual(svc.submit(make_request(svc, query_id='new'))['error'], 'round_limit')
        svc = self.make(work_limit=0)
        self.assertEqual(svc.submit(make_request(svc))['error'], 'work_budget_exhausted')

    def test_fixed_round_robin_and_rotation(self):
        svc = self.make(work_limit=10000)
        result = fixed_experiments(svc, case_index=1, decision_index=0, replications=2)
        self.assertEqual([p['root_action'] for p in result['paths']], ['start:B', 'wait', 'start:A'] * 2)
        self.assertEqual(result['sampling_scope'], 'unconditional')

    def test_no_clock_reversal_or_impossible_condition(self):
        with self.assertRaises(ValueError):
            native_advance(fixture(), None, -1, {}, WorkBudget(10))
        svc = self.make(failure_probability=0)
        self.assertEqual(svc.submit(make_request(svc, conditions=[{'job': 'A', 'first_inspection': 'fail'}]))['error'],
                         'zero_probability_condition')

    def test_bad_snapshots_and_no_actual_world_input(self):
        for value in (0, -1, float('nan'), float('inf')):
            state = fixture()
            state['jobs']['A']['process'] = value
            with self.assertRaises(ValueError):
                self.make(state)
        with self.assertRaises(TypeError):
            self.make(actual_outcomes={'A': 'fail'})
        state = fixture()
        state['hidden_outcomes'] = {'A': 'fail'}
        with self.assertRaises(ValueError):
            self.make(state)
        # Production modules must not import a private evaluator or LLM client.
        for module in (service, policy):
            tree = ast.parse(Path(module.__file__).read_text())
            imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
            self.assertFalse(any(name and ('oracle' in name or 'b2_use' in name or 'openai' in name) for name in imports))

    def test_different_planning_streams_have_different_replication_ids(self):
        first = self.make()
        other = ExperimentService(fixture(), planning_seed=992)
        a = first.submit(make_request(first))['paths'][0]['planning_replication_id']
        b = other.submit(make_request(other))['paths'][0]['planning_replication_id']
        self.assertNotEqual(a, b)


if __name__ == '__main__':
    unittest.main()
