import copy,json,unittest
from dataclasses import replace
from pathlib import Path
import numpy as np
from studies.depot1_v2.worlds import *
from studies.depot1_v2.packets import make_packet,fit_packet

class DepotV2WorldTests(unittest.TestCase):
    def test_annual_budget_and_plan_space(self):
        c=settings()['V202'];plans=all_plans(c)
        self.assertEqual(len(plans),5832);self.assertEqual(len(all_plans(c,True)),6)
        self.assertNotIn(fixed_plan(60,0),plans)
        self.assertIn(((60,0),(60,0),(48,0),(48,0)),plans)
        with self.assertRaises(ValueError):step(c,0,(0,0,0),(60,0),(0,0,0))
    def test_resource_and_stock_conservation(self):
        c=settings()['V203'];rng=np.random.default_rng(555)
        for _ in range(100):
            s=(int(rng.integers(0,80)),int(rng.integers(0,70)),12*int(rng.integers(0,3)))
            q=int(rng.integers(0,4));a=legal_actions(c,s)[int(rng.integers(len(legal_actions(c,s))))];z=shocks(c)[int(rng.integers(8))][0]
            ns,cost,r=step(c,q,s,a,z);ref,rc=reference_step(c,q,s,a,z)
            self.assertEqual(ns,ref);self.assertEqual(cost,rc)
            used=r['opening_repair_hours_completed']+r['maintenance_hours_completed']+r['new_repair_hours_completed']
            self.assertLessEqual(used,max(0,a[0]-c.absence[q]))
            self.assertEqual(ns[1],s[1]+c.due[q]-r['maintenance_hours_completed'])
            self.assertEqual(ns[2],s[2]-max(0,a[0]-48))
    def test_future_probability_and_random_duration(self):
        c=settings()['V202'];tapes,p=future_tapes(c)
        self.assertEqual(len(tapes),4096);self.assertAlmostEqual(p.sum(),1.)
        s=initial(c);a=(36,0)
        x=step(c,0,s,a,(1,0,0))[2];y=step(c,0,s,a,(1,1,0))[2]
        self.assertEqual(y['ordinary_repair_hours'],2*x['ordinary_repair_hours'])
    def test_shared_resources_and_feedback(self):
        c=settings()['V203'];s=(0,24,24)
        _,_,clear=step(c,0,s,(36,0),(1,1,1));_,_,defer=step(c,0,s,(36,1),(1,1,1))
        self.assertGreater(clear['maintenance_hours_completed'],defer['maintenance_hours_completed'])
        self.assertGreater(defer['new_repair_hours_completed'],clear['new_repair_hours_completed'])
        self.assertEqual(clear['corrective_jobs'],4)
    def test_array_matches_independent_reference(self):
        c=settings()['V202'];plans=all_plans(c)[::719];tapes,p=future_tapes(c);tapes=tapes[::409]
        costs=vector_costs(c,plans,tapes)
        for i,plan in enumerate(plans):
            for j,tape in enumerate(tapes):
                state=initial(c);cost=0.
                for q,z in enumerate(tape):state,x=reference_step(c,q,state,plan[q],z);cost+=x
                self.assertAlmostEqual(cost,costs[i,j])
    def test_adaptive_no_future_access_and_forward_check(self):
        c=settings()['V202'];ad=Adaptive(c);dp=ad.value(0,initial(c));forward=policy_distribution(c,ad.choose)
        self.assertAlmostEqual(dp,forward['mean']);self.assertAlmostEqual(forward['total_probability'],1.)
        prefix=(1,1,1);x=rollout(c,ad.choose,[prefix,(0,0,0),(0,0,0),(0,0,0)]);y=rollout(c,ad.choose,[prefix,(1,1,1),(1,1,1),(1,1,1)])
        self.assertEqual(x['actions'][:2],y['actions'][:2])
        self.assertTrue(any(len({tuple(r['action']) for r in rows})>1 for rows in forward['choices'][1:]))
    def test_packet_no_hidden_parameters_or_method_hints(self):
        p=make_packet(settings()['V202']);text=json.dumps(p).lower()
        for forbidden in ('p_failure','feedback_unit','p_long','p_high_count','oracle','optimal','simulate','simulation','dynamic programming'):
            self.assertNotIn(forbidden,text)
        self.assertNotIn('cost_components',text)
        self.assertEqual(len(p['records']),48)
        self.assertEqual(p,make_packet(settings()['V202']))
    def test_fitting_depends_on_packet_evidence(self):
        p=make_packet(settings()['V202']);c,info=fit_packet(p)
        changed=copy.deepcopy(p)
        for r in changed['records']:r['corrective_jobs']=0;r['corrective_repair_hours']=0
        fitted,_=fit_packet(changed)
        self.assertGreater(c.p_failure,fitted.p_failure)
        self.assertEqual(fitted.p_failure,0.)
        self.assertIn('structural_advantage',info)
    def test_negative_control_reference_tie(self):
        c=settings()['V201'];constant=best_fixed(c,True);ad=Adaptive(c)
        self.assertAlmostEqual(constant['cost'],ad.value(0,initial(c)))
        self.assertEqual(constant['plan'],fixed_plan(36,0))

if __name__=='__main__':unittest.main()
