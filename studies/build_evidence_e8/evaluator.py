"""EVALUATOR ONLY: exact scoring follows model selection, never admission feedback."""
from itertools import permutations, product
from collections import defaultdict
from copy import deepcopy
from random import Random
from statistics import mean
from .fixtures import FixtureModel, context_from_jobs, jobs_from_context, ledger_simulate
from studies.workshop_b2 import oracle
from studies.workshop_b2_use.b2_use import Solver, START
from studies.experiment_design_ed1.qualify import to_use
from studies.workshop_b2.spec import initial

HORIZON=24
REJECTION_PRICE=.05
UNFINISHED_PRICE=100
HEADROOM_CASES=12
HEADROOM_SEED=918200

def loss(context, completions, events):
    jobs=jobs_from_context(context)
    return sum(v['weight']*max(0,completions.get(j,HORIZON)-v['due']) +
               (UNFINISHED_PRICE if j not in completions else 0) for j,v in jobs.items()) + REJECTION_PRICE*sum(r.get('status')=='rejected' for r in events)

def plans(context, now=0):
    """Mechanism-free console sweeps; never asks a true legality service."""
    names=sorted(jobs_from_context(context))
    result=[]
    for order in permutations(names):
        for checks_first in (True,False):
            cmds=[]
            for t in range(int(now),HORIZON,2):
                checks=[dict(at=t,verb='inspect',machine=m) for m in ('M1','M2')]
                starts=[dict(at=t,verb='start',machine=m,job=j) for j in order for m in ('M1','M2')]
                cmds += checks+starts if checks_first else starts+checks
            result.append(dict(order=list(order),checks_first=checks_first,commands=cmds))
    return result

def select(model, context, history, candidates, *, validate=False):
    """Computed-selection diagnostic, not an agent. All inputs are public."""
    scores=[]
    for p in candidates:
        request=dict(context=context,history=history,commands=p['commands'],until=HORIZON,seed=100)
        if validate:
            from .runtime import checked_forecast
            response=checked_forecast(model,request)
        else:response=model.forecast(request)
        scores.append(sum(s['probability']*loss(context,s['completions'],s['events']) for s in response['scenarios']))
    selected=min(range(len(scores)),key=lambda i:(scores[i],i))
    return selected,scores

def true_scores(context,candidates, failure_probability=.3):
    """Exact mixture under independent calendar oracle, called after choices freeze."""
    names=sorted(jobs_from_context(context));totals=[0.]*len(candidates)
    for bits in product((False,True),repeat=len(names)):
        probability=1.;outcomes={}
        for j,bit in zip(names,bits):
            probability*=failure_probability if bit else 1-failure_probability
            outcomes[j]='fail' if bit else 'pass'
        for i,p in enumerate(candidates):
            got=ledger_simulate(context,[],p['commands'],HORIZON,outcomes,advance_fn=oracle.advance)
            totals[i]+=probability*loss(context,got['completions'],got['events'])
    return totals

def diagnostic_jobs(seed):
    g=Random(seed)
    return {j:dict(release=0,setup=g.choice([1,2]),process=g.choice([1,2,4]),inspect=g.choice([1,2]),
        rework=g.choice([2,4,6]),due=g.randint(4,14),weight=g.choice([1,3,8])) for j in 'AB'}

def fitted_rate(operations):
    seen=set();failed=0
    for op in operations:
        for r in op['history']:
            key=(op['operation'],r.get('job'))
            if r['kind']=='inspection_result' and key not in seen:
                seen.add(key);failed+=r['result']=='fail'
    n=len(seen)
    if not n:return {'mean':.5,'interval95':[0,1],'n':0,'method':'unknown uniform prior'}
    # Wilson interval, explicitly a binomial interval over independent jobs.
    z=1.96;p=failed/n;den=1+z*z/n;mid=(p+z*z/(2*n))/den
    half=z*((p*(1-p)/n+z*z/(4*n*n))**.5)/den
    return {'mean':p,'interval95':[max(0,mid-half),min(1,mid+half)],'n':n,'failures':failed,'method':'empirical rate / Wilson 95%'}

def rule_fit(operations):
    """Fit a priority ranking only to recorded starts, never counterfactual scores."""
    scores={k:0 for k in ('due','weight','work')}
    for op in operations:
        jobs=jobs_from_context(op['context']);seen=[]
        for r in op['history']:
            if r['kind']=='command' and r.get('verb')=='start' and r.get('status')=='accepted' and r['job'] not in seen:seen.append(r['job'])
        for k in scores:
            rank=lambda j: jobs[j]['due'] if k=='due' else -jobs[j]['weight'] if k=='weight' else jobs[j]['setup']+jobs[j]['process']
            scores[k]+=sum(rank(a)>rank(b) for i,a in enumerate(seen) for b in seen[i+1:])
    return min(scores,key=lambda k:(scores[k],k)),scores

def rule_select(context,candidates,key):
    jobs=jobs_from_context(context)
    rank=lambda j:(jobs[j]['due'] if key=='due' else -jobs[j]['weight'] if key=='weight' else jobs[j]['setup']+jobs[j]['process'],j)
    order=sorted(jobs,key=rank)
    return next(i for i,p in enumerate(candidates) if p['order']==order and p['checks_first'])

