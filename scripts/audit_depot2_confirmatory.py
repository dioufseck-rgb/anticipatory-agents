"""Audit retained native trajectories against the independent event kernel."""
from pathlib import Path
import argparse,gzip,json,math,time
from studies.depot2_rebuild import world,independent
from studies.depot2_confirmatory.design import ARMS,CONDITIONS,EVALUATION_SEEDS
from studies.depot2_confirmatory.experiment import verify_inputs,summarize


def close(a,b,path='root'):
    if isinstance(a,dict):
        if not isinstance(b,dict) or set(a)!=set(b):raise AssertionError('Keys differ: '+path)
        for k in a:close(a[k],b[k],path+'.'+k)
    elif isinstance(a,list):
        if not isinstance(b,list) or len(a)!=len(b):raise AssertionError('Length differs: '+path)
        for i,(x,y) in enumerate(zip(a,b)):close(x,y,f'{path}[{i}]')
    elif isinstance(a,int) and not isinstance(a,bool):
        if a!=b:raise AssertionError(f'Integer difference {path}: {a}, {b}')
    elif isinstance(a,float):
        if not isinstance(b,(float,int)) or not math.isclose(a,b,rel_tol=1e-10,abs_tol=2e-6):raise AssertionError(f'Numeric difference {path}: {a}, {b}')
    elif a!=b:raise AssertionError(f'Value difference {path}: {a}, {b}')


def audit(prepared,frozen,evaluation):
    start=time.perf_counter();verify_inputs(prepared,frozen)
    root=Path(evaluation);summary=json.loads((root/'summary.json').read_text())
    close(summarize(summary['rows']),{k:summary[k] for k in ('tables','primary','secondary','native_weeks','failures','truncated_attempts')})
    counts={'episodes':0,'native_weeks_replayed':0,'safeguard_overrides':0,'planner_choices_checked':0,'novelty_episodes':0}
    by_arm={a:0 for a in ARMS};max_cost_error=0.
    for row in summary['rows']:
        name=f"{row['condition']}-{row['seed']}-{row['arm']}"
        detail=json.loads((root/(name+'.json')).read_text())
        state=world.initial_state();n=0;first_new=None;components={'labor':0.,'delay':0.,'incident':0.}
        with gzip.open(root/(name+'.jsonl.gz'),'rt') as stream:
            for line in stream:
                t=json.loads(line);close(state,t['before']);action=tuple(t['action']);d=t['decision'];record=t['record']
                assert action in independent.ACTIONS
                if any(j['kind']=='pm' and j['remaining']>1e-8 for j in state['jobs']):assert action[1]==4
                if d.get('safeguard_override'):counts['safeguard_overrides']+=1
                if 'selected_index' in d:
                    idx=min(range(len(d['actions'])),key=lambda i:(d['values'][i],i))
                    assert idx==d['selected_index'] and tuple(d['actions'][idx])==action
                    counts['planner_choices_checked']+=1
                law=world.current_law(row['condition'],state['week'])
                expected,expected_record=independent.step(state,action,law,row['seed'])
                close(expected,t['after']);close(expected_record,record)
                opening=sum(j['remaining'] for j in state['jobs']);arriving=sum(j['work'] for j in record['arrivals'])
                closing=sum(j['remaining'] for j in t['after']['jobs'])
                assert math.isclose(opening+arriving-record['productive_work'],closing,abs_tol=2e-6)
                assert record['busy_hours']<=action[0]+2e-6
                assert len({j['id'] for j in t['after']['jobs']})==len(t['after']['jobs'])
                assert t['after']['active'] is None or t['after']['active'] in {j['id'] for j in t['after']['jobs']}
                for k in components:components[k]+=record['cost_components'][k]
                if first_new is None and any(j['job_type']=='new' for j in record['arrivals']):first_new=record['week']
                state=t['after'];n+=1
        close(state,detail['final_state']);close(components,row['cost_components']);close(state['cost'],row['cost'])
        assert n==row['completed_weeks']
        error=abs(state['cost']-sum(components.values()))
        assert error<=2e-6+1e-10*abs(state['cost'])
        max_cost_error=max(max_cost_error,error)
        if row['arm']!='fixed' and first_new is not None:
            detected=[x['week'] for x in detail['novelty'] if 'new' in x['unfamiliar_types']]
            assert detected and min(detected)==first_new
            counts['novelty_episodes']+=1
        counts['episodes']+=1;counts['native_weeks_replayed']+=n;by_arm[row['arm']]+=n
        if counts['episodes']%160==0:print(json.dumps(counts),flush=True)
    assert counts['episodes']==len(ARMS)*len(CONDITIONS)*len(EVALUATION_SEEDS)
    assert counts['native_weeks_replayed']==summary['native_weeks']
    verify_inputs(prepared,frozen)
    result={'status':'passed',**counts,'native_weeks_by_arm':by_arm,'max_cost_sum_error':max_cost_error,
            'source_freeze_verified':True,'summary_recomputed':True,'all_native_transitions_replayed':True,
            'scope':'Native trajectories versus independent kernel; common random-tape construction is shared. Does not establish external validity or scientific independence of the model specification.',
            'wall_seconds':time.perf_counter()-start}
    (root/'AUDIT.json').write_text(json.dumps(result,indent=2)+'\n');return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--prepared',required=True);p.add_argument('--frozen',required=True);p.add_argument('--evaluation',required=True);a=p.parse_args()
    print(json.dumps(audit(a.prepared,a.frozen,a.evaluation),indent=2))
