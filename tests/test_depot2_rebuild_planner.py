import copy
import unittest
from unittest.mock import patch
from studies.depot2_rebuild.planner import Planner,PlannerConfig,configurations,legal_candidates
from studies.depot2_rebuild.baselines import fit_law,EvidenceRepair
from studies.depot2_rebuild.experiment import episode,Rule,Planning
from studies.depot2_rebuild.world import initial_state,default_law,step

class PlannerTests(unittest.TestCase):
    def history(self):
        s=initial_state();rows=[]
        for _ in range(12):
            s,r=step(s,(40,2),default_law(),59000);rows.append(r)
        return rows
    def test_full_matrix(self):
        c=configurations()
        self.assertEqual(len(c),30)
        self.assertEqual(len({(x.futures,x.horizon,x.continuation) for x in c}),30)
    def test_guard_only_filters_open_pm(self):
        s=initial_state();self.assertEqual(len(legal_candidates(s)),9)
        s['jobs']=[{'kind':'pm','remaining':6}]
        self.assertEqual(legal_candidates(s),[(32,4),(40,4),(48,4)])
        self.assertEqual(len(legal_candidates(s,False)),9)
    def test_forecast_selection_and_compute(self):
        p=Planner(PlannerConfig(8,4,'rule'))
        with patch('studies.depot2_rebuild.independent.forecast_values',return_value={'values':[9,8,7,6,5,4,3,2,1],'forecast_weeks':288}):
            a,d=p.choose(initial_state(),default_law(),return_details=True)
        self.assertEqual(a,(48,0));self.assertEqual(p.stats['forecast_weeks'],288)
        self.assertEqual(p.stats['candidate_futures'],72)
    def test_fit_does_not_inherit_unseen_work_requirement(self):
        r=self.history();m=fit_law(r)
        self.assertEqual(m['new_type_share'],0)
        self.assertEqual(m['new_work_mean'],m['ordinary_work_mean'])
        self.assertNotEqual(m['new_work_mean'],10)
    def test_unfamiliar_visible_category_triggers_evidence_repair(self):
        h=self.history();e=EvidenceRepair(fit_law(h),h)
        record=copy.deepcopy(h[-1]);record['week']=12
        record['arrivals']=[{'id':100,'kind':'repair','job_type':'new','work':13}]
        record['ordinary_count']=1
        alert=e.observe(record)
        self.assertIn('unfamiliar_job_type',alert['reasons'])
        self.assertEqual(e.model['new_work_mean'],13)
    def test_hidden_law_never_passed_to_evidence_policy(self):
        seen=[]
        def policy(state,law):
            seen.append((copy.deepcopy(state),law));return (40,2),{}
        row,_=episode(59001,'capacity',policy,weeks=2)
        self.assertIsNone(row['failure'])
        self.assertTrue(all(law is None for _,law in seen))
        self.assertTrue(all('last_failure_week' not in j for s,_ in seen for j in s['jobs']))
    def test_same_public_input_rule_invariant_to_hidden_law(self):
        model=fit_law(self.history());rule=Rule(model,(1.2,4,16));s=initial_state()
        self.assertEqual(rule(s,{'arrival_rate':999})[0],rule(s,{'arrival_rate':0})[0])
    def test_planning_ignores_hidden_law_in_fitted_mode(self):
        h=self.history();model=fit_law(h);p=Planning(PlannerConfig(),model,(1.2,4,16),'fitted',h)
        with patch.object(p.planner,'choose',return_value=((40,2),{})) as choose:
            p(initial_state(),{'arrival_rate':999})
            self.assertEqual(choose.call_args.args[1],model)

if __name__=='__main__':unittest.main()
