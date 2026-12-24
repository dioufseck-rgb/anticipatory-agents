"""Isolated qualification of a standalone generated predictor; no host execution."""
from pathlib import Path
import json
from .runtime import resolve
from . import oracle
from .spec import check


def assess_file(source,cases,*,runtime=None):
    requests=[dict(state=s,action=a,until=t,outcomes=o) for _,s,a,t,o,_ in cases]
    runtime=runtime or resolve()
    result=runtime.run(source,requests)
    if result.returncode or len(result.stdout)>8_000_000:return {'pass':False,'error':'worker_failure','checks':[]}
    try:
        records=json.loads(result.stdout);assert len(records)==len(cases)
    except Exception:return {'pass':False,'error':'invalid_worker_output','checks':[]}
    checks=[]
    for row,(name,s,a,t,o,reject) in zip(records,cases):
        ok=row['input_unchanged']
        if reject:ok=ok and row['error']=='ValueError'
        else:
            try:
                check(row['value'])
                ok=ok and row['error'] is None and row['native_calls']>0 and row['value']==oracle.advance(s,a,t,o)
            except Exception:ok=False
        checks.append({'name':name,'pass':bool(ok),'error':row['error'],'native_calls':row['native_calls']})
    return {'pass':all(x['pass'] for x in checks),'checks':checks,
            'scope':'behavioral and native-call checks only; mechanistic source admission remains required'}
