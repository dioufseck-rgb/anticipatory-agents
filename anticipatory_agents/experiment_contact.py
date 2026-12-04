"""Reproduce frozen V0.8 controls, LLM transcripts and model-dependent routes."""
import argparse
import hashlib
from pathlib import Path

from .contact_agent import summary, public_episode
from .contact_bridge import read_json, write_json, replay
from .contact_cases import list_cases
from .contact_experiments import run_control, frozen_route_checks
from .contact_planner import plan_route

ROOT = Path(__file__).resolve().parents[1]
STRATEGIES = ('fixed_fast', 'cautious_fixed', 'residual_adaptive', 'current_truth_reference')


def check_freeze(plan):
    changed = [name for name, sha in plan['source_sha256'].items()
               if not (ROOT/name).is_file() or hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != sha]
    if hashlib.sha256((ROOT/'history/anticipatory-agents-v0.7.zip').read_bytes()).hexdigest() != plan['prior_release_sha256']:
        changed.append('prior release archive')
    if list_cases() != plan['cases']:
        changed.append('declared cases')
    for item in plan['sessions']:
        for name, field in (('controller_assignment.txt', 'assignment_sha256'), ('launcher_prompt.txt','launcher_prompt_sha256')):
            if hashlib.sha256((ROOT/item['session']/name).read_bytes()).hexdigest() != item[field]:
                changed.append(item['session']+'/'+name)
    if changed:
        raise ValueError('Frozen material changed: '+', '.join(changed))
    return {'matched': True, 'source_files': len(plan['source_sha256']), 'cases': len(plan['cases'])}


def compare_scores(left, right):
    def score(value):
        return (0, value['arrival_ms']) if value['success'] else (1, 0)
    a,b = score(left),score(right)
    return (a>b)-(a<b)


def run(output=None):
    plan = read_json(ROOT/'experiment_plan_v08.json')
    freeze = check_freeze(plan)
    controls = []
    for case in plan['cases']:
        for strategy in STRATEGIES:
            state = run_control(case, strategy)
            controls.append({'case_id': case['id'], 'scenario': case['scenario'], 'strategy': strategy,
                             'privileged': strategy == 'current_truth_reference',
                             'summary': summary(state, evaluator=True), 'episode': public_episode(state)})
    live = []
    for item in plan['sessions']:
        session = ROOT/item['session']
        state = read_json(session/'private/state.json')
        if not state['success'] and state['clock_ms'] < state['horizon_ms']:
            raise ValueError('Live episode is not complete: '+item['session'])
        verification = replay(session)
        if not verification['matched']:
            raise ValueError('Recorded LLM replay differs: '+item['session'])
        checkpoint_replay = frozen_route_checks(read_json(session/'private/initial_state.json'), state['events'])
        live.append({'case_id': item['case_id'], 'scenario': item['scenario'], 'session': item['session'],
                     'summary': summary(state,evaluator=True), 'episode': public_episode(state),
                     'replay': verification, 'frozen_route_checks': checkpoint_replay['checkpoints'],
                     'checkpoint_replay_verified_events': checkpoint_replay['verified_event_count']})
    comparison = []
    for record in live:
        ordinary = next(c for c in controls if c['case_id'] == record['case_id'] and c['strategy']=='residual_adaptive')
        comparison.append({'case_id': record['case_id'], 'llm': record['summary'],
                           'residual_adaptive': ordinary['summary'],
                           'llm_score_comparison': compare_scores(record['summary'],ordinary['summary'])})
    case = plan['cases'][0]
    gradient_check = {objective: plan_route(case['grid'], case['heights_mm'],case['start'],case['goal'],
                        bias_mm=0,gait='fast',objective=objective) for objective in ('duration','distance')}
    result = {'schema': 'contact-results-v0.8', 'freeze_verification': freeze,
              'controls': controls, 'live': live, 'paired_comparison': comparison,
              'gradient_route_check': gradient_check,
              'scope': 'One constructed world, four conditions, one fresh LLM context each; controls are deterministic. Checkpoint branches freeze future choices; they are not full adaptive-policy reruns.'}
    check_freeze(plan)
    output = Path(output) if output else ROOT/'results-contact/results.json'
    write_json(output,result)
    return {'results': str(output), 'live_episodes':len(live), 'control_episodes':len(controls),
            'live_successes':sum(r['summary']['success'] for r in live),
            'llm_vs_residual_adaptive': {'wins':sum(c['llm_score_comparison']==-1 for c in comparison),
                'ties':sum(c['llm_score_comparison']==0 for c in comparison),
                'losses':sum(c['llm_score_comparison']==1 for c in comparison)},
            'frozen_checkpoints':sum(len(r['frozen_route_checks']) for r in live),
            'source_freeze_matched':True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    import json
    print(json.dumps(run(args.output),indent=2))


if __name__=='__main__':
    main()
