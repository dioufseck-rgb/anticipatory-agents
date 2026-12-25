import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.situated_agent import workshop_attention_experiment as experiment


class AttentionExperimentTests(unittest.TestCase):
    def test_interrupted_audit_keeps_completed_and_failing_assignments(self):
        real_audit = experiment.audit_attention_episode
        calls = 0
        def injected_failure(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError('injected second assignment failure')
            return real_audit(*args, **kwargs)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'probe'
            with patch.object(experiment, 'audit_attention_episode', side_effect=injected_failure), \
                 patch.object(experiment, 'freeze_sources', return_value={'test_fixture': 'fixed'}):
                with self.assertRaisesRegex(RuntimeError, 'injected'):
                    experiment.run(out)
            journal = [json.loads(line) for line in (out / 'assignment_journal.jsonl').read_text().splitlines()]
            self.assertEqual(len(journal), 1)
            index = json.loads((out / 'trace_index.json').read_text())
            key = journal[0]['trace_key']
            chunk = json.loads(gzip.decompress((out / index[key]).read_bytes()))
            self.assertTrue(chunk[key]['world_trace'])
            failure = json.loads((out / 'failure.json').read_text())
            self.assertEqual(failure['completed_assignments'], 1)
            self.assertEqual(failure['assignment']['case_index'], 1)
            partial = json.loads(gzip.decompress((out / 'failed_assignment.json.gz').read_bytes()))
            self.assertTrue(partial['world_trace'])
            self.assertFalse((out / 'audit.json').exists())


if __name__ == '__main__':
    unittest.main()
