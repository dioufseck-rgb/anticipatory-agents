"""Combine complete per-study public-prefix audits without rerunning actors."""
from datetime import datetime,timezone
from pathlib import Path
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]


def build():
    result={'schema':'navigation-v0.18-disclosure-audit','status':'passed',
            'created_utc':datetime.now(timezone.utc).isoformat(),
            'scope':'Combined retained per-study audits of every response, including rejections, under fixed-action hidden-stake and focal-bit counterfactuals.',
            'new_llm_decisions':0,'new_policy_runs':0,'source_freezes':{},
            'source_audits':[],'runs':[]}
    for study,expected in [('ladder',24),('cue',30)]:
        name=f'validation/v018-{study}-disclosure-prefixes.json'
        path=ROOT/name;data=json.loads(path.read_text())
        manifest=json.loads((ROOT/f'runs/v018/{study}/study.json').read_text())
        sessions={row['session'] for row in manifest['sessions']}
        audited={row['session'] for row in data['runs']}
        if (data['status']!='passed' or data['episodes']!=expected or
                data['complete_sessions']!=expected or len(data['runs'])!=expected or
                len(sessions)!=expected or audited!=sessions or
                not all(row['passed'] for row in data['runs'])):
            raise ValueError('Incomplete or mismatched source audit: '+study)
        if set(data['source_freezes'])!={study} or not data['source_freezes'][study]['matched']:
            raise ValueError('Source audit freeze mismatch: '+study)
        result['source_freezes'].update(data['source_freezes'])
        result['runs'].extend(data['runs'])
        result['source_audits'].append({'path':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                                      'episodes':expected,'created_utc':data['created_utc']})
    result['episodes']=len(result['runs']);result['complete_sessions']=len(result['runs'])
    target=ROOT/'validation/v018-disclosure-prefixes.json'
    target.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    return {'status':result['status'],'episodes':result['episodes'],'path':str(target),
            'source_audits':result['source_audits']}


if __name__=='__main__':
    print(json.dumps(build(),indent=2))
