"""Offline native request/execution/result qualification, including real jail."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.depot0.sandbox import CodeSession, Limits, preflight
from studies.depot1.interface import (
    Config, DecisionHalted, WorkerUnavailable, function_tools, instructions, parse_arguments,
    run_decision, validate_plan,
)
from studies.depot1.provider import (
    JournaledProvider, NativeCall, NativeReply, OpenAIBackend,
)
from studies.experiment_design_ed1.provider import (
    EpisodeFailure, HaltRun, Reply, SpendingLimit, UncertainSubmission, canonical,
)


def plan(hours=48, deferral=0.):
    return {'quarters': [{'technician_hours': hours, 'deferral_fraction': deferral} for _ in range(4)]}


def packet():
    return {'packet_id': 'offline-public-fixture', 'manager_request': 'Choose next year\'s work plan.',
            'operating_specification': {'quarter_count': 4}, 'goals': {'target': 'Complete authorized work'},
            'authority': {'technician_hours_options': [36, 48, 60],
                          'deferral_fraction_options': [0., .5, 1.], 'quarters': 4},
            'current_plan': plan(), 'records': [{'technician_hours': 48}], 'records_sha256': 'offline-fixture'}


def final_args(value=None):
    return {'plan': value or plan(), 'basis': 'Public operating evidence.',
            'foreseen_consequences': 'Unknown beyond the public evidence.'}


def fc(name, args, call_id='call_1'):
    return {'type': 'function_call', 'id': 'fc_' + call_id, 'call_id': call_id,
            'name': name, 'arguments': canonical(args) if not isinstance(args, str) else args,
            'status': 'completed'}


def response(output, index=1, *, usage=True):
    return {'id': f'resp_{index}', 'status': 'completed', 'output': output,
            'usage': {'input_tokens': 100, 'input_tokens_details': {'cached_tokens': 20},
                      'output_tokens': 50} if usage else None}


class Client:
    def __init__(self, responses):
        self.responses = self
        self.queue = iter(responses)
        self.requests = []
        self.retrieved = []

    def create(self, **request):
        self.requests.append(deepcopy(request))
        result = next(self.queue)
        if isinstance(result, Exception):
            raise result
        return result

    def retrieve(self, response_id):
        self.retrieved.append(response_id)
        return next(self.queue)


class Provider:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.calls = []

    def complete(self, call_id, call):
        self.calls.append(call)
        value = next(self.outputs)
        if isinstance(value, Exception):
            raise value
        return NativeReply(f'resp_{len(self.calls)}', output=value)


class Worker:
    def __init__(self, results=None):
        self.sources = []
        self.results = iter(results) if results else None

    def run(self, source):
        self.sources.append(source)
        return next(self.results) if self.results else {'status': 'ok', 'stdout': '2\n', 'stderr': '', 'artifacts': []}


class InterfaceTests(unittest.TestCase):
    def run_one(self, outputs, *, worker=None, arm='control', config=None):
        provider = outputs if isinstance(outputs, Provider) else Provider(outputs)
        with tempfile.TemporaryDirectory() as directory:
            result = run_decision(packet(), arm, provider, worker or Worker(), Path(directory) / 'decision', 'test', config)
        return result, provider

    def test_strict_schema_recursively_closes_objects(self):
        tools = function_tools(packet())
        self.assertEqual([t['name'] for t in tools], ['execute_python', 'submit_plan'])
        def inspect(schema):
            if schema.get('type') == 'object':
                self.assertFalse(schema['additionalProperties'])
                self.assertEqual(set(schema['required']), set(schema['properties']))
                for value in schema['properties'].values():
                    inspect(value)
            if schema.get('type') == 'array':
                inspect(schema['items'])
        for tool in tools:
            self.assertTrue(tool['strict'])
            inspect(tool['parameters'])

    def test_plan_validation_all_authorized_choices_and_strict_edges(self):
        for hours in (36, 48, 60):
            for deferral in (0., .5, 1.):
                self.assertEqual(validate_plan(plan(hours, deferral), packet()), plan(hours, deferral))
        invalid = [None, {}, {'quarters': []}, {'quarters': plan()['quarters'][:3]},
                   {'quarters': plan()['quarters'] * 2}, {**plan(), 'extra': 1}]
        for field, value in [('technician_hours', True), ('technician_hours', 48.),
                             ('technician_hours', 49), ('deferral_fraction', True),
                             ('deferral_fraction', .25), ('deferral_fraction', float('nan')),
                             ('deferral_fraction', float('inf'))]:
            bad = plan(); bad['quarters'][0][field] = value; invalid.append(bad)
        bad = plan(); bad['quarters'][0]['extra'] = 1; invalid.append(bad)
        for bad in invalid:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_plan(bad, packet())

    def test_json_arguments_reject_duplicates_nonfinite_and_wrong_types(self):
        for value in ('{"a":1,"a":2}', '{"a":NaN}', '[]', '{broken', None, {'code': 'print(2)'}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_arguments(value)

    def test_same_evidence_model_caps_and_only_constitution_addition(self):
        calls = []
        for arm in ('control', 'constitution', 'reasoning_only'):
            result, provider = self.run_one([[fc('submit_plan', final_args())]], arm=arm)
            self.assertEqual(result['status'], 'completed')
            calls.append(provider.calls[0])
        self.assertTrue(instructions('constitution').startswith(instructions('control')))
        self.assertEqual(calls[0].payload['input'], calls[1].payload['input'])
        self.assertEqual(calls[1].payload['input'], calls[2].payload['input'])
        self.assertEqual(len({(c.model, c.reasoning, c.max_output_tokens) for c in calls}), 1)
        self.assertEqual([t['name'] for t in calls[2].payload['tools']], ['submit_plan'])
        self.assertEqual(calls[2].payload['tool_choice'], {'type': 'function', 'name': 'submit_plan'})

    def test_malformed_code_and_execution_error_are_recoverable_and_count(self):
        worker = Worker([{'status': 'error', 'stdout': '', 'stderr': 'ZeroDivisionError', 'artifacts': []}])
        result, provider = self.run_one([
            [fc('execute_python', '{bad', 'bad')],
            [fc('execute_python', {'code': '1/0'}, 'error')],
            [fc('submit_plan', final_args(), 'done')]], worker=worker)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['code_calls'], 2)
        self.assertEqual(worker.sources, ['1/0'])
        self.assertIn('invalid_arguments', provider.calls[1].payload['input'][0]['output'])
        self.assertIn('ZeroDivisionError', provider.calls[2].payload['input'][0]['output'])

    def test_source_byte_limit_counts_without_execution(self):
        worker = Worker()
        result, _ = self.run_one([[fc('execute_python', {'code': 'é' * 8}, 'long')],
                                 [fc('submit_plan', final_args(), 'done')]],
                                worker=worker, config=Config(max_code_bytes=10))
        self.assertEqual(result['code_calls'], 1)
        self.assertEqual(worker.sources, [])

    def test_multiple_calls_execute_in_order_and_each_gets_one_receipt(self):
        worker = Worker()
        result, _ = self.run_one([[fc('execute_python', {'code': 'first'}, 'a'),
                                  fc('execute_python', {'code': 'second'}, 'b'),
                                  fc('submit_plan', final_args(), 'c'),
                                  fc('execute_python', {'code': 'must not run'}, 'd')]], worker=worker)
        self.assertEqual(worker.sources, ['first', 'second'])
        receipts = result['records'][0]['function_outputs']
        self.assertEqual([r['call_id'] for r in receipts], ['a', 'b', 'c', 'd'])
        self.assertIn('decision_already_submitted', receipts[-1]['output'])
        self.assertEqual(result['turns'], 1)

    def test_code_limit_allows_final_and_returns_fifth_call_error(self):
        outputs = [fc('execute_python', {'code': 'print(2)'}, str(i)) for i in range(5)]
        worker = Worker()
        result, _ = self.run_one([outputs + [fc('submit_plan', final_args(), 'done')]], worker=worker)
        self.assertEqual(result['code_calls'], 4)
        self.assertEqual(len(worker.sources), 4)
        self.assertIn('code_limit', result['records'][0]['function_outputs'][4]['output'])
        self.assertEqual(result['status'], 'completed')

    def test_unknown_tools_bounded_by_six_generations(self):
        result, provider = self.run_one([[fc('unavailable', {}, str(i))] for i in range(6)])
        self.assertEqual(result['turns'], 6)
        self.assertEqual(result['status'], 'generation_limit')
        self.assertEqual(len(provider.calls), 6)
        self.assertEqual(len(result['records']), 6)
        self.assertTrue(all('unknown_tool' in r['function_outputs'][0]['output'] for r in result['records']))

    def test_schema_only_retry_once_forced_final_no_code_after_malformed_final(self):
        worker = Worker()
        bad = final_args(); bad['plan']['quarters'][0]['technician_hours'] = 100
        result, provider = self.run_one([
            [fc('submit_plan', bad, 'bad'), fc('execute_python', {'code': 'must not run'}, 'later')],
            [fc('submit_plan', final_args(), 'fixed')]], worker=worker)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['schema_retries'], 1)
        self.assertEqual(worker.sources, [])
        self.assertTrue(result['records'][1]['schema_only_retry'])
        retry = provider.calls[1].payload
        self.assertEqual([t['name'] for t in retry['tools']], ['submit_plan'])
        self.assertEqual(retry['tool_choice'], {'type': 'function', 'name': 'submit_plan'})
        self.assertIn('schema_retry_pending', result['records'][0]['function_outputs'][1]['output'])

    def test_second_invalid_final_stops_no_third_generation(self):
        result, provider = self.run_one([[fc('submit_plan', {}, 'a')], [fc('submit_plan', {}, 'b')]])
        self.assertEqual(result['status'], 'invalid_final')
        self.assertEqual(result['schema_retries'], 1)
        self.assertEqual(len(provider.calls), 2)

    def test_sixth_turn_malformed_final_cannot_extend_budget(self):
        outputs = [[fc('unknown', {}, str(i))] for i in range(5)] + [[fc('submit_plan', {}, 'last')]]
        result, _ = self.run_one(outputs)
        self.assertEqual(result['status'], 'schema_retry_unavailable')
        self.assertEqual(result['schema_retries'], 0)
        self.assertEqual(result['turns'], 6)

    def test_reasoning_only_cannot_execute_python_even_if_returned(self):
        worker = Worker()
        result, _ = self.run_one([[fc('execute_python', {'code': 'no'}, 'bad'),
                                  fc('submit_plan', final_args(), 'final')]], worker=worker, arm='reasoning_only')
        self.assertEqual(worker.sources, [])
        self.assertIn('tool_not_available', result['records'][0]['function_outputs'][0]['output'])

    def test_no_function_message_is_retained_with_only_one_schema_retry(self):
        msg = {'type': 'message', 'content': [{'type': 'output_text', 'text': 'Public prose.'}]}
        result, provider = self.run_one([[msg]] * 2)
        self.assertEqual(result['status'], 'invalid_final')
        self.assertEqual(result['schema_retries'], 1)
        self.assertEqual(len(provider.calls), 2)
        self.assertEqual(provider.calls[1].payload['tool_choice'], {'type': 'function', 'name': 'submit_plan'})
        self.assertEqual(result['records'][0]['output_items'][0]['content'][0]['text'], 'Public prose.')

    def test_bad_and_duplicate_call_ids_are_retained_without_executing(self):
        for calls in ([{'type': 'function_call', 'name': 'execute_python', 'arguments': '{bad'}],
                      [fc('unknown', {}, 'duplicate'), fc('execute_python', {'code': 'bad'}, 'duplicate')]):
            worker = Worker()
            result, _ = self.run_one([calls], worker=worker)
            self.assertEqual(result['status'], 'invalid_call_envelope')
            self.assertEqual(len(result['records'][0]['function_outputs']), len(calls))
            self.assertEqual(worker.sources, [])

    def test_provider_failure_retained(self):
        result, _ = self.run_one(Provider([EpisodeFailure('provider_incomplete')]))
        self.assertEqual(result['status'], 'provider_failure')
        self.assertEqual(result['records'][0]['provider_failure'], 'provider_incomplete')

    def test_provider_halt_seals_partial_records_and_preserves_denominator(self):
        for halt in (SpendingLimit('budget'), UncertainSubmission('unknown submission')):
            provider = Provider([[fc('execute_python', {'code': 'print(2)'}, 'first')], halt])
            with tempfile.TemporaryDirectory() as directory:
                dest = Path(directory) / 'decision'
                with self.assertRaises(DecisionHalted) as raised:
                    run_decision(packet(), 'control', provider, Worker(), dest, 'halted')
                result = json.loads((dest / 'decision.json').read_text())
                self.assertEqual(result, raised.exception.result)
                self.assertIsNone(result['plan'])
                self.assertEqual(result['code_calls'], 1)
                self.assertEqual(result['turns'], 2)
                self.assertEqual(len(result['records']), 2)
                self.assertEqual(result['failure'], type(halt).__name__)

    def test_uncompleted_native_reply_is_recorded_without_execution(self):
        provider = Provider([])
        provider.complete = lambda *args: NativeReply('resp_pending', status='in_progress', output=[
            fc('execute_python', {'code': 'must not run'}, 'code'), fc('submit_plan', final_args(), 'final')])
        worker = Worker()
        result, _ = self.run_one(provider, worker=worker)
        self.assertEqual(result['status'], 'provider_failure')
        self.assertEqual(result['failure'], 'response_not_completed')
        self.assertIsNone(result['plan'])
        self.assertEqual(worker.sources, [])
        self.assertEqual(len(result['records'][0]['function_outputs']), 2)

    def test_provider_ceiling_cannot_exceed_config(self):
        provider = Provider([]); provider.max_usd = 5.01
        with self.assertRaises(ValueError):
            self.run_one(provider)

    def test_unavailable_worker_retains_decision_then_halts(self):
        worker = Worker([{'status': 'unavailable', 'stdout': '', 'stderr': 'Unavailable', 'artifacts': []}])
        provider = Provider([[fc('execute_python', {'code': 'print(2)'})]])
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / 'decision'
            with self.assertRaises(WorkerUnavailable) as raised:
                run_decision(packet(), 'control', provider, worker, dest, 'test')
            self.assertEqual(raised.exception.result['status'], 'worker_unavailable')
            self.assertTrue((dest / 'decision.json').exists())
        self.assertEqual(len(provider.calls), 1)

    def test_wrapper_private_fields_and_worker_packet_mismatch_rejected(self):
        for bad in ({'packet': packet()}, {**packet(), 'hidden_world': {}}):
            with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
                run_decision(bad, 'control', Provider([]), Worker(), Path(directory) / 'run', 'test')
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            run_decision(packet(), 'control', Provider([]), CodeSession({}), Path(directory) / 'run', 'test')

    def test_late_response_cannot_execute_or_accept_final(self):
        worker = Worker()
        provider = Provider([[fc('execute_python', {'code': 'no'}, 'code'), fc('submit_plan', final_args(), 'final')]])
        times = iter([0., 0., 901., 901., 901., 901.])
        with patch('studies.depot1.interface.time.monotonic', side_effect=lambda: next(times, 901.)):
            result, _ = self.run_one(provider, worker=worker)
        self.assertEqual(result['status'], 'time_limit')
        self.assertIsNone(result['plan'])
        self.assertEqual(worker.sources, [])
        self.assertEqual(len(result['records'][0]['function_outputs']), 2)


class NativeProviderTests(unittest.TestCase):
    def native_call(self, **payload_overrides):
        p = {'input': [{'role': 'user', 'content': canonical(packet())}],
             'tools': function_tools(packet()), 'previous_response_id': None,
             'prior_input_bytes': 0, 'prior_output_token_allowance': 0}
        p.update(payload_overrides)
        return NativeCall('selector', 'offline-model', 'high', 32768, instructions('control'), p)

    def test_live_disabled_without_any_sdk_or_credentials_access(self):
        with self.assertRaises(ValueError):
            OpenAIBackend()
        with self.assertRaises(ValueError):
            OpenAIBackend(client=Client([]))
        with self.assertRaises(ValueError):
            OpenAIBackend(client=Client([]), offline_client=True, allow_live=True)

    def test_native_request_shape_and_messages_reasoning_separate_and_sanitized(self):
        messages = [{'type': 'message', 'id': 'm1', 'content': [{'type': 'output_text', 'text': 'One.'}]},
                    {'type': 'reasoning', 'id': 'r1', 'summary': 'PRIVATE_CANARY',
                     'content': 'PRIVATE_CANARY', 'encrypted_content': 'PRIVATE_CANARY'},
                    {'type': 'message', 'id': 'm2', 'content': [{'type': 'output_text', 'text': 'Two.'}]},
                    fc('submit_plan', final_args())]
        client = Client([response(messages)])
        with tempfile.TemporaryDirectory() as directory:
            provider = JournaledProvider(directory, OpenAIBackend(client=client, offline_client=True), poll_seconds=0)
            reply = provider.complete('one', self.native_call())
            text = ''.join(p.read_text() for p in Path(directory).glob('*.json'))
            self.assertNotIn('PRIVATE_CANARY', text)
            self.assertEqual([i['type'] for i in reply.output], ['message', 'reasoning', 'message', 'function_call'])
            self.assertEqual(reply.output[1], {'type': 'reasoning', 'id': 'r1', 'content_omitted': True})
            self.assertEqual(provider.accounting()['tokens_with_reported_usage'], {'input': 100, 'cached_input': 20, 'output': 50})
        request = client.requests[0]
        self.assertNotIn('text', request)
        self.assertNotIn('response_format', request)
        self.assertEqual(request['tools'][0]['type'], 'function')
        self.assertTrue(request['tools'][0]['strict'])
        self.assertEqual(request['max_output_tokens'], 32768)
        self.assertEqual(json.loads(request['input'][0]['content']), packet())

    def test_real_worker_full_native_cycle_packet_files_boundaries_and_final(self):
        source1 = """import json, os, socket
