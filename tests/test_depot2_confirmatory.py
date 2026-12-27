"""Qualification of safeguards, evidence boundaries, and prospective input freeze."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from studies.depot2_rebuild.world import initial_state,default_law,public_state
from studies.depot2_rebuild.independent import step
from studies.depot2_rebuild.baselines import fit_law,RULE_GRID
from studies.depot2_confirmatory.policies import (guarded_action,tune_model,RulePolicy,
                                                 PlannerPolicy,make_policy)
from studies.depot2_confirmatory import experiment as exp


class ConfirmatoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state=initial_state();cls.history=[]
        for _ in range(16):
            state,record=step(state,(48,4),default_law(),1170000)
            cls.history.append(record)
        cls.model=fit_law(cls.history)
        cls.pm_state,_=step(initial_state(),(32,0),default_law(),1170001)
        assert any(j['kind']=='pm' for j in cls.pm_state['jobs'])

    def test_guard_only_changes_quota_and_rejects_invalid_actions(self):
        self.assertEqual(guarded_action(initial_state(),(32,0)),(32,0))
        for hours in (32,40,48):
            self.assertEqual(guarded_action(self.pm_state,(hours,0)),(hours,4))
            self.assertEqual(guarded_action(self.pm_state,(hours,2)),(hours,4))
        for bad in ((33,0),(32,3),(32.5,0)):
            with self.assertRaises(ValueError):guarded_action(self.pm_state,bad)

    def test_common_scheduled_estimator(self):
        rule=RulePolicy(self.model,self.history,RULE_GRID[0],refit=True)
        planner=PlannerPolicy(self.model,self.history,RULE_GRID[0],refit=True)
        frozen=RulePolicy(self.model,self.history,RULE_GRID[0])
        for index,record in enumerate(self.history,1):
            a=rule.observe(record);b=planner.observe(record);frozen.observe(record)
            self.assertEqual(a,b);self.assertEqual(rule.model,planner.model)
            self.assertEqual(len(rule.model_updates),index//8)
        self.assertEqual(frozen.model,self.model);self.assertEqual(frozen.model_updates,[])

    def test_synthetic_tuning_is_guarded_and_does_not_step_native_world(self):
        actual=step;seen=[]
        def checked(state,action,model,seed):
            if any(j['kind']=='pm' and j['remaining']>1e-8 for j in state['jobs']):
                self.assertEqual(action[1],4)
            seen.append(action);return actual(state,action,model,seed)
        with patch('studies.depot2_rebuild.independent.step',side_effect=checked),patch(
                'studies.depot2_rebuild.world.step',side_effect=AssertionError('native step forbidden')):
            result=tune_model(self.model,seeds=(1170002,),weeks=2,state=public_state(self.pm_state))
        self.assertEqual(result['status'],'completed');self.assertEqual(len(seen),36)
        self.assertEqual(result['simulated_weeks'],36);self.assertEqual(result['native_weeks'],0)

    def test_failed_grid_receipt_survives_retune_failure(self):
        with patch('studies.depot2_rebuild.independent.step',side_effect=RuntimeError('fixture failure')):
            result=tune_model(self.model,seeds=(1170002,),weeks=2)
        self.assertEqual(result['status'],'failed_no_complete_candidate')
        self.assertIsNone(result['params']);self.assertEqual(len(result['rows']),18)
        self.assertTrue(all(r['paths'][0]['failure'] for r in result['rows']))
        rule=RulePolicy(self.model,self.history,RULE_GRID[0],refit=True,retune=True);rule.pending=True
        with patch('studies.depot2_confirmatory.policies.tune_model',return_value=result):
            with self.assertRaises(RuntimeError):rule(initial_state())
        self.assertEqual(len(rule.tuning),1);self.assertEqual(rule.tuning[0]['at_week'],0)

    def test_controller_receives_only_public_snapshot(self):
        seen=[]
        def controller(state):
            self.assertEqual(set(state),{'week','jobs','active','cost'})
            self.assertTrue(all('last_failure_week' not in j for j in state['jobs']))
            seen.append(deepcopy(state));return guarded_action(state,(32,0)),{}
        row=exp.run_episode(1170003,'capacity',controller,weeks=2)
        self.assertIsNone(row['failure']);self.assertEqual(row['completed_weeks'],2)
        self.assertEqual(len(seen),2)

    def test_input_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);prepared=root/'prepared';prepared.mkdir()
            prep={'source_hashes':exp.source_hashes(),'fixed_action':[48,4],
                  'real_rule_params':list(RULE_GRID[0]),'model_tuning':{'params':list(RULE_GRID[0])}}
            exp.dump(prepared/'preparation.json',prep);exp.dump(prepared/'history_records.json',self.history)
            exp.freeze(root/'frozen',prepared);exp.verify_inputs(prepared,root/'frozen')
            exp.dump(prepared/'history_records.json',[])
            with self.assertRaisesRegex(RuntimeError,'Preparation input changed'):
                exp.verify_inputs(prepared,root/'frozen')

    def test_unknown_planner_arm_rejected(self):
        with self.assertRaises(ValueError):make_policy('planner_unknown',{'initial_model':self.model},self.history)


if __name__=='__main__':unittest.main()
