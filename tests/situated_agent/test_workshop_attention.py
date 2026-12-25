from copy import deepcopy
from itertools import product
import unittest

from studies.experiment_design_ed1.run import cases
from studies.workshop_b2.spec import fixture
from studies.situated_agent.workshop_clock import run_episode, outcomes_for, map_report
from studies.situated_agent.workshop_attention import AttentionAgent, AttentionDecisions, run_attention_episode


class AttentionTests(unittest.TestCase):
    def test_disabled_gates_reproduce_frozen_workshop_on_144_assignments(self):
        for i, state in enumerate(cases(734000, 12)):
            truth = outcomes_for(state, 1734000 + i)
            for policy, delay in product(('reactive', 'periodic', 'rule_timer', 'model_timed'), (0, .5, 2)):
                with self.subTest(case=i, policy=policy, delay=delay):
                    args = dict(outcomes=truth, policy=policy, delay=delay, attention_cost=1,
                                period=1 if policy == 'periodic' else None)
                    old = run_episode(state, **args)
                    new = run_attention_episode(state, **args)
                    self.assertEqual(old['world_trace'], new['world_trace'])
                    for name in ('final_state', 'outcome', 'wakeups', 'total_cost', 'invalidated_decisions'):
                        self.assertEqual(old[name], new[name], name)

    def test_resource_and_native_timers_have_equal_operations_under_all_gates(self):
        for gr, gt, delay, notify in product((False, True), (False, True), (0, .5, 2), ('all', 'readiness_silent')):
            with self.subTest(report=gr, timer=gt, delay=delay, notify=notify):
                args = dict(outcomes={'A': 'fail', 'B': 'pass', 'C': 'fail'}, gate_report=gr,
                            gate_timer=gt, delay=delay, notify=notify)
                a = run_attention_episode(fixture(), policy='resource_timer', **args)
                b = run_attention_episode(fixture(), policy='model_timed', **args)
                self.assertEqual(a['world_trace'], b['world_trace'])
                self.assertEqual(a['agent_trace'], b['agent_trace'])
                self.assertEqual(a['wakeups'], b['wakeups'])

    def test_gate_keeps_future_action_window_in_case4_regression(self):
        state = fixture(); state['now'] = 37
        state['machines'][0] = dict(job='A', phase='process', end=40, inspections=0)
        state['done'] = {'B': 27, 'C': 31}
        mapped = dict(snapshot=state, observed_first_inspections={}, world_revision=1)
        callbacks = AttentionDecisions(delay=2, policy='model_timed')
        reason, decision = callbacks.fast_check(37, mapped)
        self.assertEqual(reason, 'forced_wait')
        self.assertEqual(decision['next_time'], 38)
        self.assertIsNone(decision['action'])

    def test_possible_action_never_skipped_because_rule_might_prefer_wait(self):
        callbacks = AttentionDecisions(delay=0, policy='model_timed')
        state = fixture()
        mapped = dict(snapshot=state, observed_first_inspections={}, world_revision=1)
        callbacks._action = lambda state: (_ for _ in ()).throw(AssertionError('gate must not select actions'))
        reason, decision = callbacks.fast_check(0, mapped)
        self.assertEqual((reason, decision), ('charged', None))

    def test_information_barrier_is_distinct_from_physical_forced_wait(self):
        state = fixture()
        state['machines'][0] = dict(job='A', phase='inspect', end=1, inspections=0)
        callbacks = AttentionDecisions(delay=2, policy='model_timed')
        reason, decision = callbacks.fast_check(0, dict(snapshot=state, observed_first_inspections={}, world_revision=1))
        self.assertEqual(reason, 'inspection_barrier')
        self.assertEqual(decision['next_time'], 1)
        self.assertEqual(decision['predictions'][0]['at'], 1)

    def test_mixed_timer_report_requires_both_switches(self):
        for gt in (False, True):
            state = fixture()
            state['machines'][0] = dict(job='A', phase='setup', end=10, inspections=0)
            mapped = dict(snapshot=state, observed_first_inspections={}, world_revision=1)
            callbacks = AttentionDecisions(delay=2, policy='model_timed')
            agent = AttentionAgent(callbacks=callbacks, gate_report=True, gate_timer=gt,
                                   assimilate=map_report, decide=callbacks.decide, delay=2,
                                   initial_state=mapped, initial_wake=None, wake_policy='model_timed',
                                   revalidate=callbacks.revalidate, settle_reports=True)
            agent._wake('timer')
            report = dict(event_time=0, received_time=0, source='workshop', sequence=2,
                          world_revision=2, values=dict(snapshot=deepcopy(state), observed_first_inspections={}))
            agent.elapsed = 0
            agent.extTransition({agent.reports_in: [report]})
            agent.intTransition()
            row = next(r for r in agent.state['history'] if r['event'] == 'wake_check')
            self.assertEqual(row['origins'], ['report', 'timer'])
            self.assertEqual(row['gate_checked'], gt)
            self.assertEqual(agent.state['wake_count'], 0 if gt else 1)

    def test_reactive_gate_cannot_invent_a_proactive_alarm(self):
        result = run_attention_episode(fixture(), outcomes={}, policy='reactive',
                                       notify='readiness_silent', gate_report=True, gate_timer=True)
        self.assertEqual(result['status'], 'unfinished')
        checks = [r for r in result['agent_trace'] if r['event'] == 'wake_check']
        self.assertTrue(all('timer' not in r['origins'] for r in checks))


if __name__ == '__main__':
    unittest.main()
