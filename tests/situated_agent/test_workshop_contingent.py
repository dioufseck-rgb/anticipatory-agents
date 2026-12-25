from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.audit_workshop_contingent_archive import verify
from studies.experiment_design_ed1.run import cases
from studies.situated_agent import workshop_contingent_experiment as experiment
from studies.situated_agent.contingent_audit import audit_contingent_episode
from studies.situated_agent.workshop_attention import run_attention_episode
from studies.situated_agent.workshop_clock import outcomes_for
from studies.situated_agent.workshop_clock_audit import AuditError
from studies.situated_agent.workshop_contingent import ContingentDecisions, run_contingent_episode
from studies.workshop_b2.reference import advance

CASES = cases(52000000, 12)
WORLDS = [outcomes_for(s, 53000000 + i) for i, s in enumerate(CASES)]
TRACES = ('world_trace', 'agent_trace', 'decision_trace')


def both(i, **kwargs):
    return run_contingent_episode(CASES[i], outcomes=WORLDS[i], prepare='conditional', lead=True, **kwargs)


def one_job(inspect=2., **changes):
    """One job in inspection until `inspect`; a second job waits for the technician."""
    job = dict(release=0., setup=1., process=1., inspect=inspect, rework=1., due=5., weight=1)
    return dict(now=0., jobs={'A': job, 'B': dict(job)}, done={}, machines=[
        dict(job='A', phase='inspect', end=inspect, inspections=0),
        dict(job=None, phase='idle', end=None, inspections=0)])


