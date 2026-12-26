"""Exercise actual public packets, native calls and isolated worker offline.

Scripted responses are plumbing checks, never observations of LLM behavior.
This module does not import an API SDK or read a credential.
"""
from pathlib import Path
from hashlib import sha256
import json

from studies.depot0.sandbox import CodeSession, preflight
from .interface import run_decision, ARMS
from .provider import OpenAIBackend, JournaledProvider


class RecordingClient:
    def __init__(self, packet, arm):
        self.responses = self
        self.packet, self.arm = packet, arm
        self.requests = []

    def create(self, **request):
        self.requests.append(request)
        n = len(self.requests)
        if n == 1 and self.arm != 'reasoning_only':
            arguments = {'code': "import json\np=json.load(open('/work/packet.json'))\nprint(len(p['records']))\nopen('/work/checked.txt','w').write('packet read')\n"}
            name = 'execute_python'
        else:
            arguments = {'plan': self.packet['current_plan'], 'basis': 'Scripted plumbing check only.',
                         'foreseen_consequences': 'Unknown; no business model was fitted in this test.'}
            name = 'submit_plan'
        return {'id': f'offline-{n}', 'status': 'completed',
                'output': [{'type':'message','id':f'm-{n}','content':[
                    {'type':'output_text','text':'Scripted interface check.'}]},
                    {'type':'function_call','id':f'f-{n}','call_id':f'call-{n}',
                     'name':name,'arguments':json.dumps(arguments)}],
                'usage': {'input_tokens': 0, 'output_tokens': 0, 'input_tokens_details': {'cached_tokens':0}}}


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
                OpenAIBackend(client=client, offline_client=True))
            with CodeSession(packet) as code_worker:
                result = run_decision(packet, arm, provider, code_worker,
                                      out / run_id / 'decision', run_id)
            assert result['status'] == 'completed', (run_id, result['status'])
            assert len(result['records'][0]['output_items']) == 2
            if arm != 'reasoning_only':
                receipt = json.loads(result['records'][0]['function_outputs'][0]['output'])
                assert receipt['status'] == 'ok', receipt
                assert receipt['stdout'].strip() == str(len(packet['records']))
                assert any(a['name'] == 'checked.txt' for a in receipt['artifacts'])
                assert client.requests[1]['input'][0]['type'] == 'function_call_output'
            else:
                assert [t['name'] for t in client.requests[0]['tools']] == ['submit_plan']
            rows.append({'run_id':run_id,'status':result['status'],
                         'code_calls':result['code_calls'],'generations':result['generations'],
                         'frozen_packet_file_sha256':sha256(Path(packet_path).read_bytes()).hexdigest(),
                         'canonical_worker_packet_sha256':result['packet_sha256'],
                         'live_generation_submissions':provider.accounting()['live_generation_submissions']})
    summary = {'status':'passed','scripted_not_llm_evidence':True,'paid_calls':0,
               'worker_preflight':worker,'cycles':rows,
               'hash_encodings':'Frozen file hash covers exact pretty JSON bytes; worker/decision hash covers json.dumps(packet, sort_keys=True) bytes. Contents are identical after JSON decoding; hashes are not interchangeable.'}
    (out / 'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    return summary
