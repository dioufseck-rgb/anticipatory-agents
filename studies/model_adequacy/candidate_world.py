"""Native hazard-AST substitution; extends the frozen calendar/queue kernel.

This is not an independently implemented simulator. Paired checks qualify the
hazard substitution and shared semantics, not real-world predictive validity.
"""
from copy import deepcopy
from pypdevs.simulator import Simulator
from studies.depot2_rebuild.world import DepotWorld
from studies.depot2_rebuild.independent import _u
from .contracts import validate_model,eval_hazard

class CandidateWorld(DepotWorld):
 def __init__(self,snapshot,action,model,seed):
  self.model=validate_model(model)
  law=deepcopy(model['law']);law.update(failure_rate=0.,failure_extra=0.)
  super().__init__(snapshot,action,law,seed)
 def intTransition(self):
  s=self.state
  if s['pending'] is not None:
   s['action']=s['pending'];s['pending']=None;s['quota']=s['action'][1];return s
  old=s['now'];t=self._next();dt=t-old
  for job in s['jobs']:
   if job['remaining']>1e-7:
    rate={'pm':.1,'repair':8.,'corrective':12.}[job['kind']]
    s['delay']+=rate*(max(0.,t-job['due'])-max(0.,old-job['due']))
  active=self._active_job()
  if active is not None and self._open(old):
   amount=min(active['remaining'],self.speed*dt);active['remaining']-=amount
   s['productive_work']+=amount;s['busy_hours']+=dt
  s['now']=t
  if active is not None and active['remaining']<=1e-7:
   active['remaining']=0.;done=deepcopy(active);done['time']=t;done.pop('last_failure_week',None)
   s['completions'].append(done);s['active']=None
  while s['arrival_index']<len(self.tape) and self.tape[s['arrival_index']]['release']<=t+1e-7:
   job=deepcopy(self.tape[s['arrival_index']]);s['jobs'].append(job)
   event=deepcopy(job);event.pop('last_failure_week',None);s['arrivals'].append(event);s['arrival_index']+=1
  day=s['failure_day']
  if day<7 and abs(t-(self.base+12.+24.*day))<1e-6:
   for job in list(s['jobs']):
    if job['kind']!='pm' or job['remaining']<=1e-7 or job['due']>=t or job.get('last_failure_week',-1)==self.week:continue
    age=(t-job['due'])/24.;s['pm_exposure']+=age
    probability=eval_hazard(self.model['hazard'],age)
    if float(_u(self.seed,self.week,50,int(job['id'])+day*10000001))<probability:
     job['last_failure_week']=self.week
     corr=dict(id=int(2000000000+self.week*10000000+job['id']*8+day),kind='corrective',job_type='ordinary',release=t,due=t+12.,work=4.,remaining=4.,start=None,last_failure_week=-1,source_id=job['id'])
     s['jobs'].append(corr);event=deepcopy(corr);event.pop('last_failure_week',None)
     s['arrivals'].append(event);s['incident']+=200.
   s['failure_day']+=1
  if t>=self.end-1e-7:s['finished']=True
  else:self._dispatch()
  return s

def step(state,action,model,seed):
 root=CandidateWorld(state,action,model,seed)
 sim=Simulator(root);sim.setClassicDEVS(False);sim.loglevel=None
 sim.setTerminationCondition(lambda clock,obj:obj.state['finished']);sim.simulate()
 return root.result()
