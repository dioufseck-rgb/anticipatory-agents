"""Finite quarterly workload model, NOT DEVS or an event-level queue.
Decisions precede each quarter's random jobs. Exact claims concern this law.
"""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import math
import numpy as np
HOURS=(36,48,60)
DEFERRALS=(0.,.5,1.)
ACTIONS=tuple(product(HOURS,DEFERRALS))
@dataclass(frozen=True)
class Config:
    packet_id:str
    label:str
    due:tuple=(12,12,12,18)
    counts:tuple=(2,7,3,6)
    spread:int=1
    absence:tuple=(0,12,0,0)
    duration:tuple=(3,6)
    p_high_count:float=.5
    p_long:float=.5
    p_failure:float=.25
    feedback_unit:int=6
    initial_maintenance:int=6
    initial_repairs:int=0
    overtime_limit:int=24
    regular_hours:int=48
    labor:float=65.
    delay:float=35.
    open_maintenance:float=18.
    terminal_maintenance:float=110.
    terminal_repair:float=240.
def settings():
    return {'V201':Config('V201','easy_slack',due=(6,6,6,6),counts=(1,1,1,1),absence=(0,0,0,0),initial_maintenance=0,p_failure=.1),'V202':Config('V202','seasonal_absence'),'V203':Config('V203','variable_feedback',due=(12,18,12,18),counts=(3,5,7,3),spread=3,absence=(0,0,12,0),p_failure=.5),'V204':Config('V204','deterministic_seasonal',spread=0,p_long=0,p_failure=0)}
def initial(c):return (c.initial_repairs,c.initial_maintenance,c.overtime_limit)
def legal_actions(c,s):return tuple(a for a in ACTIONS if max(0,a[0]-c.regular_hours)<=s[2])
def shocks(c):
    out=[]
    for hi,long,failed in product((0,1),repeat=3):
        p=(c.p_high_count if hi else 1-c.p_high_count)*(c.p_long if long else 1-c.p_long)*(c.p_failure if failed else 1-c.p_failure)
        if p:out.append(((hi,long,failed),p))
    return tuple(out)
def step(c,q,s,a,z):
    """Opening repairs, booked maintenance, then new jobs share capacity.
    Half-quarter charge for new unserved work is inventory delay, not queue time.
    """
    r,m,b=s;h,d=a;hi,long,failed=z
    if a not in legal_actions(c,s):raise ValueError('unauthorized action')
    capacity=max(0,h-c.absence[q]);ro=min(r,capacity);capacity-=ro
    due=m+c.due[q];book=math.floor(due*(1-d));pm=min(book,capacity);capacity-=pm
    n=max(0,c.counts[q]+(c.spread if hi else -c.spread));unit=c.duration[long]
    corr=math.ceil(m/c.feedback_unit) if failed else 0
    incoming=(n+corr)*unit;done=min(incoming,capacity)
    rr=r-ro+incoming-done;mm=due-pm;bb=b-max(0,h-c.regular_hours)
    parts={'labor':h*c.labor,'delay':((r-ro)+.5*(incoming-done))*c.delay,'open_maintenance':mm*c.open_maintenance,'terminal':0.}
    if q==3:parts['terminal']=mm*c.terminal_maintenance+rr*c.terminal_repair
    row=dict(quarter=q+1,opening_repair_hours=r,opening_overdue_maintenance_hours=m,technician_hours=h,deferral_fraction=d,staff_absence_hours=c.absence[q],new_due_hours=c.due[q],maintenance_hours_booked=book,maintenance_hours_completed=pm,ordinary_jobs=n,ordinary_repair_hours=n*unit,corrective_jobs=corr,corrective_repair_hours=corr*unit,opening_repair_hours_completed=ro,new_repair_hours_completed=done,closing_repair_hours=rr,closing_overdue_maintenance_hours=mm,remaining_overtime_hours=bb,cost_components=parts)
    return (rr,mm,bb),sum(parts.values()),row
