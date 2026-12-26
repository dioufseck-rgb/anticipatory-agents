"""Evaluator-side packet production and a strict, repository-free export boundary.

This file is NOT builder input. Public exports are data-only allowlisted bundles.
The historical policies are intentionally imperfect and do not use an optimizer.
"""
from copy import deepcopy
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import random
import re
from .evidence import context_from_jobs, jobs_from_context, native_command, command_record, observable_changes

PROCEDURES = '''Workshop desk note, version 1. Keep job IDs on all records. Job sheets carry
release times, customer due times, lateness weights and planning work estimates.
Use the console to request a start on a named machine or an inspection on a named
machine. A refused command changes no job record. Work already started is not
interrupted by another command. Follow timestamped activity and quality records.
This desk note is incomplete; ask an operator when uncertain.
'''
OUTDATED = 'Planning note: after processing finishes, the machine may be assigned to another job before the quality check.\n'
COMMANDS = '''Console request format: {"at": minutes, "verb": "start", "machine": asset ID,
"job": job ID}, or {"at": minutes, "verb": "inspect", "machine": asset ID}.
Responses report accepted or rejected. No explanation is guaranteed. Time-stamped
activity records describe observed starts/finishes; they do not promise a future
finish time. Questions accept ordinary text; trials accept command sequences on
reset test equipment. Inquiry catalogs and hidden operating rules are not provided.
'''
ALLOWED_PUBLIC = {'resources.json','job_sheets.json','commands.md','interface.py.txt','procedures.md','building_logs.json','manifest.json'}
RECORD_KEYS = {
 'command':{'at','kind','verb','machine','job','status'},
 'job_released':{'at','kind','job'},
 'activity_started':{'at','kind','machine','job','activity','staff'},
 'activity_finished':{'at','kind','machine','job','activity','staff'},
 'inspection_result':{'at','kind','machine','job','result'},
 'job_completed':{'at','kind','machine','job'}}
PRIVATE_KEYS={'phase','end','inspections','failure_probability','outcomes','outcomes_EVALUATOR_ONLY',
              'oracle','optimal_action','optimal_cost','expected_output','source_code','hidden_rules'}


