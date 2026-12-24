"""Behavioral admission and independent held-out diagnostics."""
from copy import deepcopy
import random
from . import oracle
from .spec import fixture, initial, check


def public_cases():
    s=fixture()
    busy=oracle.advance(s,('start',0,'A'),0,{})
    processing=oracle.advance(s,('start',0,'A'),2,{})
    one=oracle.advance(s,('start',0,'A'),1,{})
    both=oracle.advance(one,('start',1,'B'),2,{})
    ready=oracle.advance(both,None,5,{})
    return [
        ('setup',s,('start',0,'A'),0,{},False),
        ('technician_exclusion',busy,('start',1,'B'),0,{},True),
        ('processing_retains_machine',processing,('start',0,'C'),2,{},True),
        ('unreleased',s,('start',0,'C'),0,{},True),
        ('mid_processing',processing,None,5,{},False),
        ('simultaneous_completions',both,None,5,{},False),
        ('inspection_failure',ready,('inspect',0),6,{'A':'fail'},False),
        ('successful_release',ready,('inspect',0),6,{},False),
        ('inspection_prerequisite',one,('inspect',0),1,{},True)]


def assess(predict, cases):
    rows=[]
    for name,state,action,until,outcomes,reject in cases:
        before=deepcopy(state)
        try:
            got=predict(state,action,until,outcomes)
            check(got)
            ok=not reject and got==oracle.advance(before,action,until,outcomes) and state==before
            rows.append({'name':name,'pass':ok,'error':None})
        except ValueError:
            rows.append({'name':name,'pass':reject and state==before,'error':'ValueError'})
        except Exception as exc:
            rows.append({'name':name,'pass':False,'error':type(exc).__name__})
    return {'pass':all(r['pass'] for r in rows),'checks':rows}


def hidden_cases(seed=482103, episodes=40):
    rng=random.Random(seed);cases=[]
    for episode in range(episodes):
        jobs={j:dict(release=rng.randint(0,3),setup=rng.randint(1,3),process=rng.randint(1,5),inspect=rng.randint(1,2),rework=rng.randint(1,4),due=rng.randint(8,18),weight=rng.choice([1,2,5])) for j in 'ABCD'}
        s=initial(jobs);outcomes={j:rng.choice(['pass','fail']) for j in jobs}
        for step in range(24):
            actions=oracle.legal(s)
            action=rng.choice(actions+[None])
            until=s['now']+rng.choice([0.5,1,2,4])
            cases.append((f'{episode}/{step}',deepcopy(s),action,until,outcomes,False))
            s=oracle.advance(s,action,until,outcomes)
            if len(s['done'])==len(jobs):break
    return cases


def mutant(name):
    """Deliberate mechanism defects, not independently built LLM artifacts."""
    def predict(state,action,until,outcomes):
        s=deepcopy(state);o=deepcopy(outcomes)
        if name=='restart_processing':
            for m in s['machines']:
                if m['phase']=='process':m['end']=s['now']+s['jobs'][m['job']]['process']
        if name=='ignore_rework':o={}
        if name=='ignore_action':action=None
        result=oracle.advance(s,action,until,o)
        if name=='early_release':
            for m in result['machines']:
                if m['phase']=='await_inspection':
                    result['done'][m['job']]=until;m.update(job=None,phase='idle',end=None,inspections=0)
        if name=='free_technician_early':
            for m in result['machines']:
                if m['phase']=='setup':m.update(phase='process',end=until+result['jobs'][m['job']]['process'])
        if name=='lose_simultaneous_event':
            due=[i for i,m in enumerate(state['machines']) if m['end']==until]
            if len(due)>1:result['machines'][due[-1]]=deepcopy(state['machines'][due[-1]])
        return result
    return predict


MUTANTS=['restart_processing','ignore_rework','ignore_action','early_release','free_technician_early','lose_simultaneous_event']
