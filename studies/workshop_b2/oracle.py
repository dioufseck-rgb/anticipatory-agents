"""Independent calendar oracle. Does not import the DEVS reference or its rules."""
from copy import deepcopy


def legal(s):
    if any(m['phase'] in ('setup','inspect') for m in s['machines']):return []
    occupied={m['job'] for m in s['machines']}|set(s['done'])
    actions=[]
    for i,m in enumerate(s['machines']):
        if m['phase']=='await_inspection':actions.append(('inspect',i))
        if m['phase']=='idle':
            actions += [('start',i,j) for j,p in s['jobs'].items() if j not in occupied and p['release']<=s['now']]
    return actions


def advance(snapshot, action, until, outcomes):
    s=deepcopy(snapshot)
    if until<s['now']:raise ValueError('time reversal')
    if action is not None:
        if tuple(action) not in legal(s):raise ValueError('illegal intervention')
        m=s['machines'][action[1]]
        if action[0]=='start':
            m['job']=action[2];m['inspections']=0;m['phase']='setup'
            m['end']=s['now']+s['jobs'][m['job']]['setup']
        else:
            m['phase']='inspect';m['end']=s['now']+s['jobs'][m['job']]['inspect']
    while True:
        calendar=sorted((m['end'],i) for i,m in enumerate(s['machines']) if m['end'] is not None)
        if not calendar or calendar[0][0]>until:break
        at=calendar[0][0]
        due=[i for t,i in calendar if t==at]
        s['now']=at
        for i in due:
            m=s['machines'][i];j=m['job'];p=s['jobs'][j]
            phase=m['phase']
            m['end']=None
            if phase=='setup':
                m['phase']='process';m['end']=at+p['process']
            elif phase in ('process','rework'):m['phase']='await_inspection'
            elif phase=='inspect':
                attempt=m['inspections']+1
                if attempt==1 and outcomes.get(j,'pass')=='fail':
                    m['phase']='rework';m['end']=at+p['rework'];m['inspections']=attempt
                else:
                    s['done'][j]=at
                    s['machines'][i]={'job':None,'phase':'idle','end':None,'inspections':0}
    s['now']=until
    return s