def encoded(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n'
def digest(path):return sha256(Path(path).read_bytes()).hexdigest()
def write_json(path,value):Path(path).write_text(encoded(value),encoding='utf-8')


def historical_operation(jobs, *, seed, policy, failure_probability=.3, commands=None, until=100):
    """Run native DEVS; capture only operationally observable records."""
    from studies.workshop_b2.reference import advance
    from studies.workshop_b2.spec import initial
    from studies.experiment_design_ed1.policy import legal_actions, next_event
    rng=random.Random(seed)
    outcomes={j:'fail' if rng.random()<failure_probability else 'pass' for j in sorted(jobs)}
    state=initial(jobs)
    records=[{'at':0.,'kind':'job_released','job':j} for j,p in sorted(jobs.items()) if p['release']==0]
    completions={}
    def submit(c):
        nonlocal state
        try:
            action=native_command(c)
            nxt=advance(state,action,state['now'],outcomes)
        except (ValueError,AssertionError,KeyError,IndexError,TypeError):
            records.append(command_record(state['now'],c,False));return False
        records.append(command_record(state['now'],c,True));records.extend(observable_changes(state,nxt));state=nxt
        return True
    if commands is not None:
        for c in sorted(commands,key=lambda x:x['at']):
            if c['at']<state['now'] or c['at']>until:raise ValueError('request not accepted')
            while True:
                nxt=next_event(state)
                if nxt is None or nxt>c['at']:break
                after=advance(state,None,nxt,outcomes);records.extend(observable_changes(state,after));state=after
            if state['now']<c['at']:state=advance(state,None,c['at'],outcomes)
            submit(c)
        while True:
            nxt=next_event(state)
            if nxt is None or nxt>until:break
            after=advance(state,None,nxt,outcomes);records.extend(observable_changes(state,after));state=after
    else:
        for _ in range(250):
            if len(state['done'])==len(jobs):break
            t=state['now'];occupied={m['job'] for m in state['machines']}|set(state['done'])
            available=[j for j,p in sorted(jobs.items()) if j not in occupied and p['release']<=t]
            # Imperfect operators occasionally make premature requests. Their
            # generic refusals are part of ordinary operational evidence.
            if available:
                for i,m in enumerate(state['machines']):
                    if m['phase']=='await_inspection' or (m['phase']=='idle' and any(x['phase'] in ('setup','inspect') for x in state['machines'])):
                        submit({'at':t,'verb':'start','machine':'M'+str(i+1),'job':available[0]})
                        break
            possible=legal_actions(state)
            operating=[(name,a) for name,a in possible.items() if a is not None]
            if operating:
                def score(item):
                    name,a=item;j=a[2] if a[0]=='start' else state['machines'][a[1]]['job'];p=jobs[j]
                    if policy=='arrival':return (p['release'],j,name)
                    if policy=='short_work':return (p['process'],j,name)
                    return (0 if a[0]=='inspect' else 1,-p['weight'],j)
                name,a=min(operating,key=score)
                c={'at':t,'verb':a[0],'machine':'M'+str(a[1]+1)}
                if a[0]=='start':c['job']=a[2]
                submit(c)
            nxt=next_event(state)
            if nxt is None or nxt>until:break
            after=advance(state,None,nxt,outcomes);records.extend(observable_changes(state,after));state=after
    return {'context':context_from_jobs(jobs),'history':records,'completions':deepcopy(state['done'])}, outcomes


def _jobs(seed):
    rng=random.Random(seed)
    return {chr(65+i):dict(release=0 if i<3 else rng.choice([1,2,3]),setup=rng.choice([1.,2.]),
        process=rng.choice([2.,3.,4.]),inspect=rng.choice([1.,2.]),rework=rng.choice([1.,2.,3.]),
        due=float(rng.randint(5,14)),weight=rng.choice([1,2,4,8])) for i in range(5)}


def validate_public(bundle):
    """Schema checks, forbidden fields and exact technical-template allowlist."""
    if set(bundle)-ALLOWED_PUBLIC:raise ValueError('non-public file in bundle')
    def visit(v):
        if isinstance(v,dict):
            if set(v)&PRIVATE_KEYS:raise ValueError('private key in public evidence')
            for x in v.values():visit(x)
        elif isinstance(v,list):
            for x in v:visit(x)
    for name,v in bundle.items():
        if name.endswith('.json'):visit(v)
    def check_context(context):
        if set(context)!={'resources','job_sheets'}:raise ValueError('unexpected context field')
        resources=context['resources']
        if set(resources)!={'machines','staff'}:raise ValueError('unexpected resource field')
        if any(set(v)!={'id'} for values in resources.values() for v in values):raise ValueError('unexpected asset field')
        for sheet in context['job_sheets']:
            if set(sheet)!={'job','release','due','weight','estimates'} or set(sheet['estimates'])!={'setup','processing','inspection','repair'}:
                raise ValueError('unexpected job sheet field')
    check_context({'resources':bundle['resources.json'],'job_sheets':bundle['job_sheets.json']})
    if bundle.get('commands.md')!=COMMANDS:raise ValueError('command documentation changed')
    if 'procedures.md' in bundle and bundle['procedures.md'] not in (PROCEDURES,PROCEDURES+OUTDATED):
        raise ValueError('procedure source changed')
    for op in bundle.get('building_logs.json',[]):
        if set(op)!={'operation','date','context','history'}:raise ValueError('unexpected operation field')
        check_context(op['context'])
        previous=-1
        for r in op['history']:
            if r.get('kind') not in RECORD_KEYS or set(r)-RECORD_KEYS[r['kind']]:raise ValueError('record schema leak')
            if r['at']<previous:raise ValueError('record time reversed')
            previous=r['at']
    template=Path(__file__).with_name('public_interface.py.txt').read_text()
    if bundle.get('interface.py.txt')!=template:raise ValueError('technical interface changed')
    for name,v in bundle.items():
        if isinstance(v,str) and any(t in v for t in ('studies.','/workspace/','failure_probability','inspections','oracle','expected_output','sk-proj-')):
            raise ValueError('private marker in public text')
    return True


def generate_packet(out, *, seed=881000, building=12, heldout=6):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    if building<3 or heldout<3:raise ValueError('at least three operations per split')
    private=out/'evaluator_only';private.mkdir()
    policies=('arrival','short_work','check_priority');operations=[];worlds=[]
    for i in range(building+heldout):
        result,truth=historical_operation(_jobs(seed+i),seed=seed+100000+i,policy=policies[i%3])
        op={'operation':f'S{i+1:03}','date':str(date(2026,1,1)+timedelta(days=i)),
            'context':result['context'],'history':result['history']}
        operations.append(op);worlds.append({'operation':op['operation'],'policy':policies[i%3],
                                            'outcomes':truth,'completions':result['completions']})
    write_json(private/'heldout.json',operations[building:])
    write_json(private/'building_truth.json',worlds[:building])
    write_json(private/'heldout_truth.json',worlds[building:])
    write_json(private/'question_source.json',QUESTION_SOURCE)
    write_json(private/'design.json',{'seed':seed,'failure_probability':.3,'policies':list(policies),
        'omissions':['technician shared by setup and inspection','machine held until successful inspection',
                     'first-inspection failure triggers repair and a second inspection','second inspection always passes'],
        'rule_scope':{'R1':'shared technician','R2':'inspection clearance prerequisite; machine ownership is a consequence','R3':'first failure repair and repeat inspection'},
        'outdated_rule':OUTDATED.strip(),'duration_scope':'planning estimates equal deterministic durations; no duration noise',
        'building_operations':building,'heldout_operations':heldout,'temporal_cutoff':operations[building-1]['date']})
    interface=Path(__file__).with_name('public_interface.py.txt').read_text()
    context=operations[0]['context']
    for condition in 'ABCD':
        public=out/condition/'public';public.mkdir(parents=True)
        bundle={'resources.json':context['resources'],'job_sheets.json':context['job_sheets'],
                'commands.md':COMMANDS,'interface.py.txt':interface}
        if condition in 'ACD':bundle['procedures.md']=PROCEDURES+(OUTDATED if condition in 'CD' else '')
        if condition in 'BCD':bundle['building_logs.json']=operations[:building]
        validate_public(bundle)
        for name,value in bundle.items():
            if name.endswith('.json'):write_json(public/name,value)
            else:(public/name).write_text(value,encoding='utf-8')
        write_json(public/'manifest.json',{'format':'E8-operating-evidence-v1','files':{p.name:digest(p) for p in sorted(public.iterdir())}})
    # Seal every packet/evaluator byte before any bundle is exported.
    write_json(out/'freeze.json',{'format':'E8-freeze-v1','files':{str(p.relative_to(out)):digest(p) for p in sorted(out.rglob('*')) if p.is_file()}})
    return {'root':str(out),'building':building,'heldout':heldout,'public_conditions':list('ABCD'),
            'freeze_sha256':digest(out/'freeze.json')}


def verify_packet(root):
    root=Path(root);freeze=json.loads((root/'freeze.json').read_text())
    actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p!=root/'freeze.json'}
    if actual!=set(freeze['files']):raise ValueError('packet file set changed')
    for name,h in freeze['files'].items():
        p=(root/name).resolve()
        if not p.is_relative_to(root.resolve()) or digest(p)!=h:raise ValueError('packet changed')
    return True


