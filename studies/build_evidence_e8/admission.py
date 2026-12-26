"""Evidence-only admission. No simulator, oracle, optimizer or true-rate import.

Private detailed diagnostics are retained; a builder receives one pass/fail bit.
Thresholds are fixed before offline qualification, not tuned to a candidate.
"""
from collections import defaultdict
from hashlib import sha256
import json
from math import log
from pathlib import Path
from .runtime import load_candidate,checked_forecast

THRESHOLDS={'max_zero_support_fraction':0.,'max_mean_log_loss':.35,'max_mean_brier':.25,
            'minimum_windows':12,'max_attempts':3}


def event_key(records):
    # Events sharing a timestamp form an observation bag; ordering of independent
    # machine notifications is not a mechanism property.
    def normalized(r):
        r=dict(r);r['at']=float(r['at'])
        if r['kind'] in ('activity_started','activity_finished'):r.setdefault('staff',[])
        return r
    return json.dumps(sorted([normalized(r) for r in records],key=lambda r:json.dumps(r,sort_keys=True)),sort_keys=True)


def windows_from_operations(operations):
    windows=[]
    for op in operations:
        records=op['history'];positions=[i for i,r in enumerate(records) if r['kind']=='command']
        for n,i in enumerate(positions):
            next_index=positions[n+1] if n+1<len(positions) else len(records)
            command={k:records[i][k] for k in ('at','verb','machine','job') if k in records[i]}
            # Both horizons are fixed before collection. Do not send a target's
            # next-event time to the candidate. At the right endpoint physical
            # notifications precede the next operator intervention.
            for duration in (0.,1.):
                until=command['at']+duration
                if duration and next_index<len(records) and records[next_index]['at']<until:continue
                target=[r for r in records[i:next_index] if r['at']<=until]
                windows.append({'request':{'context':op['context'],'history':records[:i],'commands':[command],
                                           'until':until,'seed':0},
                                'target':target,'source':op['operation']})
    return windows


def score_predictions(model,windows):
    rows=[]
    for window in windows:
        response=checked_forecast(model,window['request']);mass=defaultdict(float)
        for scenario in response['scenarios']:mass[event_key(scenario['events'])]+=scenario['probability']
        target=event_key(window['target']);p=mass.get(target,0.)
        brier=sum((value-(key==target))**2 for key,value in mass.items())+(0. if target in mass else 1.)
        rows.append({'source':window['source'],'probability':p,'log_loss':-log(max(p,1e-12)),'brier':brier})
    return {'windows':len(rows),'zero_support_fraction':sum(r['probability']<=1e-12 for r in rows)/len(rows) if rows else 1.,
            'mean_log_loss':sum(r['log_loss'] for r in rows)/len(rows) if rows else float('inf'),
            'mean_brier':sum(r['brier'] for r in rows)/len(rows) if rows else float('inf'),'rows':rows}


class AdmissionGate:
    def __init__(self,private_directory):
        self.directory=Path(private_directory);self.directory.mkdir(parents=True,exist_ok=True)
    def admit(self,build_id,artifact,heldout_operations,*,trusted_fixture=False):
        if not build_id.replace('-','').replace('_','').isalnum():raise ValueError('invalid build identifier')
        receipt_path=self.directory/(build_id+'.json')
        attempts=json.loads(receipt_path.read_text()) if receipt_path.exists() else []
        if len(attempts)>=THRESHOLDS['max_attempts']:return {'admitted':False}
        record={'attempt':len(attempts)+1,'status':'rejected','thresholds':dict(THRESHOLDS)}
        try:
            model,manifest=load_candidate(artifact,trusted_fixture=trusted_fixture)
            record['source_sha256']=manifest['source_sha256']
            metrics=score_predictions(model,windows_from_operations(heldout_operations))
            record['metrics']=metrics
            if (metrics['windows']>=THRESHOLDS['minimum_windows'] and
                metrics['zero_support_fraction']<=THRESHOLDS['max_zero_support_fraction'] and
                metrics['mean_log_loss']<=THRESHOLDS['max_mean_log_loss'] and
                metrics['mean_brier']<=THRESHOLDS['max_mean_brier']):record['status']='admitted'
        except Exception as exc:
            record['error_type_PRIVATE']=type(exc).__name__
        attempts.append(record);receipt_path.write_text(json.dumps(attempts,indent=2)+'\n')
        return {'admitted':record['status']=='admitted'}
