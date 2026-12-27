"""Read-only final trajectory audit, independent of the event engines.

Checks every archived final episode, retaining failed prefixes. No simulation,
provider or network calls. Preparation/development archives have separate audits.
"""
import argparse,gzip,hashlib,json,math,time
from pathlib import Path
FORBIDDEN={'seed','law','laws','condition','onset','change_time','change_label','random_mark','random_marks','last_failure_week','failure_rate','failure_extra','arrival_rate','new_type_share','productivity_cv','true_model'}
REPAIRED={'planner_repaired','model_rule_repaired'}
IMMUTABLE=('id','kind','job_type','release','due','work')

def load(p):return json.loads(Path(p).read_text())
def equal(x,y,label):
    if x!=y:raise AssertionError(label)
def close(x,y,label):
    if not math.isclose(float(x),float(y),abs_tol=1e-5,rel_tol=1e-10):raise AssertionError(f'{label}: {x} != {y}')
def public_keys(x):
    if isinstance(x,dict):
        if FORBIDDEN.intersection(x):raise AssertionError('Forbidden public field')
        for v in x.values():public_keys(v)
    elif isinstance(x,list):
        for v in x:public_keys(v)
def indexed(jobs):
    result={j['id']:j for j in jobs};equal(len(result),len(jobs),'Duplicate job ID');return result

def check_frame(f,previous,known,arm):
    b,a,r=f['before'],f['after'],f['record'];action=tuple(f['action']);week=b['week'];base=week*168.;end=base+168.
    if previous is not None:equal(b,previous,'Snapshot discontinuity')
    equal(r['week'],week,'Record week');equal(a['week'],week+1,'State week');equal(list(action),r['action'],'Record action')
    if action[0] not in (32,40,48) or action[1] not in (0,2,4):raise AssertionError('Unauthorized action')
    public_keys(r);old=indexed(b['jobs']);new=indexed(a['jobs']);arr=indexed(r['arrivals']);done=indexed(r['completions'])
    if set(old)&set(arr) or set(new)&set(done):raise AssertionError('Recreated/duplicated job')
    alljobs={**old,**arr};equal(set(new)|set(done),set(alljobs),'Lost or invented job')
    delay=0.;intervals=[]
    for ident,j in alljobs.items():
        dest=new.get(ident,done.get(ident))
        for k in IMMUTABLE:equal(dest[k],j[k],'Immutable job field '+k)
        if j.get('start') is not None:equal(dest['start'],j['start'],'Changed existing start')
        if dest.get('start') is not None and dest['start']<j['release']-1e-6:raise AssertionError('Started before release')
        if ident in new:
            if not 0<dest['remaining']<=j['remaining']+1e-5:raise AssertionError('Remaining work increased or zero job kept')
            finish=end
        else:
            close(dest['remaining'],0,'Completed remaining');finish=dest['time']
            if dest['start'] is None or not base-1e-6<=finish<=end+1e-6:raise AssertionError('Completion outside segment')
        if dest.get('start') is not None:intervals.append((dest['start'],finish,ident))
        rate={'pm':.1,'repair':8.,'corrective':12.}[j['kind']]
        delay+=rate*(max(0.,finish-j['due'])-max(0.,max(base,j['release'])-j['due']))
    intervals.sort()
    for x,y in zip(intervals,intervals[1:]):
        if x[1]>y[0]+1e-5:raise AssertionError('Overlapping nonpreemptive ownership intervals')
    owner=b.get('active')
    if owner is not None:
        if owner not in old or old[owner]['start'] is None:raise AssertionError('Invalid old owner')
        if owner not in done:equal(a.get('active'),owner,'Unfinished owner preempted')
    active=a.get('active');started=[j['id'] for j in new.values() if j.get('start') is not None]
    equal(started,[] if active is None else [active],'Invalid/excess active ownership')
    for j in arr.values():
        if not base-1e-6<=j['release']<end+1e-6:raise AssertionError('Arrival outside segment')
    close(sum(j['remaining'] for j in old.values())+sum(j['work'] for j in arr.values())-r['productive_work'],sum(j['remaining'] for j in new.values()),'Work conservation')
    if not -1e-8<=r['busy_hours']<=action[0]+1e-5:raise AssertionError('Capacity exceeded')
    if r['busy_hours']==0:close(r['productive_work'],0,'Work with zero busy time')
    equal(r['ordinary_count'],sum(j['kind']=='repair' for j in arr.values()),'Ordinary count')
    corr=[j for j in arr.values() if j['kind']=='corrective'];equal(r['corrective_count'],len(corr),'Corrective count');sources=[]
    for j in corr:
        source=j.get('source_id');sources.append(source)
        if source not in alljobs or alljobs[source]['kind']!='pm':raise AssertionError('Invalid incident source')
        if source in done and done[source]['time']<=j['release']+1e-6:raise AssertionError('Completed PM generated failure')
    equal(len(sources),len(set(sources)),'More than one weekly incident per source')
    close(r['cost_components']['labor'],min(action[0],40)*60+max(0,action[0]-40)*90,'Labor cost')
    close(r['cost_components']['delay'],delay,'Lateness integral')
    close(r['cost_components']['incident'],len(corr)*200,'Incident cost')
    close(r['cost'],sum(r['cost_components'].values()),'Cost components')
    close(a['cost']-b['cost'],r['cost'],'Accumulated cost')
    equal(r['end_jobs'],len(new),'Backlog count');equal(r['active'],active,'Record owner')
    observed={str(j['job_type']) for j in arr.values()};novel=observed-known;known.update(observed)
    alert=f.get('decision',{}).get('alert')
    if arm in REPAIRED:
        actual=set(alert.get('unfamiliar_types',[])) if alert else set()
        equal(actual,novel,'Unfamiliar type alert differs from first visible appearance')
        if novel:
            equal(alert['week'],week,'Delayed type alarm')
            if 'unfamiliar_job_type' not in alert['reasons']:raise AssertionError('Missing unfamiliar reason')
    return a,novel,alert

