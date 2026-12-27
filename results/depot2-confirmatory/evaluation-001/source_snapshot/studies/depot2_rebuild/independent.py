"""Independent, Numba-accelerated event simulator for the reconstructed depot.

No provider access. The native PythonPDEVS world does not call these transitions.
Random tape construction is deliberately shared to permit paired checking.
"""
from __future__ import annotations
import math
import numpy as np
from numba import njit

KINDS = ('pm','repair','corrective')
TYPES = ('PM','ordinary','new')
# id,kind,type,release,due,work,remaining,start,last_failure_week
FIELDS = ('id','kind','job_type','release','due','work','remaining','start','last_failure_week')
ACTIONS = [(h,q) for h in (32,40,48) for q in (0,2,4)]

@njit(cache=True)
def _u(seed,week,channel,item=0):
    # Counter-keyed SplitMix64 finalizer. This is a simulation stream, not a
    # security primitive; distinct fields are combined before nonlinear mixing.
    x=(np.uint64(seed)*np.uint64(0x9E3779B97F4A7C15) ^
       np.uint64(week)*np.uint64(0xD1B54A32D192ED03) ^
       np.uint64(channel)*np.uint64(0x94D049BB133111EB) ^
       np.uint64(item)*np.uint64(0xBF58476D1CE4E5B9))
    x=(x^(x>>np.uint64(30)))*np.uint64(0xBF58476D1CE4E5B9)
    x=(x^(x>>np.uint64(27)))*np.uint64(0x94D049BB133111EB)
    x=x^(x>>np.uint64(31))
    return (float(x>>np.uint64(11))+.5)/9007199254740992.

@njit(cache=True)
def _arrivals(law,seed,week):
    lam=law[0]*law[6+week%4]
    p=math.exp(-lam); c=p; u=_u(seed,week,1); n=0
    while u>c and n<1000:
        n+=1; p*=lam/n; c+=p
    arr=np.zeros((n+2,9),np.float64)
    base=week*168.
    for j in range(2):
        arr[j]=np.array([1000000+2*week+j,0,0,base,base+120,6,6,-1,-1],np.float64)
    for j in range(n):
        t=round(_u(seed,week,2,j)*168.,6)+base
        new=_u(seed,week,3,j)<law[5]
        w=law[11] if new else (2.+2.*min(2,int(_u(seed,week,4,j)*3)))*law[10]/4.
        arr[j+2]=np.array([100000000+1000*week+j,1,2 if new else 1,t,t+24,w,w,-1,-1],np.float64)
    idx=np.argsort(arr[:,3])
    return arr[idx]

@njit(cache=True)
def _speed(law,seed,week):
    sig=math.sqrt(math.log(1.+law[2]*law[2]))
    z=math.sqrt(-2.*math.log(_u(seed,week,16)))*math.cos(2.*math.pi*_u(seed,week,17))
    return law[1]*math.exp(sig*z-.5*sig*sig)