def reference_step(c,q,s,a,z):
    """Independent unit-by-unit ledger; never calls step."""
    r,m,b=s;h,d=a;ot=max(h-c.regular_hours,0)
    if ot>b:raise ValueError('overtime exceeded')
    cap=max(h-c.absence[q],0);used=0;old=r
    while old and used<cap:old-=1;used+=1
    stock=m+c.due[q];request=int(stock*(1-d));pm=0
    while pm<request and used<cap:pm+=1;used+=1
    stock-=pm;n=max(0,c.counts[q]+(-c.spread,c.spread)[z[0]]);unit=c.duration[z[1]];corr=0
    if z[2]:
        for _ in range(0,m,c.feedback_unit):corr+=1
    new=(n+corr)*unit
    while new and used<cap:new-=1;used+=1
    cost=h*c.labor+(old+.5*new)*c.delay+stock*c.open_maintenance
    if q==3:cost+=stock*c.terminal_maintenance+(old+new)*c.terminal_repair
    return (old+new,stock,b-ot),cost
def plan_dict(a):return {'quarters':[dict(technician_hours=int(h),deferral_fraction=float(d)) for h,d in a]}
def actions_from_plan(p):return tuple((x['technician_hours'],x['deferral_fraction']) for x in p['quarters'])
def fixed_plan(h=48,d=.5):return tuple((h,d) for _ in range(4))
def all_plans(c,constant=False):
    choices=(tuple([a]*4) for a in ACTIONS) if constant else product(ACTIONS,repeat=4)
    return tuple(p for p in choices if sum(max(0,h-c.regular_hours) for h,d in p)<=c.overtime_limit)
def future_tapes(c):
    law=shocks(c);indices=list(product(range(len(law)),repeat=4))
    p=np.array([math.prod(law[i][1] for i in t) for t in indices])
    return np.array([[law[i][0] for i in t] for t in indices],dtype=np.int64),p
def vector_costs(c,plans,tapes):
    """Array implementation independent of scalar resource ledger."""
    plans=np.asarray(plans,float);n,s=len(plans),len(tapes)
    r=np.full((n,s),c.initial_repairs,dtype=float);m=np.full((n,s),c.initial_maintenance,dtype=float);cost=np.zeros((n,s))
    for q in range(4):
        h=plans[:,q,0,None];d=plans[:,q,1,None];cap=np.maximum(h-c.absence[q],0)
        rd=np.minimum(r,cap);cap=cap-rd;book=np.floor((m+c.due[q])*(1-d));pd=np.minimum(book,cap);cap=cap-pd
        count=np.maximum(0,c.counts[q]+np.where(tapes[None,:,q,0],c.spread,-c.spread));unit=np.take(c.duration,tapes[None,:,q,1])
        corr=np.where(tapes[None,:,q,2],np.ceil(m/c.feedback_unit),0)*unit;incoming=count*unit+corr;left=np.maximum(incoming-cap,0)
        r=r-rd+left;m=m+c.due[q]-pd
        cost+=h*c.labor+((r-left)+.5*left)*c.delay+m*c.open_maintenance
    return cost+c.terminal_maintenance*m+c.terminal_repair*r
def best_fixed(c,constant=False):
    tapes,p=future_tapes(c);plans=all_plans(c,constant);best=(float('inf'),None)
    for begin in range(0,len(plans),64):
        batch=plans[begin:begin+64];values=vector_costs(c,batch,tapes)@p;j=int(np.argmin(values))
        if values[j]<best[0]-1e-8:best=(float(values[j]),batch[j])
    return dict(cost=best[0],plan=best[1],plans_evaluated=len(plans),method='exhaustive exact finite-law expectation')
class Adaptive:
    """State observed BEFORE each quarter's shock; no future tape argument."""
    def __init__(self,c):self.config=c;self.actions={};self.law=shocks(c);self.value=lru_cache(None)(self._value)
    def _value(self,q,s):
        if q==4:return 0.
        best=(float('inf'),None)
        for a in legal_actions(self.config,s):
            total=0.
            for z,p in self.law:
                nxt,cost,_=step(self.config,q,s,a,z);total+=p*(cost+self.value(q+1,nxt))
            if total<best[0]-1e-8:best=(total,a)
        self.actions[(q,s)]=best[1];return best[0]
    def choose(self,q,s):self.value(q,s);return self.actions[(q,s)]
