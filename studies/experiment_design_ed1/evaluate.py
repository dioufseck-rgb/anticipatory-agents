"""Private post-run scoring. Never imported by a controller or prompt builder.

python -m studies.experiment_design_ed1.evaluate --run runs/ed1/mock
"""
import argparse
import json
from pathlib import Path
from statistics import mean

from studies.workshop_b2_use.b2_use import Solver, actions
from .provider import atomic_json
from .qualify import to_use
from .service import snapshot_id


def evaluate(directory):
    directory = Path(directory)
    manifest = json.loads((directory / 'manifest.json').read_text())
    rows = []
    for index, initial in enumerate(manifest['snapshots']):
        start, jobs = to_use(initial)
        solver = Solver(jobs, .3)
        optimum = solver.v(start)
        for arm in manifest['arms']:
            path = directory / f'case-{index}-{arm}.json'
            if not path.exists():
                rows.append({'case': index, 'arm': arm, 'status': 'not_started', 'chosen_decisions': [],
                             'initial_optimum_PRIVATE': optimum, 'terminal_cost': None})
                continue
            episode = json.loads(path.read_text())
            state = initial
            decisions = []
            for step in episode['steps']:
                assert snapshot_id(state) == step['snapshot_id_before'], 'recorded state mismatch'
                if not step['forced']:
                    s, jobs = to_use(state)
                    names = sorted(state['jobs'])
                    mapping = {'wait' if a[0] == 'wait' else a[0] + ':' + names[a[2]]: a for a in actions(s, jobs)}
                    q = solver.q(s, mapping[step['action']])
                    v = solver.v(s)
                    decisions.append({'snapshot_id': snapshot_id(state), 'action': step['action'],
                                      'q_PRIVATE': q, 'v_PRIVATE': v, 'action_regret_PRIVATE': max(0, q - v)})
                obs = step['observation']
                state = {'now': obs['time'], 'jobs': initial['jobs'], 'done': obs['job_completion_times'], 'machines': obs['machines']}
            regret = sum(d['action_regret_PRIVATE'] for d in decisions)
            rows.append({'case': index, 'arm': arm, 'status': episode['status'], 'chosen_decisions': decisions,
                         'failed_decisions_without_choice': sum(d['status'] == 'failed' for d in episode['decisions']),
                         'initial_optimum_PRIVATE': optimum, 'terminal_cost': episode['terminal_cost'],
                         'sum_action_regret_PRIVATE': regret,
                         'regret_over_initial_optimum_PRIVATE': regret / optimum if optimum > 0 else None})
    complete_cases = [i for i in range(len(manifest['snapshots']))
                      if all(any(r['case'] == i and r['arm'] == arm and r['status'] == 'completed' for r in rows)
                             for arm in manifest['arms'])]
    aggregate = {}
    for arm in manifest['arms']:
        completed = [r for r in rows if r['arm'] == arm and r['status'] == 'completed']
        aggregate[arm] = {'assigned': len(manifest['snapshots']), 'completed': len(completed),
                          'mean_realized_cost_completed_only': mean(r['terminal_cost'] for r in completed) if completed else None,
                          'sum_action_regret_completed_only_PRIVATE': sum(r['sum_action_regret_PRIVATE'] for r in completed),
                          'paired_complete_case_costs': [r['terminal_cost'] for r in rows if r['arm'] == arm and r['case'] in complete_cases]}
    output = {'audience': 'PRIVATE_EVALUATOR_ONLY_NOT_CONTROLLER_INPUT', 'backend': manifest['backend'],
              'note': 'Per-action regret uses optimal continuation only in this separate evaluator. Failures remain in assignment denominators.',
              'complete_paired_cases': complete_cases, 'arms': aggregate, 'cases': rows}
    atomic_json(directory / 'evaluation_PRIVATE.json', output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    args = parser.parse_args()
    output = evaluate(args.run)
    print(json.dumps({'backend': output['backend'], 'complete_paired_cases': output['complete_paired_cases'], 'arms': output['arms']}, indent=2))
