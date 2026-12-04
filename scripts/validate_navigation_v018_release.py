"""Validate a relocated v0.18 release using retained decisions only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studies import navigation_v015,navigation_v016,navigation_v016_baselines,navigation_v017,navigation_v018,navigation_v018_variants
from scripts.validate_navigation_v017_release import replay_one,verify_manifest

COUNTS={'ladder':24,'ablation':12,'declarations':3,'cue':30}


def read(name):
    return json.loads((ROOT/name).read_text())


def require_final_inputs():
    required=['FINDINGS-v0.18.md','FINDINGS.md','README-v0.18.md','README.md',
              'results/v018/navigation-v0.18-report.html','docs/V018_POSTRUN_REVIEW.md',
              'validation/v018-inline-presentation.json','validation/v018-disclosure-prefixes.json',
              'results/v018/navigation-v0.18-semantic-coding.json']
    for name in required:
        if not (ROOT/name).is_file() or not (ROOT/name).stat().st_size:
            raise ValueError('Missing final input: '+name)
    for stem in ('README','FINDINGS'):
        if (ROOT/(stem+'.md')).read_bytes()!=(ROOT/(stem+'-v0.18.md')).read_bytes():
            raise ValueError('Versioned/root entrypoint mismatch: '+stem)
    for study,n in COUNTS.items():
        data=read(f'results/v018/navigation-v0.18-{study}.json')
        manifest=read(f'runs/v018/{study}/study.json')
        assigned={r['session'] for r in manifest['sessions']}
        if len(assigned)!=n or {r['session'] for r in data['runs']}!=assigned:
            raise ValueError('Aggregate population mismatch: '+study)
        if (not data['complete_declared_population'] or data['summary']['exact_replays']!=n
                or data['summary']['invariant_audits_passed']!=n):
            raise ValueError('Incomplete live population: '+study)
        if not all(read(session+'/public/request.json')['done'] for session in assigned):
            raise ValueError('Active session remains: '+study)
        if not data['summary']['all_ledgers_reconcile']:
            raise ValueError('Energy ledger does not reconcile: '+study)
    presentation=read('validation/v018-inline-presentation.json')
    if presentation['status']!='passed' or len(presentation['terminals'])!=75:
        raise ValueError('Expected all 75 replay episodes in presentation check')
    from scripts.build_navigation_v018_inline import runs_for_report,fragment
    displayed=runs_for_report();expected_fragment=fragment(displayed)
    if (presentation.get('frame_interactions')!=sum(len(r['frames']) for r in displayed)
            or presentation.get('sha256')!=hashlib.sha256(expected_fragment.encode()).hexdigest()):
        raise ValueError('Presentation check does not cover the current complete fragment')
    if expected_fragment not in (ROOT/'results/v018/navigation-v0.18-report.html').read_text():
        raise ValueError('Standalone report does not contain the validated replay fragment')
    coding=read('results/v018/navigation-v0.18-semantic-coding.json')
    if coding.get('status')!='complete' or len(coding.get('cue',[]))!=30 or len(coding.get('plain',[]))!=6:
        raise ValueError('Post-hoc semantic coding incomplete')
    from scripts.merge_navigation_v018_coding import build as validate_codes
    if validate_codes(write=False)!=coding:
        raise ValueError('Semantic aggregate differs from validated original codes and quotations')
    ledger=read('runs/v018/launch_ledger.json')
    if len(ledger['rows'])!=69 or not all(r.get('fresh_context') and r.get('launch_status')=='completed' for r in ledger['rows']):
        raise ValueError('Fresh-context launch accounting incomplete')
    return {'final_inputs_present':True,'completed_new_runs':69,'presentation_episode_count':75,
            'root_entrypoints_match_versioned_files':True,'all_assigned_contexts_retained':True}


def verify_variants():
    data=read('results/v018/variants/navigation-v0.18-variants.json')
    audit=read('results/v018/variants/navigation-v0.18-variants-audit.json')
    if len(data['rows'])!=768 or not data['zero_switch_reproduction']['matched'] or not audit['all_passed']:
        raise ValueError('Deterministic variant population incomplete')
    for row in data['rows']:
        record=row['raw_record'];raw=(ROOT/record['path']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=record['sha256'] or hashlib.sha256(gzip.decompress(raw)).hexdigest()!=record['uncompressed_sha256']:
            raise ValueError('Variant raw digest mismatch: '+record['path'])
        if row['ledger_residual']!=0:
            raise ValueError('Variant energy ledger mismatch')
    if hashlib.sha256((ROOT/'results/v018/variants/navigation-v0.18-variants.json').read_bytes()).hexdigest()!=audit['summary_sha256']:
        raise ValueError('Variant aggregate changed since native invariant audit')
    return {'raw_records':768,'compressed_and_uncompressed_hashes_verified':True,
            'retained_native_invariants_passed':audit['record_count'],'zero_switch_reproduction':True}


def validate():
    started=datetime.now(timezone.utc).isoformat()
    prerequisites=require_final_inputs();manifest=verify_manifest()
    freezes={'v015':navigation_v015.verify_freeze(),'deterministic':navigation_v016_baselines.verify_freeze(),
        'gap9':navigation_v016.verify('gap9'),'stakes':navigation_v016.verify('stakes'),
        'v017_ablation':navigation_v017.verify('ablation'),'v017_delayed_stakes':navigation_v017.verify('delayed_stakes'),
        'variants':navigation_v018_variants.verify_freeze()}
    freezes.update({'v018_'+s:navigation_v018.verify(s) for s in COUNTS})
    if not all(r['matched'] for r in freezes.values()):
        raise ValueError('A source freeze changed')
    tests=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-p','*navigation*.py','-q'],cwd=ROOT,capture_output=True,text=True)
    count=re.search(r'Ran (\d+) tests',tests.stderr)
    if tests.returncode or not count or int(count.group(1))<361:
        raise ValueError(tests.stdout+tests.stderr)
    populations=[('studies.navigation_v015',read('runs/v015/study.json')['sessions'])]
    populations += [('studies.navigation_v016',read(f'runs/v016/{s}/study.json')['sessions']) for s in ('gap9','stakes')]
    populations += [('studies.navigation_v017',read(f'runs/v017/{s}/study.json')['sessions']) for s in ('ablation','delayed_stakes')]
    populations += [('studies.navigation_v018',read(f'runs/v018/{s}/study.json')['sessions']) for s in COUNTS]
    if [len(rows) for _,rows in populations]!=[4,6,30,6,12,24,12,3,30]:
        raise ValueError('Retained assigned population changed')
    with ThreadPoolExecutor(max_workers=4) as pool:
        replays=list(pool.map(replay_one,[(module,row) for module,rows in populations for row in rows]))
    disclosure=read('validation/v018-disclosure-prefixes.json')
    if disclosure['status']!='passed' or disclosure['episodes']!=54 or disclosure['complete_sessions']!=54 or not all(r['passed'] for r in disclosure['runs']):
        raise ValueError('Actual disclosure/prefix audit incomplete')
    variants=verify_variants()
    for filename,n in [('navigation-v0.16-fee-gap.json',672),('navigation-v0.16-projectors.json',32),('navigation-v0.16-stakes-baselines.json',110)]:
        if len(read('results/v016/'+filename)['rows'])!=n:
            raise ValueError('Preserved deterministic population changed')
    return {'status':'passed','started_utc':started,'completed_utc':datetime.now(timezone.utc).isoformat(),
            'relocated_root':str(ROOT),'manifest':manifest,'source_freezes':freezes,'prerequisites':prerequisites,
            'navigation_tests':{'count':int(count.group(1)),'exit_code':tests.returncode,'stdout':tests.stdout,'stderr':tests.stderr},
            'exact_replays':len(replays),'new_live_exact_replays':69,'preserved_v017_exact_replays':58,'replays':replays,
            'primary_deterministic_rollouts':1582,'new_deterministic_policy_rollouts':768,'variants_integrity':variants,
            'actual_frontier_public_surface_audits':54,
            'study_summaries':{s:read(f'results/v018/navigation-v0.18-{s}.json')['summary'] for s in COUNTS},
            'presentation':read('validation/v018-inline-presentation.json'),'fresh_llm_inference':False,
            'limits':['Replay re-executes retained actions; it is not a new stochastic sample.',
                      'The 127 replay count covers retained v0.15 through v0.18 live studies; the complete preceding archive is additionally preserved byte for byte.',
                      'Interactive presentation checks execute a minimal DOM; no browser screenshot or font-layout verification is claimed.']}


if __name__=='__main__':
    print(json.dumps(validate(),indent=2,allow_nan=False))
