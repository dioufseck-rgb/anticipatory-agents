"""Functional checks of the reconstruction; they do not verify old results."""
import unittest,json,math
from copy import deepcopy
import numpy as np
from studies.depot2_rebuild import world,independent

class RebuiltWorldTests(unittest.TestCase):
    def assert_tree(self,a,b):
        if isinstance(a,dict):
            self.assertEqual(set(a),set(b))
            for k in a:self.assert_tree(a[k],b[k])
        elif isinstance(a,list):
            self.assertEqual(len(a),len(b))
            for x,y in zip(a,b):self.assert_tree(x,y)
        elif isinstance(a,float):self.assertAlmostEqual(a,b,places=6)
        else:self.assertEqual(a,b)

    def test_native_independent_520_weeks(self):
        for ci,condition in enumerate(('no_change','workload','capacity','failure','new_type')):
            n=world.initial_state();r=world.initial_state()
            for week in range(104):
                law=world.current_law(condition,week)
                # Vary quotas deliberately to exercise backlog and incidents.
                action=(32 if week%4==0 else 48,0 if week%5==0 else 4)
                n,nr=world.step(n,action,law,81000+ci)
                r,rr=independent.step(r,action,law,81000+ci)
                self.assert_tree(n,r);self.assert_tree(nr,rr)

    def test_year_boundary_preserves_active_ownership(self):
        s=world.initial_state(51);t=51*168.
        s['jobs']=[dict(id=99,kind='repair',job_type='ordinary',release=0.,due=100.,work=100.,remaining=75.,start=0.,last_failure_week=-1)]
        s['active']=99;law=world.default_law();law.update(arrival_rate=0.,productivity_cv=0.)
        a,_=world.step(s,(32,0),law,1)
        self.assertEqual(a['active'],99)
        owned=next(j for j in a['jobs'] if j['id']==99)
        self.assertEqual(owned['remaining'],43.);self.assertEqual(owned['start'],0.)
        b,_=world.step(json.loads(json.dumps(a)),(32,4),law,1)
        owned=next(j for j in b['jobs'] if j['id']==99)
        self.assertEqual(owned['remaining'],11.);self.assertEqual(b['active'],99)

    def test_serialization_segment_invariance(self):
        a=world.initial_state();b=world.initial_state();law=world.default_law()
        for week in range(104):
            a,_=independent.step(a,(40,2),law,82001)
            b,_=independent.step(b,(40,2),law,82001)
            if week in (51,52):b=json.loads(json.dumps(b))
        self.assert_tree(a,b)

    def test_time_and_output_pure(self):
        obj=world.DepotWorld(world.initial_state(),(40,2),world.default_law(),22)
        before=deepcopy(obj.state)
        self.assertEqual(obj.timeAdvance(),0.);self.assertEqual(obj.outputFnc(),{})
        self.assertEqual(obj.state,before)
        obj.intTransition();before=deepcopy(obj.state)
        obj.timeAdvance();obj.outputFnc();self.assertEqual(obj.state,before)

    def test_conservation_and_public_logs(self):
        s=world.initial_state();law=world.current_law('failure',99)
        for w in range(20):
            before=sum(j['remaining'] for j in s['jobs'])
            s,r=world.step(s,(32,0 if w%3 else 4),law,83001)
            arrived=sum(j['work'] for j in r['arrivals']);after=sum(j['remaining'] for j in s['jobs'])
            self.assertAlmostEqual(before+arrived-r['productive_work'],after,places=6)
            self.assertLessEqual(r['busy_hours'],32.000001)
            self.assertEqual(len({j['id'] for j in s['jobs']}),len(s['jobs']))
            for j in r['arrivals']:
                self.assertNotIn('last_failure_week',j)
                if j['kind']=='corrective':self.assertIn('source_id',j)
            self.assertNotIn('law',r);self.assertNotIn('seed',r)

    def test_forecast_is_identical_to_repeated_reference(self):
        s=world.initial_state();law=world.default_law()
        for w in range(7):s,_=independent.step(s,(32,0 if w%2 else 4),law,84001)
        actions=[(32,0),(40,2),(48,4)];seeds=[85001,85002]
        for continuation in ('heuristic','rule'):
            f=independent.forecast_values(s,actions,law,seeds,4,continuation=continuation)
            for ai,first in enumerate(actions):
                for si,seed in enumerate(seeds):
                    t=deepcopy(s);cost=0.
                    for h in range(4):
                        action=first if h==0 else (independent.heuristic_action(t,law) if continuation=='heuristic' else independent.rule_action(t,law))
                        if h and any(j['kind']=='pm' for j in t['jobs']):action=(action[0],4)
                        t,r=independent.step(t,action,law,seed);cost+=r['cost']
                    cost+=independent.terminal_liability(t,law)
                    self.assertAlmostEqual(f['samples'][ai][si],cost,places=6)

    def test_counter_stream_diagnostic(self):
        # A diagnostic for accidental affine/collapsed streams, not a PRNG proof.
        x=np.array([independent._u(86000,i,1) for i in range(10000)])
        y=np.array([independent._u(86000,i,2) for i in range(10000)])
        self.assertLess(abs(np.corrcoef(x,y)[0,1]),.04)
        self.assertLess(abs(x.mean()-.5),.02)
        self.assertLess(abs(x.var()-1/12),.01)
        self.assertEqual(len(set(x)),10000)

    def test_unknown_type_uses_estimated_work_parameter(self):
        l=world.default_law();l.update(new_type_share=1.,new_work_mean=7.)
        _,r=world.step(world.initial_state(),(40,2),l,87001)
        self.assertGreater(r['ordinary_count'],0)
        for j in r['arrivals']:
            if j['kind']=='repair':self.assertEqual(j['work'],7.);self.assertEqual(j['job_type'],'new')

    def test_deferral_fixture_and_public_snapshot(self):
        s=world.initial_state()
        s['jobs']=[dict(id=99,kind='repair',job_type='ordinary',release=0.,due=0.,work=8.,remaining=8.,start=None,last_failure_week=-1)]
        law=world.default_law();law.update(arrival_rate=0.,productivity_cv=0.,failure_rate=0.)
        costs=[]
        for first in (0,2):
            t,_=world.step(s,(32,first),law,0)
            t,_=world.step(t,(32,4 if first==0 else 2),law,0)
            self.assertFalse(t['jobs']);costs.append(t['cost'])
        self.assertAlmostEqual(costs[1]-costs[0],339.)
        s=world.initial_state()
        for w in range(8):s,_=independent.step(s,(32,0),world.default_law(),86123)
        one=independent.forecast_values(s,[(32,4),(48,4)],world.default_law(),[86543],2)
        two=independent.forecast_values(world.public_state(s),[(32,4),(48,4)],world.default_law(),[86543],2)
        self.assertEqual(one,two)

    def test_illegal_action_and_input_nonmutation(self):
        s=world.initial_state();before=deepcopy(s)
        with self.assertRaises(ValueError):world.step(s,(56,4),world.default_law(),1)
        world.step(s,(40,2),world.default_law(),1)
        self.assertEqual(s,before)

if __name__=='__main__':unittest.main()
