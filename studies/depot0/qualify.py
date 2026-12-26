"""Offline engineering qualification; no live API calls or LLM conclusions."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from studies.experiment_design_ed1.provider import JournaledProvider, Reply, atomic_json
from .controller import run_decision, Config
from .experiment import fingerprint, prepare, assignments
from .packets import generate, verify, load_public, matched_pair_check, PACKET_IDS
from .sandbox import preflight, CodeSession
from .scorer import score_final
from .worlds import reference


# Engineering fixture only, never common prompt/tool documentation. It reads
# the same public file as a live agent's own code and estimates from records.
EVIDENCE_CALCULATION = '''import json, heapq
p = json.load(open('packet.json'))
costs = {}
if 'keep_one' in p['decision_choices']:
    c=p['costs']; t=p['targets']; standard=p['planning_request']['work_standard_hours_per_job']
    for action, n in [('keep_one',1),('add_second',2)]:
        losses=[]
        for shift in p['records']:
            available=[p['resources']['opening_hour']]*n
            loss=0 if n==1 else c['additional_technician']
            for j in sorted(shift['work_orders'],key=lambda j:(j['received_at'],j['job'])):
                begin=max(heapq.heappop(available),j['received_at'])
                end=begin+standard
                if end>p['resources']['closing_hour']:
                    loss+=c['unfinished_job']+max(0,p['resources']['closing_hour']-j['received_at']-t['completion_allowance_hours_from_receipt'])*c['late_job_hour']
                else:
                    loss+=max(0,end-j['received_at']-t['completion_allowance_hours_from_receipt'])*c['late_job_hour']
                heapq.heappush(available,end)
            losses.append(loss)
        costs[action]=sum(losses)/len(losses)
else:
    rows=p['records']; denom=sum(r['opening_work']**2 for r in rows)
    rate=sum(r['opening_work']*r['corrective_work_added'] for r in rows)/denom if denom else 0
    c=p['costs']
    for action in p['decision_choices']:
        b=p['planning_request']['opening_work'];loss=0
        for month,incoming in enumerate(p['planning_request']['scheduled_work_by_month'],1):
            capacity=0 if action=='defer_quarter' and month<=3 else p['resources']['monthly_purchased_capacity']
            corrective=rate*b
            b=max(0,b+incoming+corrective-capacity)
            loss+=capacity*c['purchased_capacity_unit']+b*c['month_end_open_work_unit']+corrective*c['new_corrective_work_unit']
        costs[action]=loss+b*c['year_end_open_work_unit']
result={'estimated_costs':costs,'decision':min(costs,key=costs.get)}
open('calculation_result.json','w').write(json.dumps(result))
print(json.dumps(result))
'''


class EvidenceScriptBackend:
    """A supplied calculation transcript, not a replacement language model."""
    live=False
    name='depot0-evidence-script-qualification-v1'

    def submit(self,call):
        history=call.payload['visible_history']
        if not history:
            result={'type':'python','code':EVIDENCE_CALCULATION}
        else:
            receipt=history[-1]['content']
            if receipt['status']!='ok': raise RuntimeError('qualification worker failed')
            decision=json.loads(receipt['stdout'])['decision']
            result={'type':'final','decision':decision,
                    'basis':'Offline scripted calculation from the public evidence, not an LLM answer.'}
        return Reply('offline-script-'+str(len(history)),'completed',json.dumps(result))


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    frozen=fingerprint()
    atomic_json(out/'pre_run_freeze.json',{'source_sha256':frozen,'api_calls_authorized':0,
        'scope':'Offline engineering, four fixed matched problems',
        'checks':'exact record-only pairing, independent references, leakage boundary, isolated code, final-action scoring; no effect-size gate'})
    packet_meta=generate(out/'packets')
    packets={p:load_public(out/'packets',p) for p in PACKET_IDS}
    matched_pair_check(packets)
    security=preflight();atomic_json(out/'worker-preflight.json',security)
    if not security['passed']: raise RuntimeError('worker unavailable; generated code remains disabled')
    rows=[];references={}
    for packet_id in PACKET_IDS:
        supplied=reference(packet_id);references[packet_id]=supplied
        if supplied['independent_error']>1e-8: raise AssertionError('reference disagreement')
        for arm in ('control','constitution'):
            run_id=f'scripted-{packet_id}-{arm}'
            provider=JournaledProvider(out/'scripted'/run_id/'provider',EvidenceScriptBackend())
            with CodeSession(packets[packet_id]) as worker:
                decision=run_decision(packets[packet_id],arm,provider,worker,
                    out/'scripted'/run_id/'decision',run_id)
            scored=score_final(packet_id,decision['final'],
                failure=None if decision['status']=='completed' else decision['status'])
            rows.append({'packet_id':packet_id,'arm':arm,'status':decision['status'],
                         'score':scored,'code_calls':decision['code_calls'],
                         'api_calls':0,'scope':'supplied evidence calculation, not agent behavior',
                         'tool_statuses':[r['tool_result']['status'] for r in decision['records'] if 'tool_result' in r]})
    failure_checks=[]
    for p in PACKET_IDS:
        for answer,reason in [(None,'provider_failure'),({'decision':'not_authorized'},None)]:
            s=score_final(p,answer,failure=reason)
            if s['valid_decision'] or s['optimal_valid_decision'] or not s['fallback_used']:
                raise AssertionError('failed decision promoted to success')
            failure_checks.append(s)
    archive=out/'Depot0_Evidence_Packets.zip'
    with ZipFile(archive,'x',compression=ZIP_DEFLATED) as z:
        for p in PACKET_IDS:
            z.write(out/'packets'/p/'public'/'packet.json',p+'/packet.json')
    prepare(out/'packets',out/'pricing-plan','pricing_4')
    prepare(out/'packets',out/'pilot-plan','pilot_40')
    result={'status':'offline qualification only','api_calls':0,'live_runs':0,
        'scripted_runs':len(rows),'rows':rows,'failure_checks':failure_checks,
        'references_PRIVATE':{p:{k:v for k,v in r.items() if k in ('action_costs','best_cost','best_actions','independent_error','scope')}
                              for p,r in references.items()},
        'checks':{'matched_pairs':True,'independent_references':True,
                  'isolated_worker':security['passed'],'scripted_pipeline':all(r['status']=='completed' for r in rows),
                  'failure_retention':True,'packet_unchanged':verify(out/'packets'),
                  'source_unchanged':fingerprint()==frozen},
        'packet_freeze_sha256':packet_meta['freeze_sha256'],
        'publication_status':'local research working tree; evaluator publication requires separate approval',
        'live_pricing_pending':'No key configured and no approved price/budget file; no paid calls made'}
    atomic_json(out/'references_PRIVATE.json',references)
    atomic_json(out/'summary.json',result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    result=run(args.out)
    print(json.dumps(result['checks'],sort_keys=True))
