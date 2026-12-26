"""EVALUATOR ONLY. Scripted controls, never exported to a builder.

These mechanisms are hand-supplied qualification fixtures, not models learned
from evidence. The public forecast entry point consumes operating records only.
Private adapters exist solely for offline diagnostic evaluation.
"""
from copy import deepcopy
from itertools import product
from math import inf
from pypdevs.DEVS import AtomicDEVS
from pypdevs.simulator import Simulator
from studies.workshop_b2.spec import initial

ACTIVITY = {'setup':'setup','process':'processing','inspect':'inspection','rework':'repair'}
PHASE = {v:k for k,v in ACTIVITY.items()}
HYPOTHESES = ('H0','H1','H2','H3','H4')


def jobs_from_context(context):
    return {j['job']:dict(release=j['release'], due=j['due'], weight=j['weight'],
        setup=j['estimates']['setup'],process=j['estimates']['processing'],
        inspect=j['estimates']['inspection'],rework=j['estimates']['repair'])
        for j in context['job_sheets']}


def context_from_jobs(jobs):
    return {'resources':{'machines':[{'id':'M1'},{'id':'M2'}],'staff':[{'id':'T1'}]},
        'job_sheets':[{'job':j,'release':v['release'],'due':v['due'],'weight':v['weight'],
         'estimates':{ACTIVITY[k]:v[k] for k in ACTIVITY}} for j,v in sorted(jobs.items())]}


def legal(snapshot, hypothesis='H0'):
    occupied_tech=('setup','inspect','process') if hypothesis=='H4' else ('setup','inspect')
    if hypothesis!='H1' and any(m['phase'] in occupied_tech for m in snapshot['machines']):return []
    active={m['job'] for m in snapshot['machines']}|set(snapshot['done'])
    result=[]
    for i,m in enumerate(snapshot['machines']):
        if m['phase']=='await_inspection':result.append(('inspect',i))
        if m['phase']=='idle':
            result.extend(('start',i,j) for j,p in sorted(snapshot['jobs'].items())
                          if j not in active and p['release']<=snapshot['now'])
    return result


class _FixtureAtomic(AtomicDEVS):
    """Actual transitions, not a precomputed schedule replay."""
    def __init__(self,snapshot,action,until,outcomes,hypothesis):
        super().__init__('private_fixture')
        self.state={'plant':deepcopy(snapshot),'pending':action,'finished':False}
        self.until=until;self.outcomes=outcomes;self.hypothesis=hypothesis
        if until<snapshot['now']:raise ValueError('invalid intervention')
    def timeAdvance(self):
        if self.state['finished']:return inf
        if self.state['pending'] is not None:return 0.
        return min([self.until]+[m['end'] for m in self.state['plant']['machines'] if m['end'] is not None])-self.state['plant']['now']
    def outputFnc(self):return {}
    def intTransition(self):
        s=deepcopy(self.state['plant']);h=self.hypothesis
        if self.state['pending'] is not None:
            a=tuple(self.state['pending']);self.state['pending']=None
            if a not in legal(s,h):raise ValueError('invalid intervention')
            m=s['machines'][a[1]]
            if a[0]=='start':m.update(job=a[2],phase='setup',end=s['now']+s['jobs'][a[2]]['setup'],inspections=0)
            else:m.update(phase='inspect',end=s['now']+s['jobs'][m['job']]['inspect'])
        else:
            t=s['now']+self.timeAdvance();s['now']=t
            for m in s['machines']:
                if m['end']!=t:continue
                j=m['job'];p=s['jobs'][j]
                if m['phase']=='setup':m.update(phase='process',end=t+p['process'])
                elif m['phase'] in ('process','rework'):
                    if h=='H2' and m['phase']=='process':
                        s['done'][j]=t;m.update(job=None,phase='idle',end=None,inspections=0)
                    else:m.update(phase='await_inspection',end=None)
                elif m['phase']=='inspect':
                    m['inspections']+=1
                    if h!='H3' and m['inspections']==1 and self.outcomes.get(j,'pass')=='fail':m.update(phase='rework',end=t+p['rework'])
                    else:
                        s['done'][j]=t;m.update(job=None,phase='idle',end=None,inspections=0)
            self.state['finished']=t==self.until
        self.state['plant']=s;return self.state


def native_advance(snapshot,action,until,outcomes,hypothesis='H0'):
    root=_FixtureAtomic(snapshot,action,until,outcomes,hypothesis)
    sim=Simulator(root);sim.setClassicDEVS(False);sim.loglevel=None
    sim.setTerminationCondition(lambda clock,model:model.state['finished'])
    sim.simulate();return deepcopy(root.state['plant'])


