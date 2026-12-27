"""Prospectively frozen, offline matched-safeguard study."""
from __future__ import annotations
from copy import deepcopy
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse,gzip,hashlib,json,time
from datetime import datetime,timezone
from importlib.metadata import version,PackageNotFoundError
import platform
from pathlib import Path
import numpy as np
from studies.depot2_rebuild.baselines import FIXED_GRID,RULE_GRID,fit_law
from studies.depot2_rebuild.experiment import dump,load
from .design import *
from .policies import FixedPolicy,RulePolicy,make_policy,tune_model


def file_hash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def provenance():
    packages={}
    for name in ('numpy','numba','PythonPDEVS'):
        try:packages[name]=version(name)
        except PackageNotFoundError:packages[name]='not_available'
    return {'created_at_utc':datetime.now(timezone.utc).isoformat(),
            'runtime':{'python':platform.python_version(),'packages':packages}}

def check_sources(expected):
    current=source_hashes()
    if current!=expected:raise RuntimeError('Scientific source freeze mismatch')
    return current

def copy_sources(out,source):
    for name in source:
        target=Path(out)/'source_snapshot'/name;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes())


def run_episode(seed,condition,policy,*,weeks=WEEKS,path=None):
    """Evaluator owns law and seed; policy receives only the public snapshot."""
    from studies.depot2_rebuild.world import initial_state,current_law,step,public_state
    state=initial_state();start=time.perf_counter();cpu=time.process_time();n=0;failure=None
    components={'labor':0.,'delay':0.,'incident':0.};stream=gzip.open(path,'wt') if path else None
    try:
        for _ in range(weeks):
            if time.perf_counter()-start>MAX_EPISODE_SECONDS:failure='episode_time_cap';break
            before=deepcopy(state);action,decision=policy(public_state(state))
            # No condition, true law, onset, seed or future record is an agent input.
            state,record=step(state,action,current_law(condition,state['week']),seed)
            n+=1
            for k in components:components[k]+=record['cost_components'][k]
            # A completed native transition remains evidence if its update fails.
            try:
                if hasattr(policy,'observe'):decision['observation_update']=policy.observe(record)
            except Exception as error:
                failure='observation_failure: '+type(error).__name__+': '+str(error)
                decision['observation_failure']=failure
            if stream:stream.write(json.dumps({'before':before,'action':list(action),'decision':decision,
                                               'record':record,'after':state},allow_nan=False)+'\n')
            if failure:break
            if len(state['jobs'])>MAX_OPEN_JOBS:failure='job_count_cap';break
    except Exception as error:failure=type(error).__name__+': '+str(error)
    finally:
        if stream:stream.close()
    result={'seed':seed,'condition':condition,'cost':state['cost'],'cost_components':components,
            'completed_weeks':n,'horizon_complete':n==weeks,'failure':failure,
            'cost_is_lower_bound':n<weeks,'end_jobs':len(state['jobs']),
            'end_work':sum(j['remaining'] for j in state['jobs']),'final_state':state,
            'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu}
    if hasattr(policy,'planner'):result['planner_compute']=deepcopy(policy.planner.stats)
    if hasattr(policy,'model_updates'):result['model_updates']=deepcopy(policy.model_updates)
    if hasattr(policy,'novelty'):result['novelty']=deepcopy(policy.novelty)
    if hasattr(policy,'tuning'):result['model_tuning']=deepcopy(policy.tuning)
    return result


def prepare(out,history_path,reference_freeze):
    out=Path(out);source=source_hashes();old=load(reference_freeze)
    for name,digest in old['source_hashes'].items():
        if source['studies/depot2_rebuild/'+name]!=digest:raise RuntimeError('Reconstructed source changed: '+name)
    history_path=Path(history_path);history=load(history_path)
    if len(history)!=208:raise ValueError('The declared common history has 208 weekly records')
    initial=fit_law(history);out.mkdir(parents=True,exist_ok=False)
    plan={**provenance(),'design':design_dict(),'source_hashes':source,'history_sha256':file_hash(history_path),
          'history_native_weeks_reused':len(history),'new_history_native_weeks':0,
          'grid_order':'Original 9-action and 18-coefficient listed grids; ties keep earliest listed candidate',
          'selection':'Lowest complete four-seed mean; candidate with failed training path is ineligible',
          'paid_calls':0,'llm_calls':0}
    dump(out/'PREPARATION_PLAN.json',plan);copy_sources(out,source);dump(out/'history_records.json',history)
    started=time.perf_counter();native_counts={};families={}
    for family,grid in [('fixed',FIXED_GRID),('rule',RULE_GRID)]:
        candidates=[]
        for index,params in enumerate(grid):
            cases=[]
            for seed in TRIAL_SEEDS:
                policy=FixedPolicy(params) if family=='fixed' else RulePolicy(initial,history,params)
                row=run_episode(seed,'no_change',policy,path=out/f'train-{family}-{index}-{seed}.jsonl.gz')
                cases.append(row)
            complete=all(r['failure'] is None and r['horizon_complete'] for r in cases)
            candidate={'params':list(params),'complete':complete,'cases':cases,
                       'mean_cost_or_bound':float(np.mean([r['cost'] for r in cases]))}
            candidates.append(candidate);dump(out/f'train-{family}-{index}.json',candidate)
        eligible=[(i,r) for i,r in enumerate(candidates) if r['complete']]
        if not eligible:
            dump(out/'PREPARATION_FAILURE.json',{'family':family,'candidates':candidates,'reason':'No complete candidate'})
            raise RuntimeError('No complete guarded native candidate: '+family)
        winner=min(eligible,key=lambda z:(z[1]['mean_cost_or_bound'],z[0]))
        families[family]={'candidates':candidates,'selected_index':winner[0],'params':winner[1]['params']}
        native_counts[family]=sum(r['completed_weeks'] for c in candidates for r in c['cases'])
    model_tuning=tune_model(initial,seeds=SYNTHETIC_SEEDS,weeks=WEEKS)
    dump(out/'model_tuning.json',model_tuning)
    if model_tuning['status']!='completed':
        dump(out/'PREPARATION_FAILURE.json',{'reason':'No complete synthetic candidate','model_tuning':model_tuning})
        raise RuntimeError('No complete guarded synthetic candidate')
    check_sources(source)
    if file_hash(history_path)!=plan['history_sha256']:raise RuntimeError('History changed during preparation')
    result={'source_hashes':source,'design':design_dict(),'initial_model':initial,
            'fixed_action':families['fixed']['params'],'real_rule_params':families['rule']['params'],
            'fixed_grid':families['fixed'],'rule_grid':families['rule'],'model_tuning':model_tuning,
            'history_native_weeks_reused':len(history),'new_history_native_weeks':0,
            'fixed_tuning_native_weeks':native_counts['fixed'],'rule_tuning_native_weeks':native_counts['rule'],
            'native_tuning_episodes':len(TRIAL_SEEDS)*(len(FIXED_GRID)+len(RULE_GRID)),
            'minimum_required_experience':{'fixed':native_counts['fixed'],
                'rule_real':len(history)+native_counts['rule'],
                'planner':len(history)+native_counts['rule'],'rule_model':len(history)},
            'inherited_research_selection':{'native_weeks':49920,'forecast_weeks':88940424,
                 'label':'Prior research choice of128futures/H8; not rerun or free deployment experience'},
            'wall_seconds':time.perf_counter()-started,'paid_calls':0,'llm_calls':0}
    dump(out/'preparation.json',result);return result


def freeze(out,prepared):
    prepared=Path(prepared);prep=load(prepared/'preparation.json');check_sources(prep['source_hashes'])
    out=Path(out);out.mkdir(parents=True,exist_ok=False);protocol=ROOT/'docs/DEPOT2_CONFIRMATORY_PROTOCOL.md'
    result={**provenance(),'status':'frozen_before_evaluation','source_hashes':prep['source_hashes'],'design':design_dict(),
            'input_hashes':{name:file_hash(prepared/name) for name in ('preparation.json','history_records.json')},
            'selected_fixed':prep['fixed_action'],'selected_real_rule':prep['real_rule_params'],
            'selected_model_rule':prep['model_tuning']['params'],'protocol_sha256':file_hash(protocol),
            'paid_calls':0,'llm_calls':0}
    copy_sources(out,result['source_hashes']);(out/'PROTOCOL.md').write_bytes(protocol.read_bytes())
    dump(out/'FROZEN_PROTOCOL.json',result);return result


def verify_inputs(prepared,frozen):
    prepared,frozen=Path(prepared),Path(frozen);f=load(frozen/'FROZEN_PROTOCOL.json');check_sources(f['source_hashes'])
    if f['design']!=design_dict():raise RuntimeError('Changed evaluation design')
    for name,digest in f['input_hashes'].items():
        if file_hash(prepared/name)!=digest:raise RuntimeError('Preparation input changed: '+name)
    if file_hash(frozen/'PROTOCOL.md')!=f['protocol_sha256']:raise RuntimeError('Frozen protocol changed')
    return f


def bootstrap(values,level=.95):
    a=np.array(values,dtype=float)
    if not len(a):return {'n':0,'level':level,'mean':None,'low':None,'high':None}
    rng=np.random.default_rng(BOOTSTRAP_SEED)
    means=a[rng.integers(0,len(a),size=(BOOTSTRAP_DRAWS,len(a)))].mean(axis=1);tail=(1-level)/2
    return {'n':len(a),'level':level,'mean':float(a.mean()),'low':float(np.quantile(means,tail)),
            'high':float(np.quantile(means,1-tail)),'draws':BOOTSTRAP_DRAWS}


def compact(row):
    result={k:v for k,v in row.items() if k not in ('final_state','model_tuning','model_updates','novelty')}
    result['model_update_count']=len(row.get('model_updates',[]));result['novelty_count']=len(row.get('novelty',[]))
    result['model_tuning_calls']=len(row.get('model_tuning',[]))
    result['model_tuning_weeks']=sum(r['simulated_weeks'] for r in row.get('model_tuning',[]))
    result['model_tuning_wall_seconds']=sum(r['wall_seconds'] for r in row.get('model_tuning',[]))
    result['model_tuning_cpu_seconds']=sum(r['cpu_seconds'] for r in row.get('model_tuning',[]))
    return result


def worker(job):
    prepared,output,condition,seed,arm,expected=job;check_sources(expected)
    prep=load(Path(prepared)/'preparation.json');history=load(Path(prepared)/'history_records.json')
    policy=make_policy(arm,prep,history);path=Path(output)/f'{condition}-{seed}-{arm}.jsonl.gz'
    row=run_episode(seed,condition,policy,path=path);row['arm']=arm;check_sources(expected)
    dump(Path(output)/f'{condition}-{seed}-{arm}.json',row);return compact(row)


def recover_worker_failure(job,error):
    """Retain archived evidence and block inference if any work remains unknown."""
    from studies.depot2_rebuild.world import initial_state
    _,output,condition,seed,arm,_=job
    base=Path(output)/f'{condition}-{seed}-{arm}'
    fault='worker_failure: '+type(error).__name__+': '+str(error)
    result_path=Path(str(base)+'.json');trace_path=Path(str(base)+'.jsonl.gz')
    if result_path.exists():
        row=load(result_path);row['worker_failure']=fault
        row['failure']=row['failure'] or fault;row['recovery']='complete_episode_result'
        dump(Path(str(base)+'-worker_failure.json'),row)
        return compact(row)
    frames=[];read_error=None
    if trace_path.exists():
        try:
            with gzip.open(trace_path,'rt') as stream:
                for line in stream:
                    frame=json.loads(line);expected_week=len(frames)
                    if frame['before']['week']!=expected_week or frame['after']['week']!=expected_week+1:
                        raise ValueError('Nonconsecutive native trace prefix')
                    if frames and frame['before']!=frames[-1]['after']:
                        raise ValueError('Discontinuous native trace prefix')
                    frames.append(frame)
        except Exception as problem:read_error=type(problem).__name__+': '+str(problem)
        trace_path.rename(Path(str(base)+'.interrupted.jsonl.gz'))
        with gzip.open(trace_path,'wt') as stream:
            for frame in frames:stream.write(json.dumps(frame,allow_nan=False)+'\n')
    state=frames[-1]['after'] if frames else initial_state();n=len(frames)
    row={'condition':condition,'seed':seed,'arm':arm,'cost':state['cost'],
         'cost_components':{k:sum(f['record']['cost_components'][k] for f in frames)
                            for k in ('labor','delay','incident')},
         'completed_weeks':n,'horizon_complete':n==WEEKS,'failure':fault,
         'cost_is_lower_bound':n<WEEKS,'end_jobs':len(state['jobs']),
         'end_work':sum(j['remaining'] for j in state['jobs']),'final_state':state,
         'wall_seconds':None,'cpu_seconds':None,'compute_accounting_complete':False,
         'native_weeks_is_lower_bound':True,'recovery':'verified_trace_prefix',
         'recovery_read_error':read_error,
         'accounting_limit':'Unarchived native transitions, model tuning, planner compute and elapsed time are unknown. Recovered evidence is a lower bound; final inference is blocked.'}
    dump(result_path,row);dump(Path(str(base)+'-worker_failure.json'),row)
    return compact(row)


def summarize(rows):
    if any(r.get('compute_accounting_complete') is False for r in rows):
        raise RuntimeError('Infrastructure failure left unknown work: retain attempts and block final inference')
    index={(r['condition'],r['seed'],r['arm']):r for r in rows}
    expected={(c,s,a) for c in CONDITIONS for s in EVALUATION_SEEDS for a in ARMS}
    if set(index)!=expected or len(index)!=len(rows):raise RuntimeError('Missing or duplicated attempts')
    tables={};secondary={}
    comparisons=[('planner_frozen','rule_real_frozen'),('planner_refit','rule_real_refit'),
                 ('rule_model_frozen','rule_real_frozen'),('rule_model_refit','rule_real_refit')]
    comparisons += [(a,'fixed') for a in ARMS if a!='fixed']
    for condition in CONDITIONS:
        tables[condition]={};secondary[condition]={}
        for arm in ARMS:
            group=[index[(condition,s,arm)] for s in EVALUATION_SEEDS]
            tables[condition][arm]={'n':len(group),'mean_accrued_cost_or_bound':float(np.mean([r['cost'] for r in group])),
              'includes_lower_bounds':any(r['cost_is_lower_bound'] for r in group),
              'failure_count':sum(r['failure'] is not None for r in group),
              'truncated_count':sum(not r['horizon_complete'] for r in group),
              'mean_end_work':float(np.mean([r['end_work'] for r in group])),
              'mean_wall_seconds':float(np.mean([r['wall_seconds'] for r in group])),
              'mean_cpu_seconds':float(np.mean([r['cpu_seconds'] for r in group])),
              'forecast_weeks':sum(r.get('planner_compute',{}).get('forecast_weeks',0) for r in group),
              'model_tuning_weeks':sum(r.get('model_tuning_weeks',0) for r in group)}
        for arm,baseline in comparisons:
            differences=[index[(condition,s,arm)]['cost']-index[(condition,s,baseline)]['cost']
              for s in EVALUATION_SEEDS if all(index[(condition,s,a)]['failure'] is None and index[(condition,s,a)]['horizon_complete'] for a in (arm,baseline))]
            secondary[condition][arm+' minus '+baseline]=bootstrap(differences)
    primary={}
    for arm,baseline in comparisons[:2]:
        values=[];seeds=[]
        for seed in EVALUATION_SEEDS:
            if all(index[(c,seed,a)]['failure'] is None and index[(c,seed,a)]['horizon_complete']
                   for c in CONDITIONS for a in (arm,baseline)):
                values.append(float(np.mean([index[(c,seed,arm)]['cost']-index[(c,seed,baseline)]['cost'] for c in CONDITIONS])))
                seeds.append(seed)
        primary[arm+' minus '+baseline]={**bootstrap(values,.975),'paired_seeds':seeds,
                'paired_equal_condition_means':values,'omitted_seed_count':len(EVALUATION_SEEDS)-len(seeds)}
    return {'tables':tables,'primary':primary,'secondary':secondary,
            'native_weeks':sum(r['completed_weeks'] for r in rows),
            'failures':sum(r['failure'] is not None for r in rows),
            'truncated_attempts':sum(not r['horizon_complete'] for r in rows)}


def evaluate(out,prepared,frozen,workers=4):
    prepared,frozen=Path(prepared).resolve(),Path(frozen).resolve();f=verify_inputs(prepared,frozen)
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    dump(out/'EVALUATION_PLAN.json',{**f,**provenance(),'prepared_path':str(prepared),'frozen_path':str(frozen),'workers':workers})
    copy_sources(out,f['source_hashes'])
    jobs=[(str(prepared),str(out),c,s,a,f['source_hashes']) for c in CONDITIONS for s in EVALUATION_SEEDS for a in ARMS]
    started=time.perf_counter();rows=[]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(worker,job):job for job in jobs}
        for future in as_completed(futures):
            job=futures[future]
            try:row=future.result()
            except Exception as error:
                row=recover_worker_failure(job,error)
            rows.append(row)
            dump(out/'attempts.json',rows)
            if len(rows)%28==0:print(json.dumps({'completed_attempts':len(rows),'total':len(jobs)}),flush=True)
    verify_inputs(prepared,frozen)
    rows.sort(key=lambda r:(CONDITIONS.index(r['condition']),r['seed'],ARMS.index(r['arm'])))
    if any(r.get('compute_accounting_complete') is False for r in rows):
        dump(out/'INFRASTRUCTURE_FAILURE.json',{'rows':rows,
             'reason':'Unknown compute or unarchived transitions; final summary and inference blocked',
             'verified_native_weeks_lower_bound':sum(r['completed_weeks'] for r in rows),
             'verified_accrued_cost_lower_bound':sum(r['cost'] for r in rows)})
        raise RuntimeError('Infrastructure failure: see attempts.json and INFRASTRUCTURE_FAILURE.json; no final inference produced')
    result={**summarize(rows),'rows':rows,'source_hashes':f['source_hashes'],'design':design_dict(),
            'wall_seconds':time.perf_counter()-started,'paid_calls':0,'llm_calls':0,
            'inference_limit':'Primary complete-seed contrasts condition on both arms successfully finishing all five conditions. All-attempt means/bounds and failures remain reported alongside intervals.'}
    dump(out/'summary.json',result);return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','freeze','evaluate'])
    parser.add_argument('--out',required=True);parser.add_argument('--prepared');parser.add_argument('--frozen')
    parser.add_argument('--history',default='results/depot2-rebuild/prepare-002/history_records.json')
    parser.add_argument('--reference-freeze',default='results/depot2-rebuild/development-001/FROZEN_SETTING.json')
    parser.add_argument('--workers',type=int,default=4);args=parser.parse_args()
    if args.stage=='prepare':result=prepare(args.out,args.history,args.reference_freeze)
    elif args.stage=='freeze':result=freeze(args.out,args.prepared)
    else:result=evaluate(args.out,args.prepared,args.frozen,args.workers)
    print(json.dumps({'stage':args.stage,'output':args.out,'wall_seconds':result.get('wall_seconds'),'paid_calls':0}),flush=True)
if __name__=='__main__':main()