def policy_distribution(c,choose):
    """Independent forward occupancy recursion with exact cost moments."""
    states={initial(c):(1.,0.,0.)};choices=[];components={k:0. for k in ('labor','delay','open_maintenance','terminal')}
    for q in range(4):
        nxt={};selected={}
        for s,(mass,first,second) in states.items():
            a=choose(q,s);selected[(s,a)]=mass
            for z,p in shocks(c):
                ns,x,row=step(c,q,s,a,z);old=nxt.get(ns,(0.,0.,0.))
                nxt[ns]=(old[0]+mass*p,old[1]+p*(first+x*mass),old[2]+p*(second+2*x*first+x*x*mass))
                for k,v in row['cost_components'].items():components[k]+=mass*p*v
        choices.append([dict(state=list(s),action=list(a),probability=v) for (s,a),v in selected.items()]);states=nxt
    mean=sum(v[1] for v in states.values());second=sum(v[2] for v in states.values())
    return dict(mean=mean,sd=math.sqrt(max(0,second-mean*mean)),components=components,total_probability=sum(v[0] for v in states.values()),choices=choices,final_states=len(states))
def rollout(c,choose,tape):
    s=initial(c);total=0.;rows=[];actions=[]
    for q,z in enumerate(tape):
        a=choose(q,s);actions.append(a);s,x,row=step(c,q,s,a,z);total+=x;rows.append(row)
    return dict(cost=total,records=rows,actions=actions,state=s)
def simple_policy(c):
    def choose(q,s):
        mean_duration=(1-c.p_long)*c.duration[0]+c.p_long*c.duration[1]
        count=(1-c.p_high_count)*max(0,c.counts[q]-c.spread)+c.p_high_count*max(0,c.counts[q]+c.spread)
        target=s[0]+s[1]+c.due[q]+(count+c.p_failure*math.ceil(s[1]/c.feedback_unit))*mean_duration+c.absence[q]
        legal=legal_actions(c,s);h=next((h for h in HOURS if h>=target and (h,0.) in legal),max(a[0] for a in legal))
        return (h,0.)
    return choose
def myopic_policy(c):
    def choose(q,s):return min(legal_actions(c,s),key=lambda a:sum(p*step(c,q,s,a,z)[1] for z,p in shocks(c)))
    return choose
def best_average(c):
    """Enumerate plans using deterministic expected-work balances only."""
    plans=all_plans(c);arr=np.array(plans);r=np.full(len(plans),c.initial_repairs,dtype=float);m=np.full(len(plans),c.initial_maintenance,dtype=float);cost=np.zeros(len(plans))
    unit=(1-c.p_long)*c.duration[0]+c.p_long*c.duration[1]
    for q in range(4):
        h=arr[:,q,0];d=arr[:,q,1];cap=np.maximum(0,h-c.absence[q]);rd=np.minimum(r,cap);cap-=rd
        pm=np.minimum(np.floor((m+c.due[q])*(1-d)),cap);cap-=pm
        count=(1-c.p_high_count)*max(0,c.counts[q]-c.spread)+c.p_high_count*max(0,c.counts[q]+c.spread)
        incoming=(count+c.p_failure*np.ceil(m/c.feedback_unit))*unit
        left=np.maximum(0,incoming-cap);r=r-rd+left;m=m+c.due[q]-pm
        cost+=h*c.labor+((r-left)+.5*left)*c.delay+m*c.open_maintenance
    cost+=m*c.terminal_maintenance+r*c.terminal_repair;j=int(np.argmin(cost))
    return dict(plan=plans[j],predicted_cost=float(cost[j]),method='exhaustive plan search on deterministic expected-work balances; evaluated afterwards in true stochastic law')
