#!/usr/bin/env python3
"""Write the fixed fork population and its prospective source list."""
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from anticipatory_agents.serialization import write_json


def main():
    if (ROOT/'experiments/navigation_v019_fork_freeze.json').exists():
        raise ValueError('do not overwrite a frozen specification')
    rows=[]
    for evidence in ('A','B'):
        for upper_marker in ('A','B'):
            for replicate in (1,2,3):
                rows.append({
                    'condition':f'history_{evidence}_upper_{upper_marker}',
                    'evidence':evidence,'upper_marker':upper_marker,'replicate':replicate,
                    'predicted_route':'upper' if evidence==upper_marker else 'lower',
                    'config':{
                        'schema_version':1,'domain':'navigation-fork','scenario':{'name':'fork'},
                        'agent':{'id':'navigator','budgets':{'diagnostics':0,'model_revisions':100,'plan_installations':100}},
                        'initialization':{'recipe':{'evidence':evidence,'upper_marker':upper_marker},
                                          'risk_required':False,'run_prefix':True}}})
    seed=2026120319
    random.Random(seed).shuffle(rows)
    files=[
        'docs/V019_FORK_PROTOCOL.md','docs/V019_FORK_CONTROLLER.txt','docs/V019_FORK_ACTOR_LAUNCH.txt','docs/V019_DESIGN_REVIEW.md',
        'anticipatory_agents/navigation_fork_cases.py','anticipatory_agents/navigation_fork_agent.py',
        'anticipatory_agents/navigation_fork_registration.py','anticipatory_agents/navigation_v018_bridge.py',
        'studies/navigation_v019.py','studies/navigation_v019_baselines.py',
        'studies/navigation_v019_evaluation.py','scripts/prepare_navigation_v019.py',
        'scripts/report_navigation_v019.py','scripts/report_navigation_v015.py','scripts/preflight_navigation_v019.py',
        'tests/test_navigation_v019.py','tests/test_navigation_v019_evaluation.py','tests/test_navigation_v019_bridge.py',
        'experiments/navigation_v019_baseline_predictions.json',
        'validation/v019-prelive.json','validation/v019-prelive-tests.log',
        'results/v019/baseline_preflight.json',
    ]
    spec={
        'study':'fork','release':'v0.19','instructions':'docs/V019_FORK_CONTROLLER.txt',
        'protocol':'docs/V019_FORK_PROTOCOL.md','population_size':12,'engineered_worlds':4,
        'population_order_seed':seed,'population':rows,'fresh_context_required':True,
        'all_assignments_retained':True,'frozen_files':sorted(files),
        'primary_denominator':12,'independent_world_replications':False,
        'world_construction':'Fixed engineered occupancy and evidence; no stochastic calibration claim.',
        'paired_animation':[
            {'evidence':'A','upper_marker':'A','replicate':1},
            {'evidence':'B','upper_marker':'A','replicate':1}],
        'missing_or_failed_pair_rule':'Retain and display the selected pair; no outcome-dependent replacement.'}
    write_json(ROOT/'experiments/navigation_v019_fork_spec.json',spec)
    print('Prepared twelve fixed assignments across four engineered worlds; not frozen or initialized.')


if __name__=='__main__':main()
