from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from studies.experiment_design_ed1.provider import (
    Call, Reply, JournaledProvider, OpenAIBackend, EpisodeFailure, HaltRun,
    PendingResponse, SpendingLimit, UncertainSubmission,
)


class FakeBackend:
    live = False
    name = 'fake-v1'

    def __init__(self, submissions, retrievals=()):
        self.submissions = list(submissions)
        self.retrievals = list(retrievals)
        self.posts = 0
        self.gets = []

    def submit(self, call):
        self.posts += 1
        value = self.submissions.pop(0)
        if isinstance(value, Exception):
            raise value
        return value

    def retrieve(self, response_id):
        self.gets.append(response_id)
        value = self.retrievals.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


def call(payload=None):
    return Call('selector', 'configured-model', 'low', 128, 'Return JSON only.', payload or {'state': 'visible', 'response_format': 'JSON'})


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def provider(self, backend, **kwargs):
        return JournaledProvider(self.temp.name, backend, max_polls=kwargs.pop('max_polls', 2), poll_seconds=0, **kwargs)

    def test_completed_call_reused_after_restart_without_post(self):
        backend = FakeBackend([Reply('resp_1', 'completed', '{"action":"wait"}')])
        p = self.provider(backend)
        self.assertEqual(p.complete('a', call()), {'action': 'wait'})
        other = self.provider(backend)
        self.assertEqual(other.complete('a', call()), {'action': 'wait'})
        self.assertEqual(backend.posts, 1)
        self.assertEqual(other.accounting()['generation_submissions'], 1)

    def test_pending_response_retrieved_after_restart_and_cached_calls_replay(self):
        backend = FakeBackend([Reply('resp_0', 'completed', '{}'), Reply('resp_1', 'queued')],
                              [Reply('resp_1', 'completed', '{}')])
        p = self.provider(backend, max_polls=0)
        p.complete('past', call())
        with self.assertRaises(PendingResponse):
            p.complete('pending', call())
        other = self.provider(backend)
        self.assertEqual(other.complete('past', call()), {})
        with self.assertRaises(PendingResponse):
            other.complete('new', call())
        self.assertEqual(other.complete('pending', call()), {})
        self.assertEqual(backend.posts, 2)
        self.assertEqual(backend.gets, ['resp_1'])

    def test_uncertain_submission_blocks_new_posts_and_can_attach_known_id(self):
        backend = FakeBackend([Reply('resp_0', 'completed', '{}'), TimeoutError()],
                              [Reply('resp_recovered', 'completed', '{}')])
        p = self.provider(backend)
        p.complete('past', call())
        with self.assertRaises(UncertainSubmission):
            p.complete('uncertain', call())
        self.assertEqual(p.complete('past', call()), {})
        with self.assertRaises(UncertainSubmission):
            p.complete('new', call())
        with self.assertRaises(UncertainSubmission):
            p.complete('uncertain', call())
        p.attach_recovered_id('uncertain', 'resp_recovered')
        with self.assertRaises(PendingResponse):
            p.complete('new', call())
        self.assertEqual(p.complete('uncertain', call()), {})
        self.assertEqual(backend.posts, 2)

    def test_failed_response_not_retried_unrelated_assignment_can_continue(self):
        backend = FakeBackend([Reply('resp_bad', 'failed', error_code='server_error'),
                               Reply('resp_ok', 'completed', '{}')])
        p = self.provider(backend)
        for _ in range(2):
            with self.assertRaisesRegex(EpisodeFailure, 'provider_failed'):
                p.complete('bad-episode', call())
        self.assertEqual(p.complete('different-episode', call()), {})
        self.assertEqual(backend.posts, 2)

    def test_incomplete_generation_is_terminal(self):
        backend = FakeBackend([Reply('resp_short', 'incomplete', '{', error_code='max_output_tokens')])
        p = self.provider(backend)
        with self.assertRaisesRegex(EpisodeFailure, 'provider_incomplete'):
            p.complete('short', call())
        self.assertEqual(p.records()[0]['error_code'], 'max_output_tokens')

    def test_known_http_rejection_and_unknown_server_failure(self):
        for status in (400, 429, 503):
            with tempfile.TemporaryDirectory() as directory:
                error = RuntimeError('private provider details must not be logged')
                error.status_code = status
                backend = FakeBackend([error])
                p = JournaledProvider(directory, backend, max_polls=0)
                with self.assertRaises(EpisodeFailure if status < 500 else UncertainSubmission):
                    p.complete('x', call())
                self.assertNotIn('private provider details', json.dumps(p.records()))

    def test_transient_get_failure_retains_id_without_new_post(self):
        backend = FakeBackend([Reply('resp_1', 'queued')], [TimeoutError(), Reply('resp_1', 'completed', '{}')])
        p = self.provider(backend)
        with self.assertRaises(PendingResponse):
            p.complete('x', call())
        self.assertEqual(p.complete('x', call()), {})
        self.assertEqual(backend.posts, 1)
        self.assertEqual(backend.gets, ['resp_1', 'resp_1'])

    def test_input_conflict_and_live_configuration_require_explicit_limits(self):
        backend = FakeBackend([Reply('resp_1', 'completed', '{}')])
        p = self.provider(backend)
        p.complete('x', call())
        with self.assertRaisesRegex(HaltRun, 'request_conflict'):
            p.complete('x', call({'state': 'changed'}))
        backend.live = True
        with self.assertRaises(ValueError):
            self.provider(backend)

    def test_spend_reservation_precedes_post_and_usage_uses_cached_rate(self):
        backend = FakeBackend([Reply('resp_1', 'completed', '{}', {'input': 100, 'cached_input': 20, 'output': 50})])
        backend.live = True
        p = self.provider(backend, prices={'input': 2, 'cached_input': .2, 'output': 8}, max_usd=.1)
        p.complete('x', call())
        self.assertAlmostEqual(p.accounting()['estimated_known_usd'], .000564)
        self.assertEqual(p.accounting()['unknown_usage_reserved_usd'], 0)
        with tempfile.TemporaryDirectory() as directory:
            blocked = JournaledProvider(directory, backend, prices=p.prices, max_usd=.000001)
            with self.assertRaises(SpendingLimit):
                blocked.complete('no-money', call())
        self.assertEqual(backend.posts, 1)

    def test_unknown_usage_stays_reserved_and_call_limit_counts_failures(self):
        backend = FakeBackend([Reply('resp_1', 'failed')])
        backend.live = True
        p = self.provider(backend, prices={'input': 2, 'cached_input': .2, 'output': 8}, max_usd=.1, max_calls=1)
        with self.assertRaises(EpisodeFailure):
            p.complete('x', call())
        self.assertGreater(p.accounting()['unknown_usage_reserved_usd'], 0)
        with self.assertRaises(SpendingLimit):
            p.complete('y', call())

    def test_invalid_json_duplicate_keys_and_nonfinite_numbers(self):
        for text in ('not JSON', '{"x":1,"x":2}', '{"x":NaN}'):
            with tempfile.TemporaryDirectory() as directory:
                p = JournaledProvider(directory, FakeBackend([Reply('resp_1', 'completed', text)]))
                with self.assertRaisesRegex(EpisodeFailure, 'invalid_json_output'):
                    p.complete('x', call())

    def test_input_size_guard_before_post(self):
        backend = FakeBackend([])
        p = self.provider(backend, max_input_bytes=10)
        with self.assertRaisesRegex(EpisodeFailure, 'input_byte_limit'):
            p.complete('x', call())
        self.assertEqual(backend.posts, 0)

    def test_json_mode_requires_json_in_input_before_submission(self):
        backend = FakeBackend([])
        backend.live = True
        p = self.provider(backend, prices={'input': 2, 'cached_input': .2, 'output': 8}, max_usd=.1)
        with self.assertRaisesRegex(EpisodeFailure, 'json_mode_requires_json_in_input'):
            p.complete('x', call({'state': 'visible'}))
        self.assertEqual(backend.posts, 0)
        self.assertEqual(p.records(), [])

    def test_openai_adapter_background_store_and_no_raw_reasoning_persistence(self):
        class Responses:
            def create(self, **kwargs):
                self.kwargs = kwargs
                return SimpleNamespace(id='resp_realshape', status='completed', output_text='{}', usage=None,
                                       error=None, incomplete_details=None, output=[{'reasoning': 'PRIVATE_CANARY'}])
        responses = Responses()
        backend = OpenAIBackend(allow_live=True, client=SimpleNamespace(responses=responses))
        p = self.provider(backend, prices={'input': 2, 'cached_input': .2, 'output': 8}, max_usd=.1)
        p.complete('x', call())
        self.assertTrue(responses.kwargs['store'])
        self.assertTrue(responses.kwargs['background'])
        self.assertEqual(responses.kwargs['service_tier'], 'default')
        self.assertEqual(responses.kwargs['reasoning'], {'effort': 'low'})
        self.assertNotIn('PRIVATE_CANARY', json.dumps(p.records()))
        with self.assertRaises(ValueError):
            OpenAIBackend(client=SimpleNamespace(responses=responses))


if __name__ == '__main__':
    unittest.main()
