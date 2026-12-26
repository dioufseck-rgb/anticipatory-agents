"""Offline reconciliation of completed Depot-1 pricing records. No API calls."""
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from studies.depot1.live import check_approval, evaluate_sealed
from studies.depot1.design import PRICES, score_outcome


def audit():
    directory=Path(__file__).resolve().parent
    summary=json.loads((directory/'summary.json').read_text())
    plan,approval,assignments=check_approval(ROOT/'results/depot1/probe-plan',directory/'approval.json')
    checks={'scope_and_frozen_hashes':True,'completed_three':summary['status']=='completed' and len(summary['rows'])==3,
            'only_original_assignments':[r['run_id'] for r in summary['rows']]==[r['run_id'] for r in assignments],
            'no_other_pilots':not summary['remaining_probe_launched'] and not summary['main_comparison_launched'],
            'usage_pricing':True,'tool_scope':True,'separate_output_items':True,'scores_match':True,
            'reservation_caps':True,'failures_retained':True,'no_credential_in_artifacts':True}
    aggregate={k:0 for k in ['input','cached_input','output']}
    cost=0;calls=0;rows=[]
    for r in summary['rows']:
        location=directory/'runs'/r['run_id']
        packet=json.loads((ROOT/'results/depot1/offline-001/packets'/f"{r['packet_id']}.json").read_text())
        decision=json.loads((location/'decision/decision.json').read_text())
        expected=score_outcome(packet,decision['final'],decision['status'],lambda p:evaluate_sealed(r['packet_id'],p))
        checks['scores_match'] &= expected==r['score']
        checks['failures_retained'] &= (decision['status']=='completed')==r['score']['valid_decision']
        for p in (location/'provider').glob('call-*.json'):
            record=json.loads(p.read_text());calls+=1
            usage=record['usage']
            assert usage is not None,'unresolved usage'
            estimate=((usage['input']-usage['cached_input'])*PRICES['input']+usage['cached_input']*PRICES['cached_input']+usage['output']*PRICES['output'])/1e6
            checks['usage_pricing'] &= math.isclose(estimate,record['estimated_usd'],abs_tol=1e-12)
            cost+=estimate
            for k in aggregate:aggregate[k]+=usage[k]
            request=record['request']
            checks['tool_scope'] &= [t['name'] for t in request['payload']['tools']]==['submit_plan'] and request['reasoning']=='high'
            checks['separate_output_items'] &= isinstance(record.get('output_items'),list)
            checks['reservation_caps'] &= estimate<=record['reservation_usd']+1e-12
        checks['reservation_caps'] &= r['accounting']['estimated_known_usd']<=5 and r['accounting']['unknown_usage_reserved_usd']==0
        rows.append({'run_id':r['run_id'],'packet_id':r['packet_id'],'status':r['status'],
                     'plan':decision['plan'],'api_usd':r['accounting']['estimated_known_usd'],
                     'elapsed_seconds':r['elapsed_seconds'],'schema_retries':r['schema_retries'],
                     'evaluation':r['score']['evaluation']})
    checks['usage_pricing'] &= math.isclose(cost,summary['known_usage_usd'],abs_tol=1e-12)
    checks['reservation_caps'] &= cost<=15 and summary['unknown_usage_reserved_usd']==0
    # Report only a boolean if a key-shaped string is found; never reveal it.
    for p in directory.rglob('*.json'):
        checks['no_credential_in_artifacts'] &= re.search(rb'sk-(?:proj-)?[A-Za-z0-9_-]{20,}',p.read_bytes()) is None
    result={'all_checks_passed':all(checks.values()),'checks':checks,'known_usage_usd':cost,
            'generation_submissions':calls,'tokens':aggregate,'rows':rows,
            'valid_decisions':sum(r['score']['valid_decision'] for r in summary['rows']),
            'schema_retries':sum(r['schema_retries'] for r in summary['rows']),
            'elapsed_seconds':sum(r['elapsed_seconds'] for r in summary['rows']),
            'scope':'Three single-invocation development cases; no main comparison or code-tool qualification.',
            'summary_sha256':sha256((directory/'summary.json').read_bytes()).hexdigest()}
    (directory/'audit.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))
    assert result['all_checks_passed']


if __name__=='__main__':audit()