def audit(evaluated,prepared,frozen):
    evaluated,prepared,frozen=map(Path,(evaluated,prepared,frozen));start=time.perf_counter()
    summary=load(evaluated/'summary.json');plan=load(evaluated/'EVALUATION_PLAN.json')
    prep=load(prepared/'preparation.json');history=load(prepared/'history_records.json');freeze=load(frozen/'FROZEN_SETTING.json')
    expected={(c,s,a) for c in plan['conditions'] for s in plan['seeds'] for a in plan['arms']}
    index={(r['condition'],r['seed'],r['arm']):r for r in summary['rows']}
    equal(set(index),expected,'Missing final episodes');equal(len(index),len(summary['rows']),'Duplicate final episodes')
    equal(plan['source_hashes'],summary['source_hashes'],'Plan/summary source hashes')
    equal(freeze['source_hashes'],summary['source_hashes'],'Freeze/evaluation source hashes')
    equal(plan['frozen_config'],summary['config'],'Plan setting');equal(freeze['selected'],summary['config'],'Frozen setting')
    if set(freeze['plan']['seeds'])&set(plan['seeds']):raise AssertionError('Development/evaluation seed overlap')
    if set(prep['history_seeds']+prep['real_trial_seeds'])&set(plan['seeds']):raise AssertionError('History/trial/evaluation overlap')
    for name,digest in summary['source_hashes'].items():
        equal(hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest(),digest,'Changed source '+name)
    initial_types={str(j['job_type']) for r in history for j in r['arrivals']}
    weeks=0;failures=0;novelties=[];paths=[]
    for (condition,seed,arm),row in sorted(index.items()):
        path=evaluated/f'{condition}-{seed}-{arm}.jsonl.gz'
        previous=None;known=set(initial_types);count=0;cost=0.;components={'labor':0.,'delay':0.,'incident':0.};alerts=[]
        with gzip.open(path,'rt') as handle:
            for line in handle:
                frame=json.loads(line)
                if count==0:equal(frame['before'],{'week':0,'jobs':[],'active':None,'cost':0.},'Initial state')
                previous,novel,alert=check_frame(frame,previous,known,arm)
                if novel:novelties.append({'condition':condition,'seed':seed,'arm':arm,'week':frame['record']['week'],'types':sorted(novel),'alert_week':alert['week'] if alert and 'unfamiliar_job_type' in alert.get('reasons',[]) else None})
                if alert:alerts.append(alert)
                count+=1;cost+=frame['record']['cost']
                for k in components:components[k]+=frame['record']['cost_components'][k]
        equal(count,row['completed_weeks'],'Recorded prefix length')
        if previous is not None:equal(previous,row['final_state'],'Final snapshot')
        close(cost,row['cost'],'Episode total')
        for k in components:close(components[k],row['cost_components'][k],'Episode '+k)
        if 'alerts' in row:equal(row['alerts'],alerts,'Alert ledger')
        failed=row['failure'] is not None;equal(failed,bool(row['cost_is_lower_bound']),'Failure lower-bound flag')
        if not failed:equal(count,plan['weeks'],'Incomplete episode reported complete')
        weeks+=count;failures+=failed;paths.append({'condition':condition,'seed':seed,'arm':arm,'weeks':count,'failure':row['failure']})
    equal(weeks,summary['native_weeks'],'Total archived weeks');equal(failures,summary['failures'],'Total failures')
    return {'status':'passed','scope':'All final main-evaluation trajectories, including every failed prefix; no world re-execution',
            'source_hashes':summary['source_hashes'],'episodes':len(paths),'archived_native_weeks':weeks,
            'failed_prefixes':failures,'unfamiliar_first_appearances':novelties,
            'repaired_first_appearance_checks':sum(x['arm'] in REPAIRED for x in novelties),
            'paths':paths,'wall_seconds':time.perf_counter()-start,'paid_calls':0}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evaluated',required=True);p.add_argument('--prepared',required=True);p.add_argument('--frozen',required=True);p.add_argument('--out',required=True)
    args=p.parse_args()
    try:result=audit(args.evaluated,args.prepared,args.frozen)
    except Exception as exc:result={'status':'failed','error':type(exc).__name__+': '+str(exc),'paid_calls':0}
    path=Path(args.out)
    if path.exists():raise FileExistsError('Audit receipts are immutable: '+str(path))
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('paths','unfamiliar_first_appearances','source_hashes')}))
    if result['status']!='passed':raise SystemExit(1)

if __name__=='__main__':main()