class ContingentTests(unittest.TestCase):
    def test_no_preparation_reproduces_the_attention_study(self):
        for i in range(4):
            for policy in ('reactive', 'periodic', 'rule_timer', 'resource_timer', 'model_timed'):
                for gates in (False, True):
                    for delay in (0., .5, 2.):
                        with self.subTest(i=i, policy=policy, gates=gates, delay=delay):
                            shared = dict(outcomes=WORLDS[i], policy=policy, delay=delay,
                                          period=1. if policy == 'periodic' else None)
                            new = run_contingent_episode(CASES[i], gates=gates, **shared)
                            old = run_attention_episode(CASES[i], gate_report=gates, gate_timer=gates, **shared)
                            for key in (*TRACES, 'total_cost'):
                                self.assertEqual(new[key], old[key])

    def test_prototype_losses_are_reproduced(self):
        expected = [54, 10, 31, 28, 99, 30, 14, 76, 22, 67, 29, 34]
        self.assertEqual([both(i, delay=2.)['operating_cost'] for i in range(12)], expected)

    def test_zero_delay_preparation_is_inert(self):
        for i in range(4):
            for gates in (False, True):
                prepared = both(i, delay=0., gates=gates, branch_time=1.)
                waiting = run_contingent_episode(CASES[i], outcomes=WORLDS[i], delay=0., gates=gates)
                self.assertEqual(prepared['world_trace'], waiting['world_trace'])
                self.assertEqual(prepared['attention_metrics']['prepared_plans'], 0)

    def test_hidden_result_cannot_change_earlier_records(self):
        for i in range(6):
            shared = dict(delay=.5, gates=True, prepare='conditional', lead=True)
            first = run_contingent_episode(CASES[i], outcomes=WORLDS[i], **shared)
            reveal = next(r for r in first['world_trace'] if r['observed_first_inspections'])
            job, result = next(iter(reveal['observed_first_inspections'].items()))
            flipped = {**WORLDS[i], job: 'fail' if result == 'pass' else 'pass'}
            second = run_contingent_episode(CASES[i], outcomes=flipped, **shared)

            def before(run):
                return [r for r in run['agent_trace'] if r['time'] < reveal['time']]
            self.assertTrue(any(r['event'] == 'plan_prepared' for r in before(first)))
            self.assertEqual(before(first), before(second))

    def test_preparation_window_boundaries(self):
        def window(now, *, delay, branch_time=0., inspect=2., prepare='conditional'):
            d = ContingentDecisions(delay=delay, policy='model_timed', prepare=prepare, lead=True, branch_time=branch_time)
            state = one_job(inspect); state['now'] = now
            return d.window(now, dict(snapshot=state, observed_first_inspections={}, terminal=False))
        self.assertIsNone(window(1.25, delay=.5))                       # too early
        self.assertEqual(window(1.5, delay=.5), ('A', 2.))              # ready exactly with the result
        self.assertEqual(window(1.75, delay=.5), ('A', 2.))             # late, still beats waiting
        self.assertEqual(window(1., delay=.5, branch_time=1.), ('A', 2.))
        self.assertIsNone(window(1.5, delay=.5, branch_time=1.))        # tie with waiting
        self.assertIsNone(window(0., delay=2., branch_time=1.))         # never fits a 2-unit inspection
        self.assertIsNone(window(1.5, delay=.5, prepare='likely', inspect=3.))

    def test_prepared_action_starts_when_the_result_arrives(self):
        for i in range(6):
            run = both(i, delay=.5)
            starts = {r['time'] for r in run['world_trace'] if r['kind'] == 'action_committed'}
            chosen = [r for r in run['agent_trace'] if r['event'] == 'branch_selected' and r['action']]
            self.assertTrue(chosen)
            self.assertTrue(all(r['time'] in starts for r in chosen))

    def test_wrong_forecast_is_charged_and_replanned(self):
        misses = 0
        for i in range(8):
            run = run_contingent_episode(CASES[i], outcomes=WORLDS[i], delay=1., prepare='likely', lead=True)
            history = run['agent_trace']
            for k, row in enumerate(history):
                if row['event'] == 'branch_missing':
                    misses += 1
                    self.assertEqual(row['result'], 'fail')
                    self.assertEqual(history[k + 1]['event'], 'decision_invalidated')
                    self.assertEqual(next(r for r in history[k:] if r['event'] == 'decision_start')['time'], row['time'])
            self.assertEqual(run['attention_metrics']['extra_branches'], 0)
        self.assertGreater(misses, 0)

    def test_prepared_certificate_does_not_run_the_selector_again(self):
        state = one_job(); state['now'] = 1.5
        d = ContingentDecisions(delay=.5, policy='model_timed', prepare='conditional', lead=True)
        source = dict(snapshot=state, observed_first_inspections={}, terminal=False, world_revision=1)
        plan = d.decide(1.5, source)
        actual = dict(snapshot=advance(state, None, 2., {'A': 'pass'}),
                      observed_first_inspections={'A': 'pass'}, terminal=False, world_revision=2)
        with patch.object(d, '_action', side_effect=AssertionError('unpaid selector call')):
            self.assertTrue(d.revalidate(plan['branches']['pass'], actual))
            self.assertFalse(d.revalidate(plan['branches']['fail'], actual))

    def test_prepared_certificate_rejects_still_legal_state_and_configuration_changes(self):
        state = one_job(); state['now'] = 1.5
        d = ContingentDecisions(delay=.5, policy='model_timed', prepare='conditional', lead=True)
        source = dict(snapshot=state, observed_first_inspections={}, terminal=False, world_revision=1)
        branch = d.decide(1.5, source)['branches']['pass']
        actual = dict(snapshot=advance(state, None, 2., {'A': 'pass'}),
                      observed_first_inspections={'A': 'pass'}, terminal=False, world_revision=2)
        changed = deepcopy(actual); changed['snapshot']['jobs']['B']['due'] += 1
        self.assertEqual(d._action(changed['snapshot'])[0], branch['action'])
        self.assertFalse(d.revalidate(branch, changed))
        self.assertTrue(d.revalidate(branch, actual))
        d.failure_probability = .4
        self.assertFalse(d.revalidate(branch, actual))

    def test_prepared_certificate_cannot_be_retimed(self):
        state = one_job(); state['now'] = 1.5
        d = ContingentDecisions(delay=.5, policy='model_timed', prepare='conditional', lead=True)
        source = dict(snapshot=state, observed_first_inspections={}, terminal=False, world_revision=1)
        branch = d.decide(1.5, source)['branches']['pass']
        late = dict(snapshot=advance(state, None, 2.25, {'A': 'pass'}),
                    observed_first_inspections={'A': 'pass'}, terminal=False, world_revision=2)
        self.assertFalse(d.revalidate(branch, late))
        branch['effective_at'] = 2.25
        self.assertFalse(d.revalidate(branch, late))

    def test_gate_skips_when_no_result_allows_an_action(self):
        state = one_job()
        state['jobs']['B']['release'] = 50.
        d = ContingentDecisions(delay=.5, policy='model_timed', prepare='conditional', lead=True)
        state['now'] = 1.5
        verdict, decision = d.fast_check(1.5, dict(snapshot=state, observed_first_inspections={},
                                                   terminal=False, world_revision=1))
        self.assertEqual((verdict, decision['action'], decision['next_time']), ('forced_wait_prepared', None, 2.))

    def test_all_arms_pass_the_independent_audit(self):
        for i in range(3):
            for notify, gates, delay in experiment.SETTINGS:
                for policy in experiment.POLICIES:
                    for prepare, lead, b in experiment.arms(policy, delay):
                        with self.subTest(i=i, notify=notify, gates=gates, delay=delay, policy=policy, prepare=prepare, b=b):
                            run = run_contingent_episode(CASES[i], outcomes=WORLDS[i], policy=policy, delay=delay,
                                                         period=1. if policy == 'periodic' else None, notify=notify,
                                                         gates=gates, prepare=prepare, lead=lead, branch_time=b)
                            self.assertTrue(audit_contingent_episode(CASES[i], WORLDS[i], run)['valid'])

    def test_audit_rejects_tampering(self):
        run = both(0, delay=.5, gates=True)

        def change(event, **fields):
            bad = deepcopy(run)
            next(r for r in bad['agent_trace'] if r['event'] == event).update(fields)
            return bad
        bad_branch = deepcopy(run)
        row = next(r for r in bad_branch['agent_trace'] if r['event'] == 'plan_prepared')
        row['branches']['pass'] = 'start:Z'
        bad_metric = deepcopy(run); bad_metric['attention_metrics']['extra_branches'] -= 1
        reported = next(r for r in run['agent_trace'] if r['event'] == 'branch_selected')['result']
        for name, bad in dict(branch=bad_branch, metric=bad_metric,
                              result=change('branch_selected', result='fail' if reported == 'pass' else 'pass'),
                              duration=change('decision_start', computation_duration=0.),
                              window=change('wake_check', prepared=True),
                              cost={**run, 'total_cost': run['total_cost'] - 1}).items():
            with self.subTest(name), self.assertRaises(AuditError):
                audit_contingent_episode(CASES[0], WORLDS[0], bad)

    def test_invalid_configurations_are_refused(self):
        for kwargs in (dict(prepare='maybe'), dict(lead=True), dict(prepare='likely', branch_time=.5),
                       dict(prepare='conditional', branch_time=-1), dict(prepare='conditional', lead=True, policy='reactive')):
            with self.subTest(kwargs), self.assertRaises(ValueError):
                ContingentDecisions(**{'delay': 1., 'policy': 'model_timed', **kwargs})


