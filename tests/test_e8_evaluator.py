import unittest
from unittest.mock import patch
from studies.build_evidence_e8.evaluator import fitted_rate,rule_fit,plans,select,closed_loop_fixture,diagnostic_jobs
from studies.build_evidence_e8.fixtures import FixtureModel,context_from_jobs

class EvaluatorChecks(unittest.TestCase):
    def test_cost_tuning_uses_only_fitted_model_not_oracle(self):
        from studies.build_evidence_e8.evaluator import tune_rule_cost
        c=context_from_jobs(diagnostic_jobs(3))
        op=dict(operation="fit",context=c,history=[])
        with patch("studies.build_evidence_e8.evaluator.oracle.advance",side_effect=AssertionError("oracle leak")):
            got=tune_rule_cost([op])
        self.assertFalse(got["oracle_used"]);self.assertEqual(got["parameters"]["n"],0)
        self.assertEqual(set(got["training_mean_forecast_cost"]),{"due","weight","work"})

    def test_rate_counts_first_result_not_repeat_inspections(self):
        ops=[dict(operation='x',history=[dict(kind='inspection_result',job='A',result='fail'),dict(kind='inspection_result',job='A',result='pass'),dict(kind='inspection_result',job='B',result='pass')])]
        got=fitted_rate(ops);self.assertEqual(got['n'],2);self.assertEqual(got['mean'],.5)
    def test_no_logs_do_not_supply_true_rate(self):
        self.assertEqual(fitted_rate([])['interval95'],[0,1]);self.assertEqual(fitted_rate([])['n'],0)
    def test_invalid_forecast_cannot_operate(self):
        class Invalid:
            def forecast(self,r):return {'scenarios':[{'probability':2,'events':[],'completions':{}}]}
        c=context_from_jobs(diagnostic_jobs(1))
        with self.assertRaises(ValueError):select(Invalid(),c,[],plans(c),validate=True)
    def test_selection_does_not_read_posthoc_oracle(self):
        c=context_from_jobs(diagnostic_jobs(1))
        with patch('studies.build_evidence_e8.evaluator.oracle.advance',side_effect=AssertionError('oracle access')):
            choice,scores=select(FixtureModel(),c,[],plans(c),validate=True)
        self.assertIn(choice,range(len(scores)))
    def test_rejected_model_uses_no_forecast(self):
        class MustNotRun:
            def forecast(self,r):raise AssertionError('rejected model ran')
        c=context_from_jobs(diagnostic_jobs(1))
        result=closed_loop_fixture(MustNotRun(),c,{'A':'pass','B':'fail'},fallback=True)
        self.assertEqual(result['mode'],'declared_safe_fallback');self.assertTrue(result['decisions'])

if __name__=='__main__':unittest.main()
