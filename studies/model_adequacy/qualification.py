"""Visible-past predictive qualification and model-vs-model action sensitivity.

No evaluator truth, realized future costs or change labels enter this module.
Predictive qualification and action sensitivity do not prove operating benefit.
"""
from copy import deepcopy
from dataclasses import asdict,dataclass
import math
from .contracts import validate_frame,validate_model,eval_hazard,digest,linear_model,repair_kind

@dataclass(frozen=True)
class GateConfig:
 validation_records:int=8
 minimum_training_records:int=12
 minimum_validation_exposures:int=24
 minimum_validation_events:int=3
 minimum_logscore_improvement:float=.01
 minimum_forecast_improvement:float=.01
 action_value_tolerance:float=1.
 decision_states:int=2
 decision_futures:int=8
 decision_horizon:int=2
 # These are engineering precommitments, not calibrated probabilities.

def split_visible(frames,decision_week,config=GateConfig()):
 for f in frames:
  validate_frame(f)
  if f['available_at_week']>decision_week:raise ValueError('Future evidence')
 if len({f['record_id'] for f in frames})!=len(frames):raise ValueError('Duplicate evidence')
 if any(a['available_at_week']>=b['available_at_week'] for a,b in zip(frames,frames[1:])):raise ValueError('Unordered evidence')
 if len(frames)<config.minimum_training_records+config.validation_records:return [],[]
 return frames[:-config.validation_records],frames[-config.validation_records:]

def exposures(frames):
 """Reconstruct daily PM exposure/outcome from public event times only."""
 out=[]
 for f in frames:
  validate_frame(f);week=f['record']['week'];base=week*168.;r=f['record']
  jobs={j['id']:j for j in f['before']['jobs'] if j['kind']=='pm'}
  jobs.update({j['id']:j for j in r['arrivals'] if j['kind']=='pm'})
  done={j['id']:j['time'] for j in r['completions']}
  failures={(j['source_id'],j['release']) for j in r['arrivals'] if j['kind']=='corrective'}
  already=set()
  for day in range(7):
   time=base+12+24*day
   for ident,j in jobs.items():
    if j['release']>time or j['due']>=time or done.get(ident,math.inf)<=time+1e-6 or ident in already:continue
    y=int((ident,time) in failures)
    out.append({'record_id':f['record_id'],'job_id':ident,'age_days':(time-j['due'])/24.,'event':y})
    if y:already.add(ident)
 return out

def hazard_loss(model,samples):
 if not samples:return None
 total=0.
 for x in samples:
  p=min(1.-1e-9,max(1e-9,eval_hazard(model['hazard'],x['age_days'])))
  total-=math.log(p if x['event'] else 1-p)
 return total/len(samples)

def conventional_candidate(training):
 from studies.depot2_rebuild.baselines import fit_law
 if not training:raise ValueError('No training evidence')
 return linear_model(fit_law([f['record'] for f in training]),[f['record_id'] for f in training])

def rebuilt_candidate(training):
 """Supplied numerical structural baseline; not discovery by an LLM.

Fit a generic one-knot step-plus-linear hazard on training evidence only.
The basis/grid is a declared representational advantage, never a change label.
"""
 model=conventional_candidate(training);samples=exposures(training)
 if not samples:return model
 best=(hazard_loss(model,samples),model)
 for threshold in (.5,1.,1.5,2.,3.,5.,7.):
  for rate in (0.,.005,.01,.02,.04):
   for extra in (.0,.1,.2,.3,.4,.5):
    candidate=deepcopy(model)
    candidate['hazard']={'op':'add','args':[{'op':'mul','args':[{'const':rate},{'var':'age_days'}]},{'op':'mul','args':[{'const':extra},{'op':'ge','args':[{'var':'age_days'},{'const':threshold}]}]}]}
    score=hazard_loss(candidate,samples)
    if score<best[0]-1e-12:best=(score,candidate)
 return validate_model(best[1])

def semantic_checks(model,states,seeds=(1610000,1610001)):
 from .candidate_world import step
 from studies.depot2_rebuild.planner import legal_candidates
 checks=0
 for state in states:
  for action in legal_candidates(state,True):
   for seed in seeds:
    before=deepcopy(state);after,record=step(state,action,model,seed)
    if state!=before:raise ValueError('Candidate mutated input')
    if after['week']!=state['week']+1:raise ValueError('Candidate clock error')
    lhs=sum(j['remaining'] for j in before['jobs'])+sum(j['work'] for j in record['arrivals'])-record['productive_work']
    rhs=sum(j['remaining'] for j in after['jobs'])
    if not math.isclose(lhs,rhs,abs_tol=1e-5,rel_tol=1e-9):raise ValueError('Work conservation')
    if record['cost']<0 or not math.isfinite(record['cost']):raise ValueError('Invalid accrued cost')
    if not -1e-8<=record['busy_hours']<=action[0]+1e-5:raise ValueError('Capacity violation')
    if len({j['id'] for j in after['jobs']})!=len(after['jobs']):raise ValueError('Duplicate identity')
    owner=before['active'];done={j['id'] for j in record['completions']}
    if owner is not None and owner not in done and after['active']!=owner:raise ValueError('In-flight work preempted')
    checks+=1
 return {'status':'passed','native_candidate_weeks':checks,'scope':'shared native-kernel invariants; not empirical world validity'}

