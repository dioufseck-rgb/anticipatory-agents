#!/usr/bin/env python3
"""Archive stable completed sessions while retaining all assigned initial states.

This is an explicitly partial preservation artifact, not a validated release.
An active session is copied only when it has never been launched and has no
transcript attempts; otherwise its directory is omitted. Completed
sessions never receive subsequent controller writes.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse
import hashlib
import json
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studies import navigation_v018


def build(output):
    freezes={study:navigation_v018.require_freeze(study) for study in navigation_v018.STUDIES}
    statuses=[]
    omitted=set()
    ledger=json.loads((ROOT/'runs/v018/launch_ledger.json').read_text())
    rows=ledger['assignments'] if isinstance(ledger,dict) and 'assignments' in ledger else ledger
    if isinstance(rows,dict):
        rows=rows['rows']
    launched={row['session'] for row in rows if row.get('actor') or row.get('launch_status')!='pending'}
    for study in navigation_v018.STUDIES:
        manifest=json.loads((ROOT/'runs/v018'/study/'study.json').read_text())
        for row in manifest['sessions']:
            session=ROOT/row['session']
            state=json.loads((session/'private/state.json').read_text())
            has_attempt=any((session/'transcript').glob('attempt-*'))
            active=state['status']=='active'
            if active and (has_attempt or row['session'] in launched):
                omitted.add(row['session'])
            statuses.append({'study':study,'condition':row['condition'],'replicate':row['replicate'],
                             'session':row['session'],'status':state['status'],
                             'included':row['session'] not in omitted,
                             'accepted_cycles':state['decision_index'],'commands':state['clock']})
    receipt={'created_utc':datetime.now(timezone.utc).isoformat(),'release':'v0.18',
             'artifact':'partial preservation checkpoint','source_freezes':freezes,
             'assigned':len(statuses),'completed':sum(r['status']!='active' for r in statuses),
             'omitted_active_sessions':sorted(omitted),'sessions':statuses,
             'not_a_final_release':True}
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    temporary=output.with_suffix('.building.zip')
    count=0
    with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in sorted(ROOT.rglob('*')):
            if not path.is_file() or '__pycache__' in path.parts or path.suffix=='.pyc':
                continue
            rel=path.relative_to(ROOT).as_posix()
            if any(rel==skip or rel.startswith(skip+'/') for skip in omitted):
                continue
            archive.write(path,ROOT.name+'/'+rel)
            count+=1
        archive.writestr(ROOT.name+'/CHECKPOINT.json',json.dumps(receipt,indent=2)+'\n')
    temporary.replace(output)
    receipt.update(path=str(output.resolve()),files=count+1,bytes=output.stat().st_size,
                   sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(build(args.output),indent=2))
