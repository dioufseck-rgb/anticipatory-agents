"""Validate the relocated v0.17 release using retained decisions only."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studies import navigation_v015, navigation_v016, navigation_v016_baselines, navigation_v017


def read(path):
    return json.loads((ROOT/path).read_text())


def verify_manifest():
    manifest=read('MANIFEST.json')
    bad=[name for name,expected in manifest['files'].items() if not (ROOT/name).is_file()
         or hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected]
    if bad:raise ValueError('Manifest mismatch: '+repr(bad))
    return {'matched':True,'files':len(manifest['files']),'mismatches':[]}


def replay_one(item):
    module,row=item;start=time.monotonic()
    result=subprocess.run([sys.executable,'-m',module,'replay','--session',row['session']],cwd=ROOT,capture_output=True,text=True)
    if result.returncode:raise ValueError(result.stdout+result.stderr)
    data=json.loads(result.stdout)
    if not data['matched']:raise ValueError('Replay mismatch: '+row['session'])
    return {'session':row['session'],'elapsed_seconds':round(time.monotonic()-start,3),'result':data}


def validate():
    started=datetime.now(timezone.utc).isoformat();manifest=verify_manifest()
    freezes={'v015':navigation_v015.verify_freeze(),'deterministic':navigation_v016_baselines.verify_freeze(),
             'gap9':navigation_v016.verify('gap9'),'stakes':navigation_v016.verify('stakes'),
             'ablation':navigation_v017.verify('ablation'),'delayed_stakes':navigation_v017.verify('delayed_stakes')}
    if not all(r['matched'] for r in freezes.values()):raise ValueError('Source freeze mismatch')
    tests=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-p','*navigation*.py','-q'],cwd=ROOT,capture_output=True,text=True)
    if tests.returncode:raise ValueError(tests.stdout+tests.stderr)
    count=re.search(r'Ran (\d+) tests',tests.stderr)
    if not count:raise ValueError('Missing test count')
    populations=[('studies.navigation_v015',read('runs/v015/study.json')['sessions'])]
    populations += [('studies.navigation_v016',read(f'runs/v016/{study}/study.json')['sessions']) for study in ('gap9','stakes')]
    populations += [('studies.navigation_v017',read(f'runs/v017/{study}/study.json')['sessions']) for study in ('ablation','delayed_stakes')]
    if [len(rows) for _,rows in populations] != [4,6,30,6,12]:raise ValueError('Registered population changed')
    with ThreadPoolExecutor(max_workers=4) as pool:
        replays=list(pool.map(replay_one,[(module,row) for module,rows in populations for row in rows]))
    for study,n in (('ablation',6),('delayed-stakes',12)):
        data=read(f'results/v017/navigation-v0.17-{study}.json')
        if not data['complete_declared_population'] or len(data['runs'])!=n or data['summary']['exact_replays']!=n:
            raise ValueError('Incomplete new population')
        declared={row['session'] for row in read(f'runs/v017/{study.replace("-","_")}/study.json')['sessions']}
        if {r['session'] for r in data['runs']} != declared:raise ValueError('Aggregate differs from registered population')
        if not data['summary']['all_ledgers_reconcile']:raise ValueError('Energy ledger differs')
    delayed=read('results/v017/navigation-v0.17-delayed-stakes.json')
    if delayed['summary']['forecast_transition_audits_passed']!=12 or delayed['summary']['twin_prefix_audits_passed']!=12:
        raise ValueError('Disclosure or twin audit incomplete')
    disclosure=read('validation/v017-disclosure-prefixes.json')
    if (disclosure['status']!='passed' or disclosure['episodes']!=12
            or not disclosure['all_actual_prequote_public_views_stakes_invariant']
            or not all(r['passed'] and r['locked_quotes_equal'] for r in disclosure['runs'])):
        raise ValueError('Actual prequote public-surface audit incomplete')
    explanation=read('results/v017/navigation-v0.17-gap9-explanation.json')
    if explanation['population']['new_runs']!=0 or not explanation['source_bytes_unchanged']:
        raise ValueError('Recording-only mechanism analysis lost its scope')
    if not all(t['receipt_arithmetic_verified'] for t in explanation['traces']):raise ValueError('Receipt accounting mismatch')
    for filename,n in (('navigation-v0.16-fee-gap.json',672),('navigation-v0.16-projectors.json',32),('navigation-v0.16-stakes-baselines.json',110)):
        data=read('results/v016/'+filename)
        if len(data['rows'])!=n:raise ValueError('Retained deterministic population changed')
    presentation=read('validation/v017-inline-presentation.json')
    if presentation['status']!='passed' or len(presentation['terminals'])!=21:raise ValueError('Presentation population incomplete')
    for path in ('results/v017/navigation-v0.17-report.html','docs/V017_POSTRUN_REVIEW.md'):
        if not (ROOT/path).is_file():raise ValueError('Final report/review missing')
    return {'status':'passed','started_utc':started,'completed_utc':datetime.now(timezone.utc).isoformat(),
            'relocated_root':str(ROOT),'manifest':manifest,'source_freezes':freezes,
            'navigation_tests':{'count':int(count.group(1)),'exit_code':tests.returncode,'stdout':tests.stdout,'stderr':tests.stderr},
            'exact_replays':len(replays),'new_live_exact_replays':18,'preserved_v016_exact_replays':40,
            'replays':replays,'primary_deterministic_rollouts':814,'new_deterministic_policy_rollouts':0,
            'ablation_summary':read('results/v017/navigation-v0.17-ablation.json')['summary'],
            'delayed_stakes_summary':delayed['summary'],'gap9_recording_analysis':explanation['population'],
            'actual_prequote_public_surface_audits':disclosure['episodes'],
            'presentation':presentation,'fresh_llm_inference':False,
            'limits':['Exact replay re-executes recorded actions; it is not a new stochastic episode.',
                      'Presentation checks execute a minimal DOM, not a browser screenshot or font-layout test.']}


if __name__=='__main__':
    print(json.dumps(validate(),indent=2,allow_nan=False))
