"""Read-only consistency audit of reconstructed planner archives."""
import argparse,gzip,json,math
from pathlib import Path
from .experiment import load,dump,hashes
from .baselines import fit_law

def audit(prepared,development,evaluated):
    p=Path(prepared);d=Path(development);e=Path(evaluated)
    prep=load(p/'preparation.json');freeze=load(d/'FROZEN_SETTING.json');result=load(e/'summary.json')
    assert fit_law(load(p/'history_records.json'))==prep['initial_model']
    assert len(freeze['settings'])==30
    winner=min((r for r in freeze['settings'] if r['complete']),key=lambda r:(r['mean_cost'],r['forecast_weeks'],r['index']))
    assert winner['config']==freeze['selected']==result['config']
    assert freeze['source_hashes']==result['source_hashes']==hashes()
    assert not set(freeze['plan']['seeds'])&set(result['seeds'])
    paths=0;weeks=0;failure_count=0
    for row in result['rows']:
        fn=e/f"{row['condition']}-{row['seed']}-{row['arm']}.jsonl.gz"
        total=0.;previous=None;n=0
        with gzip.open(fn,'rt') as handle:
            for line in handle:
                t=json.loads(line);before=t['before'];after=t['after'];record=t['record']
                if previous is not None:assert previous==before
                assert after['week']==before['week']+1
                assert record['week']==before['week']
                assert t['action']==record['action']
                total+=record['cost'];n+=1
                assert math.isclose(after['cost']-before['cost'],record['cost'],abs_tol=1e-6,rel_tol=1e-10)
                work=sum(j['remaining'] for j in before['jobs'])+sum(j['work'] for j in record['arrivals'])-record['productive_work']
                assert math.isclose(work,sum(j['remaining'] for j in after['jobs']),abs_tol=1e-5,rel_tol=1e-9)
                assert len({j['id'] for j in after['jobs']})==len(after['jobs'])
                if row['arm'] in ('planner_fitted','planner_repaired','model_rule_frozen','model_rule_repaired'):
                    assert t['decision']['model']['failure_extra']==0
                previous=after
        assert n==row['completed_weeks']
        assert math.isclose(total,row['cost'],abs_tol=1e-5,rel_tol=1e-10)
        assert previous==row['final_state']
        paths+=1;weeks+=n;failure_count+=row['failure'] is not None
    assert paths==len(result['seeds'])*5*8
    assert weeks==result['native_weeks'];assert failure_count==result['failures']
    return {'status':'passed','paths':paths,'native_weeks':weeks,'failures':failure_count,
            'matrix_settings':30,'fresh_seeds':result['seeds'],'paid_calls':0,
            'scope':'recomputed fitting/selection, source freeze, seed disjointness, all final trajectories, conservation and no oracle failure repair'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--prepared',required=True);p.add_argument('--development',required=True);p.add_argument('--evaluated',required=True)
    a=p.parse_args();r=audit(a.prepared,a.development,a.evaluated);dump(Path(a.evaluated)/'audit.json',r);print(json.dumps(r))
