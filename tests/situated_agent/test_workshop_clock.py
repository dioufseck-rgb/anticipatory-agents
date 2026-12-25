from copy import deepcopy
import unittest

from studies.workshop_b2.spec import fixture
from studies.workshop_b2.reference import advance
from studies.situated_agent.scheduler import PhasedAgent
from studies.situated_agent.contracts import Report, report_to_scheduler
from studies.situated_agent.workshop_clock import project_visible, run_episode, WorkshopDecisions
from studies.situated_agent.workshop_clock_audit import (
    audit_world_trace, legacy_episode, compare_legacy_zero_delay, audit_world_outcome)


class WorkshopClockTests(unittest.TestCase):
    def test_typed_report_bridge_preserves_times_and_payload_isolation(self):
        payload = {'snapshot': fixture()}
        report = Report('r1', 2, 3, 'desk', 'observation', payload, ('r0',))
        exported = report_to_scheduler(report, sequence=10)
        self.assertEqual((exported['event_time'], exported['received_time']), (2, 3))
        self.assertEqual(exported['retracts'], ['r0'])
        exported['values']['snapshot']['now'] = 99
        self.assertEqual(payload['snapshot']['now'], 0)
        with self.assertRaises(ValueError):
            report_to_scheduler(Report('r2', 4, 3, 'desk', 'observation'), sequence=11)

    def test_unknown_first_inspection_is_not_silently_assumed_to_pass(self):
        state = fixture()
        state['machines'][0] = {'job': 'A', 'phase': 'inspect', 'end': 3, 'inspections': 0}
        mapped = {'snapshot': state, 'observed_first_inspections': {}, 'world_revision': 1}
        predicted, barrier = project_visible(mapped, 6)
        self.assertEqual(barrier, 3)
        self.assertLess(predicted['now'], 3)
        self.assertEqual(predicted['machines'][0]['phase'], 'inspect')
        self.assertNotIn('A', predicted['done'])
        reported = advance(state, None, 3, {'A': 'fail'})
        predicted, barrier = project_visible({'snapshot': reported,
            'observed_first_inspections': {'A': 'fail'}}, 5)
        self.assertIsNone(barrier)
        self.assertEqual(predicted['machines'][0]['phase'], 'await_inspection')

    def test_numeric_report_sequences_do_not_rewind_mapped_state(self):
        seen = []
        def mapper(report, state):
            seen.append(report['sequence'])
            return {'value': report['sequence']}
        agent = PhasedAgent(assimilate=mapper, decide=lambda t, s: {'action': None})
        reports = [{'sequence': n, 'event_time': 0, 'received_time': 0, 'source': 'world'} for n in (10, 9)]
        agent.elapsed = 0
        agent.extTransition({agent.reports_in: reports})
        self.assertEqual(seen, [9, 10])
        self.assertEqual(agent.state['mapped_state']['value'], 10)

    def test_zero_delay_report_driven_loop_preserves_legacy_commitments(self):
        state, truth = fixture(), {'A': 'fail', 'B': 'pass', 'C': 'fail'}
        result = run_episode(state, outcomes=truth)
        reference = legacy_episode(state, truth)
        self.assertTrue(compare_legacy_zero_delay(state, truth, result['world_trace'], reference)['matches_legacy'])
        self.assertEqual(result['status'], 'completed')

    def test_inspection_report_precedes_same_time_timer_decision(self):
        state = fixture()
        state['machines'][0] = {'job': 'A', 'phase': 'inspect', 'end': 3, 'inspections': 0}
        result = run_episode(state, outcomes={'A': 'fail'}, policy='model_timed', delay=1)
        records = [r for r in result['decision_trace'] if r['time'] == 3]
        self.assertEqual(len(records), 1)
        self.assertNotEqual(records[0]['status'], 'await_observed_inspection')
        self.assertFalse(any(r['kind'] == 'action_rejected' for r in result['world_trace']))

    def test_world_progresses_during_deliberation_and_norm_is_checked(self):
        state, truth = fixture(), {'A': 'fail', 'B': 'pass', 'C': 'fail'}
        result = run_episode(state, outcomes=truth, delay=2, policy='model_timed', attention_cost=.1)
        audit_world_trace(state, truth, result['world_trace'], require_complete=True)
        self.assertTrue(audit_world_outcome(result['final_state'], result['outcome'],
                                          horizon=100, unfinished_penalty=100)['valid'])
        intervals = [(r['time'], r['time'] + r['computation_duration']) for r in result['agent_trace']
                     if r['event'] == 'decision_start']
        self.assertTrue(any(a < event['time'] < b for a, b in intervals for event in result['world_trace']
                            if event['kind'] == 'physical' and event['events']))

    def test_silent_reactive_failure_retained_and_charged(self):
        result = run_episode(fixture(), outcomes={}, notify='readiness_silent', attention_cost=.1)
        self.assertEqual(result['status'], 'unfinished')
        self.assertGreater(len(result['unfinished_jobs']), 0)
        self.assertEqual(result['final_state']['now'], 100)
        self.assertTrue(audit_world_outcome(result['final_state'], result['outcome'],
                                          horizon=100, unfinished_penalty=100)['valid'])
        self.assertAlmostEqual(result['total_cost'], result['operating_cost'] + .1 * result['wakeups'])

    def test_computed_wait_remains_valid_without_new_evidence(self):
        state = fixture()
        mapped = {'snapshot': state, 'observed_first_inspections': {}, 'world_revision': 4}
        actor = WorkshopDecisions(selector='computed')
        self.assertTrue(actor.revalidate({'action': None, 'effective_at': 0, 'input_revision': 4}, mapped))
        mapped['world_revision'] = 5
        self.assertFalse(actor.revalidate({'action': None, 'effective_at': 0, 'input_revision': 4}, mapped))


if __name__ == '__main__':
    unittest.main()
