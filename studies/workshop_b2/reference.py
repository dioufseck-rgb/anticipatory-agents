"""Native autonomous atomic DEVS reference for the coupled workshop.

The wrapper initializes a snapshot and pending intervention, then runs the
engine. All actions and phase changes occur in internal transitions. The two
machines share technician capacity inside one atomic state (not a port network).
"""
from copy import deepcopy
from math import inf
from pypdevs.DEVS import AtomicDEVS
from pypdevs.simulator import Simulator


class Workshop(AtomicDEVS):
    def __init__(self, snapshot, action, until, outcomes):
        super().__init__('workshop')
        if until < snapshot['now']: raise ValueError('time reversal')
        self.state={'plant':deepcopy(snapshot), 'pending':action, 'finished':False}
        self.until=until
        self.outcomes=outcomes

    def timeAdvance(self):
        if self.state['finished']:return inf
        if self.state['pending'] is not None:return 0.0
        deadlines=[m['end'] for m in self.state['plant']['machines'] if m['end'] is not None]
        return min([self.until]+deadlines)-self.state['plant']['now']

    def outputFnc(self):
        return {}

    def intTransition(self):
        s=deepcopy(self.state['plant'])
        if self.state['pending'] is not None:
            a=self.state['pending']; self.state['pending']=None
            if len(a) not in (2,3) or a[0] not in ('start','inspect'):raise ValueError('action')
            if not isinstance(a[1],int) or a[1] not in (0,1):raise ValueError('machine')
            m=s['machines'][a[1]]
            if any(x['phase'] in ('setup','inspect') for x in s['machines']):raise ValueError('technician busy')
            if a[0]=='start':
                if len(a)!=3 or a[2] not in s['jobs']:raise ValueError('job')
                j=a[2]
                if m['phase']!='idle' or j in s['done'] or any(x['job']==j for x in s['machines']):raise ValueError('locked')
                if s['jobs'][j]['release']>s['now']:raise ValueError('unreleased')
                m.update(job=j,phase='setup',end=s['now']+s['jobs'][j]['setup'],inspections=0)
            else:
                if len(a)!=2 or m['phase']!='await_inspection':raise ValueError('not ready')
                m.update(phase='inspect',end=s['now']+s['jobs'][m['job']]['inspect'])
            self.state['plant']=s
            # The observation barrier still runs, including when until == now.
            return self.state
        t=s['now']+self.timeAdvance();s['now']=t
        # Process the entire simultaneous completion bag before returning control.
        for m in s['machines']:
            if m['end']!=t:continue
            j=m['job'];p=s['jobs'][j]
            if m['phase']=='setup':m.update(phase='process',end=t+p['process'])
            elif m['phase'] in ('process','rework'):m.update(phase='await_inspection',end=None)
            elif m['phase']=='inspect':
                m['inspections']+=1
                if m['inspections']==1 and self.outcomes.get(j,'pass')=='fail':
                    m.update(phase='rework',end=t+p['rework'])
                else:
                    s['done'][j]=t
                    m.update(job=None,phase='idle',end=None,inspections=0)
        self.state['finished']=t==self.until
        self.state['plant']=s
        return self.state


def advance(snapshot, action, until, outcomes):
    root=Workshop(snapshot,action,until,outcomes)
    sim=Simulator(root);sim.setClassicDEVS(False)
    sim.loglevel=None
    sim.setTerminationCondition(lambda clock, model:model.state['finished'])
    sim.simulate()
    return deepcopy(root.state['plant'])
