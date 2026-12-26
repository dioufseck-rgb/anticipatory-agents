"""Actual-packet native-call/isolated-worker qualification with a scripted client.

This is interface evidence only. It never imports an SDK or reads credentials.
"""
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
import json

from studies.depot0.sandbox import CodeSession, preflight
from studies.depot1.provider import OpenAIBackend, JournaledProvider
from .interface import run_decision, ARMS, review_message, validate_plan


class RecordingClient:
    def __init__(self, packet, arm):
        self.responses = self
        self.packet, self.arm = packet, arm
        self.requests = []
        # A legal plumbing fixture derived only from public choice sets. It is
        # not a current-plan copy, example sent to the agent, or optimized answer.
        self.plan = {'quarters': [{'technician_hours': min(packet['authority']['technician_hours_options']),
                                 'deferral_fraction': max(packet['authority']['deferral_fraction_options'])}
                                 for _ in range(4)]}
        self.plan = validate_plan(self.plan, packet)

    def create(self, **request):
        self.requests.append(deepcopy(request))
        n = len(self.requests)
        review = request.get('tool_choice') == {'type': 'function', 'name': 'review_plan'}
        if n == 1 and self.arm != 'reasoning_only':
            arguments = {'code': "import json\np=json.load(open('/work/packet.json'))\nprint(len(p['records']))\nopen('/work/checked.txt','w').write('packet read')\n"}
            name = 'execute_python'
        else:
            arguments = {'reasoning': 'Scripted plumbing check only.',
                         'foreseen_consequences': 'Unknown; no business model was fitted in this test.'}
            if review:
                arguments['disposition'] = 'confirm'
            arguments['plan'] = self.plan
            name = 'review_plan' if review else 'submit_plan'
        return {'id': f'offline-{n}', 'status': 'completed',
                'output': [{'type': 'message', 'id': f'm-{n}', 'content': [
                    {'type': 'output_text', 'text': 'Scripted interface check.'}]},
                    {'type': 'function_call', 'id': f'f-{n}', 'call_id': f'call-{n}',
                     'name': name, 'arguments': json.dumps(arguments)}],
                'usage': {'input_tokens': 0, 'output_tokens': 0, 'input_tokens_details': {'cached_tokens': 0}}}


def qualify(packet_files, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    worker = preflight()
    if not worker['passed']:
        raise RuntimeError('isolation preflight failed')
    rows = []
    for packet_path in packet_files:
        packet = json.loads(Path(packet_path).read_text())
        for arm in ARMS:
            run_id = packet['packet_id'] + '-' + arm
            client = RecordingClient(packet, arm)
            provider = JournaledProvider(out / run_id / 'provider',
                OpenAIBackend(client=client, offline_client=True), max_calls=7,
                max_total_output_tokens=7 * 32768)
            with CodeSession(packet) as code_worker:
                result = run_decision(packet, arm, provider, code_worker,
                                      out / run_id / 'decision', run_id)
            assert result['status'] == 'completed', (run_id, result['status'])
            assert all(len(r['output_items']) == 2 for r in result['records'])
            assert result['initial_submission']['plan'] == result['confirmation']['plan'] == client.plan
            assert result['confirmation_attempts'] == 1 and result['schema_retries'] == 0
            assert client.requests[-1]['input'][-1]['content'] == review_message(client.plan)
            assert [t['name'] for t in client.requests[-1]['tools']] == ['review_plan']
            for request in client.requests:
                assert next(iter(request['tools'][-1]['parameters']['properties'])) == 'reasoning'
            if arm != 'reasoning_only':
                receipt = json.loads(result['records'][0]['function_outputs'][0]['output'])
                assert receipt['status'] == 'ok', receipt
                assert receipt['stdout'].strip() == str(len(packet['records']))
                assert any(a['name'] == 'checked.txt' for a in receipt['artifacts'])
                assert client.requests[1]['input'][0]['type'] == 'function_call_output'
            else:
                assert [t['name'] for t in client.requests[0]['tools']] == ['submit_plan']
            rows.append({'run_id': run_id, 'status': result['status'],
                         'code_calls': result['code_calls'], 'generations': result['generations'],
                         'confirmation_attempts': result['confirmation_attempts'],
                         'initial_and_final_retained': True, 'schema_rationale_first_at_transport': True,
                         'frozen_packet_file_sha256': sha256(Path(packet_path).read_bytes()).hexdigest(),
                         'canonical_worker_packet_sha256': result['packet_sha256'],
                         'live_generation_submissions': provider.accounting()['live_generation_submissions']})
    summary = {'status': 'passed', 'scripted_not_llm_evidence': True, 'paid_calls': 0,
               'worker_preflight': worker, 'cycles': rows,
               'hash_encodings': 'Frozen hash covers exact file bytes; worker/decision hash covers json.dumps(packet, sort_keys=True) bytes. Decoded contents agree; hashes are not interchangeable.'}
    (out / 'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
    return summary
