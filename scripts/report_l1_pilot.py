"""Post-run L1 scoring. Never imported by the operating agents."""
import argparse
import json
from pathlib import Path
from statistics import mean

from studies.experiment_design_ed1.evaluate import evaluate
from studies.experiment_design_ed1.policy import fixed_rule
from studies.experiment_design_ed1.provider import atomic_json
from studies.experiment_design_ed1.run import cases, Environment
from studies.workshop_b2.spec import cost


def report(run):
    run=Path(run)
    manifest=json.loads((run/'manifest.json').read_text())
    snapshots=cases(manifest['case_seed'],manifest['operations'])
    private=run/'evaluation'
    private.mkdir(exist_ok=True)
    atomic_json(private/'manifest.json',{'snapshots':snapshots,'arms':['D','S','B'],'backend':manifest['kind']})
    for i in range(manifest['operations']):
        for arm in ('D','S','B'):
            p=run/f'operation-{i+1}-{arm}.json'
            if p.exists(): (private/f'case-{i}-{arm}.json').write_bytes(p.read_bytes())
    evaluation=evaluate(private)
    records=[json.loads(p.read_text()) for p in (run/'provider').glob('call-*.json')]
    if (run/'parallel_execution.json').exists():
        records=[r for r in records if r['call_id'].startswith('build/')]
        records += [json.loads(p.read_text()) for p in (run/'parallel').glob('*/provider/call-*.json')]
    rows=[]
    for e in evaluation['cases']:
        n=e['case']+1; arm=e['arm']
        calls=[r for r in records if r['call_id'].startswith(f'operation-{n}/{arm}/')]
        rows.append({'operation':n,'arm':arm,'status':e['status'],'task_cost':e['terminal_cost'],
                     'sum_action_regret':e.get('sum_action_regret_PRIVATE'),
                     'api_usd':sum(r.get('estimated_usd') or 0 for r in calls),
                     'reserved_usd':sum(r['reservation_usd'] for r in calls if r.get('estimated_usd') is None),
                     'api_seconds':sum(r['active_seconds'] for r in calls),'api_calls':len(calls)})
    rule=[]
    for i,state in enumerate(snapshots):
        world=Environment(state,world_seed=manifest['world_seed']+i)
        for _ in range(100):
            if len(world.state['done'])==len(state['jobs']):break
            world.step(fixed_rule(world.state,.3))
        rule.append({'operation':i+1,'task_cost':cost(world.state)})
    builds=[r for r in records if r['call_id'].startswith('build/')]
    startup={'api_usd':sum(r.get('estimated_usd') or 0 for r in builds),
             'api_seconds':sum(r['active_seconds'] for r in builds),'calls':len(builds)}
    cumulative=[]
    for n in range(1,manifest['operations']+1):
        row={'operations':n}
        for arm in ('D','S','B'):
            selected=[r for r in rows if r['arm']==arm and r['operation']<=n]
            row[arm]={'api_usd_including_build':sum(r['api_usd'] for r in selected)+(startup['api_usd'] if arm=='B' else 0),
                      'api_seconds_including_build':sum(r['api_seconds'] for r in selected)+(startup['api_seconds'] if arm=='B' else 0),
                      'completed':sum(r['status']=='completed' for r in selected)}
        cumulative.append(row)
    result={'kind':manifest['kind'],'independent_build_lineages':1,'rows':rows,'rule':rule,
            'construction':startup,'cumulative':cumulative,
            'note':'One lineage, three operations, no confidence claim. Action-regret sums are diagnostic, not exact policy expected cost. API seconds exclude source review, admission and simulation overhead. Supplied-model construction cost is not charged.'}
    atomic_json(run/'metrics.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True)
    print(json.dumps(report(p.parse_args().run),indent=2))
