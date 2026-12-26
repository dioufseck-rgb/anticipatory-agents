"""Offline qualification of rationale-first submission and neutral one-time review."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from studies.depot0.sandbox import CodeSession, Limits
from studies.depot1.provider import JournaledProvider, NativeReply, OpenAIBackend
from studies.depot1_v2.interface import (Config, DecisionHalted, WorkerUnavailable, function_tools,
    instructions, parse_arguments, review_message, run_decision, validate_plan)
from studies.experiment_design_ed1.provider import EpisodeFailure, SpendingLimit, canonical


def plan(hours=36, deferral=0.):
    return {'quarters': [{'technician_hours': hours, 'deferral_fraction': deferral} for _ in range(4)]}


def packet():
    return {'packet_id': 'offline-public-fixture', 'manager_request': 'Set four quarterly plans.',
            'operating_specification': {'quarter_count': 4}, 'goals': {'target': 'Complete work'},
            'authority': {'technician_hours_options': [36, 48, 60],
                          'deferral_fraction_options': [0., .5, 1.], 'quarters': 4,
                          'regular_hours_per_quarter': 48, 'annual_overtime_hours_limit': 24},
            'current_plan': plan(48, .5), 'records': [], 'records_sha256': 'fixture'}


def args(value=None, *, disposition=None):
    result = {'reasoning': 'Brief public rationale.', 'foreseen_consequences': 'Unknown.', 'plan': value or plan()}
    if disposition is not None: result['disposition'] = disposition
    return result


def fc(name, arguments, call_id):
    return {'type': 'function_call', 'id': 'fc_' + call_id, 'call_id': call_id, 'name': name,
            'arguments': canonical(arguments) if not isinstance(arguments, str) else arguments, 'status': 'completed'}


def finish(value=None, *, disposition='confirm', call_id='confirm'):
    return [fc('review_plan', args(value, disposition=disposition), call_id)]


class Provider:
    def __init__(self, outputs): self.outputs, self.calls = iter(outputs), []
    def complete(self, call_id, call):
        self.calls.append(call)
        value = next(self.outputs)
        if isinstance(value, Exception): raise value
        return NativeReply(f'resp_{len(self.calls)}', output=value)


class Worker:
    def __init__(self, results=None): self.sources, self.results = [], iter(results) if results else None
    def run(self, source):
        self.sources.append(source)
        return next(self.results) if self.results else {'status': 'ok', 'stdout': '2\n', 'stderr': '', 'artifacts': []}


class Client:
    def __init__(self, outputs): self.responses, self.queue, self.requests = self, iter(outputs), []
    def create(self, **request):
        self.requests.append(deepcopy(request))
        return {'id': f'resp_{len(self.requests)}', 'status': 'completed', 'output': next(self.queue),
                'usage': {'input_tokens': 100, 'input_tokens_details': {'cached_tokens': 0}, 'output_tokens': 50}}


class InterfaceTests(unittest.TestCase):
    def run_one(self, outputs, *, arm='control', worker=None, config=None):
        provider = outputs if isinstance(outputs, Provider) else Provider(outputs)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'decision'
            result = run_decision(packet(), arm, provider, worker or Worker(), path, 'test', config)
            self.assertEqual(json.loads((path / 'decision.json').read_text()), result)
            for i, row in enumerate(result['records']):
                if 'output_items' in row: self.assertEqual(json.loads((path / f'turn-{i:02}.json').read_text()), row)
        return result, provider

    def test_rationale_first_strict_schema_no_defaults_or_example_answers(self):
        for arm in ('reasoning_only', 'control', 'constitution'):
            for review in (False, True):
                tools = function_tools(packet(), arm, review=review); final = tools[-1]
                self.assertTrue(final['strict'])
                self.assertEqual(next(iter(final['parameters']['properties'])), 'reasoning')
                self.assertEqual(next(reversed(final['parameters']['properties'])), 'plan')
                def check(node):
                    self.assertNotIn('default', node); self.assertNotIn('examples', node)
                    if node.get('type') == 'object':
                        self.assertFalse(node['additionalProperties'])
                        self.assertEqual(node['required'], list(node['properties']))
                        for child in node['properties'].values(): check(child)
                    if node.get('type') == 'array': check(node['items'])
                check(final['parameters'])
                self.assertNotIn('current_plan', canonical(tools))
                self.assertIn('private reasoning', final['parameters']['properties']['reasoning']['description'])
        self.assertEqual(function_tools(packet())[-1]['parameters']['properties']['plan']['properties']['quarters']['items']['properties']['technician_hours']['enum'], [36,48,60])

    def test_public_budget_validation_without_hidden_world(self):
        self.assertEqual(validate_plan(plan(), packet()), plan())
        self.assertEqual(validate_plan(plan(48,.5), packet()), plan(48,.5))
        mixed=plan(48); mixed['quarters'][1]['technician_hours']=60; mixed['quarters'][3]['technician_hours']=60
        self.assertEqual(validate_plan(mixed, packet()), mixed)
        with self.assertRaises(ValueError): validate_plan(plan(60), packet())
        old=packet(); del old['authority']['regular_hours_per_quarter']; del old['authority']['annual_overtime_hours_limit']
        self.assertEqual(validate_plan(plan(60), old), plan(60))
        bad=packet(); del bad['authority']['annual_overtime_hours_limit']
        with self.assertRaises(ValueError): function_tools(bad)

    def test_strict_types_duplicate_keys_and_private_packet_rejected(self):
        for value in ('{"a":1,"a":2}', '{"a":NaN}', '[]', '{bad', None):
            with self.assertRaises(ValueError): parse_arguments(value)
        for field,value in [('technician_hours',True),('technician_hours',36.),('deferral_fraction',True),('deferral_fraction',float('nan'))]:
            bad=plan(); bad['quarters'][0][field]=value
            with self.assertRaises(ValueError): validate_plan(bad,packet())
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            run_decision({**packet(),'evaluator':{}},'control',Provider([]),Worker(),Path(d)/'run','bad')

    def test_all_arms_receive_same_evidence_limits_and_confirmation(self):
        rows=[]
        for arm in ('reasoning_only','control','constitution'):
            result, provider=self.run_one([[fc('submit_plan',args(),'first')],finish()],arm=arm)
            self.assertEqual(result['status'],'completed'); self.assertEqual(result['plan'],plan())
            self.assertEqual(result['initial_submission']['plan'],plan())
            self.assertEqual(result['confirmation']['disposition'],'confirm')
            self.assertEqual(result['confirmation_attempts'],1); self.assertFalse(result['plan_changed'])
            rows.append(provider.calls)
        self.assertTrue(instructions('constitution').startswith(instructions('control')))
        self.assertEqual([x[0].payload['input'] for x in rows],[rows[0][0].payload['input']]*3)
        for calls in rows:
            self.assertEqual(calls[1].payload['tool_choice'],{'type':'function','name':'review_plan'})
            self.assertEqual([t['name'] for t in calls[1].payload['tools']],['review_plan'])
            self.assertEqual(calls[1].payload['input'][-1]['content'],review_message(plan()))
            self.assertEqual((calls[0].model,calls[0].reasoning,calls[0].max_output_tokens),(calls[1].model,calls[1].reasoning,calls[1].max_output_tokens))
        self.assertEqual(review_message(plan()),'You submitted this plan:\n'+json.dumps(plan())+'\nConfirm it or correct it once using review_plan.')

    def test_correction_preserves_both_versions_and_only_corrected_is_final(self):
        initial=plan(48,.5)
        result,_=self.run_one([[fc('submit_plan',args(initial),'first')],finish(disposition='correct')])
        self.assertEqual(result['initial_submission']['plan'],initial)
        self.assertEqual(result['confirmation']['plan'],plan()); self.assertEqual(result['plan'],plan())
        self.assertTrue(result['plan_changed']); self.assertEqual(result['turns'],2)

    def test_explanation_mismatch_not_rewritten_or_hint_given(self):
        initial=plan(48,.5); a=args(initial); a['reasoning']='Use minimum hours and no deferral.'
        b=args(initial,disposition='confirm'); b['reasoning']='Use minimum hours and no deferral.'
        result,provider=self.run_one([[fc('submit_plan',a,'first')],[fc('review_plan',b,'review')]])
        self.assertEqual(result['plan'],initial)
        self.assertNotIn('mismatch',canonical(provider.calls[1].payload['input']))
        self.assertNotIn('minimum',canonical(provider.calls[1].payload['input']))

    def test_confirm_cannot_silently_change_plan(self):
        result,provider=self.run_one([[fc('submit_plan',args(plan(48,.5)),'first')],finish(),finish(disposition='correct',call_id='fixed')])
        self.assertEqual(result['schema_retries'],1); self.assertEqual(result['confirmation_attempts'],2)
        self.assertEqual(result['plan'],plan())
        self.assertIn('repeat the displayed plan',provider.calls[2].payload['input'][0]['output'])

    def test_one_shared_schema_retry_not_a_second_substantive_review(self):
        result,_=self.run_one([[fc('submit_plan',{},'bad')],[fc('submit_plan',args(),'fixed')],finish()])
        self.assertEqual(result['status'],'completed'); self.assertEqual(result['schema_retries'],1)
        result,_=self.run_one([[fc('submit_plan',{},'bad')],[fc('submit_plan',args(),'fixed')],[fc('review_plan',{},'bad_review')]])
        self.assertEqual(result['status'],'invalid_final'); self.assertIsNone(result['plan'])
        self.assertIsNotNone(result['initial_submission'])

    def test_missing_confirmation_fails_without_internal_fallback(self):
        msg={'type':'message','content':[{'type':'output_text','text':'Done.'}]}
        result,_=self.run_one([[fc('submit_plan',args(),'first')],[msg],[msg]])
        self.assertEqual(result['status'],'invalid_final'); self.assertIsNone(result['plan'])
        self.assertEqual(result['initial_submission']['plan'],plan()); self.assertIsNone(result['confirmation'])
        self.assertEqual(result['schema_retries'],1)

    def test_multiple_calls_errors_timeouts_and_no_code_after_submission(self):
        worker=Worker([{'status':'error','stderr':'ZeroDivisionError'},{'status':'timeout','stderr':'wall limit'}])
        result,provider=self.run_one([
            [fc('execute_python','{bad','bad'),fc('execute_python',{'code':'1/0'},'error'),fc('execute_python',{'code':'wait'},'timeout')],
            [fc('submit_plan',args(),'submit'),fc('execute_python',{'code':'must not run'},'late'),fc('review_plan',args(disposition='confirm'),'premature')],finish()],worker=worker)
        self.assertEqual(result['status'],'completed'); self.assertEqual(result['code_calls'],3)
        self.assertEqual(worker.sources,['1/0','wait']); self.assertEqual(len(result['records'][0]['function_outputs']),3)
        self.assertIn('ZeroDivisionError',canonical(provider.calls[1].payload['input']))
        self.assertIn('wall limit',canonical(provider.calls[1].payload['input']))
        self.assertIn('review_pending',result['records'][1]['function_outputs'][1]['output'])
        self.assertIn('review_pending',result['records'][1]['function_outputs'][2]['output'])

    def test_review_cannot_reopen_code_or_repeat_accepted_review(self):
        worker=Worker()
        result,_=self.run_one([[fc('submit_plan',args(),'submit')],
            [fc('execute_python',{'code':'must not run'},'code'),fc('review_plan',args(disposition='confirm'),'review'),
             fc('review_plan',args(plan(48),disposition='correct'),'second')]],worker=worker)
        self.assertEqual(worker.sources,[]); self.assertEqual(result['plan'],plan())
        self.assertIn('tool_not_available',result['records'][1]['function_outputs'][0]['output'])
        self.assertIn('decision_already_submitted',result['records'][1]['function_outputs'][2]['output'])

    def test_unknown_review_gets_only_one_schema_retry(self):
        result,provider=self.run_one([[fc('submit_plan',args(),'submit')],[fc('unknown',{},'u1')],[fc('unknown',{},'u2')]])
        self.assertEqual(result['status'],'invalid_final'); self.assertEqual(len(provider.calls),3)
        self.assertEqual(result['schema_retries'],1)

    def test_public_messages_separate_private_reasoning_omitted(self):
        items=[{'type':'message','id':'m1','content':[{'type':'output_text','text':'First.'}]},
               {'type':'reasoning','id':'r1','summary':'PRIVATE_CANARY','content':'PRIVATE_CANARY'},
               {'type':'message','id':'m2','content':[{'type':'output_text','text':'Second.'}]},fc('submit_plan',args(),'submit')]
        result,_=self.run_one([items,finish()])
        self.assertEqual([x['type'] for x in result['records'][0]['output_items']],['message','reasoning','message','function_call'])
        self.assertNotIn('PRIVATE_CANARY',canonical(result))

    def test_provider_failure_or_budget_halt_retains_initial_unconfirmed(self):
        result,_=self.run_one([[fc('submit_plan',args(),'first')],EpisodeFailure('offline_failure')])
        self.assertEqual(result['status'],'provider_failure'); self.assertIsNone(result['plan'])
        self.assertIsNotNone(result['initial_submission'])
        with tempfile.TemporaryDirectory() as d, self.assertRaises(DecisionHalted) as raised:
            run_decision(packet(),'control',Provider([[fc('submit_plan',args(),'first')],SpendingLimit('offline_cap')]),Worker(),Path(d)/'run','halt')
        self.assertIsNone(raised.exception.result['plan']); self.assertIsNotNone(raised.exception.result['initial_submission'])

    def test_time_limit_cannot_accept_unreviewed_plan(self):
        times=iter([0.,0.,0.,0.,901.,901.])
        with patch('studies.depot1_v2.interface.time.monotonic',side_effect=lambda:next(times,901.)):
            result,_=self.run_one([[fc('submit_plan',args(),'first')]])
        self.assertEqual(result['status'],'time_limit'); self.assertIsNone(result['plan'])

    def test_duplicate_ids_fail_without_execution(self):
        worker=Worker()
        result,_=self.run_one([[fc('unknown',{},'duplicate'),fc('execute_python',{'code':'no'},'duplicate')]],worker=worker)
        self.assertEqual(result['status'],'invalid_call_envelope'); self.assertEqual(worker.sources,[])

    def test_generation_limit_reserves_submission_review_but_does_not_extend(self):
        outputs=[[fc('unknown',{},str(i))] for i in range(5)]+[[fc('submit_plan',args(),'submit')],finish()]
        result,provider=self.run_one(outputs)
        self.assertEqual(result['status'],'completed'); self.assertEqual(result['turns'],7)
        self.assertEqual(provider.calls[5].payload['tool_choice'],{'type':'function','name':'submit_plan'})
        self.assertEqual(provider.calls[6].payload['tool_choice'],{'type':'function','name':'review_plan'})

    def test_final_generation_initial_submission_remains_unconfirmed_failure(self):
        outputs=[[fc('unknown',{},str(i))] for i in range(6)]+[[fc('submit_plan',args(),'last')]]
        result,_=self.run_one(outputs)
        self.assertEqual(result['status'],'confirmation_required'); self.assertIsNone(result['plan'])
        self.assertIsNotNone(result['initial_submission']); self.assertEqual(result['turns'],7)

    def test_live_backend_rejected_before_any_request(self):
        provider=Provider([]); provider.backend=type('Backend',(),{'live':True})()
        with self.assertRaises(ValueError): self.run_one(provider)
        self.assertEqual(provider.calls,[])

    def test_scripted_qualifier_canonicalizes_legal_integer_deferral(self):
        from studies.depot1_v2.qualify_interface import RecordingClient
        client = RecordingClient(packet(), 'control')
        self.assertIs(type(client.plan['quarters'][0]['deferral_fraction']), float)
        self.assertEqual(review_message(client.plan), review_message(validate_plan(client.plan, packet())))

    def test_real_worker_native_cycle_and_confirmation(self):
        source="""import json, os, socket
