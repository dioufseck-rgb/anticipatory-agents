"""Offline qualification of the evidence-only gate and trusted fixtures."""
import json
from pathlib import Path
import tempfile
import unittest
from copy import deepcopy
from studies.build_evidence_e8.packet import generate_packet, historical_operation
from studies.build_evidence_e8.runtime import (make_fixture_artifact,load_candidate,validate_manifest,
    validate_forecast,known_constraints)
from studies.build_evidence_e8.admission import AdmissionGate,windows_from_operations,score_predictions,THRESHOLDS
from studies.build_evidence_e8.fixtures import FixtureModel,context_from_jobs,ledger_simulate
from studies.workshop_b2.spec import fixture
from studies.workshop_b2 import oracle


class AdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        generate_packet(cls.root/'packet',building=3,heldout=3)
        cls.ops=json.loads((cls.root/'packet/evaluator_only/heldout.json').read_text())
        cls.windows=windows_from_operations(cls.ops)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_scripted_controls(self):
        gate=AdmissionGate(self.root/'gate')
        for hypothesis,wanted in [('H0',True),('H1',False),('H2',False),('H3',False),('H4',False)]:
            with self.subTest(hypothesis=hypothesis):
                p=make_fixture_artifact(self.root/hypothesis,hypothesis)
                self.assertEqual(gate.admit(hypothesis,p,self.ops,trusted_fixture=True),{'admitted':wanted})
    def test_no_oracle_in_gate(self):
        import studies.build_evidence_e8.admission as gate
        source=Path(gate.__file__).read_text()
        self.assertNotIn('import oracle',source)
        self.assertNotIn('from studies.workshop',source)
    def test_generated_execution_fails_closed(self):
        with self.assertRaises(RuntimeError):load_candidate(self.root/'missing')
    def test_wrong_source_does_not_execute(self):
        p=make_fixture_artifact(self.root/'tamper','H0')
        (p/'model.py').write_text('raise RuntimeError("must never execute")')
        with self.assertRaises(ValueError):load_candidate(p,trusted_fixture=True)
    def test_feedback_one_bit_and_attempt_cap(self):
        p=make_fixture_artifact(self.root/'retries','H3');gate=AdmissionGate(self.root/'attempts')
        for _ in range(6):self.assertEqual(gate.admit('one-build',p,self.ops,trusted_fixture=True),{'admitted':False})
        self.assertEqual(len(json.loads((self.root/'attempts/one-build.json').read_text())),3)
    def test_windows_use_fixed_not_target_event_horizon(self):
        for w in self.windows:
            self.assertIn(w['request']['until']-w['request']['commands'][0]['at'],(0.,1.))
            self.assertNotIn('target',w['request'])
    def test_correct_fixture_predicts_heldout(self):
        s=score_predictions(FixtureModel(),self.windows)
        self.assertEqual(s['zero_support_fraction'],0.)
        self.assertLess(s['mean_log_loss'],THRESHOLDS['max_mean_log_loss'])
    def test_native_matches_independent_calendar_for_commands(self):
        c=context_from_jobs(fixture()['jobs'])
        commands=[dict(at=0,verb='start',machine='M1',job='A'),dict(at=1,verb='start',machine='M2',job='B'),dict(at=5,verb='inspect',machine='M1')]
        for result in ('pass','fail'):
            with self.subTest(result=result):
                actual=ledger_simulate(c,[],commands,9,{'A':result})
                independent=ledger_simulate(c,[],commands,9,{'A':result},advance_fn=oracle.advance)
                self.assertEqual(actual,independent)
    def test_nonpreemption_and_staff_identity(self):
        req={'history':[dict(at=0,kind='activity_started',machine='M1',job='A',activity='setup',staff=['T1'])]}
        with self.assertRaises(ValueError):known_constraints(req,[dict(at=.5,kind='activity_started',machine='M1',job='B',activity='processing',staff=[])])
        with self.assertRaises(ValueError):known_constraints(req,[dict(at=.5,kind='activity_started',machine='M2',job='B',activity='setup',staff=['T1'])])
    def test_manifest_sources_and_uncertainty(self):
        p=make_fixture_artifact(self.root/'manifest','H0')
        m=json.loads((p/'model_manifest.json').read_text());validate_manifest(m,{'fixture:qualification'})
        m['parameters'][0]['interval']=[.5,1.]
        with self.assertRaises(ValueError):validate_manifest(m)
    def test_probability_and_time_contract(self):
        req=self.windows[0]['request'];out=FixtureModel().forecast(req);validate_forecast(req,out)
        out['scenarios'][0]['probability']=-1
        with self.assertRaises(ValueError):validate_forecast(req,out)


if __name__=='__main__':unittest.main()
