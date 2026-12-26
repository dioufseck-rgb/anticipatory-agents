from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from studies.depot1.live import ROOT, ApprovedPricingBackend, check_approval, run_pricing


class ScriptedNativeClient:
    def __init__(self):
        self.responses = self
        self.calls = []

    def create(self, **request):
        self.calls.append(request)
        packet = json.loads(request['input'][0]['content'])
        assert request['tool_choice'] == {'type':'function','name':'submit_plan'}
        assert [t['name'] for t in request['tools']] == ['submit_plan']
        return {'id':'offline_'+str(len(self.calls)),'status':'completed',
                'output':[{'type':'function_call','call_id':'call_'+str(len(self.calls)),
                           'name':'submit_plan','arguments':json.dumps({
                               'plan':packet['current_plan'],'basis':'Offline transport check.',
                               'foreseen_consequences':'Unknown.'})}],
                'usage':{'input_tokens':100,'output_tokens':100,
                         'input_tokens_details':{'cached_tokens':0}}}


class LiveLaunchTests(unittest.TestCase):
    def approval(self, directory):
        plan_dir=ROOT/'results/depot1/probe-plan'
        approval=json.loads((plan_dir/'approval-template.json').read_text())
        approval.update(approved=True,approved_by='Offline unit test only',max_usd_per_run=5,
                        live_adapter_sha256=sha256((ROOT/'studies/depot1/live.py').read_bytes()).hexdigest())
        path=Path(directory)/'approval.json'
        path.write_text(json.dumps(approval))
        return plan_dir,path

    def test_unapproved_or_changed_adapter_refused(self):
        with tempfile.TemporaryDirectory() as d:
            plan,path=self.approval(d)
            a=json.loads(path.read_text());a['approved']=False;path.write_text(json.dumps(a))
            with self.assertRaises(ValueError): check_approval(plan,path)
            a['approved']=True;a['live_adapter_sha256']='wrong';path.write_text(json.dumps(a))
            with self.assertRaises(ValueError): check_approval(plan,path)

    def test_exact_scope_and_caps(self):
        with tempfile.TemporaryDirectory() as d:
            plan,path=self.approval(d)
            p,a,rows=check_approval(plan,path)
            self.assertEqual(len(rows),3)
            self.assertEqual([r['packet_id'] for r in rows],['D319','D207','D101'])
            for key,value in [('max_usd',16),('remaining_probe_approved',True),('max_usd_per_run',6)]:
                altered=dict(a);altered[key]=value;path.write_text(json.dumps(altered))
                with self.assertRaises(ValueError): check_approval(plan,path)

    def test_three_fake_sdk_calls_and_stop_no_key_or_network(self):
        with tempfile.TemporaryDirectory() as d:
            plan,path=self.approval(d)
            client=ScriptedNativeClient()
            result=run_pricing(plan,path,Path(d)/'out',offline_client=client)
            self.assertEqual(len(client.calls),3)
            self.assertEqual(result['status'],'completed')
            self.assertFalse(result['remaining_probe_launched'])
            self.assertEqual(result['unknown_usage_reserved_usd'],0)
            self.assertAlmostEqual(result['known_usage_usd'],.00525)
            self.assertTrue(all(r['score']['valid_decision'] for r in result['rows']))
            self.assertTrue(all(r['code_calls']==0 for r in result['rows']))

    def test_missing_usage_blocks_retry_and_remaining_assignments(self):
        class MissingUsage(ScriptedNativeClient):
            def create(self, **request):
                result=super().create(**request)
                result['usage']=None
                result['output'][0]['arguments']='{}'
                return result
        with tempfile.TemporaryDirectory() as d:
            plan,path=self.approval(d)
            client=MissingUsage()
            result=run_pricing(plan,path,Path(d)/'out',offline_client=client)
            self.assertEqual(len(client.calls),1)
            self.assertEqual(result['status'],'halted')
            self.assertEqual(len(result['unstarted_assignments']),2)
            self.assertGreater(result['unknown_usage_reserved_usd'],0)

    def test_excess_usage_blocks_remaining_assignments(self):
        class ExcessUsage(ScriptedNativeClient):
            def create(self, **request):
                result=super().create(**request)
                result['usage']['output_tokens']=32769
                return result
        with tempfile.TemporaryDirectory() as d:
            plan,path=self.approval(d)
            client=ExcessUsage()
            result=run_pricing(plan,path,Path(d)/'out',offline_client=client)
            self.assertEqual(len(client.calls),1)
            self.assertEqual(result['status'],'halted')
            self.assertFalse(result['rows'][0]['score']['valid_decision'])


if __name__=='__main__':
    unittest.main()