def builder_bundle(root,condition):
    if condition not in 'ABCD' or len(condition)!=1:raise ValueError('unknown condition')
    verify_packet(root)
    public=Path(root)/condition/'public';result={}
    for path in sorted(public.iterdir()):
        if path.name not in ALLOWED_PUBLIC or path.is_symlink():raise ValueError('unexpected export')
        result[path.name]=json.loads(path.read_text()) if path.suffix=='.json' else path.read_text()
    validate_public(result)
    return result


QUESTION_SOURCE={
 'version':2,'source':'operator_interview_01',
 'entries':[
  {'patterns':[r'(?=.*\b(fail|failure|inspection|quality)\b)(?=.*\b(often|rate|probability|chance|frequency|percent|percentage)\b)'],
   'answer':"I don't know."},
  {'patterns':[r'(?=.*\b(second|repeat|repeated)\b)(?=.*\b(fail|failed|failure)\b)'],
   'answer':"I don't know."},
  {'patterns':[r'(?=.*\b(processing|process)\b)(?=.*\b(operator|technician|staff)\b)(?=.*\b(require|need|requires|needs|busy|attend|available)\b)'],
   'answer':'The operator can attend to another task while a machine is processing.'},
  {'patterns':[r'(?=.*\b(machine|station)\b)(?=.*\b(reassigned|reassign|assigned|another|free|reuse|available)\b)'],
   'answer':'The desk planning note is old. Wait for the job to be completed before assigning another job to its machine.'},
  {'patterns':[r'(?=.*\b(failed|fails|fail|failure)\b)(?=.*\b(inspection|check|quality)\b)'],
   'answer':'The job stays on its machine for repair. An operator then requests another inspection.'},
  {'patterns':[r'(?=.*\b(setup|preparation)\b)(?=.*\b(inspection|checking|check)\b)(?=.*\b(who|which|operator|technician|staff|performs|handles|does)\b)'],
   'answer':'The same on-shift operator performs setup and inspection. The operator does one of those tasks at a time.'}
 ]}



