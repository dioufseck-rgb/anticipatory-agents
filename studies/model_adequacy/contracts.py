"""Closed JSON contracts for public evidence and constrained executable models."""
from copy import deepcopy
import hashlib,json,math
PUBLIC_STATE_KEYS={'week','jobs','active','cost'}
PUBLIC_JOB_KEYS={'id','kind','job_type','release','due','work','remaining','start','source_id','time'}
PUBLIC_RECORD_KEYS={'week','action','cost','cost_components','arrivals','completions','end_jobs','active','productive_work','busy_hours','pm_exposure','ordinary_count','corrective_count'}
PUBLIC_LAW_KEYS={'arrival_rate','productivity','productivity_cv','new_type_share','ordinary_work_mean','new_work_mean','seasonality'}
PROPOSAL_KEYS={'intent','reason','evidence_record_ids','candidate_model'}
INTENTS={'continue','investigate','revise','fallback'}

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def finite(x,name):
 if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x):raise ValueError('Finite numeric value required: '+name)
 return float(x)

def validate_hazard(node,depth=0):
 if depth>12 or not isinstance(node,dict):raise ValueError('Invalid AST/depth')
 if set(node)=={'var'}:
  if node['var']!='age_days':raise ValueError('Unavailable hazard variable')
  return 1
 if set(node)=={'const'}:
  if abs(finite(node['const'],'AST constant'))>1e6:raise ValueError('AST constant bound')
  return 1
 if set(node)!={'op','args'} or node['op'] not in ('add','mul','min','max','ge'):raise ValueError('Unsupported AST operator or fields')
 args=node['args']
 if not isinstance(args,list) or len(args)!=2:raise ValueError('Binary AST operator required')
 count=1+sum(validate_hazard(x,depth+1) for x in args)
 if count>128:raise ValueError('AST node budget exceeded')
 return count

def eval_hazard(node,age_days):
 def walk(n):
  if 'const' in n:return float(n['const'])
  if 'var' in n:return float(age_days)
  a,b=(walk(x) for x in n['args'])
  return {'add':lambda:a+b,'mul':lambda:a*b,'min':lambda:min(a,b),'max':lambda:max(a,b),'ge':lambda:float(a>=b)}[n['op']]()
 value=walk(node)
 if not math.isfinite(value):raise ValueError('Nonfinite hazard output')
 return min(.8,max(0.,value))

def validate_model(model):
 if not isinstance(model,dict) or set(model)!={'schema','law','hazard','evidence_record_ids'}:raise ValueError('Closed model contract violated')
 if model['schema']!='depot-hazard-ast-v1':raise ValueError('Unknown model schema')
 law=model['law']
 if not isinstance(law,dict) or set(law)!=PUBLIC_LAW_KEYS:raise ValueError('Model scalar contract')
 bounds={'arrival_rate':(0,30),'productivity':(.1,3),'productivity_cv':(0,1),'new_type_share':(0,1),'ordinary_work_mean':(.1,50),'new_work_mean':(.1,50)}
 for name,(lo,hi) in bounds.items():
  if not lo<=finite(law[name],name)<=hi:raise ValueError('Model parameter outside envelope: '+name)
 if not isinstance(law['seasonality'],list) or len(law['seasonality'])!=4:raise ValueError('Four supplied seasonal phases required')
 for x in law['seasonality']:
  if not .1<=finite(x,'seasonality')<=5:raise ValueError('Invalid seasonal multiplier')
 validate_hazard(model['hazard'])
 ids=model['evidence_record_ids']
 if not isinstance(ids,list) or any(not isinstance(x,str) for x in ids) or len(ids)!=len(set(ids)):raise ValueError('Unique evidence IDs required')
 for age in (0,.01,.5,1,1.75,2,7,30,365):eval_hazard(model['hazard'],age)
 return deepcopy(model)

def linear_model(law,evidence_record_ids=()):
 return validate_model({'schema':'depot-hazard-ast-v1','law':{k:deepcopy(law[k]) for k in PUBLIC_LAW_KEYS},'hazard':{'op':'mul','args':[{'const':float(law['failure_rate'])},{'var':'age_days'}]},'evidence_record_ids':list(evidence_record_ids)})

def public_job(job):return {k:deepcopy(v) for k,v in job.items() if k in PUBLIC_JOB_KEYS}
def public_state(state):
 from .public_schema import state as check
 out={'week':state['week'],'jobs':[public_job(j) for j in state['jobs']],'active':state['active'],'cost':state['cost']}
 check(out);return out
def public_record(record):
 out={k:deepcopy(record[k]) for k in PUBLIC_RECORD_KEYS}
 for key in ('arrivals','completions'):out[key]=[public_job(j) for j in record[key]]
 out['cost_components']={k:deepcopy(record['cost_components'][k]) for k in ('labor','delay','incident')}
 from .public_schema import record as check
 check(out);return out