def action_sensitivity(current,candidate,states,config=GateConfig()):
 from .candidate_world import step
 from studies.depot2_rebuild.baselines import rule_action
 from studies.depot2_rebuild.planner import legal_candidates
 from studies.depot2_rebuild.independent import terminal_liability
 rows=[];weeks=0
 for state in states[-config.decision_states:]:
  actions=legal_candidates(state,True);models=[]
  for model in (current,candidate):
   law=deepcopy(model['law']);law.update(failure_rate=0.,failure_extra=0.)
   values=[]
   for first in actions:
    costs=[]
    for seed in range(1620000,1620000+config.decision_futures):
     s=deepcopy(state);base=s['cost']
     for h in range(config.decision_horizon):
      action=first if h==0 else rule_action(s,law,(1.2,4,16),safeguard=True)
      s,_=step(s,action,model,seed);weeks+=1
      if len(s['jobs'])>2000:raise ValueError('Candidate rollout resource cap')
     costs.append(s['cost']-base+terminal_liability(s,law))
    values.append(sum(costs)/len(costs))
   selected=min(range(len(actions)),key=lambda i:(values[i],i));models.append({'values':values,'selected':selected})
  old,new=models
  changed=old['selected']!=new['selected']
  margin=new['values'][old['selected']]-new['values'][new['selected']]
  rows.append({'week':state['week'],'actions':[list(a) for a in actions],'current':old,'candidate':new,'action_changed':changed,'candidate_assessed_improvement':margin,'material':changed and margin>config.action_value_tolerance})
 return {'rows':rows,'material':any(r['material'] for r in rows),'candidate_forecast_weeks':weeks,'interpretation':'Model-vs-model action sensitivity only; not realized causal operating value.'}

def qualify(current,candidate,frames,decision_week,config=GateConfig(),*,lock_week=None,candidate_hash=None):
 current=validate_model(current);candidate=validate_model(candidate)
 if lock_week is None or candidate_hash!=digest(candidate):raise ValueError('A pre-outcome candidate lock is required')
 training,validation=split_visible(frames,decision_week,config)
 base={'config':asdict(config),'decision_week':decision_week,'current_model_hash':digest(current),'candidate_model_hash':digest(candidate),'realized_value_used':False,'repair_kind':repair_kind(current,candidate)}
 if not training:return {**base,'status':'INSUFFICIENT_EVIDENCE','reason':'fewer than required visible training/validation records'}
 if any(f['available_at_week']>lock_week for f in training) or any(f['record']['week']<lock_week for f in validation):raise ValueError('Candidate lock/validation chronology violated')
 train_ids={f['record_id'] for f in training}
 if any(i not in train_ids for i in candidate['evidence_record_ids']):return {**base,'status':'REJECT_EVIDENCE_LEAK','reason':'candidate trained on validation or unavailable records'}
 hazard_changed=current['hazard']!=candidate['hazard']
 samples=exposures(validation);n=len(samples);events=sum(x['event'] for x in samples)
 base.update(training_record_ids=sorted(train_ids),validation_record_ids=[f['record_id'] for f in validation],validation_exposures=n,validation_events=events,hazard_changed=hazard_changed)
 # A scalar-only candidate preserves the incumbent hazard. It is judged on
 # preissued aggregate forecasts, not forced to identify an unaltered hazard.
 if hazard_changed or current['law']==candidate['law']:
  if n<config.minimum_validation_exposures or events<config.minimum_validation_events:return {**base,'status':'INSUFFICIENT_EVIDENCE','reason':'insufficient observed hazard exposure/events; changed truth alone cannot trigger repair'}
  old=hazard_loss(current,samples);new=hazard_loss(candidate,samples);base.update(current_logloss=old,candidate_logloss=new,logscore_improvement=old-new)
  if old-new<config.minimum_logscore_improvement:return {**base,'status':'REJECT_PREDICTIVE','reason':'no prespecified prequential predictive improvement'}
 else:base['scalar_predictive_check']='requires preissued aggregate forecast improvement in broker'
 states=[f['before'] for f in validation[-config.decision_states:]]
 try:
  base['semantics']=semantic_checks(candidate,states)
  base['decision_sensitivity']=action_sensitivity(current,candidate,states,config)
 except Exception as exc:return {**base,'status':'REJECT_SEMANTICS','reason':type(exc).__name__+': '+str(exc)}
 if not base['decision_sensitivity']['material']:return {**base,'status':'DEFER_ACTION_IRRELEVANT','reason':'predictive improvement without material guarded-action change'}
 return {**base,'status':'AWAIT_PREISSUED_FORECAST_CHECK','reason':'shared-kernel invariants and model-relative action sensitivity passed; broker must check preissued predictive score before adoption'}
