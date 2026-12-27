"""JSON capability broker with prequential candidate locking and shadow checks.

The future hosted agent receives serialized public packets and two named broker
operations only. No file, shell, network or evaluator-config tool is exposed.
This is an interface boundary, not an OS sandbox for arbitrary Python plugins.
"""
from copy import deepcopy
from dataclasses import asdict
import json,math
from .contracts import digest,make_packet,public_frame,public_state,validate_frame,validate_model,validate_proposal
from .qualification import GateConfig,qualify

class Ledger:
 def __init__(self):self.events=[]
 def append(self,event,week,**fields):
  row={'sequence':len(self.events),'week':int(week),'event':event,'previous':self.events[-1]['hash'] if self.events else None,**deepcopy(fields)}
  row['hash']=digest(row);self.events.append(row);return deepcopy(row)
 def verify(self):
  prev=None
  for i,row in enumerate(self.events):
   body={k:v for k,v in row.items() if k!='hash'}
   if row['sequence']!=i or row['previous']!=prev or digest(body)!=row['hash']:raise ValueError('Ledger discontinuity')
   prev=row['hash']
  return True

def forecast(model,state,action,n=8):
 from .candidate_world import step
 names=('ordinary_count','corrective_count','productive_work','end_jobs','cost')
 samples=[]
 for seed in range(1630000,1630000+n):
  _,r=step(state,action,model,seed);samples.append({k:float(r[k]) for k in names})
 return {'model_hash':digest(model),'before_hash':digest(state),'action':list(action),'issued_at_week':state['week'],
  'samples':samples,'candidate_native_weeks':n,'summary':{k:{'mean':sum(s[k] for s in samples)/n,'variance':sum((s[k]-sum(t[k] for t in samples)/n)**2 for s in samples)/max(1,n-1)} for k in names}}

def forecast_score(receipts,frames):
 if len(receipts)!=len(frames):raise ValueError('Forecast/outcome count mismatch')
 total=0.;terms=0
 floors={'ordinary_count':1.,'corrective_count':1.,'productive_work':4.,'end_jobs':1.,'cost':10000.}
 for receipt,frame in zip(receipts,frames):
  if receipt['issued_at_week']!=frame['record']['week'] or receipt['before_hash']!=digest(frame['before']) or receipt['action']!=frame['action']:raise ValueError('Forecast not issued from prior public state')
  for k,stats in receipt['summary'].items():
   total+=(frame['record'][k]-stats['mean'])**2/floors[k];terms+=1
 return total/max(1,terms)

