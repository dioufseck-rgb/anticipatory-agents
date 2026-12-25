from copy import deepcopy
import unittest

from studies.workshop_b2.spec import fixture
from studies.situated_agent.attention_audit import audit_attention_episode, gate_verdict_from_reports
from studies.situated_agent.workshop_clock_audit import AuditError
from studies.situated_agent.workshop_attention import run_attention_episode


class AttentionAuditTests(unittest.TestCase):
    def episode(self, **kwargs):
        options = dict(policy='model_timed', delay=.5, gate_report=True, gate_timer=True,
                       notify='readiness_silent')
        options.update(kwargs)
        return run_attention_episode(fixture(), outcomes={'A': 'fail', 'C': 'fail'}, **options)

    def audit(self, result, **kwargs):
        return audit_attention_episode(fixture(), {'A': 'fail', 'C': 'fail'}, result, **kwargs)

    def test_public_predicate_separates_wait_information_barrier_and_real_choice(self):
        state = fixture()
        self.assertEqual(gate_verdict_from_reports(state, {}, .5), 'charged')
        state['machines'][0] = {'job': 'A', 'phase': 'setup', 'end': 3, 'inspections': 0}
        self.assertEqual(gate_verdict_from_reports(state, {}, 2), 'forced_wait')
        # When the setup ends, another idle machine can start a known available job.
        self.assertEqual(gate_verdict_from_reports(state, {}, 3), 'charged')
        state['machines'][0] = {'job': 'A', 'phase': 'inspect', 'end': 3, 'inspections': 0}
        self.assertEqual(gate_verdict_from_reports(state, {}, 3), 'inspection_barrier')
        self.assertEqual(gate_verdict_from_reports(state, {}, 9), 'inspection_barrier')
        # The predicate has no private-outcomes parameter; an observed failure is public history.
        self.assertEqual(gate_verdict_from_reports(state, {'A': 'fail'}, 4), 'charged')
        self.assertEqual(gate_verdict_from_reports(state, {}, 4, terminal=True), 'terminal')

    def test_all_clock_policies_full_and_fast_pass_independent_audit(self):
        for policy in ('reactive', 'periodic', 'rule_timer', 'resource_timer', 'model_timed'):
            for gated in (False, True):
                with self.subTest(policy=policy, gated=gated):
                    result = self.episode(policy=policy, period=1 if policy == 'periodic' else None,
                                          gate_report=gated, gate_timer=gated)
                    audit = self.audit(result)
                    self.assertTrue(audit['valid'])
                    counts = audit['attention_counts']
                    self.assertEqual(counts['wake_opportunities'], counts['fast_skips'] + counts['charged_decisions'])
                    if gated:
                        self.assertGreater(counts['fast_skips'], 0)
                    else:
                        self.assertEqual(counts['fast_skips'], 0)
                        self.assertEqual(counts['gate_checks'], 0)

    def test_gate_price_is_posthoc_and_does_not_rewrite_execution_cost(self):
        result = self.episode()
        saved = deepcopy(result)
        audit = self.audit(result, gate_price=.125)
        self.assertEqual(audit['gate_cost'], .125 * result['attention_metrics']['gate_checks'])
        self.assertEqual(audit['priced_total_cost'], result['total_cost'] + audit['gate_cost'])
        self.assertEqual(result, saved)
        self.assertFalse(audit['gate_host_samples_complete'])

    def test_counter_and_forecast_tampering_is_rejected(self):
        original = self.episode()
        for key in ('report_count', 'wake_opportunities', 'gate_checks', 'fast_skips', 'charged_decisions'):
            altered = deepcopy(original); altered['attention_metrics'][key] += 1
            with self.subTest(counter=key), self.assertRaises(AuditError):
                self.audit(altered)
        altered = deepcopy(original); altered['attention_metrics']['gate_host_seconds'] = -1
        with self.assertRaises(AuditError):
            self.audit(altered)
        altered = deepcopy(original); altered['forecast_metrics']['alarm_calls'] += 1
        with self.assertRaises(AuditError):
            self.audit(altered)

    def test_gate_cannot_skip_a_real_choice_or_relabel_a_trigger(self):
        original = self.episode()
        check_index = next(i for i, row in enumerate(original['agent_trace']) if row['event'] == 'wake_check')
        self.assertEqual(original['agent_trace'][check_index]['outcome'], 'charged')
        altered = deepcopy(original); altered['agent_trace'][check_index]['outcome'] = 'forced_wait'
        with self.assertRaisesRegex(AuditError, 'predicate'):
            self.audit(altered)
        altered = deepcopy(original); altered['agent_trace'][check_index]['origins'] = ['timer']
        with self.assertRaisesRegex(AuditError, 'trigger events'):
            self.audit(altered)
        altered = deepcopy(original); altered['gate_report'] = False
        with self.assertRaisesRegex(AuditError, 'eligibility'):
            self.audit(altered)

    def test_unseen_outcome_and_fabricated_report_state_are_rejected(self):
        original = self.episode()
        report_index = next(i for i, row in enumerate(original['agent_trace']) if row['event'] == 'report')
        altered = deepcopy(original)
        altered['agent_trace'][report_index]['report']['values']['observed_first_inspections']['A'] = 'fail'
        with self.assertRaisesRegex(AuditError, 'premature'):
            self.audit(altered)
        altered = deepcopy(original)
        altered['agent_trace'][report_index]['report']['values']['snapshot']['jobs']['A']['process'] = 1000
        with self.assertRaisesRegex(AuditError, 'physical history'):
            self.audit(altered)

    def test_inspection_barrier_and_terminal_skips_are_audited_separately(self):
        result = self.episode(delay=2, notify='all')
        audit = self.audit(result)
        self.assertGreater(audit['wake_outcomes']['inspection_barrier'], 0)
        index = next(i for i, row in enumerate(result['agent_trace'])
                     if row['event'] == 'wake_check' and row['outcome'] == 'inspection_barrier')
        altered = deepcopy(result); altered['agent_trace'][index]['outcome'] = 'forced_wait'
        with self.assertRaisesRegex(AuditError, 'predicate'):
            self.audit(altered)
        # Final report can be delivered before its zero-time terminal check executes;
        # terminal skips are counted only if they appear in the execution history.
        self.assertEqual(audit['wake_outcomes']['terminal'], sum(
            row['event'] == 'wake_check' and row['outcome'] == 'terminal' for row in result['agent_trace']))

    def test_revalidation_remains_charged_even_with_timer_gating_enabled(self):
        result = self.episode(policy='periodic', period=1, delay=2, notify='all',
                              gate_report=False, gate_timer=True)
        audit = self.audit(result)
        self.assertGreater(audit['wake_origins']['revalidation'], 0)
        index = next(i for i, row in enumerate(result['agent_trace'])
                     if row['event'] == 'wake_check' and row['origins'] == ['revalidation'])
        self.assertFalse(result['agent_trace'][index]['gate_eligible'])
        altered = deepcopy(result); altered['agent_trace'][index]['gate_eligible'] = True
        altered['agent_trace'][index]['gate_checked'] = True
        with self.assertRaisesRegex(AuditError, 'eligibility'):
            self.audit(altered)


if __name__ == '__main__':
    unittest.main()