def public_frame(before,action,record,after):
 if int(record['week'])!=int(before['week']) or int(after['week'])!=int(before['week'])+1:raise ValueError('Frame chronology mismatch')
 return {'record_id':f"record-{int(record['week']):04d}",'available_at_week':int(after['week']),'before':public_state(before),'action':list(action),'record':public_record(record),'after':public_state(after)}

def validate_frame(frame):
 if set(frame)!={'record_id','available_at_week','before','action','record','after'}:raise ValueError('Frame contains extra fields')
 from .public_schema import integer
 integer(frame['available_at_week'],'availability')
 before,after,record=frame['before'],frame['after'],frame['record']
 from .public_schema import state as check_state,record as check_record
 check_state(before);check_state(after);check_record(record)
 if set(before)!=PUBLIC_STATE_KEYS or set(after)!=PUBLIC_STATE_KEYS:raise ValueError('Nonpublic state')
 if set(record)!=PUBLIC_RECORD_KEYS:raise ValueError('Nonpublic record')
 for state in (before,after):
  for job in state['jobs']:
   if set(job)-PUBLIC_JOB_KEYS:raise ValueError('Nonpublic job state')
 for key in ('arrivals','completions'):
  for job in record[key]:
   if set(job)-PUBLIC_JOB_KEYS:raise ValueError('Nonpublic event')
 week=int(before['week'])
 if frame['record_id']!=f'record-{week:04d}' or record['week']!=week or after['week']!=week+1 or frame['available_at_week']!=week+1:raise ValueError('Frame availability/chronology mismatch')
 if record['end_jobs']!=len(after['jobs']) or record['active']!=after['active']:raise ValueError('Inconsistent public boundary state')
 if not math.isclose(after['cost']-before['cost'],record['cost'],abs_tol=1e-5):raise ValueError('Inconsistent accrued cost')
 if frame['action']!=record['action']:raise ValueError('Inconsistent public action')
 return frame

def make_packet(state,frames,current_model):
 week=int(state['week']);ids=[];last=-1
 for frame in frames:
  validate_frame(frame)
  if frame['available_at_week']>week:raise ValueError('Future record unavailable')
  if frame['record']['week']<=last:raise ValueError('Evidence must be strictly chronological')
  last=frame['record']['week'];ids.append(frame['record_id'])
 if frames and frames[-1]['after']!=public_state(state):raise ValueError('Current state differs from delivered evidence')
 if len(ids)!=len(set(ids)):raise ValueError('Duplicate evidence')
 if any(i not in ids for i in current_model['evidence_record_ids']):raise ValueError('Current model cites unavailable evidence')
 return {'schema':'adequacy-public-packet-v1','decision_week':week,'state':public_state(state),'evidence':deepcopy(frames),'current_model':validate_model(current_model),'authority':{'hours':[32,40,48],'preventive_quotas':[0,2,4],'opening_preventive_backlog_requires_quota':4,'fallback_action':[48,4]},'allowed_operations':['request_public_window','submit_proposal'],'disclosure':'Supplied depot vocabulary and seasonal structure; no private evaluator access.'}

def validate_proposal(proposal,packet):
 if not isinstance(proposal,dict) or set(proposal)!=PROPOSAL_KEYS:raise ValueError('Closed proposal contract violated')
 if not isinstance(proposal['intent'],str) or proposal['intent'] not in INTENTS:raise ValueError('Unknown intent')
 if not isinstance(proposal['reason'],str) or len(proposal['reason'])>4000:raise ValueError('Reason bound')
 known={f['record_id'] for f in packet['evidence']};ids=proposal['evidence_record_ids']
 if not isinstance(ids,list) or any(not isinstance(x,str) or x not in known for x in ids):raise ValueError('Unobserved evidence citation')
 if proposal['candidate_model'] is not None:
  validate_model(proposal['candidate_model'])
  if any(x not in known for x in proposal['candidate_model']['evidence_record_ids']):raise ValueError('Candidate uses unavailable evidence')
 if proposal['intent']=='revise' and proposal['candidate_model'] is None:raise ValueError('Revision needs a candidate')
 return deepcopy(proposal)


def repair_kind(current,candidate):
 def shape(node):
  if 'const' in node:return {'const':'scalar'}
  if 'var' in node:return node
  return {'op':node['op'],'args':[shape(x) for x in node['args']]}
 if current['law']==candidate['law'] and current['hazard']==candidate['hazard']:return 'unchanged'
 if shape(current['hazard'])!=shape(candidate['hazard']):return 'structural_hazard_revision'
 return 'parameter_repair'