class AdequacyBroker:
 def __init__(self,state,frames,current_model,config=GateConfig()):
  self.state=public_state(state);self.frames=deepcopy(frames);self.model=validate_model(current_model);self.config=config
  make_packet(self.state,self.frames,self.model)
  self.pending=None;self.preissued=None;self.revision_count=0;self.ledger=Ledger();self.completed_qualifications=[]
  self.ledger.append('INITIALIZE',self.state['week'],model_hash=digest(self.model),evidence_hash=digest(self.frames),config=asdict(config))
 def packet(self):return json.loads(json.dumps(make_packet(self.state,self.frames,self.model),allow_nan=False))
 def request(self,operation,payload):
  if operation=='request_public_window':
   if not isinstance(payload,dict) or set(payload)!={'start_week','end_week'}:raise ValueError('Closed evidence request')
   a,b=payload['start_week'],payload['end_week']
   if isinstance(a,bool) or isinstance(b,bool) or not isinstance(a,int) or not isinstance(b,int) or not 0<=a<=b<self.state['week']:raise ValueError('Window is not available')
   return deepcopy([f for f in self.frames if a<=f['record']['week']<=b])
  if operation=='submit_proposal':return self.submit(payload)
  raise PermissionError('Capability unavailable: '+str(operation))
 def submit(self,proposal):
  p=validate_proposal(proposal,self.packet());week=self.state['week']
  self.ledger.append('PROPOSAL',week,proposal=p)
  if p['intent']!='revise':
   result={'status':{'continue':'CONTINUE','investigate':'INVESTIGATE_PUBLIC_EVIDENCE','fallback':'FALLBACK'}[p['intent']]}
   if p['intent']=='fallback':
    result['action']=[48,4]
    if self.pending:self.ledger.append('CANCEL_PENDING',week,reason='fallback requested');self.pending=None
   self.ledger.append('DISPOSITION',week,**result);return result
  if self.preissued is not None:raise ValueError('Cannot revise after issuing this week forecast')
  if self.revision_count>=12:raise ValueError('Per-case revision budget exhausted')
  self.revision_count+=1
  if self.pending:self.ledger.append('CANCEL_PENDING',week,reason='new committed candidate; validation restarts')
  self.pending={'candidate':deepcopy(p['candidate_model']),'incumbent':deepcopy(self.model),'locked_at_week':week,
    'candidate_hash':digest(p['candidate_model']),'training':deepcopy(self.frames),'training_hash':digest(self.frames),
    'validation':[],'forecasts':[]}
  self.ledger.append('CANDIDATE_LOCKED',week,candidate_hash=self.pending['candidate_hash'],training_hash=self.pending['training_hash'],
      training_record_ids=[f['record_id'] for f in self.frames],validation_records_required=self.config.validation_records)
  return {'status':'LOCKED_PENDING_VALIDATION','locked_at_week':week,'candidate_hash':self.pending['candidate_hash'],
          'earliest_qualification_week':week+self.config.validation_records}
 def before_action(self,action):
  from studies.depot2_rebuild.planner import legal_candidates
  if tuple(action) not in legal_candidates(self.state,True):raise ValueError('Common guard/authority violation')
  if self.preissued is not None:raise ValueError('Duplicate pre-outcome forecast')
  row={'before':deepcopy(self.state),'action':list(action),'models':None}
  if self.pending:
   row['models']=[forecast(m,self.state,action,self.config.decision_futures) for m in (self.pending['incumbent'],self.pending['candidate'])]
   self.ledger.append('FORECAST_ISSUED',self.state['week'],candidate_hash=self.pending['candidate_hash'],forecasts=row['models'])
  self.preissued=row
 def observe(self,after,record):
  if self.preissued is None:raise ValueError('Outcome arrived before pre-outcome forecast/commitment')
  issued=self.preissued;frame=public_frame(issued['before'],issued['action'],record,after);validate_frame(frame)
  if frame['record']['week']!=self.state['week']:raise ValueError('Out-of-order delivery')
  self.frames.append(frame);self.state=public_state(after);self.preissued=None
  self.ledger.append('OBSERVATION',self.state['week'],record_id=frame['record_id'],frame_hash=digest(frame))
  if self.pending:
   self.pending['validation'].append(frame);self.pending['forecasts'].append(issued['models'])
   if len(self.pending['validation'])>=self.config.validation_records:return self._qualify_pending()
  return None
 def _qualify_pending(self):
  p=self.pending
  if digest(self.model)!=digest(p['incumbent']):raise ValueError('Incumbent changed during validation')
  for pair in p['forecasts']:
   if pair is None or [x['model_hash'] for x in pair]!=[digest(p['incumbent']),p['candidate_hash']]:raise ValueError('Forecast model changed after commitment')
  if digest(p['candidate'])!=p['candidate_hash'] or digest(p['training'])!=p['training_hash']:raise ValueError('Locked candidate/training changed')
  if any(f['available_at_week']>p['locked_at_week'] for f in p['training']):raise ValueError('Future proposal evidence')
  if any(f['record']['week']<p['locked_at_week'] for f in p['validation']):raise ValueError('Validation predates candidate lock')
  result=qualify(p['incumbent'],p['candidate'],p['training']+p['validation'],self.state['week'],self.config,lock_week=p['locked_at_week'],candidate_hash=p['candidate_hash'])
  old=forecast_score([x[0] for x in p['forecasts']],p['validation']);new=forecast_score([x[1] for x in p['forecasts']],p['validation'])
  result.update(proposal_locked_at_week=p['locked_at_week'],prequential_validation=True,
      preissued_current_score=old,preissued_candidate_score=new,
      score_note='Squared point-forecast error with fixed field scales; variance cannot lower the score. Engineering gate, not a calibrated probability or causal benefit estimate.')
  if result['status']=='AWAIT_PREISSUED_FORECAST_CHECK':
   required=0. if result['hazard_changed'] else self.config.minimum_forecast_improvement
   if old-new<required:result.update(status='REJECT_PREQUENTIAL',reason='preissued aggregate forecast improvement requirement not met')
   else:result.update(status='QUALIFIED_FOR_BOUNDED_ADOPTION',reason='prequential predictive gate, shared-kernel invariants and model-relative action sensitivity passed; operating benefit unproven')
  if result['status']=='QUALIFIED_FOR_BOUNDED_ADOPTION':
   self.model=deepcopy(p['candidate']);self.ledger.append('ADOPT_MODEL',self.state['week'],model_hash=digest(self.model),realized_value_claimed=False)
  else:self.ledger.append('RETAIN_MODEL',self.state['week'],reason=result['status'])
  self.completed_qualifications.append(result);self.ledger.append('QUALIFICATION',self.state['week'],receipt=result)
  self.pending=None;return deepcopy(result)

def call_endpoint(endpoint,broker):
 """Serialize across the boundary; never pass broker/evaluator objects."""
 request=json.dumps(broker.packet(),sort_keys=True,allow_nan=False)
 response=endpoint(request)
 if not isinstance(response,str):raise TypeError('Endpoint returns JSON text only')
 return broker.request('submit_proposal',json.loads(response))