def reconstruct(context,history):
    """Assimilate observed activities, never accept a hidden plant snapshot."""
    s=initial(jobs_from_context(context))
    for r in history:
        s['now']=max(s['now'],r['at'])
        if r['kind']=='job_completed':
            s['done'][r['job']]=r['at']
            for m in s['machines']:
                if m['job']==r['job']:m.update(job=None,phase='idle',end=None,inspections=0)
        elif r['kind'] in ('activity_started','activity_finished','inspection_result'):
            i=int(r['machine'][1:])-1;m=s['machines'][i];j=r['job']
            if r['kind']=='activity_started':
                phase=PHASE[r['activity']]
                if m['job']!=j:m['inspections']=0
                m.update(job=j,phase=phase,end=r['at']+s['jobs'][j][phase])
            elif r['kind']=='activity_finished':m.update(job=j,phase='await_inspection',end=None)
            elif r['result']=='fail':m['inspections']+=1
    if any(m['end'] is not None and m['end']<s['now'] for m in s['machines']):
        raise ValueError('incomplete operating history')
    return s


def transition_records(before,after):
    records=[];t=after['now']
    for i,(b,a) in enumerate(zip(before['machines'],after['machines'])):
        machine=f'M{i+1}'
        if b['phase'] in ACTIVITY and b['end']==t:
            records.append(dict(at=t,kind='activity_finished',machine=machine,job=b['job'],activity=ACTIVITY[b['phase']],staff=['T1'] if b['phase'] in ('setup','inspect') else []))
            if b['phase']=='inspect':records.append(dict(at=t,kind='inspection_result',machine=machine,job=b['job'],result='fail' if a['phase']=='rework' else 'pass'))
        if a['phase'] in ACTIVITY and (a['phase']!=b['phase'] or a['job']!=b['job']):
            records.append(dict(at=t,kind='activity_started',machine=machine,job=a['job'],activity=ACTIVITY[a['phase']],staff=['T1'] if a['phase'] in ('setup','inspect') else []))
        if b['job'] is not None and b['job'] in after['done'] and b['job'] not in before['done']:
            records.append(dict(at=t,kind='job_completed',machine=machine,job=b['job']))
    return records


def ledger_simulate(context,history,commands,until,outcomes,hypothesis='H0',advance_fn=None):
    advance = (lambda s,a,t,o:native_advance(s,a,t,o,hypothesis)) if advance_fn is None else advance_fn
    s=reconstruct(context,history);events=[]
    if until<s['now']:raise ValueError('invalid request')
    commands=sorted(deepcopy(commands),key=lambda c:c['at'])
    if any(c['at']<s['now'] or c['at']>until for c in commands):raise ValueError('invalid request')
    released={r['job'] for r in history if r['kind']=='job_released'}
    todo=list(commands)
    while True:
        times=[until]+[m['end'] for m in s['machines'] if m['end'] is not None]
        if todo:times.append(todo[0]['at'])
        times += [p['release'] for j,p in s['jobs'].items() if j not in released and p['release']>=s['now']]
        t=min(times)
        after=advance(s,None,t,outcomes);events.extend(transition_records(s,after));s=after
        for j,p in sorted(s['jobs'].items()):
            if j not in released and p['release']<=t:
                events.append(dict(at=t,kind='job_released',job=j));released.add(j)
        while todo and todo[0]['at']==t:
            c=todo.pop(0);i=int(c['machine'][1:])-1
            a=('start',i,c['job']) if c['verb']=='start' else ('inspect',i)
            rec={**c,'kind':'command'}
            try:after=advance(s,a,t,outcomes)
            except ValueError:events.append({**rec,'status':'rejected'})
            else:
                events.append({**rec,'status':'accepted'});events.extend(transition_records(s,after));s=after
        if t==until:break
    return dict(events=events,completions=deepcopy(s['done']),snapshot_PRIVATE=s)


class FixtureModel:
    def __init__(self,hypothesis='H0',failure_probability=.3):
        if hypothesis not in HYPOTHESES:raise ValueError('unknown fixture')
        self.hypothesis=hypothesis
        self.failure_probability=0. if hypothesis=='H3' else failure_probability
    def legal(self,snapshot):return legal(snapshot,self.hypothesis)
    def advance(self,snapshot,action,until,outcomes):return native_advance(snapshot,action,until,outcomes,self.hypothesis)
    def forecast(self,request):
        context=request['context'];history=request['history'];s=reconstruct(context,history)
        resolved={r['job'] for r in history if r['kind']=='inspection_result'}
        future=sorted(set(s['jobs'])-set(s['done'])-resolved)
        if len(future)>8:raise ValueError('fixture branch limit')
        past={r['job']:r['result'] for r in history if r['kind']=='inspection_result'}
        scenarios=[];p=self.failure_probability
        for bits in product((False,True),repeat=len(future)):
            probability=1.;outcomes=dict(past)
            for j,failed in zip(future,bits):
                probability*=p if failed else 1-p;outcomes[j]='fail' if failed else 'pass'
            if not probability:continue
            got=ledger_simulate(context,history,request['commands'],request['until'],outcomes,self.hypothesis)
            scenarios.append(dict(probability=probability,events=got['events'],completions=got['completions']))
        return {'scenarios':scenarios}
