import json
from pathlib import Path
import tempfile
import unittest

from studies.experiment_design_ed1.provider import HaltRun
from studies.model_lifetime_l1.pilot import freeze, provider_for, build, review_and_admit, operate


class PilotTests(unittest.TestCase):
    def test_build_once_pair_and_resume_without_new_generations(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            manifest = freeze(out, live=False, operations=1)
            provider = provider_for(out, manifest)
            record = build(out, provider, manifest)
            self.assertEqual(record['status'], 'awaiting_source_review')
            self.assertFalse((out/'build-0/artifact').exists())
            self.assertEqual(build(out, provider, manifest), record)
            self.assertEqual(provider.accounting()['generation_submissions'], 1)
            review = {'source_sha256': record['source_sha256'], 'safe_to_execute': True,
                      'transition_derived': True, 'reviewer': 'fixture', 'notes': 'supplied native reference'}
            self.assertEqual(review_and_admit(out, 0, review, live=False)['status'], 'admitted')
            result = operate(out, provider, manifest)
            self.assertEqual(len(result['episodes']), 3)
            self.assertEqual(len({e['task_cost'] for e in result['episodes']}), 1)
            before = provider.accounting()['generation_submissions']
            self.assertEqual(operate(out, provider, manifest)['episodes'], result['episodes'])
            self.assertEqual(provider.accounting()['generation_submissions'], before)
            self.assertEqual(build(out, provider, manifest)['status'], 'already_admitted')
            self.assertEqual(provider.accounting()['live_generation_submissions'], 0)

    def test_review_hash_and_changed_manifest_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            manifest = freeze(out, live=False, operations=1)
            provider = provider_for(out, manifest)
            build(out, provider, manifest)
            with self.assertRaises(HaltRun): review_and_admit(out, 0, {}, live=False)
            with self.assertRaises(HaltRun): operate(out, provider, manifest)
            with self.assertRaises(HaltRun): freeze(out, live=False, operations=2)

    def test_rejected_source_never_executes_and_failure_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            manifest = freeze(out, live=False, operations=1)
            provider = provider_for(out, manifest)
            record = build(out, provider, manifest)
            review = {'source_sha256': record['source_sha256'], 'safe_to_execute': False,
                      'notes': 'fixture rejection'}
            result = review_and_admit(out, 0, review, live=False)
            self.assertEqual(result['status'], 'source_review_rejected')
            self.assertFalse((out/'build-0/artifact').exists())
            self.assertEqual(build(out, provider, manifest)['attempt'], 1)
