import unittest
import os,shutil,tempfile
from pathlib import Path
from unittest.mock import patch
import json
from copy import deepcopy
from studies.workshop_b2 import reference, oracle, validation
from studies.workshop_b2.spec import fixture, check
from studies.workshop_b2.tree import explore


def isolation_available():
    if os.environ.get('B2_TEST_RUNTIME') in ('native','docker'):
        # CI must fail rather than silently skip an explicitly requested runtime.
        from studies.workshop_b2.runtime import resolve
        resolve(os.environ['B2_TEST_RUNTIME'])
        return True
    if not shutil.which('bwrap'):return False
    try:
        from studies.workshop_b2.candidate import assess_file
        return assess_file(Path(reference.__file__),validation.public_cases())['pass']
    except Exception:return False

ISOLATED = isolation_available()


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get('B2_TEST_RUNTIME') in ('native','docker'):
            runtime_patch=patch('studies.workshop_b2.runtime.default_backend',return_value=os.environ['B2_TEST_RUNTIME'])
            runtime_patch.start();self.addCleanup(runtime_patch.stop)

    @unittest.skipUnless(ISOLATED,'local sandbox namespaces unavailable')
    def test_fail_fast_retains_first_failure_and_makes_no_next_call(self):
        from studies.workshop_b2 import build
        calls=[]
        class FailingProvider:
            def __init__(self,*args):pass
            def ask(self,tag,messages,phase):
                calls.append(tag)
                return None,{'event':'provider_failure','status_code':503}
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'run'
            with patch.object(build,'Provider',FailingProvider),patch.dict('os.environ',{'OPENAI_API_KEY':'offline-test-canary'}),patch('sys.argv',['build','--output',str(out),'--stop-on-provider-error']):
                with self.assertRaises(build.ProviderInfrastructureStop):build.main()
            self.assertEqual(len(calls),1)
            self.assertTrue((out/'rep-0/attempt-0.json').exists())
            self.assertFalse((out/'rep-1').exists())
            self.assertEqual(json.loads((out/'status.json').read_text())['status'],'incomplete')

    @unittest.skipUnless(ISOLATED,'local sandbox namespaces unavailable')
    def test_build_lifecycle_offline_no_hidden_feedback(self):
        from studies.workshop_b2 import build
        calls=[];configs=[]
        class FakeProvider:
            def __init__(self,out,config):configs.append(dict(config))
            def ask(self,tag,messages,phase):
                calls.append((tag,messages))
                return {'source':Path(reference.__file__).read_text()},{'event':'fixture'}
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'run'
            with patch.object(build,'Provider',FakeProvider),patch.dict('os.environ',{'OPENAI_API_KEY':'offline-test-canary'}),patch('sys.argv',['build','--output',str(out)]):build.main()
            self.assertEqual(len(calls),3)
            frozen=json.loads((out/'freeze.json').read_text())['config']
            self.assertEqual(configs,[frozen])
            self.assertEqual(frozen['builder_output_tokens'],32768)
            self.assertEqual(frozen['api_timeout_seconds'],900)
            self.assertEqual(frozen['max_api_calls'],9)
            for _,messages in calls:
                self.assertEqual(len(messages),2)
                self.assertNotIn('hidden_seed',json.dumps(messages))
            for rep in range(3):
                record=json.loads((out/f'rep-{rep}/frozen_model.json').read_text())
                self.assertTrue(record['behaviorally_admitted'])
                self.assertEqual(record['mechanistic_admission'],'pending_source_review')

    @unittest.skipUnless(ISOLATED,'local sandbox namespaces unavailable')
    def test_isolated_native_reference(self):
        from studies.workshop_b2.candidate import assess_file
        r=assess_file(Path(reference.__file__),validation.public_cases())
        self.assertTrue(r['pass'],r)

    @unittest.skipUnless(ISOLATED,'local sandbox namespaces unavailable')
    def test_formula_without_native_execution_is_rejected(self):
        from studies.workshop_b2.candidate import assess_file
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'model.py'
            source.write_text(Path(oracle.__file__).read_text())
            self.assertFalse(assess_file(source,validation.public_cases())['pass'])

    def test_public_mechanisms(self):
        result=validation.assess(reference.advance,validation.public_cases())
        self.assertTrue(result['pass'],result)

    def test_independent_generated_trajectories(self):
        result=validation.assess(reference.advance,validation.hidden_cases())
        self.assertTrue(result['pass'],[r for r in result['checks'] if not r['pass']])

    def test_validator_rejects_all_six_known_defects(self):
        for name in validation.MUTANTS:
            with self.subTest(name=name):
                self.assertFalse(validation.assess(validation.mutant(name),validation.public_cases())['pass'])

    def test_snapshot_continuity_and_input_immutability(self):
        s=fixture();original=deepcopy(s)
        whole=reference.advance(s,('start',0,'A'),5,{})
        split=reference.advance(s,('start',0,'A'),0,{})
        for t in [0.5,1,2.5,4.5,5]:split=reference.advance(split,None,t,{})
        self.assertEqual(whole,split);self.assertEqual(s,original)
        self.assertEqual(whole['machines'][0]['phase'],'await_inspection')

    def test_rework_does_not_release_machine(self):
        s=reference.advance(fixture(),('start',0,'A'),5,{})
        s=reference.advance(s,('inspect',0),6,{'A':'fail'})
        self.assertEqual(s['machines'][0]['phase'],'rework');self.assertFalse(s['done'])
        with self.assertRaises(ValueError):reference.advance(s,('start',0,'C'),6,{})
        s=reference.advance(s,None,8,{})
        s=reference.advance(s,('inspect',0),9,{'A':'fail'})
        self.assertEqual(s['done'],{'A':9});check(s)

    def test_simultaneous_events_are_not_lost(self):
        s=reference.advance(fixture(),('start',0,'A'),1,{})
        s=reference.advance(s,('start',1,'B'),5,{})
        self.assertEqual([m['phase'] for m in s['machines']],['await_inspection']*2)
        s=reference.advance(s,('inspect',0),5,{})
        with self.assertRaises(ValueError):reference.advance(s,('inspect',1),5,{})

    def test_conditional_tree_branches_without_mutation(self):
        s=reference.advance(fixture(),('start',0,'A'),5,{})
        before=deepcopy(s);tree=explore(reference.advance,s,depth=2,budget=40)
        edges=[e for e in tree['nodes'][0]['edges'] if e['action']==('inspect',0)]
        self.assertEqual({e['outcomes']['A'] for e in edges},{'pass','fail'})
        self.assertLessEqual(tree['model_queries'],40);self.assertEqual(s,before)
        states=[tree['nodes'][e['child']]['state'] for e in edges]
        self.assertEqual({x['machines'][0]['phase'] for x in states},{'idle','rework'})


if __name__=='__main__':unittest.main()
