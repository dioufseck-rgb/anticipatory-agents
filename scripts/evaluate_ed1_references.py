"""Private post-run references for ED1; no network calls or controller inputs.

The supplied continuation rule and an optimal policy are different references.
This script evaluates both and runs the supplied rule on the same world stream.
"""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studies.experiment_design_ed1.policy import fixed_rule
from studies.experiment_design_ed1.provider import atomic_json
from studies.experiment_design_ed1.qualify import to_use
from studies.experiment_design_ed1.run import Environment
from studies.experiment_design_ed1.service import snapshot_id
from studies.workshop_b2.spec import cost
from studies.workshop_b2_use.b2_use import Solver, actions, advance, apply, name, rule


def evaluate(directory):
    directory = Path(directory)
    manifest = json.loads((directory / 'manifest.json').read_text())
    rows = []
    for i, initial in enumerate(manifest['snapshots']):
        start, jobs = to_use(initial)
        solver = Solver(jobs, .3)

        @lru_cache(None)
        def rule_value(state):
            if state[1] == (1 << len(jobs)) - 1:
                return 0.0
            return rule_q(state, rule(state, jobs, .3))

        def rule_q(state, action):
            return sum(p * (c + rule_value(nxt))
                       for p, nxt, c, _ in advance(apply(state, action, jobs), jobs, .3))

        world = Environment(initial, world_seed=manifest['world_seed_start_PRIVATE'] + i)
        rule_steps = []
        while len(world.state['done']) < len(initial['jobs']):
            state = world.state
            action = fixed_rule(state, .3)
            rule_steps.append({'at': state['now'], 'action': action})
            world.step(action)
            if len(rule_steps) > 100:
                raise RuntimeError('rule failed to finish')
        reference = {'case': i, 'initial_optimum_expected_cost': solver.v(start),
                     'rule_expected_cost': rule_value(start), 'rule_realized_cost': cost(world.state),
                     'rule_steps': rule_steps, 'decisions': []}
        for arm in manifest['arms']:
            path = directory / f'case-{i}-{arm}.json'
            if not path.exists():
                continue
            episode = json.loads(path.read_text())
            lookup = {d['snapshot_id']: d for d in episode['decisions'] if d['status'] == 'selected'}
            state = initial
            for step in episode['steps']:
                assert snapshot_id(state) == step['snapshot_id_before']
                if not step['forced']:
                    s, _ = to_use(state)
                    legal = actions(s, jobs)
                    optimal_q = {name(a): solver.q(s, a) for a in legal}
                    rollout_q = {name(a): rule_q(s, a) for a in legal}
                    d = lookup[snapshot_id(state)]
                    covered = set()
                    paired_samples = []
                    for q in d['experiments']:
                        if q['response']['status'] == 'ok':
                            covered.update(q['request']['root_actions'])
                            request, response = q['request'], q['response']
                            paired = set(response['paired_complete_replications'])
                            if not request['conditions'] and paired:
                                means = {}
                                for root in request['root_actions']:
                                    costs = [p.get('terminal_cost') for p in response['paths']
                                             if p['root_action'] == root and p['planning_replication_id'] in paired]
                                    if len(costs) == len(paired) and all(c is not None for c in costs):
                                        means[root] = sum(costs) / len(costs)
                                if len(means) == len(request['root_actions']):
                                    best = min(means.values())
                                    paired_samples.append({'query_id': request['query_id'],
                                                           'paired_replications': len(paired),
                                                           'all_legal_roots_requested': set(means) == set(optimal_q),
                                                           'paired_sample_means': means,
                                                           'sample_minimizers': [a for a,v in means.items() if abs(v-best)<1e-8]})
                    opt = min(optimal_q.values())
                    roll = min(rollout_q.values())
                    reference['decisions'].append({
                        'arm': arm, 'decision_id': d['decision_id'], 'at': state['now'],
                        'selected': step['action'], 'optimal_continuation_q': optimal_q,
                        'fixed_rule_continuation_q': rollout_q,
                        'unconditional_paired_sample_references': paired_samples,
                        'chosen_optimal_continuation_regret': optimal_q[step['action']] - opt,
                        'chosen_rollout_regret': rollout_q[step['action']] - roll,
                        'optimal_root_in_requested_experiments': any(abs(v - opt) < 1e-8 and a in covered for a, v in optimal_q.items()),
                        'best_rollout_root_in_requested_experiments': any(abs(v - roll) < 1e-8 and a in covered for a, v in rollout_q.items())})
                obs = step['observation']
                state = {'now': obs['time'], 'jobs': initial['jobs'],
                         'done': obs['job_completion_times'], 'machines': obs['machines']}
        rows.append(reference)
    output = {'audience': 'PRIVATE_EVALUATOR_ONLY_NOT_CONTROLLER_INPUT',
              'note': 'Exact expected costs for the supplied rule and optimal reference; realized rule costs use the paired actual-world stream. These are reference policies, not LLM experimental arms.',
              'cases': rows}
    atomic_json(directory / 'references_PRIVATE.json', output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    args = parser.parse_args()
    result = evaluate(args.run)
    print(json.dumps([{k: v for k, v in row.items() if k not in ('decisions', 'rule_steps')}
                      for row in result['cases']], indent=2))
