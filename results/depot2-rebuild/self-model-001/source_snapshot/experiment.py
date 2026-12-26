"""Offline reconstructed planner study. No SDK, network or credentials."""
from __future__ import annotations
import argparse,copy,gzip,hashlib,json,math,time
from pathlib import Path
import numpy as np
from .planner import Planner,PlannerConfig,configurations
from .baselines import RULE_GRID,FIXED_GRID,rule_action,fit_law,EvidenceRepair

CONDITIONS=("no_change","workload","capacity","failure","new_type")
DEV_CONDITIONS=CONDITIONS[:4]
WEEKS=104

def dump(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")

def load(path):return json.loads(Path(path).read_text())

def hashes():
    base=Path(__file__).parent
    names=("world.py","independent.py","planner.py","baselines.py","novelty.py","experiment.py")
    return {n:hashlib.sha256((base/n).read_bytes()).hexdigest() for n in names}

def episode(seed,condition,policy,*,weeks=WEEKS,path=None,state=None,true_model=None,stop_cost=None):
    from .world import initial_state,current_law,step,public_state
    state=initial_state() if state is None else copy.deepcopy(state)
    records=[];started=time.perf_counter();cpu=time.process_time();failure=None
    stream=gzip.open(path,"wt") if path else None
    components={"labor":0.,"delay":0.,"incident":0.}
    try:
        for _ in range(weeks):
            week=state["week"]
            law=copy.deepcopy(true_model) if true_model is not None else current_law(condition,week)
            action,detail=policy(public_state(state),law if getattr(policy,"mode",None)=="correct" else None)
            before=copy.deepcopy(state)
            state,record=step(state,action,law,seed)
            if hasattr(policy,"observe"):detail["alert"]=policy.observe(record)
            for k,v in record["cost_components"].items():components[k]+=v
            records.append(record)
            if stream:stream.write(json.dumps({"before":before,"action":list(action),"decision":detail,"record":record,"after":state})+"\n")
            if len(state["jobs"])>2000:
                failure="job_count_cap";break
            if stop_cost is not None and state["cost"]>stop_cost:
                failure="dominated_accrued_cost_bound";break
    except Exception as error:
        failure=type(error).__name__+": "+str(error)
    finally:
        if stream:stream.close()
    result={"seed":seed,"condition":condition,"cost":state["cost"],"completed_weeks":len(records),
            "failure":failure,"cost_is_lower_bound":failure is not None,"end_jobs":len(state["jobs"]),
            "end_work":sum(j["remaining"] for j in state["jobs"]),"wall_seconds":time.perf_counter()-started,
            "cpu_seconds":time.process_time()-cpu,"cost_components":components,"final_state":state}
    if hasattr(policy,"planner"):result["planner_compute"]=policy.planner.stats
    if hasattr(policy,"repair"):result["alerts"]=policy.repair.alerts
    if hasattr(policy,"tuning"):result["model_tuning"]=policy.tuning
    return result,records

class Fixed:
    def __init__(self,action):self.action=tuple(action)
    def __call__(self,state,law):return self.action,{}

class Rule:
    def __init__(self,model,params,refit=False):
        self.initial=copy.deepcopy(model);self.model=copy.deepcopy(model);self.params=params
        self.refit=refit;self.records=[]
    def __call__(self,state,law):return rule_action(state,self.model,self.params),{"model":self.model,"rule_params":self.params}
    def observe(self,record):
        self.records.append(record)
        if self.refit and len(self.records)%8==0:
            before=copy.deepcopy(self.model)
            self.model=fit_law(self.records[-16:],prior=self.initial,prior_weeks=8)
            return {"week":record["week"],"kind":"scheduled_refit","before":before,"after":self.model}

class Planning:
    def __init__(self,config,model,params,mode,history,seed_base=930000):
        self.model=copy.deepcopy(model);self.mode=mode
        self.planner=Planner(config,params,seed_base=seed_base)
        self.repair=EvidenceRepair(model,history)
    def __call__(self,state,true_law):
        model=true_law if self.mode=="correct" else (self.repair.model if self.mode=="repaired" else self.model)
        action,detail=self.planner.choose(state,model,return_details=True)
        detail["model"]=copy.deepcopy(model)
        return action,detail
    def observe(self,record):
        return self.repair.observe(record) if self.mode=="repaired" else None

def paired_interval(values,seed=995001):
    a=np.array(values,dtype=float)
    if not len(a):return None
    rng=np.random.default_rng(seed)
    draws=a[rng.integers(0,len(a),size=(2000,len(a)))].mean(axis=1)
    return {"mean":float(a.mean()),"low":float(np.quantile(draws,.025)),"high":float(np.quantile(draws,.975)),"n":len(a)}

def tune_synthetic(model,*,seeds=(54000,54001),weeks=52,state=None):
    """No real trial scores accepted. Every grid policy sees its own future."""
    from .independent import step as fast_step
    from .world import initial_state
    begin=time.perf_counter();cpu=time.process_time();rows=[];count=0
    for params in RULE_GRID:
        costs=[]
        for seed in seeds:
            s=initial_state() if state is None else copy.deepcopy(state)
            initial_cost=s["cost"]
            for _ in range(weeks):
                action=rule_action(s,model,params)
                s,_=fast_step(s,action,model,seed);count+=1
            costs.append(s["cost"]-initial_cost)
        rows.append({"params":list(params),"mean_cost":float(np.mean(costs)),"costs":costs})
    selected=min(range(len(rows)),key=lambda i:(rows[i]["mean_cost"],i))
    return {"params":rows[selected]["params"],"rows":rows,"simulated_weeks":count,"real_weeks":0,
            "wall_seconds":time.perf_counter()-begin,"cpu_seconds":time.process_time()-cpu}

class ModelTunedRule:
    def __init__(self,initial,history,initial_tuning,revise=True):
        self.repair=EvidenceRepair(initial,history);self.params=initial_tuning["params"]
        self.tuning=[];self.pending=False;self.revise=revise
    def __call__(self,state,true_law):
        if self.pending:
            result=tune_synthetic(self.repair.model,seeds=(55000,55001),weeks=26,state=state)
            result["at_week"]=state["week"];self.tuning.append(result);self.params=result["params"]
            self.pending=False
        return rule_action(state,self.repair.model,self.params),{"model":copy.deepcopy(self.repair.model),"rule_params":self.params}
    def observe(self,record):
        if not self.revise:return None
        event=self.repair.observe(record)
        if event:self.pending=True
        return event

def prepare(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();source=hashes();history=[];hist_rows=[]
    for seed in range(51000,51004):
        def historical(state,law):
            actions=((40,2),(32,2),(40,0),(48,4))
            return actions[(state['week']//8+seed)%len(actions)],{}
        row,records=episode(seed,'no_change',historical,weeks=52,path=out/f'history-{seed}.jsonl.gz')
        if row['failure']:raise RuntimeError(row['failure'])
        history.extend(records);hist_rows.append(row)
    model=fit_law(history)
    dump(out/'history_records.json',history);dump(out/'fitted_model.json',model)
    seed_list=(52000,52001);fixed_rows=[];rule_rows=[];real_weeks=0;real_episodes=0
    for family,grid,destination in (('fixed',FIXED_GRID,fixed_rows),('rule',RULE_GRID,rule_rows)):
        best_total=None
        for index,param in enumerate(grid):
            rows=[];total=0.;complete=True
            for seed in seed_list:
                policy=Fixed(param) if family=='fixed' else Rule(model,param)
                row,_=episode(seed,'no_change',policy,path=out/f'trial-{family}-{index}-{seed}.jsonl.gz',
                              stop_cost=None if best_total is None else best_total-total)
                real_weeks+=row['completed_weeks'];real_episodes+=1;rows.append(row);total+=row['cost']
                if row['failure']:complete=False;break
            destination.append({'params':list(param),'complete':complete,'total_cost_or_lower_bound':total,
                                'mean_cost':total/len(seed_list) if complete else None,'episodes':rows})
            if complete and (best_total is None or total<best_total):best_total=total
    fixed_best=min((r for r in fixed_rows if r['complete']),key=lambda r:r['mean_cost'])
    rule_best=min((r for r in rule_rows if r['complete']),key=lambda r:r['mean_cost'])
    synthetic=tune_synthetic(model)
    manifest={'label':'reconstructed; not original Depot-2 reproduction','source_hashes':source,
      'history_seeds':list(range(51000,51004)),'real_trial_seeds':list(seed_list),
      'history_native_weeks':len(history),'real_tuning_native_weeks':real_weeks,'real_tuning_episodes':real_episodes,
      'fixed_action':fixed_best['params'],'real_rule_params':rule_best['params'],'initial_model':model,
      'history_summaries':hist_rows,'fixed_grid':fixed_rows,'rule_grid':rule_rows,'synthetic_tuning':synthetic,
      'wall_seconds':time.perf_counter()-started,'paid_calls':0,'llm_calls':0}
    if hashes()!=source:raise RuntimeError('Source changed during preparation')
    dump(out/'preparation.json',manifest)
    return manifest

def development(out,prepared):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    prep=load(Path(prepared)/'preparation.json');history=load(Path(prepared)/'history_records.json')
    source=hashes();configs=configurations();seeds=list(range(53000,53004))
    plan={'source_hashes':source,'seeds':seeds,'conditions':list(DEV_CONDITIONS),'weeks':WEEKS,
          'matrix':[c.to_dict() for c in configs],'selection':'mean accrued cost; exact ties lower forecast weeks then index',
          'future_seed_base':930000,'paid_calls':0}
    dump(out/'PREFREEZE_PLAN.json',plan)
    rows=[];started=time.perf_counter()
    for index,config in enumerate(configs):
        cases=[]
        for condition in DEV_CONDITIONS:
            for seed in seeds:
                policy=Planning(config,prep['initial_model'],prep['real_rule_params'],'correct',history)
                row,_=episode(seed,condition,policy,path=out/f'dev-{index}-{condition}-{seed}.jsonl.gz')
                cases.append(row)
        complete=all(r['failure'] is None and r['completed_weeks']==WEEKS for r in cases)
        item={'index':index,'config':config.to_dict(),'complete':complete,
              'mean_cost':float(np.mean([r['cost'] for r in cases])) if complete else None,
              'forecast_weeks':sum(r['planner_compute']['forecast_weeks'] for r in cases),
              'wall_seconds':sum(r['wall_seconds'] for r in cases),'cpu_seconds':sum(r['cpu_seconds'] for r in cases),'cases':cases}
        rows.append(item);dump(out/f'setting-{index:02d}.json',item)
        print(json.dumps({'setting':index,'config':config.to_dict(),'complete':complete,'mean_cost':item['mean_cost'],'wall_seconds':item['wall_seconds']}),flush=True)
    winner=min((r for r in rows if r['complete']),key=lambda r:(r['mean_cost'],r['forecast_weeks'],r['index']))
    if hashes()!=source:raise RuntimeError('Source changed during development')
    result={'plan':plan,'settings':rows,'selected':winner['config'],'selected_index':winner['index'],
            'selected_mean_cost':winner['mean_cost'],'wall_seconds':time.perf_counter()-started,
            'source_hashes':source,'prepared_path':str(Path(prepared).resolve()),'paid_calls':0}
    dump(out/'FROZEN_SETTING.json',result)
    return result

def evaluate(out,prepared,frozen):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    prep=load(Path(prepared)/'preparation.json');history=load(Path(prepared)/'history_records.json')
    freeze=load(Path(frozen)/'FROZEN_SETTING.json');config=PlannerConfig(**freeze['selected'])
    source=hashes();seeds=list(range(56000,56008));rows=[];started=time.perf_counter()
    arms=('fixed','rule','refitted_rule','planner_correct','planner_fitted','planner_repaired','model_rule_frozen','model_rule_repaired')
    dump(out/'EVALUATION_PLAN.json',{'source_hashes':source,'frozen_config':config.to_dict(),'seeds':seeds,
          'conditions':list(CONDITIONS),'arms':list(arms),'weeks':WEEKS,'paid_calls':0})
    for condition in CONDITIONS:
        for seed in seeds:
            for arm in arms:
                if arm=='fixed':policy=Fixed(prep['fixed_action'])
                elif arm in ('rule','refitted_rule'):policy=Rule(prep['initial_model'],prep['real_rule_params'],arm=='refitted_rule')
                elif arm.startswith('planner_'):policy=Planning(config,prep['initial_model'],prep['real_rule_params'],arm[8:],history)
                else:policy=ModelTunedRule(prep['initial_model'],history,prep['synthetic_tuning'],arm=='model_rule_repaired')
                row,_=episode(seed,condition,policy,path=out/f'{condition}-{seed}-{arm}.jsonl.gz')
                row['arm']=arm;rows.append(row)
                dump(out/f'{condition}-{seed}-{arm}.json',row)
            print(json.dumps({'condition':condition,'seed':seed,'completed':len(rows)}),flush=True)
    tables={};contrasts={}
    for condition in CONDITIONS:
        tables[condition]={}
        for arm in arms:
            group=[r for r in rows if r['condition']==condition and r['arm']==arm]
            tables[condition][arm]={'mean_cost':float(np.mean([r['cost'] for r in group])),
              'failure_count':sum(r['failure'] is not None for r in group),'n':len(group),
              'mean_end_work':float(np.mean([r['end_work'] for r in group])),
              'mean_wall_seconds':float(np.mean([r['wall_seconds'] for r in group])),
              'mean_cpu_seconds':float(np.mean([r['cpu_seconds'] for r in group])),
              'forecast_weeks':sum(r.get('planner_compute',{}).get('forecast_weeks',0) for r in group),
              'model_tuning_weeks':sum(sum(t['simulated_weeks'] for t in r.get('model_tuning',[])) for r in group)}
        contrasts[condition]={}
        for arm in arms[3:]:
            for comparator in arms[:3]:
                differences=[]
                for seed in seeds:
                    a=next(r for r in rows if r['condition']==condition and r['arm']==arm and r['seed']==seed)
                    b=next(r for r in rows if r['condition']==condition and r['arm']==comparator and r['seed']==seed)
                    if a['failure'] is None and b['failure'] is None:differences.append(a['cost']-b['cost'])
                contrasts[condition][arm+' minus '+comparator]=paired_interval(differences)
    if hashes()!=source:raise RuntimeError('Source changed during evaluation')
    result={'source_hashes':source,'config':config.to_dict(),'seeds':seeds,'weeks':WEEKS,'rows':rows,
            'tables':tables,'paired_extra_cost':contrasts,'wall_seconds':time.perf_counter()-started,
            'paid_calls':0,'llm_calls':0,'native_weeks':sum(r['completed_weeks'] for r in rows),
            'failures':sum(r['failure'] is not None for r in rows)}
    dump(out/'summary.json',result)
    return result

def diagnose(out,prepared,evaluated):
    from .world import current_law
    from .independent import forecast_values
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    prep=load(Path(prepared)/'preparation.json');evaluation=load(Path(evaluated)/'summary.json')
    config=PlannerConfig(**evaluation['config']);rows=[];started=time.perf_counter();forecast_weeks=0
    for condition in CONDITIONS:
        table=evaluation['tables'][condition]
        best=min(('fixed','rule','refitted_rule'),key=lambda a:table[a]['mean_cost'])
        if table['planner_correct']['mean_cost']<=table[best]['mean_cost']:continue
        for seed in evaluation['seeds'][:2]:
            count=0
            comparator=Fixed(prep['fixed_action']) if best=='fixed' else Rule(prep['initial_model'],prep['real_rule_params'],best=='refitted_rule')
            with gzip.open(Path(evaluated)/f'{condition}-{seed}-planner_correct.jsonl.gz','rt') as handle:
                for line in handle:
                    trace=json.loads(line);state=trace['before'];week=state['week']
                    action=tuple(trace['action']);alternative,_=comparator(state,None)
                    if hasattr(comparator,'observe'):comparator.observe(trace['record'])
                    if action==tuple(alternative) or count>=8:continue
                    count+=1;law=current_law(condition,week);actions=[action,tuple(alternative)]
                    experiments={}
                    for name,horizon,nf,continuation,terminal in (
                      ('short',config.horizon,config.futures,config.continuation,True),
                      ('short_no_terminal',config.horizon,config.futures,config.continuation,False),
                      ('immediate',1,512,'rule',False),('long_rule',52,512,'rule',False)):
                        forecast=forecast_values(state,actions,law,range(960000,960000+nf),horizon,continuation,prep['real_rule_params'],True,terminal)
                        diff=np.array(forecast['samples'][0])-np.array(forecast['samples'][1])
                        experiments[name]={'values':forecast['values'],'planner_extra_cost':paired_interval(diff),
                                           'forecast_weeks':forecast['forecast_weeks']}
                        forecast_weeks+=forecast['forecast_weeks']
                    from .planner import legal_candidates
                    rows.append({'condition':condition,'seed':seed,'week':week,'state':state,'comparator':best,
                                 'planner_action':list(action),'comparator_action':list(alternative),
                                 'comparator_excluded_by_guard':tuple(alternative) not in legal_candidates(state,True),
                                 'experiments':experiments})
    result={'label':'posthoc same-state diagnostic; frozen setting unchanged','rows':rows,
            'states':len(rows),'forecast_weeks':forecast_weeks,'wall_seconds':time.perf_counter()-started,'paid_calls':0}
    dump(out/'same_state.json',result)
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('prepare','development','evaluate','diagnose'))
    p.add_argument('--out',required=True);p.add_argument('--prepared');p.add_argument('--frozen');p.add_argument('--evaluated')
    a=p.parse_args()
    if a.stage=='prepare':r=prepare(a.out)
    elif a.stage=='development':r=development(a.out,a.prepared)
    elif a.stage=='evaluate':r=evaluate(a.out,a.prepared,a.frozen)
    else:r=diagnose(a.out,a.prepared,a.evaluated)
    print(json.dumps({'stage':a.stage,'output':a.out,'wall_seconds':r.get('wall_seconds'),'paid_calls':0}),flush=True)

if __name__=='__main__':main()
