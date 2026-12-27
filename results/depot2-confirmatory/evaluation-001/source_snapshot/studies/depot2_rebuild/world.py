"""Native PythonPDEVS world reconstructed from reports, not recovered code."""
from copy import deepcopy
import math
from pypdevs.DEVS import AtomicDEVS
from pypdevs.simulator import Simulator
from .independent import ACTIONS, law_array, _arrivals, _speed, _u, unpack

def default_law():
    return dict(arrival_rate=4.5,productivity=1.,productivity_cv=.15,failure_rate=.01,failure_extra=0.,new_type_share=0.,ordinary_work_mean=4.,new_work_mean=10.,seasonality=[.75,1.,1.25,1.])

def initial_state(week=0):return dict(week=int(week),jobs=[],active=None,cost=0.)

def current_law(condition,week,onset=48):
    law=default_law()
    if condition not in ('no_change','workload','capacity','failure','failure_mechanism','new_type'):raise ValueError('Unknown evaluator condition')
    if week>=onset:
        if condition=='workload':law['arrival_rate']=6.5
        elif condition=='capacity':law['productivity']=.7
        elif condition in ('failure','failure_mechanism'):law['failure_extra']=.35
        elif condition=='new_type':law['new_type_share']=.4
    return law

def public_state(state):
    result=deepcopy(state)
    for job in result['jobs']:job.pop('last_failure_week',None)
    return result

def clone(state):return deepcopy(state)
def _rate(kind):return {'pm':.1,'repair':8.,'corrective':12.}[kind]

class DepotWorld(AtomicDEVS):
    """Weekly native segment; completion derives from remaining work, not replay."""
    def __init__(self,snapshot,action,law,seed):
        super().__init__('depot')
        if tuple(action) not in ACTIONS:raise ValueError('Unauthorized action')
        self.command=self.addInPort('command')
        self.week=int(snapshot['week']);self.base=self.week*168.;self.end=self.base+168.
        self.law=deepcopy(law);self.seed=int(seed);a=law_array(law)
        self.tape=unpack(_arrivals(a,self.seed,self.week));self.speed=float(_speed(a,self.seed,self.week))
        self.state=dict(now=self.base,jobs=deepcopy(snapshot['jobs']),active=snapshot.get('active'),pending=tuple(action),action=None,quota=0,arrival_index=0,failure_day=0,finished=False,delay=0.,incident=0.,productive_work=0.,busy_hours=0.,pm_exposure=0.,arrivals=[],completions=[])
        self.initial_cost=float(snapshot.get('cost',0.))

    def _open(self,t):
        rel=round(t-self.base,6);day=int(math.floor((rel+1e-8)/24.))
        return day<int(self.state['action'][0]//8) and rel-day*24.<8.-1e-8

    def _active_job(self):
        aid=self.state['active']
        return None if aid is None else next(j for j in self.state['jobs'] if j['id']==aid)

    def _next(self):
        s=self.state;t=s['now']
        if s['pending'] is not None:return t
        nxt=self.end
        if s['arrival_index']<len(self.tape):nxt=min(nxt,self.tape[s['arrival_index']]['release'])
        if s['failure_day']<7:nxt=min(nxt,self.base+12.+24.*s['failure_day'])
        for day in range(s['action'][0]//8):
            for z in (0.,8.):
                event=self.base+day*24.+z
                if event>t+1e-7:nxt=min(nxt,event)
        active=self._active_job()
        if active is not None and self._open(t):
            finish=math.ceil((t+active['remaining']/self.speed-1e-10)*1e6)/1e6
            if finish<=t+1e-8:finish=t+1e-6
            nxt=min(nxt,finish)
        return nxt

    def timeAdvance(self):return math.inf if self.state['finished'] else round(max(0.,self._next()-self.state['now']),6)
    def outputFnc(self):return {}

    def extTransition(self,inputs):
        if self.command not in inputs:return self.state
        if self.state['action'] is not None or self.state['now']!=self.base:raise ValueError('Actions require a weekly boundary')
        action=inputs[self.command]
        if isinstance(action,list) and len(action)==1:action=action[0]
        if tuple(action) not in ACTIONS:raise ValueError('Unauthorized action')
        self.state['pending']=tuple(action);return self.state

    def confTransition(self,inputs):
        self.extTransition(inputs);return self.intTransition()

    def _dispatch(self):
        s=self.state;t=s['now']
        if s['active'] is not None or not self._open(t):return
        available=[j for j in s['jobs'] if j['remaining']>1e-7 and j['release']<=t+1e-7]
        pms=[j for j in available if j['kind']=='pm'] if s['quota']>0 else []
        pool=pms or [j for j in available if j['kind']!='pm']
        if not pool:return
        job=min(pool,key=lambda j:j['release'])
        if job['kind']=='pm':s['quota']-=1
        s['active']=job['id']
        if job.get('start') is None:job['start']=t

    def intTransition(self):
        s=self.state
        if s['pending'] is not None:
            s['action']=s['pending'];s['pending']=None;s['quota']=s['action'][1];return s
        old=s['now'];t=self._next();dt=t-old
        for job in s['jobs']:
            if job['remaining']>1e-7:s['delay']+=_rate(job['kind'])*(max(0.,t-job['due'])-max(0.,old-job['due']))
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
                probability=min(.8,self.law['failure_rate']*age+(self.law['failure_extra'] if t-job['due']>=42. else 0.))
                if float(_u(self.seed,self.week,50,int(job['id'])+day*10000001))<probability:
                    job['last_failure_week']=self.week
                    corr=dict(id=int(2000000000+self.week*10000000+job['id']*8+day),kind='corrective',job_type='ordinary',release=t,due=t+12.,work=4.,remaining=4.,start=None,last_failure_week=-1)
                    corr['source_id']=job['id']
                    s['jobs'].append(corr);event=deepcopy(corr);event.pop('last_failure_week',None)
                    s['arrivals'].append(event);s['incident']+=200.
            s['failure_day']+=1
        if t>=self.end-1e-7:s['finished']=True
        else:self._dispatch()
        return s

    def result(self):
        s=self.state
        if not s['finished']:raise RuntimeError('World has not reached observation boundary')
        jobs=[deepcopy(j) for j in s['jobs'] if j['remaining']>1e-7]
        hours=s['action'][0];labor=min(hours,40)*60.+max(0,hours-40)*90.;cost=labor+s['delay']+s['incident']
        state=dict(week=self.week+1,jobs=jobs,active=s['active'],cost=self.initial_cost+cost)
        record=dict(week=self.week,action=list(s['action']),cost=cost,cost_components=dict(labor=labor,delay=s['delay'],incident=s['incident']),arrivals=deepcopy(s['arrivals']),completions=deepcopy(s['completions']),end_jobs=len(jobs),active=s['active'],productive_work=s['productive_work'],busy_hours=s['busy_hours'],pm_exposure=s['pm_exposure'],ordinary_count=sum(j['kind']=='repair' for j in s['arrivals']),corrective_count=sum(j['kind']=='corrective' for j in s['arrivals']))
        return state,record

def step(state,action,law,seed,week=None,native=True):
    if week is not None and int(week)!=state['week']:raise ValueError('Week must match snapshot')
    if not native:
        from .independent import step as reference
        return reference(state,action,law,seed,week)
    root=DepotWorld(state,action,law,seed)
    sim=Simulator(root);sim.setClassicDEVS(False);sim.loglevel=None
    sim.setTerminationCondition(lambda clock,model:model.state['finished']);sim.simulate()
    return root.result()