class ContingentExperimentTests(unittest.TestCase):
    SEEDS = dict(tuning=990000, development=991000, tuning_world=1990000, development_world=1991000)

    def test_design_size_matches_the_protocol(self):
        development = sum(len(experiment.arms(p, d)) for _, _, d in experiment.SETTINGS for p in experiment.POLICIES)
        tuned = sum(len(experiment.arms('periodic', d)) for _, _, d in experiment.SETTINGS)
        self.assertEqual((development * 32, tuned * 4 * 12), (6336, 1440))

    def test_support_rule_needs_both_margin_and_interval(self):
        def row(cost):
            return dict(operating_cost=cost, wakeups=0, total_cost=cost, attention_metrics=dict(extra_branches=0))
        base = [row(100. + i) for i in range(12)]
        for shift, expected in ((-20, True), (-2, False), (3, False)):
            result = experiment.contrast('x', base, [row(r['total_cost'] + shift) for r in base], family=9)
            self.assertIs(result['supported'], expected)
        mixed = [row(r['total_cost'] + (-100 if i == 0 else 1)) for i, r in enumerate(base)]
        self.assertFalse(experiment.contrast('x', base, mixed, family=9)['supported'])

    def test_overrides_cannot_touch_protocol_seeds(self):
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(ValueError):
            experiment.run(Path(temp) / 'x', sizes=dict(tuning=1, development=1))

    def test_small_run_archives_and_verifies(self):
        settings = (('all', True, 0.), ('all', True, .5))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'smoke'
            experiment.run(out, sizes=dict(tuning=1, development=2), seeds=self.SEEDS, settings=settings)
            result = verify(out)
            self.assertEqual((result['status'], result['smoke']), ('passed', True))
            self.assertIn('NOT EVIDENCE', (out / 'REPORT.md').read_text())
            original = (out / 'summary.csv').read_text()
            header, first, *rest = original.splitlines()
            for column in ('completed', 'mean_operating_cost', 'mean_total_price_1'):
                fields = first.split(','); fields[header.split(',').index(column)] = '1'
                (out / 'summary.csv').write_text('\n'.join([header, ','.join(fields), *rest]) + '\n')
                with self.subTest(column), self.assertRaises(Exception):
                    verify(out)
            (out / 'summary.csv').write_text(original)
            self.assertEqual(verify(out)['status'], 'passed')

    def test_failed_assignment_is_retained(self):
        real, calls = experiment.audit_contingent_episode, []

        def fail_third(*args, **kwargs):
            calls.append(1)
            if len(calls) == 3:
                raise RuntimeError('injected')
            return real(*args, **kwargs)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'broken'
            with patch.object(experiment, 'audit_contingent_episode', side_effect=fail_third), \
                    self.assertRaisesRegex(RuntimeError, 'injected'):
                experiment.run(out, sizes=dict(tuning=1, development=2), seeds=self.SEEDS, settings=(('all', True, .5),))
            self.assertEqual(json.loads((out / 'failure.json').read_text())['completed_assignments'], 2)
            self.assertEqual(len((out / 'assignment_journal.jsonl').read_text().splitlines()), 2)
            self.assertTrue((out / 'failed_assignment.json.gz').exists())
            self.assertFalse((out / 'audit.json').exists())


if __name__ == '__main__':
    unittest.main()
