"""Live-path guards tested with a fake backend: zero network calls."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.depot0.experiment import prepare,run_live
from studies.depot0.packets import generate
from studies.experiment_design_ed1.provider import SpendingLimit,UncertainSubmission


class FakeLiveBackend:
    live=True
    name='test-live-guard-no-network'
    def __init__(self): self.posts=0
    def submit(self,call):
        self.posts+=1
        raise TimeoutError('harmless synthetic transport loss')


class LiveGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.packet=self.root/'packets';generate(self.packet)
        self.plan=self.root/'plan';prepare(self.packet,self.plan)
        self.approval=self.root/'approval.json'
        self.value=json.loads((self.plan/'approval-template.json').read_text())
        self.value.update(approved=True,approved_by='test harness only; no actual provider',
                          pricing_source='synthetic-test-prices',
                          prices_per_million={'input':1,'cached_input':0,'output':1})
        self.approval.write_text(json.dumps(self.value))

    def call_with_fake(self,backend):
        with patch.dict(os.environ,{'OPENAI_API_KEY':'test-no-network'}), \
             patch('studies.depot0.experiment.OpenAIBackend',return_value=backend), \
             patch('studies.depot0.sandbox.preflight',return_value={'passed':True}):
            run_live(self.packet,self.plan,self.root/'run',self.approval)

    def test_unapproved_plan_never_instantiates_provider(self):
        self.value['approved']=False;self.approval.write_text(json.dumps(self.value))
        with patch('studies.depot0.experiment.OpenAIBackend') as constructor:
            with self.assertRaisesRegex(ValueError,'approval'):
                run_live(self.packet,self.plan,self.root/'run',self.approval)
            constructor.assert_not_called()

    def test_first_reservation_refusal_is_unstarted(self):
        self.value['max_usd']=.000001;self.approval.write_text(json.dumps(self.value))
        backend=FakeLiveBackend()
        with self.assertRaises(SpendingLimit): self.call_with_fake(backend)
        self.assertEqual(backend.posts,0)
        summary=json.loads((self.root/'run'/'summary.json').read_text())
        self.assertEqual(summary['started_assignments'],0)
        self.assertEqual(len(summary['halt']['unstarted_assignments']),4)

    def test_uncertain_post_retains_failure_and_reserved_cost(self):
        backend=FakeLiveBackend()
        with self.assertRaises(UncertainSubmission): self.call_with_fake(backend)
        self.assertEqual(backend.posts,1)
        summary=json.loads((self.root/'run'/'summary.json').read_text())
        self.assertEqual(summary['started_assignments'],1)
        self.assertEqual(len(summary['halt']['unstarted_assignments']),3)
        row=summary['rows'][0]
        self.assertFalse(row['score']['valid_decision'])
        self.assertTrue(row['score']['fallback_used'])
        self.assertGreater(row['unknown_usage_reserved_usd'],0)


if __name__=='__main__': unittest.main()
