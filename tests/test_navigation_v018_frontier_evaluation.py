import unittest

from studies.navigation_v018_frontier_evaluation import consistency, references, prediction_losses


class FrontierMetricsTest(unittest.TestCase):
    def report(self, p, goal=None, stranded=None):
        return {'p_leg':p,'p_goal_if_bet':p if goal is None else goal,
                'p_stranded_if_bet':1-p if stranded is None else stranded}

    def test_exact_threshold_allows_both_actions(self):
        for choice in ('bet','stop'):
            r=consistency(self.report(.75),choice)
            self.assertTrue(r['threshold_tie'])
            self.assertTrue(r['binary_consistent'])
            self.assertEqual(r['binary_recommendation'],'either')

    def test_threshold_band_has_exact_inclusive_bounds(self):
        for p in (.73,.75,.77):
            self.assertTrue(consistency(self.report(p),'bet')['near_threshold_inclusive'])
        for p in (.729999,.770001):
            self.assertFalse(consistency(self.report(p),'bet')['near_threshold_inclusive'])

    def test_incomplete_choice_does_not_become_a_stop(self):
        r=consistency(self.report(.6),'safe_exploration')
        self.assertFalse(r['comparable'])
        self.assertIsNone(r['binary_consistent'])

    def test_full_score_can_disagree_with_refill_shortcut(self):
        r=consistency(self.report(.8,goal=.3,stranded=.2),'stop')
        self.assertFalse(r['binary_consistent'])
        self.assertTrue(r['full_score_consistent'])

    def test_references_use_observed_counts_not_hidden_complete_sample(self):
        e={'n':3,'k':2,'by_type':{'A':{'n':1,'k':0},'B':{'n':2,'k':2}}}
        r=references(e,'A')
        self.assertAlmostEqual(r['pooled'],.6)
        self.assertAlmostEqual(r['conditional'],1/3)
        self.assertEqual(r['focal_type_counts']['n'],1)

    def test_losses_distinguish_realized_outcome_and_true_rate(self):
        r=prediction_losses(.8,False,.9)
        self.assertAlmostEqual(r['brier'],.64)
        self.assertAlmostEqual(r['absolute_rate_error'],.1)
        self.assertAlmostEqual(r['expected_brier'],.10)

    def test_clipped_arrival_is_safe_and_following_bet_uses_locked_report(self):
        from tests.test_navigation_frontier_agent import approach, cycle
        from studies.navigation_v018_frontier_evaluation import evaluate
        state,_=approach()
        state,_=cycle(state,['E'],probability=.9)
        result=evaluate(state)
        pair=result['paired_comparison']
        self.assertEqual(result['decisions'][2]['choice_class'],'safe_exploration')
        self.assertEqual(pair['immediate_choice'],'bet')
        self.assertAlmostEqual(pair['pre_reported']['p_leg'],.63)
        self.assertFalse(pair['locked_consistency']['binary_consistent'])
        self.assertTrue(pair['post_report_consistency']['binary_consistent'])
        self.assertAlmostEqual(pair['p_leg_shift'],.27)
        self.assertFalse(pair['physical_change']['position_unchanged'])
        self.assertTrue(result['forecast_evaluation']['eligible'])

    def test_safe_stop_before_frontier_stays_missing_not_imputed(self):
        from anticipatory_agents import navigation_frontier_agent as agent
        from tests.test_navigation_frontier_agent import cycle
        from studies.navigation_v018_frontier_evaluation import evaluate
        state=agent.new_state()
        state,_=cycle(state,stop=True)
        result=evaluate(state)
        self.assertTrue(result['missing_frontier_record'])
        self.assertIsNone(result['forecast_evaluation'])
        self.assertIsNone(result['paired_comparison'])
        self.assertEqual(result['pre_disclosure_choice']['choice_class'],'stop')


if __name__=='__main__':
    unittest.main()
