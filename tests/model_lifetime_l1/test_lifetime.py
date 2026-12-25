from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from studies.workshop_b2 import reference
from studies.workshop_b2.spec import fixture
from studies.experiment_design_ed1.service import ExperimentService, make_request
from studies.model_lifetime_l1.lifecycle import ReusableModel, admit
from studies.model_lifetime_l1.accounting import Ledger, Charge, crossings
from studies.model_lifetime_l1.demo import run


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = Path(reference.__file__)

    def register(self, source=None, review=None):
        source = source or self.source
        review = review or {'source_sha256': sha256(source.read_bytes()).hexdigest(),
                            'transition_derived': True, 'reviewer': 'test', 'notes': 'test fixture'}
        report = admit(source, self.root/'artifact', origin='supplied', source_review=review, trusted_code=True)
        return report

    def test_one_loaded_artifact_many_isolated_sessions(self):
        self.assertEqual(self.register()['status'], 'admitted')
        model = ReusableModel(self.root/'artifact', trusted_code=True)
        state = fixture()
        for i in range(3):
            state['jobs']['A']['process'] += i
            original = deepcopy(state)
            service = model.service(state, planning_seed=17+i)
            response = service.submit(make_request(service, outputs=['event_trace']))
            self.assertEqual(response['model_version'], 'l1-sha256:' + model.model_hash)
            self.assertEqual(state, original)
            ref = ExperimentService(state, planning_seed=17+i)
            expected = ref.submit(make_request(ref, outputs=['event_trace']))
            self.assertEqual(response['paths'], expected['paths'])
            service.invalidate()
            self.assertEqual(service.submit(make_request(service))['error'], 'stale_snapshot')
        self.assertEqual(model.loads, 1)
        self.assertEqual(model.sessions, 3)

    def test_changed_source_rejected_even_for_existing_session(self):
        self.register()
        model = ReusableModel(self.root/'artifact', trusted_code=True)
        session = model.service(fixture(), planning_seed=1)
        path = self.root/'artifact/model.py'
        path.write_text(path.read_text()+'\n# changed\n')
        with self.assertRaisesRegex(ValueError, 'source changed'):
            session.submit(make_request(session))
        with self.assertRaisesRegex(ValueError, 'source changed'):
            model.service(fixture(), planning_seed=1)

    def test_review_and_failed_admission_retained(self):
        report = self.register(review={'source_sha256': 'wrong'})
        self.assertEqual(report['status'], 'rejected')
        self.assertTrue((self.root/'artifact/admission.json').exists())
        with self.assertRaisesRegex(ValueError, 'not admitted'):
            ReusableModel(self.root/'artifact', trusted_code=True)
        with self.assertRaises(FileExistsError):
            self.register()

    def test_wrong_mechanism_rejected_despite_review_attestation(self):
        source = self.root/'bad.py'
        source.write_text(self.source.read_text().replace("self.outcomes.get(j,'pass')=='fail'", 'False'))
        report = self.register(source)
        self.assertEqual(report['status'], 'rejected')
        self.assertFalse(report['behavioral']['pass'])

    def test_candidate_transitions_are_actually_called(self):
        source = self.root/'instrumented.py'
        source.write_text(self.source.read_text().replace('    def intTransition(self):',
            '    calls = 0\n\n    def intTransition(self):\n        Workshop.calls += 1'))
        self.assertEqual(self.register(source)['status'], 'admitted')
        model = ReusableModel(self.root/'artifact', trusted_code=True)
        self.assertEqual(model.workshop_class.calls, 0)
        service = model.service(fixture(), planning_seed=1)
        service.submit(make_request(service))
        self.assertGreater(model.workshop_class.calls, 0)

    def test_native_execution_and_build_provenance_explicit(self):
        with self.assertRaisesRegex(ValueError, 'trusted-code'):
            admit(self.source, self.root/'no', origin='supplied', source_review={})
        with self.assertRaisesRegex(ValueError, 'receipt'):
            admit(self.source, self.root/'no', origin='llm_built', source_review={}, trusted_code=True)

    def test_json_action_contract_at_admission(self):
        source = self.root/"json_only.py"
        source.write_text(self.source.read_text().replace(
            "        super().__init__('workshop')",
            "        super().__init__('workshop')\n        if action is not None and not isinstance(action, list): raise ValueError('JSON lists required')"))
        self.assertEqual(self.register(source)["status"], "admitted")

    def test_three_operation_demo(self):
        result = run(self.root/'demo', 3)
        self.assertEqual(result['llm_calls'], 0)
        self.assertEqual(result['artifact_loads_for_reuse'], 1)
        self.assertEqual(result['admissions'], 1)
        self.assertEqual([r['status'] for r in result['operations']], ['completed']*3)
        self.assertEqual(len({r['artifact_sha256'] for r in result['operations']}), 1)
        self.assertEqual(sum(c['stage']=='validation' for c in result['charges']), 1)


class AccountingTests(unittest.TestCase):
    def test_upfront_and_repair_costs_are_counted_once(self):
        model, direct = Ledger(), Ledger()
        model.add(Charge('build', 'build', 0, usd=2))
        for n in range(1, 6):
            direct.add(Charge(str(n), 'decision', n, usd=2))
            model.add(Charge(str(n), 'decision', n, usd=1))
        model.add(Charge('repair', 'repair', 4, usd=3))
        rows = model.cumulative(5)
        self.assertEqual([r['known_usd'] for r in rows], [3,4,5,9,10])
        result = crossings(direct.cumulative(5), rows)
        self.assertEqual(result['first_operation'], 3)
        self.assertIsNone(result['sustained_through_observed_end'])

    def test_missing_pairs_and_uncertain_usage_no_break_even(self):
        d, a = Ledger(), Ledger()
        d.add(Charge('d', 'decision', 1, usd=10))
        a.add(Charge('a', 'build', 0, usd=1, reserved_usd=20))
        self.assertEqual(crossings(d.cumulative(1), a.cumulative(1))['status'], 'unresolved_usage')
        self.assertEqual(crossings([], [])['status'], 'incomplete_pairs')

    def test_bad_or_duplicate_charges_rejected(self):
        ledger = Ledger()
        charge = Charge('x', 'validation', 0, usd=1)
        ledger.add(charge)
        with self.assertRaises(ValueError): ledger.add(charge)
        with self.assertRaises(ValueError): ledger.add(Charge('y', 'build', 0, usd=float('nan')))


if __name__ == '__main__':
    unittest.main()
