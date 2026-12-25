"""Check recovery of experiment evidence through its on-disk public format."""
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.situated_agent.workshop_clock_experiment import TraceArchive, run
from studies.workshop_b2.spec import fixture


TRACE_FIELDS = ('world_trace', 'agent_trace', 'decision_trace', 'model_queries')


def example_result(index):
    return {'status': 'completed', 'world_trace': [{'kind': 'physical', 'time': index / 2}],
            'agent_trace': [{'event': 'decision_start', 'time': 0}],
            'decision_trace': [{'action': 'start:A', 'input_revision': index}],
            'model_queries': [], 'operating_cost': index}


def reconstruct(directory):
    """A separate reader: use only the persisted index, gzip files and hashes."""
    index = json.loads((directory / 'trace_index.json').read_text())
    result = {}
    for identity, filename in index.items():
        payload = json.loads(gzip.decompress((directory / filename).read_bytes()))
        trace = payload[identity]
        canonical = json.dumps(trace, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
        if sha256(canonical).hexdigest() != identity:
            raise AssertionError('persisted trace does not match its identity')
        result[identity] = trace
    return result


class WorkshopClockArchiveTests(unittest.TestCase):
    def test_pending_checkpoint_reconstructs_exact_traces_after_writer_is_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            archive = TraceArchive(directory)
            original = example_result(1)
            expected = {key: deepcopy(original[key]) for key in TRACE_FIELDS}
            first = archive.add(original)
            duplicate = archive.add(example_result(1))
            archive.checkpoint()
            del archive
            self.assertEqual(first, duplicate)
            self.assertEqual(reconstruct(directory), {first: expected})
            self.assertEqual(original, {'status': 'completed', 'operating_cost': 1})

    def test_chunk_rollover_duplicate_and_final_flush_keep_every_identity_resolvable(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            archive = TraceArchive(directory)
            expected = {}
            for i in range(21):
                value = example_result(i)
                trace = {key: deepcopy(value[key]) for key in TRACE_FIELDS}
                identity = archive.add(value)
                expected[identity] = trace
                archive.checkpoint()
                # Read the public archive at each checkpoint, including across rollover.
                self.assertEqual(reconstruct(directory), expected)
            duplicate = archive.add(example_result(0))
            self.assertIn(duplicate, expected)
            archive.flush(); archive.checkpoint()
            archive.flush(); archive.checkpoint()  # finalization can be repeated safely
            del archive
            self.assertEqual(reconstruct(directory), expected)
            self.assertEqual(len(json.loads((directory / 'trace_index.json').read_text())), 21)
            self.assertFalse((directory / 'pending_traces.json.gz').exists())

    def test_execution_failure_preserves_prior_journal_and_current_partial_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / 'failed-run'
            first = example_result(1)
            partial = {'status': 'simulation_error', 'world_trace': [{'time': 1, 'kind': 'physical'}]}
            error = RuntimeError('deliberate evidence-retention probe')
            error.partial_record = deepcopy(partial)
            module = 'studies.situated_agent.workshop_clock_experiment.'
            with patch(module + 'cases', side_effect=[[fixture()], [fixture(), fixture()]]), \
                 patch(module + 'run_episode', side_effect=[first, error]), \
                 patch(module + 'audit_episode_result', return_value={'records_checked': 1}), \
                 patch(module + 'legacy_episode', return_value={}), \
                 patch(module + 'compare_legacy_zero_delay', return_value={'matches_legacy': True}):
                with self.assertRaisesRegex(RuntimeError, 'evidence-retention probe'):
                    run(directory)
            journal = [json.loads(line) for line in (directory / 'assignment_journal.jsonl').read_text().splitlines()]
            self.assertEqual(len(journal), 1)
            self.assertIn(journal[0]['trace_key'], reconstruct(directory))
            failure = json.loads((directory / 'failure.json').read_text())
            self.assertEqual(failure['completed_assignments'], 1)
            self.assertEqual(failure['assignment']['index'], 1)
            self.assertEqual(failure['error_type'], 'RuntimeError')
            recovered = json.loads(gzip.decompress((directory / 'failed_assignment.json.gz').read_bytes()))
            self.assertEqual(recovered, partial)
            self.assertFalse((directory / 'audit.json').exists())


if __name__ == '__main__':
    unittest.main()
