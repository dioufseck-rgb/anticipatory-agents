from copy import deepcopy
import unittest

from studies.workshop_b2 import oracle
from studies.workshop_b2.spec import fixture
from studies.situated_agent.workshop_clock_audit import (
    AuditError, audit_episode_result, audit_world_outcome, audit_world_trace,
    compare_legacy_zero_delay, legacy_episode,
)


class TraceBuilder:
    """Build explicit evaluator fixtures, including physical synchronization."""
    def __init__(self, state, outcomes):
        self.state = deepcopy(state)
        self.truth = {job: outcomes.get(job, 'pass') for job in state['jobs']}
        self.rows = []

    def row(self, kind, until=None, action_id=None, native_action=None, reason=None):
        before = deepcopy(self.state)
        at = before['now'] if until is None else until
        observed = {}
        if kind == 'physical':
            observed = {m['job']: self.truth[m['job']] for m in before['machines']
                        if m['phase'] == 'inspect' and m['inspections'] == 0 and m['end'] <= at}
        after = oracle.advance(before, native_action if kind == 'action_committed' else None,
                               at, self.truth)
        row = dict(seq=len(self.rows), time=at, kind=kind, before=before, after=after,
                   action_id=action_id, native_action=native_action,
                   observed_first_inspections=observed, events=[], report_version=len(self.rows))
        if reason is not None:
            row['reason'] = reason
        self.rows.append(row)
        self.state = deepcopy(after)
        return row


def failed_inspection_trace():
    b = TraceBuilder(fixture(), {'A': 'fail'})
    b.row('action_committed', action_id='start:A', native_action=['start', 0, 'A'])
    b.row('physical', 1)
    # A delayed command arrives while processing is still committed to minute 5.
    b.row('physical', 4)
    b.row('action_rejected', action_id='start:A', reason='illegal_action')
    b.row('physical', 5)
    b.row('action_committed', action_id='inspect:A', native_action=['inspect', 0])
    b.row('physical', 6)
    b.row('physical', 8)
    b.row('action_committed', action_id='inspect:A', native_action=['inspect', 0])
    b.row('physical', 9)
    return b


def legacy_trace(initial, outcomes, episode):
    builder = TraceBuilder(initial, outcomes)
    for step in episode['steps']:
        if step['action_id'] == 'wait':
            builder.row('wait', action_id='wait')
        else:
            builder.row('action_committed', action_id=step['action_id'],
                        native_action=step['native_action'])
        builder.row('physical', step['after']['now'])
        if builder.state != step['after']:
            raise AssertionError('legacy native event step disagrees with oracle fixture')
    return builder