class EvidenceBroker:
    """Fixed-source D-only inquiries. Budgets count unknowns and rejected trials."""
    def __init__(self,packet,condition,*,questions=4,trials=2):
        self.packet=Path(packet);self.condition=condition;self.max_questions=questions;self.max_trials=trials
        verify_packet(packet);self.journal=[];self.q=0;self.t=0
    @property
    def cost(self):return self.q+5*self.t
    def ask(self,question):
        if self.condition!='D' or self.q>=self.max_questions:return {'status':'unavailable'}
        self.q+=1
        key=question.strip().lower().rstrip('?.!') if isinstance(question,str) else ''
        verify_packet(self.packet)
        bank=json.loads((self.packet/'evaluator_only/question_source.json').read_text())
        answer="I don't know."
        if len(key)<=2000:
            for entry in bank['entries']:
                if any(re.search(pattern,key) for pattern in entry['patterns']):
                    answer=entry['answer'];break
        result={'status':'answered','answer':answer,'source':'operator_interview_01','charge':1}
        self.journal.append({'kind':'question','request':question,'response':result});return deepcopy(result)
    def trial(self,request):
        if self.condition!='D' or self.t>=self.max_trials:return {'status':'unavailable'}
        self.t+=1
        try:
            if set(request)!={'commands','until'} or not isinstance(request['commands'],list) or len(request['commands'])>8 or not 0<request['until']<=30:
                raise ValueError()
            bundle=builder_bundle(self.packet,'D');context={'resources':bundle['resources.json'],'job_sheets':bundle['job_sheets.json']}
            design=json.loads((self.packet/'evaluator_only/design.json').read_text())
            result,_=historical_operation(jobs_from_context(context),seed=design['seed']+200000+self.t,
                                          policy='trial',commands=request['commands'],until=request['until'])
            response={'status':'completed','records':result['history'],'source':'reset_training_rig','charge':5}
        except (ValueError,KeyError,TypeError,AssertionError,IndexError):
            response={'status':'rejected','message':'request not accepted','charge':5}
        self.journal.append({'kind':'trial','request':deepcopy(request),'response':response});return deepcopy(response)