@njit(cache=True)
def _isopen(t,week,hours):
    rel=round(t-week*168.,6)
    day=int(math.floor((rel+1e-8)/24.))
    return day<int(hours//8) and rel-day*24.<8.-1e-8

@njit(cache=True)
def _rate(kind):
    return .1 if kind==0 else (8. if kind==1 else 12.)

@njit(cache=True)
def _dispatch(jobs,n,t,quota):
    chosen=-1; best=1e30
    if quota>0:
        for i in range(n):
            if jobs[i,6]>1e-7 and jobs[i,1]==0 and jobs[i,3]<=t+1e-7 and jobs[i,3]<best:
                chosen=i;best=jobs[i,3]
        if chosen>=0:return chosen,quota-1
    best=1e30
    for i in range(n):
        if jobs[i,6]>1e-7 and jobs[i,1]!=0 and jobs[i,3]<=t+1e-7 and jobs[i,3]<best:
            chosen=i;best=jobs[i,3]
    return chosen,quota

@njit(cache=True)
def _week(start,active_id,law,seed,week,hours,quota):
    arr=_arrivals(law,seed,week)
    pmn=2
    for i in range(len(start)):
        if start[i,1]==0:pmn+=1
    cap=len(start)+len(arr)+pmn+8
    jobs=np.zeros((cap,9)); n=len(start)
    jobs[:n]=start
    added=np.zeros((len(arr)+pmn+8,9));na=0
    completed=np.zeros((cap,10));nc=0
    active=-1
    for i in range(n):
        if jobs[i,0]==active_id:active=i
    base=week*168.;end=base+168.;t=base
    speed=_speed(law,seed,week)
    delay=0.;incident=0.;work=0.;busy=0.;exposure=0.;ac=0;fc=0
    while True:
        # Completion first. Remaining work reaches zero only by service progress.
        if active>=0 and jobs[active,6]<=1e-7:
            jobs[active,6]=0
            completed[nc,:9]=jobs[active];completed[nc,9]=t;nc+=1
            active=-1
        # Arrivals precede opening/dispatch at ties.
        while ac<len(arr) and arr[ac,3]<=t+1e-7:
            jobs[n]=arr[ac];added[na]=arr[ac];n+=1;na+=1;ac+=1
        # One potential incident check per calendar day, at noon.
        if fc<7 and abs(t-(base+12.+24.*fc))<1e-6:
            nn=n
            for i in range(nn):
                if jobs[i,1]==0 and jobs[i,6]>1e-7 and jobs[i,4]<t and jobs[i,8]!=week:
                    age=(t-jobs[i,4])/24.;exposure+=age
                    prob=min(.8,law[3]*age+(law[4] if t-jobs[i,4]>=42. else 0.))
                    mark=_u(seed,week,50,int(jobs[i,0])+fc*10000001)
                    if mark<prob:
                        jobs[i,8]=week
                        row=np.array([2000000000+week*10000000+jobs[i,0]*8+fc,2,1,t,t+12.,4.,4.,-1.,-1.])
                        jobs[n]=row;added[na]=row;n+=1;na+=1;incident+=200.
            fc+=1
        if t>=end-1e-7:break
        opened=_isopen(t,week,hours)
        if active<0 and opened:
            active,quota=_dispatch(jobs,n,t,quota)
            if active>=0 and jobs[active,7]<0:jobs[active,7]=t
        nxt=end
        if ac<len(arr):nxt=min(nxt,arr[ac,3])
        if fc<7:nxt=min(nxt,base+12.+24.*fc)
        # Fixed calendar boundaries, six possible shifts per week.
        for day in range(int(hours//8)):
            for z in (0.,8.):
                ev=base+day*24.+z
                if ev>t+1e-7:nxt=min(nxt,ev)
        if active>=0 and opened:
            finish=t+jobs[active,6]/speed
            # Round upward to the declared microhour clock; no early completion.
            finish=math.ceil((finish-1e-10)*1e6)/1e6
            if finish<=t+1e-8:finish=t+1e-6
            nxt=min(nxt,finish)
        dt=nxt-t
        for i in range(n):
            if jobs[i,6]>1e-7:
                delay+=_rate(int(jobs[i,1]))*(max(0.,nxt-jobs[i,4])-max(0.,t-jobs[i,4]))
        if active>=0 and opened:
            amount=min(jobs[active,6],speed*dt)
            jobs[active,6]-=amount;work+=amount;busy+=dt
        t=nxt
    keep=np.empty((n,9));nk=0
    for i in range(n):
        if jobs[i,6]>1e-7:keep[nk]=jobs[i];nk+=1
    aid=jobs[active,0] if active>=0 else -1.
    labor=min(hours,40)*60.+max(0,hours-40)*90.
    metrics=np.array([labor,delay,incident,work,busy,exposure],np.float64)
    return keep[:nk].copy(),aid,metrics,added[:na].copy(),completed[:nc].copy()

@njit(cache=True)
def _rule(jobs,law,week,params):
    backlog=0.;repairs=0.;pm=0
    for i in range(len(jobs)):
        backlog+=jobs[i,6]
        if jobs[i,1]==0:pm+=1
        else:repairs+=jobs[i,6]
    expected=12.+law[0]*law[6+week%4]*(law[10]*(1.-law[5])+law[11]*law[5])
    required=params[0]*(backlog+expected)/max(.1,law[1])+params[1]
    hours=32 if required<=32. else (40 if required<=40. else 48)
    quota=0 if repairs>params[2] else (4 if pm>0 else 2)
    return hours,quota

@njit(cache=True)
def _heuristic(jobs,law,week):
    work=0.;pm=0
    for i in range(len(jobs)):
        work+=jobs[i,6]
        if jobs[i,1]==0:pm+=1
    expected=12.+law[0]*law[6+week%4]*(law[10]*(1.-law[5])+law[11]*law[5])
    hours=32 if work+expected<25.*law[1] else (40 if work+expected<38.*law[1] else 48)
    return hours,4 if pm else 2

@njit(cache=True)
def _terminal(jobs,law,time):
    total=0.;remaining=0.
    for i in range(len(jobs)):remaining+=jobs[i,6]
    # A declared approximation, not an exact disposal or perfect-information cost.
    for i in range(len(jobs)):
        service=jobs[i,6]/max(.1,law[1])
        total+=60.*service+_rate(int(jobs[i,1]))*service*.5
    return total

@njit(cache=True)
def _forecasts(start,active,law,actions,seeds,horizon,week,continuation,params,safeguard,terminal):
    samples=np.empty((len(actions),len(seeds)))
    for a in range(len(actions)):
        for f in range(len(seeds)):
            jobs=start.copy();aid=active;cost=0.
            for h in range(horizon):
                if h==0:hours,quota=actions[a,0],actions[a,1]
                elif continuation==0:hours,quota=_heuristic(jobs,law,week+h)
                else:hours,quota=_rule(jobs,law,week+h,params)
                if safeguard and h>0:
                    for j in range(len(jobs)):
                        if jobs[j,1]==0:quota=4;break
                jobs,aid,m,_,_=_week(jobs,aid,law,seeds[f],week+h,hours,quota)
                cost+=m[0]+m[1]+m[2]
            if terminal:cost+=_terminal(jobs,law,(week+horizon)*168.)
            samples[a,f]=cost
    return samples

def law_array(law):
    vals=[float(law.get(k,v)) for k,v in [('arrival_rate',4.5),('productivity',1.),('productivity_cv',.15),('failure_rate',.01),('failure_extra',0.),('new_type_share',0.)]]
    vals.extend(law.get('seasonality',[.75,1.,1.25,1.]))
    vals.extend([float(law.get('ordinary_work_mean',4.)),float(law.get('new_work_mean',law.get('ordinary_work_mean',4.)))])
    a=np.asarray(vals,dtype=float)
    if len(a)!=12 or not np.isfinite(a).all() or a[0]<0 or a[0]*max(a[6:10])>100 or a[1]<=0 or a[2]<0 or a[3]<0 or not 0<=a[5]<=1 or a[10]<=0 or a[11]<=0:
        raise ValueError('Invalid model parameters')
    return a

def pack(state):
    rows=[]
    for j in state['jobs']:
        rows.append([j['id'],KINDS.index(j['kind']),TYPES.index(j.get('job_type','PM' if j['kind']=='pm' else 'ordinary')),j['release'],j['due'],j['work'],j['remaining'],-1 if j.get('start') is None else j['start'],j.get('last_failure_week',-1)])
    return np.array(rows,dtype=float).reshape((-1,9))

def unpack(rows):
    out=[]
    for r in rows:
        out.append(dict(id=int(r[0]),kind=KINDS[int(r[1])],job_type=TYPES[int(r[2])],release=float(r[3]),due=float(r[4]),work=float(r[5]),remaining=float(r[6]),start=None if r[7]<0 else float(r[7]),last_failure_week=int(r[8])))
        if int(r[1])==2:
            incident_week=int(r[3]//168.)
            out[-1]['source_id']=int((r[0]-2000000000-incident_week*10000000)//8)
    return out

def _record(state,action,week,metrics,arrivals,completed,jobs,active):
    comps=unpack(completed[:,:9])
    for j,r in zip(comps,completed):j['time']=float(r[9])
    added=unpack(arrivals)
    # Do not expose incident-clock bookkeeping in public event logs.
    for j in added+comps:j.pop('last_failure_week',None)
    return {'week':int(week),'action':list(map(int,action)),'cost':float(sum(metrics[:3])),
      'cost_components':dict(zip(('labor','delay','incident'),map(float,metrics[:3]))),
      'arrivals':added,'completions':comps,'end_jobs':len(jobs),'active':active,
      'productive_work':float(metrics[3]),'busy_hours':float(metrics[4]),'pm_exposure':float(metrics[5]),
      'ordinary_count':sum(j['kind']=='repair' for j in added),'corrective_count':sum(j['kind']=='corrective' for j in added)}

def step(state,action,law,seed,week=None,native=False):
    if native:
        from .world import step as native_step
        return native_step(state,action,law,seed,week,native=True)
    week=int(state['week'] if week is None else week)
    if week!=state['week']:raise ValueError('Week must match snapshot')
    action=tuple(action)
    if action not in ACTIONS:raise ValueError('Unauthorized action')
    start=pack(state);active=-1 if state.get('active') is None else state['active']
    rows,aid,m,arr,done=_week(start,active,law_array(law),int(seed),week,*action)
    jobs=unpack(rows);aid=None if aid<0 else int(aid)
    cost=float(sum(m[:3]));result={'week':week+1,'jobs':jobs,'active':aid,'cost':float(state.get('cost',0.))+cost}
    return result,_record(state,action,week,m,arr,done,jobs,aid)

def forecast_values(state,actions,law,forecast_seeds,horizon,continuation='heuristic',rule_params=(1.2,4,16),safeguard=True,terminal=True):
    if continuation not in ('heuristic','rule','oldheuristic','tunedrule'):raise ValueError('Unknown continuation')
    if not actions or horizon<1 or len(forecast_seeds)<1:raise ValueError('Empty experiment')
    if any(tuple(a) not in ACTIONS for a in actions):raise ValueError('Unauthorized candidate')
    a=np.array(actions,dtype=np.int64);seeds=np.array(forecast_seeds,dtype=np.int64)
    samples=_forecasts(pack(state),-1 if state.get('active') is None else state['active'],law_array(law),a,seeds,int(horizon),int(state['week']),int(continuation in ('rule','tunedrule')),np.array(rule_params,dtype=float),bool(safeguard),bool(terminal))
    return {'values':samples.mean(axis=1).tolist(),'samples':samples.tolist(),'forecast_weeks':len(actions)*len(seeds)*horizon}

def rule_action(state,law,params=(1.2,4,16)):
    return tuple(map(int,_rule(pack(state),law_array(law),state['week'],np.array(params,dtype=float))))

def heuristic_action(state,law):
    return tuple(map(int,_heuristic(pack(state),law_array(law),state['week'])))

def terminal_liability(state,law):
    return float(_terminal(pack(state),law_array(law),state['week']*168.))
