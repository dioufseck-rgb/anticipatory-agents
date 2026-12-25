"""Execution-only amendment for L1: independent arms, capped provider journals.

The paused serial journal remains immutable evidence. Existing operation call
records are copied once into their owning arm journal and replayed by request
hash; known pending responses are retrieved. They are never regenerated.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import getpass
from hashlib import sha256
import json
import os
from pathlib import Path

from studies.experiment_design_ed1.controller import Controller,ControllerConfig
from studies.experiment_design_ed1.provider import JournaledProvider,OpenAIBackend,atomic_json
from studies.experiment_design_ed1.run import cases,run_episode
from studies.model_lifetime_l1.lifecycle import ReusableModel


def prepare(out):
    manifest=json.loads((out/'manifest.json').read_text())
    records=[json.loads(p.read_text()) for p in (out/'provider').glob('call-*.json')]
    if any(r['status'] in ('submitting','uncertain_submission') for r in records):
        raise RuntimeError('Resolve uncertain submission before changing scheduling')
    builds=[r for r in records if r['call_id'].startswith('build/')]
    if not builds or any(r['status']!='completed' or r['estimated_usd'] is None for r in builds):
        raise RuntimeError('Construction must be complete with known usage')
    build_usd=sum(r['estimated_usd'] for r in builds)
    cap=3.0
    if build_usd+3*cap > manifest['max_usd']:
        raise RuntimeError('Parallel caps exceed approved aggregate cap')
    plan={'kind':'execution_only_amendment','arms':['D','S','B'],'arm_caps_usd':cap,
          'construction_known_usd':build_usd,'aggregate_maximum_usd':build_usd+3*cap,
          'serial_source':'provider','operation_sources':{a:f'parallel/{a}/provider' for a in ['D','S','B']},
          'note':'Same assignments, prompts, memory, seeds and model. Arm order becomes parallel. Original serial records preserved; copied operation records count only at their new destination.',
          'runner_sha256':sha256(Path(__file__).read_bytes()).hexdigest()}
    plan_path=out/'parallel_execution.json'
    if plan_path.exists():
        if json.loads(plan_path.read_text())!=plan:raise RuntimeError('parallel amendment changed')
        return manifest,plan
    for arm in plan['arms']:
        dest=out/plan['operation_sources'][arm];dest.mkdir(parents=True,exist_ok=False)
        for p in (out/'provider').glob('call-*.json'):
            r=json.loads(p.read_text())
            if r['call_id'].startswith('operation-') and r['call_id'].split('/')[1]==arm:
                (dest/p.name).write_bytes(p.read_bytes())
    atomic_json(plan_path,plan)
    return manifest,plan


def execute_arm(out,manifest,plan,arm):
    quote=json.loads((out/'price_quote.json').read_text())
    provider=JournaledProvider(out/plan['operation_sources'][arm],OpenAIBackend(allow_live=True),
                               max_usd=plan['arm_caps_usd'],prices=quote['per_million'],max_calls=60)
    artifacts=[p for p in out.glob('build-*/artifact/admission.json') if json.loads(p.read_text())['status']=='admitted']
    if len(artifacts)!=1:raise RuntimeError('exactly one admitted model required')
    model=ReusableModel(artifacts[0].parent,trusted_code=True) if arm=='B' else None
    snapshots=cases(manifest['case_seed'],manifest['operations'])
    memory=''; results=[]
    for i,state in enumerate(snapshots):
        path=out/f'operation-{i+1}-{arm}.json'
        previous=json.loads(path.read_text()) if path.exists() else None
        if previous and previous['status'] in ('completed','failed'):
            result=previous
        else:
            kwargs={'service_factory':model.service} if model else {}
            c=Controller(provider,'D' if arm=='D' else 'F',ControllerConfig(**manifest['controller_config']),**kwargs)
            result=run_episode(c,state,assignment_id=f'operation-{i+1}/{arm}',
                               world_seed=manifest['world_seed']+i,planning_seed=manifest['planning_seed']+i,
                               case_index=i,initial_worksheet=memory,checkpoint=path)
        memory=result['final_worksheet']
        results.append({'operation':i+1,'arm':arm,'status':result['status'],'task_cost':result['terminal_cost']})
        print(json.dumps({'progress':results[-1],'provider':provider.accounting()}),flush=True)
        atomic_json(out/f'progress-{arm}.json',{'episodes':results,'provider':provider.accounting()})
    return {'arm':arm,'episodes':results,'provider':provider.accounting()}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True)
    args=p.parse_args();manifest,plan=prepare(args.run)
    if not os.environ.get('OPENAI_API_KEY'):
        os.environ['OPENAI_API_KEY']=getpass.getpass('API credential (hidden): ')
    results=[]
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures={executor.submit(execute_arm,args.run,manifest,plan,arm):arm for arm in plan['arms']}
        for f in as_completed(futures):
            arm=futures[f]
            try:result=f.result()
            except Exception as e:
                result={'arm':arm,'status':'stopped','error_type':type(e).__name__}
            results.append(result)
            atomic_json(args.run/'parallel_summary.json',{'kind':manifest['kind'],'arms':results,'execution':plan})
    os.environ.pop('OPENAI_API_KEY',None)
    print('PARALLEL COLLECTION FINISHED',flush=True)


if __name__=='__main__':main()
