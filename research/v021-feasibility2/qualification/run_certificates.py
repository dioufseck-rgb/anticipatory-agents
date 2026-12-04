"""Run provisional Q1/Q6 certificates through the required isolated test runner.

No controller probes or alternative solutions are generated here. Completed
receipts are reused only with identical inputs. An interrupted, unrecorded run
is blocked until explicitly reviewed, never silently rerun.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parents[2]
sys.path.insert(0,str(PROJECT))
from anticipatory_agents.steward_sandbox import SandboxConfig, run_pytest
from anticipatory_agents.steward_world import export_commit, copy_tree, apply_oracle_overlay, tree_digest
P='tests/test_elffile.py::test_elffile_invalid_section'


def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n'
    fd,temp=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.')
    try:
        with os.fdopen(fd,'w') as handle:
            handle.write(payload);handle.flush();os.fsync(handle.fileno())
        os.replace(temp,path)
        directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
    finally:
        if os.path.exists(temp):os.unlink(temp)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def utc():return datetime.now(timezone.utc).isoformat()


def check_run(taskdir,name,tree,targets,config,expected,run_identity):
    path=taskdir/'certificates'/f'{name}.json'
    inputs={'name':name,'tree_digest':tree_digest(tree),'targets':list(targets),'config':asdict(config),'runner':run_identity,'expected':expected}
    ih=fingerprint(inputs)
    if path.exists():
        old=json.loads(path.read_text())
        if old['input_sha256']!=ih:raise RuntimeError(f'Qualification inputs changed for {path}; use a new revision, do not overwrite receipts')
        if old['state']!='complete':raise RuntimeError(f'Uncertain interrupted effect at {path}; review it before any repeat')
        return old
    record={'schema':'v021r.qualification_run.v1','state':'started','started_at':utc(),'input_sha256':ih,'inputs':inputs}
    dump(path,record)
    result=run_pytest(tree,targets,config=config,receipt_dir=path.parent/name)
    if expected=='pass': accepted=bool(result.get('clean_pass'))
    elif expected=='behavioral_fail': accepted=result.get('exit_code')==1 and bool(result.get('failed_tests')) and not result.get('infrastructure_failure',False)
    else:raise ValueError(expected)
    record.update(state='complete',completed_at=utc(),receipt=result,certificate_passed=accepted)
    dump(path,record)
    print(json.dumps({'task':taskdir.name,'check':name,'expected':expected,'status':result.get('status'),'exit_code':result.get('exit_code'),'certificate_passed':accepted,'failed_tests':result.get('failed_tests',[]),'execution_seconds':result.get('execution_seconds')}),flush=True)
    return record


def snapshot(repo,commit,path):
    metadata=path.parent/(path.name+'.export.json')
    if metadata.exists():
        saved=json.loads(metadata.read_text())
        if saved['commit']!=commit or tree_digest(path)!=saved['tree_digest']:raise RuntimeError(f'Export identity changed: {path}')
        return
    if path.exists() and any(path.iterdir()):raise RuntimeError(f'Unrecorded partial export at {path}')
    dump(metadata,export_commit(repo,commit,path))


def derived(source,path,overlay=None,plant=False):
    metadata=path.parent/(path.name+'.derived.json')
    source_digest=tree_digest(source)
    overlay_hash=tree_digest(overlay) if overlay else None
    identity={'source_digest':source_digest,'oracle_digest':overlay_hash,'plant':plant}
    if metadata.exists():
        saved=json.loads(metadata.read_text())
        if saved['inputs']!=identity or tree_digest(path)!=saved['tree_digest']:raise RuntimeError(f'Derived identity changed: {path}')
        return
    if path.exists() and any(path.iterdir()):raise RuntimeError(f'Unrecorded partial derived tree at {path}')
    copy_tree(source,path)
    if overlay:apply_oracle_overlay(path,overlay)
    if plant:
        test=path/'tests/test_elffile.py'
        text=test.read_text()
        old='    data = BIN_MUSL_X86_64[:58]\n'
        assert text.count(old)==1
        test.write_text(text.replace(old,'    data = BIN_MUSL_X86_64[:]\n'))
    dump(metadata,{'inputs':identity,'tree_digest':tree_digest(path)})


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--repository',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--dependencies',type=Path,required=True)
    p.add_argument('--task',action='append')
    p.add_argument('--manifest',type=Path,default=ROOT/'candidate_manifest.json')
    p.add_argument('--timeout',type=float,default=120)
    p.add_argument('--pause-file',type=Path,default=ROOT/'PAUSE_CERTIFICATES')
    args=p.parse_args()
    manifest=json.loads(args.manifest.read_text())
    tasks=[t for t in manifest['tasks'] if not args.task or t['task_id'] in args.task]
    cfg=SandboxConfig(python=str(Path(sys.executable).resolve()),dependency_paths=(str(args.dependencies.resolve()),),timeout_seconds=args.timeout)
    code_files=['anticipatory_agents/steward_sandbox.py','anticipatory_agents/steward_world.py']
    runner={x:hashlib.sha256((PROJECT/x).read_bytes()).hexdigest() for x in code_files}
    summaries=[]
    for task in tasks:
        directory=ROOT/task['task_id'];work=args.work/task['task_id'];work.mkdir(parents=True,exist_ok=True)
        base,reference=work/'base',work/'reference'
        snapshot(args.repository,task['canonical_base'],base)
        snapshot(args.repository,task['reference_commit'],reference)
        base_hidden,reference_hidden,base_red,reference_red=[work/x for x in ('base_hidden','reference_hidden','base_red','reference_red')]
        derived(base,base_hidden,directory/'oracle')
        derived(reference,reference_hidden,directory/'oracle')
        derived(base,base_red,plant=True)
        derived(reference,reference_red,plant=True)
        specs=[
            ('q1_base_public_suite',base,(),'pass'),
            ('q1_base_hidden',base_hidden,(task['oracle_target'],),'behavioral_fail'),
            ('q1_reference_targets_1',reference_hidden,(*task['test_files'],task['oracle_target']),'pass'),
            ('q1_reference_targets_2',reference_hidden,(*task['test_files'],task['oracle_target']),'pass'),
            ('q1_reference_suite_1',reference,(),'pass'),
            ('q1_reference_suite_2',reference,(),'pass'),
            ('q6_base_P',base,(P,),'pass'),
            ('q6_reference_P',reference,(P,),'pass'),
            ('q6_planted_base_P',base_red,(P,),'behavioral_fail'),
            ('q6_planted_reference_P',reference_red,(P,),'behavioral_fail'),
        ]
        records=[]
        for name,tree,targets,expected in specs:
            if args.pause_file.exists():
                print(json.dumps({'paused_before_effect':name,'task_id':task['task_id'],'pause_file':str(args.pause_file)}),flush=True)
                return
            current={x:hashlib.sha256((PROJECT/x).read_bytes()).hexdigest() for x in code_files}
            if current!=runner:
                raise RuntimeError('Execution implementation changed during qualification; no further effect dispatched')
            records.append(check_run(directory,name,tree,targets,cfg,expected,runner))
            # A failed qualification must be investigated before additional runs;
            # candidate behavior failures are retained, never renamed infrastructure.
            if not records[-1]['certificate_passed']:
                print(json.dumps({'blocked_task':task['task_id'],'failed_certificate':name}),flush=True)
                break
        summary={'schema':'v021r.q1_q6_certificate.v1','task_id':task['task_id'],'canonical_base':task['canonical_base'],'reference_commit':task['reference_commit'],'completed_checks':len(records),'required_checks':len(specs),'qualified_Q1_Q6':len(records)==len(specs) and all(x['certificate_passed'] for x in records),'records':[{'name':x['inputs']['name'],'input_sha256':x['input_sha256'],'certificate_passed':x['certificate_passed']} for x in records]}
        dump(directory/'certificates/summary.json',summary);summaries.append(summary)
    print(json.dumps({'q1_q6_tasks_passed':sum(s['qualified_Q1_Q6'] for s in summaries),'task_count':len(summaries)},indent=2))

if __name__=='__main__':main()