def headroom(operations,count=HEADROOM_CASES):
    rate=fitted_rate(operations);rule_key,fit_scores=rule_fit(operations)
    tuned=tune_rule_cost(operations)
    models={h:FixtureModel(h) for h in ('H0','H1','H2','H3','H4')}
    models['fixed_structure_fitted']=FixtureModel('H0',rate['mean'])
    rows=[]
    for k in range(count):
        context=context_from_jobs(diagnostic_jobs(HEADROOM_SEED+k));candidates=plans(context)
        choices={};predicted={}
        for h,model in models.items():choices[h],predicted[h]=select(model,context,[],candidates)
        choices['same_logs_priority_rule']=rule_select(context,candidates,rule_key)
        choices['cost_tuned_rule']=rule_select(context,candidates,tuned['selected'])
        # No true outcome, cost or oracle call occurs before the choices above.
        scores=true_scores(context,candidates)
        s,J=to_use(initial(jobs_from_context(context)))
        optimum=Solver(J,.3).v(s)
        rows.append(dict(case=k,context=context,selected=choices,predicted=predicted,true_script_costs=scores,
            cost={h:scores[i] for h,i in choices.items()},best_script=min(scores),global_optimum_tardiness_only=optimum,
            correct_forecast_error=max(abs(a-b) for a,b in zip(predicted['H0'],scores))))
        print('headroom',k+1,count,flush=True)
    summaries={}
    for h in rows[0]['cost']:
        diffs=[r['cost'][h]-r['cost']['H0'] for r in rows]
        summaries[h]=dict(mean_cost=mean(r['cost'][h] for r in rows),mean_excess_vs_correct=mean(diffs),
            worse_cases=sum(x>1e-8 for x in diffs),ties=sum(abs(x)<=1e-8 for x in diffs),better_cases=sum(x< -1e-8 for x in diffs))
    passed={h:summaries[h]['mean_excess_vs_correct']>=.25 and summaries[h]['worse_cases']>=2 for h in ('H1','H2','H3')}
    return dict(scope='Exact finite-script ranking diagnostic; supplied fixture models; NOT learned-agent or closed-loop primary results',
        criteria='Each omitted mechanism: mean excess >=0.25 and >=2 worse cases; frozen before execution',
        norm=dict(horizon=HORIZON,rejection_price=REJECTION_PRICE,unfinished_price=UNFINISHED_PRICE),
        rule_gates=passed,all_rule_gates_pass=all(passed.values()),cases=rows,summaries=summaries,
        fitted_parameters=rate,rule_fit=dict(selected=rule_key,observed_pair_errors=fit_scores),cost_tuned_rule=tuned,api_calls=0)


def closed_loop_fixture(model,context,outcomes, *, fallback=False):
    """Public forecast→computed selection→actual observations, receding every2 units.

    Native forecasts never receive true outcomes; the private operating adapter
    applies them only after selection. Used for scripted engineering qualification.
    """
    history=[];decisions=[];all_events=[]
    for now in range(0,HORIZON,2):
        if len({r['job'] for r in history if r['kind']=='job_completed'})==len(context['job_sheets']):break
        candidates=plans(context,now)
        if fallback:chosen=0;scores=[]
        else:chosen,scores=select(model,context,history,candidates,validate=True)
        cmds=[c for c in candidates[chosen]['commands'] if c['at']==now]
        actual=ledger_simulate(context,history,cmds,now+2,outcomes,advance_fn=oracle.advance)
        history += actual['events'];all_events += actual['events']
        # End of observation interval is observable even with no physical event.
        history.append(dict(at=now+2,kind='observation'))
        decisions.append(dict(at=now,selected=chosen,predicted_costs=scores,commands=cmds))
    completed={r['job']:r['at'] for r in history if r['kind']=='job_completed'}
    return dict(decisions=decisions,history=history,cost=loss(context,completed,all_events),completions=completed,
        mode='declared_safe_fallback' if fallback else 'computed_selection_diagnostic',api_calls=0)


def tune_rule_cost(operations):
    """Cost-tune three simple priority rules using only log-fitted parameters.

    This baseline has the stated fixed-structure advantage. Training forecasts
    use historical job sheets, not held-out data or the hidden oracle. This is a
    small declared grid, not a claim of exhaustive heuristic tuning.
    """
    rate=fitted_rate(operations);model=FixtureModel('H0',rate['mean'])
    scores={k:[] for k in ('due','weight','work')}
    for op in operations:
        context=op['context'];jobs=jobs_from_context(context)
        for key in scores:
            rank=lambda j:(jobs[j]['due'] if key=='due' else -jobs[j]['weight'] if key=='weight' else jobs[j]['setup']+jobs[j]['process'],j)
            order=sorted(jobs,key=rank);commands=[]
            for t in range(0,HORIZON,2):
                commands.extend(dict(at=t,verb='inspect',machine=m) for m in ('M1','M2'))
                commands.extend(dict(at=t,verb='start',machine=m,job=j) for j in order for m in ('M1','M2'))
            response=model.forecast(dict(context=context,history=[],commands=commands,until=HORIZON,seed=0))
            scores[key].append(sum(s['probability']*loss(context,s['completions'],s['events']) for s in response['scenarios']))
    means={k:mean(v) for k,v in scores.items()}
    return {'selected':min(means,key=lambda k:(means[k],k)),'training_mean_forecast_cost':means,
        'training_operations':len(operations),'parameters':rate,
        'structural_advantage':'Supplied fixed structure; durations from job sheets and rate fitted only to building logs',
        'scope':'Three-rule model-assisted cost tuning; not exhaustive and not an agent','oracle_used':False}
