#!/usr/bin/env python3
"""Read assigned session status and record root-managed fresh-context launches.

This utility never chooses or submits a controller action.
"""
import argparse
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def status(launched=(),limit=6):
    path=ROOT/'runs/v018/launch_ledger.json'
    ledger=json.loads(path.read_text())
    timestamp=datetime.now(timezone.utc).isoformat()
    for row in ledger['rows']:
        if row['sequence'] in launched:
            if row['launch_status']!='pending':
                raise ValueError('Assignment already launched: '+str(row['sequence']))
            row.update(actor=f"/root/v018_actor_{row['sequence']:03d}",launch_status='running',
                       launch_recorded_utc=timestamp,fresh_context=True)
        if row['launch_status']=='pending':
            continue
        packet=json.loads((ROOT/row['session']/'public/request.json').read_text())
        row.update(observed_status=packet['status'],observed_tick=packet['tick'],
                   observed_paid_cycles=packet['decision_index'])
        if packet['done'] and row['launch_status']!='completed':
            row.update(launch_status='completed',completion_recorded_utc=timestamp)
    path.write_text(json.dumps(ledger,indent=2)+'\n')
    completed=[row for row in ledger['rows'] if row['launch_status']=='completed']
    running=[row for row in ledger['rows'] if row['launch_status']=='running']
    pending=[row for row in ledger['rows'] if row['launch_status']=='pending']
    return {'assigned':len(ledger['rows']),'completed':len(completed),
            'completed_by_study':dict(Counter(row['study'] for row in completed)),
            'outcomes':dict(Counter(row['observed_status'] for row in completed)),
            'running':running,'next_pending':pending[:limit]}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--launched',type=int,nargs='*',default=[])
    parser.add_argument('--next',type=int,default=6)
    args=parser.parse_args()
    print(json.dumps(status(args.launched,args.next),indent=2))