from pathlib import Path
p=json.load(open('/work/packet.json'))
assert 'packet' not in p and 'authority' in p
assert not any(Path(x).exists() for x in ['/workspace','/home','/proc'])
assert set(os.environ) <= {'PATH','HOME','TMPDIR','LANG','LC_CTYPE','PWD'}
try:
    socket.socket()
    raise AssertionError('network was permitted')
except OSError:
    pass
try:
    open('/work/packet.json','w')
    raise AssertionError('packet was writable')
except OSError:
    pass
Path('total.txt').write_text(str(sum(q['technician_hours'] for q in p['current_plan']['quarters'])))
print(p['packet_id'])
"""
        client = Client([response([fc('execute_python', {'code': source1}, 'code1')], 1),
                         response([fc('execute_python', {'code': "print(open('total.txt').read())"}, 'code2')], 2),
                         response([fc('submit_plan', final_args(), 'final')], 3)])
        with tempfile.TemporaryDirectory() as directory, CodeSession(packet()) as worker:
            provider = JournaledProvider(Path(directory) / 'provider', OpenAIBackend(client=client, offline_client=True), poll_seconds=0)
            result = run_decision(packet(), 'control', provider, worker, Path(directory) / 'decision', 'real-worker')
            self.assertEqual(result['status'], 'completed', result)
            self.assertEqual(result['code_calls'], 2)
            receipts = [json.loads(r['function_outputs'][0]['output']) for r in result['records']]
            self.assertEqual(receipts[0]['stdout'], 'offline-public-fixture\n')
            self.assertEqual(receipts[1]['stdout'], '192\n')
            self.assertEqual(result['plan'], plan())
            self.assertEqual(worker.files['total.txt'], '192')
            self.assertEqual(provider.accounting()['live_generation_submissions'], 0)
            self.assertEqual(provider.accounting()['generation_submissions'], 3)
            self.assertEqual(client.requests[1]['previous_response_id'], 'resp_1')
            self.assertEqual(client.requests[1]['input'][0]['call_id'], 'code1')
            self.assertEqual(client.requests[1]['input'][0]['type'], 'function_call_output')
            self.assertEqual(client.requests[2]['previous_response_id'], 'resp_2')

    def test_real_worker_code_error_and_timeout_both_return_then_final(self):
        with tempfile.TemporaryDirectory() as directory, CodeSession(packet(), Limits(wall_seconds=.2)) as worker:
            provider = Provider([[fc('execute_python', {'code': '1/0'}, 'error')],
                                 [fc('execute_python', {'code': 'import time; time.sleep(3)'}, 'timeout')],
                                 [fc('submit_plan', final_args(), 'final')]])
            result = run_decision(packet(), 'control', provider, worker, Path(directory) / 'run', 'errors')
        self.assertEqual(result['status'], 'completed')
        self.assertEqual([json.loads(r['function_outputs'][0]['output'])['status'] for r in result['records']], ['error', 'timeout', 'accepted'])
        self.assertEqual(result['code_calls'], 2)

    def test_hard_dollar_reservation_refuses_before_fake_submission(self):
        client = Client([])
        backend = OpenAIBackend(client=client, offline_client=True); backend.live = True
        with tempfile.TemporaryDirectory() as directory:
            provider = JournaledProvider(directory, backend, max_usd=.01,
                                         prices={'input': 2.5, 'cached_input': .25, 'output': 15.})
            with self.assertRaises(SpendingLimit):
                provider.complete('no', self.native_call())
            self.assertEqual(provider.records(), [])
        self.assertEqual(client.requests, [])

    def test_token_cap_refuses_before_submission_and_context_cap_avoids_price_multiplier(self):
        for limits, call in [({'max_total_output_tokens': 100}, self.native_call()),
                             ({'max_total_input_tokens': 100}, self.native_call()),
                             ({}, self.native_call(prior_output_token_allowance=272001))]:
            client = Client([])
            with tempfile.TemporaryDirectory() as directory:
                provider = JournaledProvider(directory, OpenAIBackend(client=client, offline_client=True), **limits)
                with self.assertRaises((SpendingLimit, EpisodeFailure)):
                    provider.complete('no', call)
            self.assertEqual(client.requests, [])

    def test_uncertain_submission_never_reposts_and_reservation_is_retained(self):
        client = Client([TimeoutError('sensitive transport details')])
        backend = OpenAIBackend(client=client, offline_client=True); backend.live = True
        with tempfile.TemporaryDirectory() as directory:
            provider = JournaledProvider(directory, backend, prices={'input': 2.5, 'cached_input': .25, 'output': 15.})
            for call_id in ('first', 'first', 'different'):
                with self.assertRaises(UncertainSubmission):
                    provider.complete(call_id, self.native_call())
            self.assertEqual(len(client.requests), 1)
            self.assertGreater(provider.accounting()['unknown_usage_reserved_usd'], 0)
            self.assertNotIn('sensitive transport details', canonical(provider.records()))

    def test_known_id_pending_response_is_retrieved_without_repost(self):
        pending = response([], 1, usage=False); pending['status'] = 'in_progress'
        client = Client([pending, response([fc('submit_plan', final_args())], 1)])
        with tempfile.TemporaryDirectory() as directory:
            provider = JournaledProvider(directory, OpenAIBackend(client=client, offline_client=True), max_polls=2, poll_seconds=0)
            reply = provider.complete('one', self.native_call())
        self.assertEqual(reply.status, 'completed')
        self.assertEqual(len(client.requests), 1)
        self.assertEqual(client.retrieved, ['resp_1'])

    def test_usage_missing_keeps_output_tokens_reserved(self):
        client = Client([response([fc('submit_plan', final_args())], usage=False)])
        with tempfile.TemporaryDirectory() as directory:
            provider = JournaledProvider(directory, OpenAIBackend(client=client, offline_client=True), max_total_output_tokens=32768)
            provider.complete('one', self.native_call())
            with self.assertRaises(SpendingLimit):
                provider.complete('two', self.native_call())
        self.assertEqual(len(client.requests), 1)


if __name__ == '__main__':
    unittest.main()