class WorkshopClockAuditTests(unittest.TestCase):
    def test_independent_audit_checks_delayed_progress_and_failed_first_inspection(self):
        builder = failed_inspection_trace()
        result = audit_world_trace(fixture(), {'A': 'fail'}, builder.rows)
        self.assertTrue(result['valid'])
        self.assertEqual(result['actions_checked'], 3)
        self.assertEqual(result['physical_transitions_checked'], 6)
        self.assertEqual(result['rejections_checked'], 1)
        self.assertEqual(result['first_inspections_checked'], 1)
        self.assertEqual(result['elapsed_physical_time'], 9)
        self.assertEqual(result['final_state']['done'], {'A': 9})
        # Time advances through the delayed command but the existing job owns its machine.
        self.assertEqual(builder.rows[2]['after']['machines'][0]['end'], 5)
        self.assertEqual(builder.rows[3]['before'], builder.rows[3]['after'])
        with self.assertRaisesRegex(AuditError, 'incomplete'):
            audit_world_trace(fixture(), {'A': 'fail'}, builder.rows, require_complete=True)

    def test_rejects_reset_deadline_wrong_action_and_early_or_wrong_reveal(self):
        original = failed_inspection_trace().rows
        corruptions = []
        rows = deepcopy(original); rows[2]['after']['machines'][0]['end'] = 7
        corruptions.append(rows)
        rows = deepcopy(original); rows[0]['native_action'] = ['start', 1, 'A']
        corruptions.append(rows)
        rows = deepcopy(original); rows[0]['action_id'] = 'start:B'
        corruptions.append(rows)
        rows = deepcopy(original); rows[5]['observed_first_inspections'] = {'A': 'fail'}
        corruptions.append(rows)
        rows = deepcopy(original); rows[6]['observed_first_inspections'] = {'A': 'pass'}
        corruptions.append(rows)
        rows = deepcopy(original); rows[3]['action_id'] = 'start:B'
        corruptions.append(rows)  # B is physically legal while A processes.
        rows = deepcopy(original); rows[4]['before']['now'] = 3
        corruptions.append(rows)
        rows = deepcopy(original); rows[1]['seq'] = 10
        corruptions.append(rows)
        for i, rows in enumerate(corruptions):
            with self.subTest(corruption=i), self.assertRaises(AuditError):
                audit_world_trace(fixture(), {'A': 'fail'}, rows)

    def test_stale_version_rejection_can_be_physically_legal_but_cannot_change_state(self):
        b = TraceBuilder(fixture(), {})
        b.row('action_rejected', action_id='start:A', reason='stale_observation_version')
        self.assertEqual(audit_world_trace(fixture(), {}, b.rows)['rejections_checked'], 1)
        b.rows[0]['after'] = oracle.advance(fixture(), ['start', 0, 'A'], 0, {})
        with self.assertRaises(AuditError):
            audit_world_trace(fixture(), {}, b.rows)

    def test_legacy_native_episode_matches_independent_trace_and_idle_drain(self):
        initial = fixture(); outcomes = {'A': 'fail', 'B': 'pass', 'C': 'fail'}
        episode = legacy_episode(initial, outcomes, selector='rule')
        self.assertEqual(episode['status'], 'completed')
        self.assertEqual(episode['api_calls'], 0)
        trace = legacy_trace(initial, outcomes, episode)
        before = deepcopy(trace.state)
        trace.row('physical', before['now'] + 5)
        result = compare_legacy_zero_delay(initial, outcomes, trace.rows, episode)
        self.assertTrue(result['matches_legacy'])
        self.assertEqual(result['new_final_time'], result['legacy_final_time'] + 5)
        audit_world_trace(initial, outcomes, trace.rows, require_complete=True)
        changed = deepcopy(episode)
        changed['commitment_schedule'][0]['time'] = .5
        with self.assertRaisesRegex(AuditError, 'differs from legacy'):
            compare_legacy_zero_delay(initial, outcomes, trace.rows, changed)

    def test_computed_legacy_episode_uses_paired_planning_and_keeps_initial_state(self):
        initial = fixture(); saved = deepcopy(initial)
        result = legacy_episode(initial, {'A': 'fail'}, selector='computed', planning_seed=99)
        self.assertEqual(result['status'], 'completed')
        self.assertGreater(result['decisions'], 0)
        self.assertEqual(initial, saved)
        trace = legacy_trace(initial, {'A': 'fail'}, result)
        self.assertTrue(compare_legacy_zero_delay(initial, {'A': 'fail'}, trace.rows, result)['matches_legacy'])

    def test_true_outcome_domain_is_validated(self):
        for outcomes in ({'unknown': 'fail'}, {'A': 'unknown'}, []):
            with self.subTest(outcomes=outcomes), self.assertRaises(ValueError):
                audit_world_trace(fixture(), outcomes, [])

    def test_unfinished_horizon_norm_is_independently_checked(self):
        state = fixture(); state['now'] = 20
        reported = {'status': 'unfinished', 'completed_jobs': 0, 'unfinished_jobs': ['A', 'B', 'C'],
                    'completed_tardiness': 0, 'unfinished_lateness': 99,
                    'unfinished_penalty': 300, 'operating_cost': 399}
        self.assertTrue(audit_world_outcome(state, reported, horizon=20, unfinished_penalty=100)['valid'])
        bad = deepcopy(reported); bad['operating_cost'] = 300
        with self.assertRaisesRegex(AuditError, 'horizon norm'):
            audit_world_outcome(state, bad, horizon=20, unfinished_penalty=100)
        state['now'] = 10
        with self.assertRaisesRegex(AuditError, 'declared horizon'):
            audit_world_outcome(state, reported, horizon=20, unfinished_penalty=100)

    def test_native_coupled_world_all_reports_matches_legacy_nonwait_commitments(self):
        from pypdevs.DEVS import CoupledDEVS
        from pypdevs.simulator import Simulator
        from studies.experiment_design_ed1.policy import fixed_rule
        from studies.situated_agent.scheduler import PhasedAgent
        from studies.situated_agent.workshop_world import WorkshopWorld

        initial = fixture(); outcomes = {'A': 'fail', 'B': 'pass', 'C': 'fail'}

        def decide(now, mapped):
            if mapped['terminal']:
                return {'action': None, 'passivate': True}
            return {'action': fixed_rule(mapped['snapshot'], .3)}

        class AuditCoupling(CoupledDEVS):
            pass

        root = AuditCoupling('audit_integration')
        world = root.addSubModel(WorkshopWorld(initial, outcomes=outcomes, notify='all'))
        agent = root.addSubModel(PhasedAgent(
            assimilate=lambda report, old: deepcopy(report['values']),
            decide=decide, initial_wake=None, delay=0, settle_reports=True))
        root.connectPorts(world.reports_out, agent.reports_in)
        root.connectPorts(agent.proposals_out, world.actions_in)
        simulator = Simulator(root)
        simulator.setClassicDEVS(False)
        simulator.loglevel = None
        simulator.setTerminationCondition(lambda clock, model: world.state['finished'])
        simulator.simulate()
        trace = world.state['trace']
        reference = legacy_episode(initial, outcomes)
        self.assertEqual(world.state['status'], 'completed')
        self.assertTrue(compare_legacy_zero_delay(initial, outcomes, trace, reference)['matches_legacy'])
        self.assertGreater(audit_world_trace(initial, outcomes, trace)['records_checked'], 0)

    def test_full_native_runner_summary_matches_trace_norm_and_attention(self):
        from studies.situated_agent.workshop_clock import run_episode
        initial = fixture(); truth = {'A': 'fail', 'C': 'fail'}
        result = run_episode(initial, outcomes=truth, policy='reactive', delay=0,
                             notify='readiness_silent', horizon=30, attention_cost=.2)
        audit = audit_episode_result(initial, truth, result, horizon=30, attention_rate=.2)
        self.assertTrue(audit['valid'])
        self.assertEqual(result['status'], 'unfinished')
        bad = deepcopy(result); bad['total_cost'] += 1
        with self.assertRaisesRegex(AuditError, 'traced decisions'):
            audit_episode_result(initial, truth, bad, horizon=30, attention_rate=.2)
        bad = deepcopy(result); bad['operating_cost'] -= 100
        with self.assertRaisesRegex(AuditError, 'horizon norm'):
            audit_episode_result(initial, truth, bad, horizon=30, attention_rate=.2)


if __name__ == '__main__':
    unittest.main()
