"""Same guard and estimator, with distinct model-use policies."""
from copy import deepcopy
import time
import numpy as np
from studies.depot2_rebuild.baselines import RULE_GRID,fit_law,rule_action
from studies.depot2_rebuild.planner import Planner,PlannerConfig,legal_candidates
from studies.depot2_rebuild.novelty import UnfamiliarTypeCheck
from .design import (FORECAST_SEED_BASE,PLANNER_SETTING,REFIT_INTERVAL,REFIT_WINDOW,
                     PRIOR_WEEKS,RETUNE_SEEDS,RETUNE_WEEKS,MAX_OPEN_JOBS)


def guarded_action(state,proposed):
    from studies.depot2_rebuild.independent import ACTIONS
    proposed=tuple(proposed)
    if proposed not in ACTIONS:raise ValueError('Unauthorized physical action')
    return proposed if proposed in legal_candidates(state,True) else (proposed[0],4)


def tune_model(model,*,seeds,weeks,state=None):
    """Tune only against supplied model; no native score or truth input accepted."""
    from studies.depot2_rebuild.independent import step
    from studies.depot2_rebuild.world import initial_state
    start=time.perf_counter();cpu=time.process_time();rows=[];count=0
    for params in RULE_GRID:
        paths=[]
        for seed in seeds:
            s=initial_state() if state is None else deepcopy(state)
            initial_cost=s['cost'];complete=0;failure=None
            try:
                for _ in range(weeks):
                    action=rule_action(s,model,params,safeguard=True)
                    s,_=step(s,action,model,seed);count+=1;complete+=1
                    if len(s['jobs'])>MAX_OPEN_JOBS:
                        failure='job_count_cap';break
            except Exception as error:
                failure=type(error).__name__+': '+str(error)
            paths.append({'seed':seed,'cost':s['cost']-initial_cost,'completed_weeks':complete,
                          'failure':failure,'cost_is_lower_bound':complete<weeks,
                          'end_jobs':len(s['jobs'])})
        eligible=all(r['failure'] is None and r['completed_weeks']==weeks for r in paths)
        rows.append({'params':list(params),'complete':eligible,'paths':paths,
                     'mean_cost_or_bound':float(np.mean([r['cost'] for r in paths]))})
    eligible=[(i,r) for i,r in enumerate(rows) if r['complete']]
    winner=min(eligible,key=lambda z:(z[1]['mean_cost_or_bound'],z[0])) if eligible else None
    return {'status':'completed' if winner else 'failed_no_complete_candidate',
            'params':winner[1]['params'] if winner else None,'selected_index':winner[0] if winner else None,'rows':rows,
            'seeds':list(seeds),'weeks':weeks,'simulated_weeks':count,'native_weeks':0,
            'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu}


class Estimate:
    def __init__(self,initial,history,refit=False):
        self.initial=deepcopy(initial);self.model=deepcopy(initial);self.records=[]
        self.refit=refit;self.model_updates=[];self.type_check=UnfamiliarTypeCheck.from_history(
            [j for r in history for j in r.get('arrivals',[])])
        self.novelty=[];self.changed=False

    def observe(self,record):
        self.records.append(deepcopy(record))
        novel=self.type_check.observe(record['week'],record.get('arrivals',[]))
        self.changed=False
        event={'week':record['week'],'unfamiliar_types':[x.job_type for x in novel]}
        if novel:self.novelty.append(deepcopy(event))
        if self.refit and len(self.records)%REFIT_INTERVAL==0:
            before=deepcopy(self.model)
            self.model=fit_law(self.records[-REFIT_WINDOW:],prior=self.initial,prior_weeks=PRIOR_WEEKS)
            self.changed=self.model!=before
            event.update(kind='scheduled_refit',before=before,after=deepcopy(self.model),model_changed=self.changed)
            self.model_updates.append(deepcopy(event))
        return event if novel or 'kind' in event else None


class FixedPolicy:
    def __init__(self,action):self.action=tuple(action)
    def __call__(self,state):
        selected=guarded_action(state,self.action)
        return selected,{'proposed_action':list(self.action),'safeguard_override':selected!=self.action}


class RulePolicy(Estimate):
    def __init__(self,initial,history,params,refit=False,retune=False):
        super().__init__(initial,history,refit);self.params=tuple(params)
        self.retune=retune;self.pending=False;self.tuning=[]
    def __call__(self,state):
        if self.pending:
            result=tune_model(self.model,seeds=RETUNE_SEEDS,weeks=RETUNE_WEEKS,state=state)
            result['at_week']=state['week'];self.tuning.append(result);self.pending=False
            if result['status']!='completed':raise RuntimeError('No complete model-rule candidate; attempted grid retained')
            self.params=tuple(result['params'])
        proposed=rule_action(state,self.model,self.params,safeguard=False)
        selected=guarded_action(state,proposed)
        return selected,{'model':deepcopy(self.model),'rule_params':list(self.params),
                         'proposed_action':list(proposed),'safeguard_override':selected!=proposed}
    def observe(self,record):
        event=super().observe(record)
        if self.retune and self.changed:self.pending=True
        return event


class PlannerPolicy(Estimate):
    def __init__(self,initial,history,params,refit=False):
        super().__init__(initial,history,refit)
        self.planner=Planner(PlannerConfig(**PLANNER_SETTING),tuple(params),
                             seed_base=FORECAST_SEED_BASE,safeguard=True,terminal=True)
    def __call__(self,state):
        action,detail=self.planner.choose(state,self.model,return_details=True)
        detail['model']=deepcopy(self.model);detail['rule_params']=list(self.planner.rule_params)
        return action,detail


def make_policy(arm,preparation,history):
    initial=preparation['initial_model']
    if arm=='fixed':return FixedPolicy(preparation['fixed_action'])
    if arm in ('planner_frozen','planner_refit'):
        return PlannerPolicy(initial,history,preparation['real_rule_params'],arm.endswith('_refit'))
    if arm not in ('rule_real_frozen','rule_real_refit','rule_model_frozen','rule_model_refit'):
        raise ValueError('Unknown arm')
    model_tuned=arm.startswith('rule_model_')
    params=preparation['model_tuning']['params'] if model_tuned else preparation['real_rule_params']
    return RulePolicy(initial,history,params,arm.endswith('_refit'),model_tuned and arm.endswith('_refit'))
