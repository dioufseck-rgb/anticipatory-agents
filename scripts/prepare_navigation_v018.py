#!/usr/bin/env python3
"""Write prospective frontier population recipes without materializing food draws."""
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from anticipatory_agents.serialization import write_json
RATES={'R1':(.9,.9),'R2':(.5,.5),'R3':(.7,.7),'R4':(.9,.5),'R5':(.5,.9)}
COMMON_FILES=[
    'docs/V018_STUDY_PLAN.md','docs/V018_FRONTIER_ENGINE.md',
    'docs/V018_FRONTIER_CONTROLLER.txt','studies/navigation_v018.py',
    'studies/navigation_v018_frontier_evaluation.py',
    'anticipatory_agents/navigation_v018_bridge.py',
    'anticipatory_agents/navigation_frontier_agent.py',
    'anticipatory_agents/navigation_frontier_cases.py',
    'anticipatory_agents/navigation_frontier_registration.py',
    'tests/test_navigation_frontier_agent.py',
    'tests/test_navigation_v018_frontier_evaluation.py',
    'scripts/prepare_navigation_v018.py',
    'studies/navigation_v018_frontier_audit.py',
    'tests/test_navigation_v018_frontier_audit.py',
    'scripts/audit_navigation_v018_disclosure.py',
    'scripts/report_navigation_v018.py',
    'tests/test_navigation_v018_collector.py',
]


def config(recipe):
    return {'schema_version':1,'domain':'navigation-frontier','scenario':{'name':'frontier'},
            'agent':{'id':'navigator','budgets':{'diagnostics':0,'model_revisions':100,'plan_installations':100}},
            'initialization':{'recipe':recipe,'risk_required':False}}


def write_spec(study, population, shuffle_seed, protocol):
    if (ROOT/f'experiments/navigation_v018_{study}_freeze.json').exists():
        raise ValueError('do not rewrite a frozen population')
    random.Random(shuffle_seed).shuffle(population)
    spec={'study':study,'release':'v0.18','instructions':'docs/V018_FRONTIER_CONTROLLER.txt',
          'protocol':protocol,'population':population,'population_size':len(population),
          'population_order_seed':shuffle_seed,
          'fresh_context_required':True,'all_assignments_retained':True,
          'world_materialization':'Recipe only before freeze; assigned food generated at native session initialization.',
          'frozen_files':sorted(COMMON_FILES+[protocol])}
    write_json(ROOT/f'experiments/navigation_v018_{study}_spec.json',spec)


def main():
    ladder=[]
    for level in ('L1','L2','L3','L4','L5','L6'):
        for variant in ('regular','dead_end'):
            for replicate in (1,2):
                recipe={'family':'ladder','level':level,'variant':variant,'stakes':3}
                ladder.append({'condition':level+'_'+variant,'level':level,'variant':variant,
                               'replicate':replicate,'config':config(recipe)})
    write_spec('ladder',ladder,180216,'docs/V018_LADDER_PROTOCOL.md')
    cue=[]
    for ri,(rate_set,(a,b)) in enumerate(RATES.items(),1):
        for ti,focal_type in enumerate(('A','B'),1):
            for replicate in (1,2,3):
                seed=202612030180000+1000*ri+100*ti+replicate
                recipe={'family':'cue','rate_set':rate_set,'theta_a':a,'theta_b':b,
                        'focal_type':focal_type,'seed':seed,'stakes':3}
                cue.append({'condition':rate_set+'_'+focal_type,'rate_set':rate_set,
                            'focal_type':focal_type,'replicate':replicate,'seed':seed,
                            'config':config(recipe)})
    assert len({r['seed'] for r in cue})==30
    write_spec('cue',cue,180516,'docs/V018_CUE_PROTOCOL.md')
    shared=set(COMMON_FILES)
    for pattern in (
        'anticipatory_agents/navigation_frontier*.py',
        'anticipatory_agents/navigation_plain*.py',
        'anticipatory_agents/navigation_declarations*.py',
        'studies/navigation_v018*.py',
        'tests/test_navigation_frontier*.py',
        'tests/test_navigation_plain*.py',
        'tests/test_navigation_declarations*.py',
        'tests/test_navigation_v018*.py',
    ):
        shared.update(str(p.relative_to(ROOT)) for p in ROOT.glob(pattern))
    shared.update([
        'docs/V018_LADDER_PROTOCOL.md','docs/V018_CUE_PROTOCOL.md',
        'docs/V018_ABLATION_PROTOCOL.md','docs/V018_ABLATION_N_CONTROLLER.txt',
        'docs/V018_ABLATION_P_CONTROLLER.txt','docs/V018_DECLARATIONS_PROTOCOL.md',
        'docs/V018_DECLARATIONS_CONTROLLER.txt','docs/V018_PRELIVE_REVIEW.md',
        'docs/V018_CROSS_REVIEW_ABLATION_AGENT.md',
        'validation/v018-prelive-review.json','validation/v018-prelive-tests.json',
        'validation/v018-prelive-tests.log',
        'experiments/navigation_v018_ablation_instruction_diff.json',
    ])
    shared.update(f'experiments/navigation_v018_{study}_spec.json'
                  for study in ('ladder','ablation','declarations','cue'))
    for study in ('ladder','ablation','declarations','cue'):
        path=ROOT/f'experiments/navigation_v018_{study}_spec.json'
        spec=__import__('json').loads(path.read_text())
        spec['frozen_files']=sorted(shared | set(spec['frozen_files']))
        missing=[name for name in spec['frozen_files'] if not (ROOT/name).is_file()]
        if missing:
            raise ValueError('Prospective sources are missing: '+', '.join(missing))
        write_json(path,spec)
    print('Wrote 24 ladder and 30 cue recipes. No world generator imported; no assigned draw materialized.')


if __name__=='__main__':
    main()
