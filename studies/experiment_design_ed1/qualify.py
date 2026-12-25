"""Offline engineering qualification. Private references never enter the service.

python -m studies.experiment_design_ed1.qualify --out results/ed1/offline

This is NOT an LLM experiment, a frozen evaluation set, or optimal planning.
The exact reference enumerates outcomes under the fixed continuation rule.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform
import random
from statistics import mean, median
import subprocess

from studies.workshop_b2 import oracle
from studies.workshop_b2.spec import initial, cost
from studies.workshop_b2_use import b2_use
from . import policy, service
from .service import ExperimentService, fixed_experiments, make_request


def generated_jobs(seed, n=5):
    names = dict(r='release', s='setup', p='process', q='inspect', w2='rework', d='due', w='weight')
    return {chr(65 + i): {names[k]: v if k == 'w' else v / 2 for k, v in p.items()}
            for i, p in enumerate(b2_use.gen_case(seed, n))}


def to_use(state):
    ids = sorted(state['jobs'])
    names = dict(release='r', setup='s', process='p', inspect='q', rework='w2', due='d', weight='w')
    jobs = [{names[k]: v if k == 'weight' else v * 2 for k, v in state['jobs'][j].items()} for j in ids]
    machines = tuple((ids.index(m['job']) if m['job'] else -1, b2_use.PHASE.index(m['phase']),
                      (m['end'] - state['now']) * 2 if m['end'] is not None else 0, m['inspections'])
                     for m in state['machines'])
    return (state['now'] * 2, sum(1 << ids.index(j) for j in state['done']), machines), jobs


def check_rule(state, pf):
    converted, jobs = to_use(state)
    action = b2_use.rule(converted, jobs, pf)
    public = 'wait' if action[0] == 'wait' else action[0] + ':' + sorted(state['jobs'])[action[2]]
    assert public == policy.fixed_rule(state, pf), (public, policy.fixed_rule(state, pf), state)


def decision_snapshot(seed, choice_index=2):
    """Third nontrivial decision under a separate world stream; no LLM needed."""
    state = initial(generated_jobs(seed))
    rng = random.Random(seed + 90000000)
    world = {j: 'fail' if rng.random() < .3 else 'pass' for j in state['jobs']}
    seen = 0
    for _ in range(100):
        actions = policy.legal_actions(state)
        if len(actions) > 1:
            if seen == choice_index:
                return state
            seen += 1
        if not actions:
            break
        action = actions[policy.fixed_rule(state, .3)]
        if action is not None:
            state = oracle.advance(state, action, state['now'], world)
        state = oracle.advance(state, None, policy.next_event(state), world)
    raise RuntimeError('case lacks the requested decision')


def calendar_rollout(snapshot, root, outcomes, pf=.3):
    state = deepcopy(snapshot)
    action = root
    while len(state['done']) < len(state['jobs']):
        native = policy.legal_actions(state)[action]
        if native is not None:
            state = oracle.advance(state, native, state['now'], outcomes)
        state = oracle.advance(state, None, policy.next_event(state), outcomes)
        if len(state['done']) != len(state['jobs']):
            check_rule(state, pf)
            action = policy.fixed_rule(state, pf)
    return cost(state)


def exact_fixed_reference(snapshot):
    """Enumerate hidden outcomes for audit only; never called by query service."""
    resolved = set(snapshot['done']) | {m['job'] for m in snapshot['machines'] if m['inspections']}
    unresolved = sorted(set(snapshot['jobs']) - resolved)
    roots = list(policy.legal_actions(snapshot))
    total = dict.fromkeys(roots, 0.0)
    conditional = {j: {v: dict.fromkeys(roots, 0.0) for v in ('pass', 'fail')} for j in unresolved}
    for outcomes_tuple in product(('pass', 'fail'), repeat=len(unresolved)):
        outcomes = dict(zip(unresolved, outcomes_tuple))
        weight = .3 ** outcomes_tuple.count('fail') * .7 ** outcomes_tuple.count('pass')
        for root in roots:
            value = calendar_rollout(snapshot, root, outcomes)
            total[root] += weight * value
            for j, v in outcomes.items():
                conditional[j][v][root] += weight * value / (.3 if v == 'fail' else .7)
    return total, conditional


def replay_check(snapshot, response, svc):
    checked = 0
    rules = 0
    for path in response['paths']:
        r = int(path['planning_replication_id'].split(':r')[-1])
        outcomes = svc._outcomes(r, {})
        state = deepcopy(snapshot)
        for event in path['event_trace']:
            expected = oracle.advance(state, event['action'], event['time'], outcomes)
            assert service.observation(expected) == {k: event[k] for k in service.observation(expected)}
            if policy.legal_actions(expected):
                check_rule(expected, .3)
                rules += 1
            state = expected
            checked += 1
        assert state == path['end_snapshot']
    return checked, rules


def minimum_set(values):
    low = min(values.values())
    return {key for key, value in values.items() if abs(value - low) <= 1e-8}


def qualify(out, cases=20):
    out.mkdir(parents=True, exist_ok=True)
    rows, full_records = [], []
    checked, rules, conditional_flips = 0, 0, 0
    example = None
    for index in range(cases):
        seed = 6200000 + index
        state = decision_snapshot(seed)
        exact, conditional = exact_fixed_reference(state)
        flips = [(j, values) for j, values in conditional.items()
                 if not minimum_set(values['pass']) & minimum_set(values['fail'])]
        conditional_flips += bool(flips)
        for cap in (128, 512, 100000):
            svc = ExperimentService(state, planning_seed=7300000 + index, work_limit=cap)
            result = fixed_experiments(svc, case_index=index, decision_index=2)
            assert result['status'] == 'ok'
            # Replay with trace enabled using the identical root order/replications.
            # This independent rerun is qualification work, outside F's budget.
            audit = ExperimentService(state, planning_seed=7300000 + index, work_limit=cap)
            request = deepcopy(svc.ledger[0]['request'])
            request['outputs'] = ['event_trace']
            traced = audit.submit(request)
            transitions, rule_checks = replay_check(state, traced, audit)
            checked += transitions
            rules += rule_checks
            assert result['summary'] == traced['summary']
            paired = set(result['paired_complete_replications'])
            paired_means = {a: mean(p['terminal_cost'] for p in result['paths']
                                   if p['root_action'] == a and p['planning_replication_id'] in paired)
                            for a in exact} if paired else {}
            # Offline numerical diagnostic only; the actual F selector will be an LLM.
            numerical_pick = min(paired_means, key=lambda a: (paired_means[a], a)) if paired_means else None
            row = {
                'case_seed': seed, 'snapshot_id': svc.snapshot_id, 'cap': cap,
                'legal_roots': len(exact), 'requested_paths': len(result['paths']),
                'completed_paths': sum(p['status'] == 'completed' for p in result['paths']),
                'truncated_paths': sum(p['status'] == 'truncated' for p in result['paths']),
                'not_started_paths': sum(p['status'] == 'not_started' for p in result['paths']),
                'paired_complete_replications': len(paired), 'work_used': result['work_used'],
                'simulator_calls': result['simulator_calls'], 'wall_seconds': result['wall_seconds'],
                'cpu_seconds': result['cpu_seconds'],
                'diagnostic_sample_mean_choice': numerical_pick,
                'diagnostic_choice_excess_fixed_policy_cost': exact[numerical_pick] - min(exact.values()) if numerical_pick else None,
                'exact_fixed_policy_root_costs_PRIVATE_AUDIT': exact,
            }
            rows.append(row)
            full_records.append({'case_seed': seed, 'cap': cap, 'snapshot': state,
                                 'request': svc.ledger[0]['request'], 'response': result})
        if flips and example is None:
            job, values = flips[0]
            svc = ExperimentService(state, planning_seed=7300000 + index, work_limit=10000)
            queries = [make_request(svc, query_id='unconditional', replications=8, outputs=['event_trace'])]
            for v in ('pass', 'fail'):
                queries.append(make_request(svc, query_id='if-' + v, replications=8,
                                            conditions=[{'job': job, 'first_inspection': v}], outputs=['event_trace']))
            responses = [svc.submit(q) for q in queries]
            example = {'case_seed': seed, 'snapshot': state, 'conditioned_job': job,
                       'exact_fixed_policy_costs_PRIVATE_AUDIT': {'unconditional': exact, **values},
                       'requests': queries, 'responses': responses,
                       'note': 'Illustrative, selected after offline inspection. Not an agent-designed experiment or a live result.'}
    aggregate = []
    for cap in (128, 512, 100000):
        group = [r for r in rows if r['cap'] == cap]
        errors = [r['diagnostic_choice_excess_fixed_policy_cost'] for r in group
                  if r['diagnostic_choice_excess_fixed_policy_cost'] is not None]
        aggregate.append({
            'cap': cap, 'cases': cases,
            'completed_paths': sum(r['completed_paths'] for r in group),
            'requested_paths': sum(r['requested_paths'] for r in group),
            'cases_with_all_paths_completed': sum(r['completed_paths'] == r['requested_paths'] for r in group),
            'cases_with_paired_evidence': sum(r['paired_complete_replications'] > 0 for r in group),
            'median_paired_replications': median(r['paired_complete_replications'] for r in group),
            'median_work_used': median(r['work_used'] for r in group),
            'median_wall_seconds': median(r['wall_seconds'] for r in group),
            'diagnostic_picks_minimizing_exact_fixed_policy_cost': sum(abs(e) < 1e-8 for e in errors),
            'diagnostic_picks_available': len(errors),
            'diagnostic_mean_excess_fixed_policy_cost': mean(errors) if errors else None,
        })
    root = Path(__file__).resolve().parents[2]
    source_files = ['ED1_EXPERIMENT_CONTRACT.schema.json',
                    'studies/experiment_design_ed1/policy.py', 'studies/experiment_design_ed1/service.py',
                    'studies/experiment_design_ed1/qualify.py', 'studies/workshop_b2/reference.py',
                    'studies/workshop_b2/oracle.py', 'studies/workshop_b2_use/b2_use.py']
    summary = {'kind': 'offline_engineering_qualification', 'date': '2026-12-24', 'llm_calls': 0,
               'python': platform.python_version(), 'platform': platform.platform(),
               'source_parent_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
               'source_sha256': {p: sha256((root / p).read_bytes()).hexdigest() for p in source_files},
               'model_version': service.MODEL_VERSION, 'case_seeds': [6200000, 6200000 + cases - 1],
               'planning_seeds': [7300000, 7300000 + cases - 1], 'selection': 'third nontrivial rule decision',
               'failure_probability': .3, 'replications_per_root': 8,
               'native_transitions_matched_independent_calendar': checked,
               'native_rule_choices_matched_original_use_rule': rules,
               'snapshots_with_single_job_conditional_ranking_flip': conditional_flips,
               'aggregate': aggregate, 'cases': rows,
               'limitations': ['No live LLM, adaptive designer, final selector, or operational latency experiment.',
                               'Eight-sample completion is not exhaustive outcome enumeration.',
                               'Exact audit values follow the fixed rule, not optimal continuation.',
                               'Illustrative cases are development fixtures, not a frozen paper evaluation set.',
                               'Hardware-dependent runtimes include native simulator initialization; replay checks are extra audit work.']}
    (out / 'qualification.json').write_text(json.dumps(summary, indent=2) + '\n')
    (out / 'fixed_experiments.json').write_text(json.dumps(full_records, indent=2) + '\n')
    if example:
        (out / 'conditional_example.json').write_text(json.dumps(example, indent=2) + '\n')
    print(json.dumps({k: summary[k] for k in ('llm_calls', 'native_transitions_matched_independent_calendar',
                                             'native_rule_choices_matched_original_use_rule',
                                             'snapshots_with_single_job_conditional_ranking_flip', 'aggregate')}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('results/ed1/offline'))
    parser.add_argument('--cases', type=int, default=20)
    args = parser.parse_args()
    if args.cases <= 0:
        parser.error('--cases must be positive')
    qualify(args.out, args.cases)
