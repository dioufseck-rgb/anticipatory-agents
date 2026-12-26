"""Depot-0 assignment, freeze and offline/live runner.

Live execution requires an explicit approval file, exact packet/source hashes,
verified prices, an available API key and a passing isolated-worker preflight.
There is no automatic transition from four pricing runs to the forty-run pilot.
"""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import time

from studies.experiment_design_ed1.provider import (
    JournaledProvider, OpenAIBackend, HaltRun, Reply, atomic_json,
)
from .controller import Config, constitution_text, run_decision


def fingerprint():
    root=Path(__file__).resolve().parents[2]
    paths=list(Path(__file__).parent.glob('*.py'))
    paths += [root/'studies/experiment_design_ed1/provider.py',
              root/'studies/depot_entry_d1/worlds.py',
              root/'docs/MODELING_CONSTITUTION_V1.md',root/'docs/DEPOT0_PROTOCOL.md',
              root/'docs/DEPOT0_BEHAVIOR_CODING.md',root/'docs/DEPOT0_CODE_WORKER.md']
    return {str(p.relative_to(root)):sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def assignments(scope, *, seed=401):
    from .packets import PACKET_IDS
    if scope=='pricing_4':
        # Balanced 2+2 across arms/families; not a treatment-effect comparison.
        arms=('constitution','constitution','control','control')
        rows=[{'packet_id':p,'arm':a,'repeat':0} for p,a in zip(PACKET_IDS,arms)]
    elif scope=='pilot_40':
        rows=[{'packet_id':p,'arm':a,'repeat':r} for p in PACKET_IDS
              for a in ('control','constitution') for r in range(5)]
    else:
        raise ValueError('unknown execution scope')
    random.Random(seed).shuffle(rows)
    for i,row in enumerate(rows): row['run_id']=f'{scope}-{i:03}'
    return rows


def prepare(packet_root, out, scope='pricing_4', config=None):
    from .packets import verify
    verify(packet_root)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    config=config or Config()
    freeze={'schema':'depot0-plan-v1','scope':scope,'config':asdict(config),
            'assignments':assignments(scope),'source_sha256':fingerprint(),
            'packet_freeze_sha256':sha256((Path(packet_root)/'freeze.json').read_bytes()).hexdigest(),
            'constitution_sha256':sha256(constitution_text().encode()).hexdigest(),
            'paid_calls_authorized':False}
    atomic_json(out/'plan.json',freeze)
    template={'approved':False,'scope':scope,'plan_sha256':sha256((out/'plan.json').read_bytes()).hexdigest(),
              'max_usd':20 if scope=='pricing_4' else None,
              'prices_per_million':{'input':None,'cached_input':None,'output':None},
              'pricing_source':None,'approved_by':None}
    atomic_json(out/'approval-template.json',template)
    return freeze


def check_plan(packet_root, plan):
    from .packets import verify
    verify(packet_root)
    if plan['source_sha256']!=fingerprint(): raise ValueError('source changed since plan freeze')
    if plan['packet_freeze_sha256']!=sha256((Path(packet_root)/'freeze.json').read_bytes()).hexdigest():
        raise ValueError('packet changed since plan freeze')
    if plan['assignments']!=assignments(plan['scope']): raise ValueError('assignments changed')
    return True


class ScriptedBackend:
    """Offline plumbing only: known transcripts, not simulated LLM performance."""
    live=False
    name='depot0-scripted-pipeline-control-v1'

    def __init__(self,responses):
        self.responses=list(responses);self.count=0

    def submit(self,call):
        if not self.responses: raise RuntimeError('scripted response exhausted')
        self.count+=1
        return Reply(f'offline_{self.count}','completed',json.dumps(self.responses.pop(0)))


def run_live(packet_root, plan_dir, out, approval_path):
    from .packets import load_public
    from .sandbox import CodeSession, preflight
    from .scorer import score_final
    plan_dir=Path(plan_dir)
    plan=json.loads((plan_dir/'plan.json').read_text())
    check_plan(packet_root,plan)
    approval=json.loads(Path(approval_path).read_text())
    expected=sha256((plan_dir/'plan.json').read_bytes()).hexdigest()
    if (approval.get('approved') is not True or approval.get('scope')!=plan['scope'] or
        approval.get('plan_sha256')!=expected or not approval.get('approved_by')):
        raise ValueError('explicit approval for this exact plan is required')
    if not approval.get('pricing_source') or not approval.get('prices_per_million'):
        raise ValueError('verified price configuration required')
    if not os.environ.get('OPENAI_API_KEY'):
        raise ValueError('OPENAI_API_KEY is not configured')
    qualification=preflight()
    if not qualification.get('passed'): raise RuntimeError('isolated worker preflight failed')
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    atomic_json(out/'plan.json',plan);atomic_json(out/'approval.json',approval)
    atomic_json(out/'worker-preflight.json',qualification)
    config=Config(**plan['config'])
    provider=JournaledProvider(out/'provider',OpenAIBackend(allow_live=True),
        max_usd=approval['max_usd'],prices=approval['prices_per_million'],
        max_calls=len(plan['assignments'])*config.max_turns)
    rows=[]
    for assignment_index,assignment in enumerate(plan['assignments']):
        # Credentials stay only in the API process, never in the code worker.
        public=load_public(packet_root,assignment['packet_id'])
        before=provider.accounting()
        run_started_at=time.monotonic()
        try:
            with CodeSession(public) as worker:
                decision=run_decision(public,assignment['arm'],provider,worker,
                    out/'runs'/assignment['run_id'],assignment['run_id'],config)
        except HaltRun as exc:
            after=provider.accounting()
            attempted=after['generation_submissions']>before['generation_submissions']
            # A rejected initial reservation is unstarted. A billed/pending or
            # partly completed invocation stays in the outcome denominator.
            if attempted:
                scored=score_final(assignment['packet_id'],None,failure=type(exc).__name__)
                row={**assignment,'decision_status':'started_incomplete','score':scored,
                     'elapsed_seconds':time.monotonic()-run_started_at,
                     'api_usd':after['estimated_known_usd']-before['estimated_known_usd'],
                     'unknown_usage_reserved_usd':after['unknown_usage_reserved_usd']-before['unknown_usage_reserved_usd'],
                     'api_calls':after['generation_submissions']-before['generation_submissions'],
                     'accounting_cumulative':after}
                rows.append(row)
                atomic_json(out/'runs'/assignment['run_id']/'incomplete.json',row)
            unstarted=plan['assignments'][assignment_index+(1 if attempted else 0):]
            atomic_json(out/'scored_runs_PRIVATE.json',rows)
            halt={'run_id':assignment['run_id'],'reason':type(exc).__name__,
                  'accounting':after,'started_runs':len(rows),'unstarted_assignments':unstarted}
            atomic_json(out/'halt.json',halt)
            atomic_json(out/'summary.json',{'status':'halted','scope':plan['scope'],
                'completed_assignments':assignment_index,'started_assignments':len(rows),
                'planned_assignments':len(plan['assignments']),'rows':rows,
                'halt':halt,'not_confirmatory':True})
            raise
        # Private scoring is after the answer is sealed; no receipt goes back.
        scored=score_final(assignment['packet_id'],decision.get('final'),
                           failure=None if decision['status']=='completed' else decision['status'])
        after=provider.accounting()
        row={**assignment,'decision_status':decision['status'],'score':scored,
             'elapsed_seconds':decision['elapsed_seconds'],'code_calls':decision['code_calls'],
             'api_usd':after['estimated_known_usd']-before['estimated_known_usd'],
             'api_calls':after['generation_submissions']-before['generation_submissions'],
             'tokens':{k:after['tokens_with_reported_usage'][k]-before['tokens_with_reported_usage'][k]
                       for k in ('input','cached_input','output')},
             'accounting_cumulative':after}
        rows.append(row);atomic_json(out/'scored_runs_PRIVATE.json',rows)
    result={'scope':plan['scope'],'completed_assignments':len(rows),'planned_assignments':len(plan['assignments']),
            'accounting':provider.accounting(),'rows':rows,
            'sources_unchanged':fingerprint()==plan['source_sha256'],
            'behavior_coding':'pending review of visible artifacts, blind to arm',
            'not_confirmatory':True}
    atomic_json(out/'summary.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    freeze=sub.add_parser('prepare')
    freeze.add_argument('--packet-root',required=True,type=Path)
    freeze.add_argument('--out',required=True,type=Path)
    freeze.add_argument('--scope',choices=['pricing_4','pilot_40'],default='pricing_4')
    run=sub.add_parser('run')
    run.add_argument('--packet-root',required=True,type=Path)
    run.add_argument('--plan-dir',required=True,type=Path)
    run.add_argument('--out',required=True,type=Path)
    run.add_argument('--approval',required=True,type=Path)
    run.add_argument('--live',required=True,action='store_true')
    args=p.parse_args()
    if args.command=='prepare': prepare(args.packet_root,args.out,args.scope)
    else: run_live(args.packet_root,args.plan_dir,args.out,args.approval)