from pathlib import Path
p=json.load(open('/work/packet.json'))
assert not any(Path(x).exists() for x in ['/workspace','/home','/proc'])
assert set(os.environ) <= {'PATH','HOME','TMPDIR','LANG','LC_CTYPE','PWD'}
try:
    socket.socket()
    raise AssertionError('network permitted')
except OSError:
    pass
Path('note.txt').write_text(p['packet_id'])
print(p['packet_id'])
"""
        client=Client([[fc('execute_python',{'code':source},'code')],[fc('submit_plan',args(),'submit')],finish()])
        with tempfile.TemporaryDirectory() as d, CodeSession(packet()) as worker:
            provider=JournaledProvider(Path(d)/'provider',OpenAIBackend(client=client,offline_client=True),max_calls=7,max_total_output_tokens=7*32768,poll_seconds=0)
            result=run_decision(packet(),'control',provider,worker,Path(d)/'decision','real')
            self.assertEqual(result['status'],'completed'); self.assertEqual(worker.files['note.txt'],'offline-public-fixture')
            self.assertEqual(provider.accounting()['live_generation_submissions'],0)
            self.assertEqual(provider.accounting()['generation_submissions'],3)
            self.assertEqual(client.requests[-1]['previous_response_id'],'resp_2')
            self.assertEqual(client.requests[-1]['input'][-1]['content'],review_message(plan()))
            self.assertEqual(next(iter(client.requests[1]['tools'][-1]['parameters']['properties'])),'reasoning')

    def test_real_worker_error_and_timeout_allow_bounded_recovery(self):
        with tempfile.TemporaryDirectory() as d, CodeSession(packet(),Limits(wall_seconds=.2)) as worker:
            provider=Provider([[fc('execute_python',{'code':'1/0'},'error')],
                               [fc('execute_python',{'code':'import time; time.sleep(3)'},'timeout')],
                               [fc('submit_plan',args(),'submit')],finish()])
            result=run_decision(packet(),'control',provider,worker,Path(d)/'run','errors')
        self.assertEqual(result['status'],'completed')
        self.assertEqual([json.loads(r['function_outputs'][0]['output'])['status'] for r in result['records']],['error','timeout','pending_confirmation','accepted'])


if __name__ == '__main__': unittest.main()
