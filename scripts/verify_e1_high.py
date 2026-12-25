#!/usr/bin/env python3
"""Verify a completed E1 high-effort archive offline; never submit API requests.

Requires the repository dependencies used by the exact B2 evaluator. By default,
writes ARCHIVE/verification.json. Use --output to preserve a previous verification.
Exit 0 means verification passed, 1 means a recorded mismatch, and 2 means invalid
or incomplete input. No waiting or live-run resumption is performed.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean, median
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studies.experiment_design_ed1.qualify import to_use
from studies.experiment_design_ed1.service import snapshot_id
from studies.workshop_b2_use.b2_use import Solver, actions


def verify(archive):
    """Recompute the original live-001 verification without modifying its inputs."""
    archive = Path(archive).resolve()
    manifest = json.loads((archive / 'manifest.json').read_text())
    summary = json.loads((archive / 'summary.json').read_text())
    if not manifest.get('live') or not summary.get('live'):
        raise ValueError('Expected a live E1 high-effort calibration archive.')
    files = sorted((archive / 'provider').glob('call-*.json'))
    rows = [json.loads(path.read_text()) for path in files]
    prices = manifest['price_quote']['per_million']
    issues = []

    def check(condition, message):
        if not condition:
            issues.append(message)

    def same(first, second):
        return math.isclose(first, second, rel_tol=1e-10, abs_tol=1e-10)

    usage = {key: sum((row.get('usage') or {}).get(key, 0) for row in rows)
             for key in ('input', 'cached_input', 'output')}
    known = 0.0
    unknown_reserved = 0.0
    for row in rows:
        reported = row.get('usage')
        if reported is None:
            unknown_reserved += row['reservation_usd']
            check(row.get('estimated_usd') is None,
                  'Missing usage has non-null cost: ' + row['call_id'])
        else:
            value = ((reported['input'] - reported['cached_input']) * prices['input']
                     + reported['cached_input'] * prices['cached_input']
                     + reported['output'] * prices['output']) / 1e6
            known += value
            check(same(value, row['estimated_usd']),
                  'Per-call price mismatch: ' + row['call_id'])
        request = row['request']
        check(request['model'] == manifest['config']['model'],
              'Model mismatch: ' + row['call_id'])
        check(request['reasoning'] == 'high', 'Reasoning mismatch: ' + row['call_id'])
        check(request['max_output_tokens'] == manifest['config']['selector_tokens'],
              'Output cap mismatch: ' + row['call_id'])
        check(request['payload'].get('experiments') == [],
              'Direct arm received experiments: ' + row['call_id'])

    accounting = summary['accounting']
    elapsed = sum(row.get('active_seconds', 0) for row in rows)
    check(accounting['generation_submissions'] == len(rows), 'Call count mismatch')
    check(accounting['live_generation_submissions'] == len(rows), 'Live call count mismatch')
    check(accounting['tokens_with_reported_usage'] == usage, 'Usage aggregate mismatch')
    check(same(accounting['estimated_known_usd'], known), 'Aggregate cost mismatch')
    check(same(accounting['unknown_usage_reserved_usd'], unknown_reserved),
          'Unknown reservation mismatch')
    check(same(accounting['active_provider_seconds'], elapsed), 'Provider time mismatch')
    check(accounting['missing_usage_records'] == sum(row.get('usage') is None for row in rows),
          'Missing usage count mismatch')
    check(len(rows) <= manifest['max_calls'], 'Call ceiling exceeded')
    check(known + unknown_reserved <= manifest['max_usd'] + 1e-9, 'Dollar ceiling exceeded')

    source_checks = {}
    for name, digest in manifest['source_hashes'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError('Source path is outside the repository.')
        source_checks[name] = sha256(path.read_bytes()).hexdigest() == digest
        check(source_checks[name], 'Source changed: ' + name)
    check((archive / 'runner_source.py').read_bytes()
          == (ROOT / 'scripts/price_e1_high.py').read_bytes(), 'Runner snapshot mismatch')

    case_rows = []
    episode_files = []
    for index, initial in enumerate(manifest['cases']):
        path = archive / 'episodes' / f'case-{index}.json'
        if not path.exists():
            case_rows.append({'case': index, 'status': 'unstarted', 'chosen_decisions': []})
            continue
        episode_files.append(path)
        episode = json.loads(path.read_text())
        start, jobs = to_use(initial)
        solver = Solver(jobs, .3)
        state = initial
        decisions = []
        for step in episode['steps']:
            check(snapshot_id(state) == step['snapshot_id_before'],
                  f'Case {index} state mismatch before step {step["step"]}')
            if not step['forced']:
                solver_state, _ = to_use(state)
                names = sorted(initial['jobs'])
                mapping = {'wait' if action[0] == 'wait'
                           else action[0] + ':' + names[action[2]]: action
                           for action in actions(solver_state, jobs)}
                q = solver.q(solver_state, mapping[step['action']])
                v = solver.v(solver_state)
                decisions.append({'at': state['now'], 'action': step['action'],
                                  'q_optimal_continuation': q, 'v_optimal_continuation': v,
                                  'action_regret': max(0, q - v)})
            observation = step['observation']
            state = {'now': observation['time'], 'jobs': initial['jobs'],
                     'done': observation['job_completion_times'],
                     'machines': observation['machines']}
        check(state == episode['final_state'], f'Case {index} reconstructed final state differs')
        norm = sum(initial['jobs'][job]['weight']
                   * max(0, completed_at - initial['jobs'][job]['due'])
                   for job, completed_at in state['done'].items())
        check(same(norm, episode['accrued_cost']), f'Case {index} accrued norm mismatch')
        if episode['status'] == 'completed':
            check(len(state['done']) == len(initial['jobs']),
                  f'Case {index} incomplete plant marked complete')
            check(same(norm, episode['terminal_cost']), f'Case {index} terminal norm mismatch')
        case_calls = [row for row in rows if row['call_id'].startswith(f'e1-high-{index}/')]
        check(all(decision.get('model_work') == 0
                  and decision.get('native_simulator_calls') == 0
                  and decision.get('experiments') == [] for decision in episode['decisions']),
              f'Case {index} direct arm model work not zero')
        case_rows.append({
            'case': index, 'status': episode['status'], 'error': episode.get('error'),
            'initial_expected_optimum': solver.v(start),
            'realized_terminal_cost': episode['terminal_cost'],
            'accrued_cost': episode['accrued_cost'], 'chosen_decisions': decisions,
            'chosen_count': len(decisions),
            'optimal_choices': sum(decision['action_regret'] < 1e-8 for decision in decisions),
            'pathwise_action_regret_sum': sum(decision['action_regret'] for decision in decisions),
            'failed_decisions_without_choice': sum(decision['status'] == 'failed'
                                                   for decision in episode['decisions']),
            'api_calls': len(case_calls),
            'api_usd': sum(row.get('estimated_usd') or 0 for row in case_calls),
            'episode_wall_seconds': episode['episode_wall_seconds'],
            'api_wait_polling_seconds': sum(row.get('active_seconds', 0) for row in case_calls),
        })

    counts = Counter(case['status'] for case in case_rows)
    check(summary['assigned_cases'] == len(case_rows), 'Assigned case count mismatch')
    check(summary['attempted_cases'] == len(episode_files), 'Attempted case count mismatch')
    check(summary['completed_cases'] == counts['completed'], 'Completed case count mismatch')
    check(summary['failed_or_paused_cases']
          == sum(value for key, value in counts.items() if key not in ('completed', 'unstarted')),
          'Failure/pause count mismatch')
    check(summary['unstarted_cases'] == counts['unstarted'], 'Unstarted case count mismatch')
    durations = [row.get('active_seconds', 0) for row in rows if row['status'] == 'completed']
    completed = [case for case in case_rows if case['status'] == 'completed']
    verified_files = [archive / 'manifest.json', archive / 'summary.json',
                      archive / 'runner_source.py', *files, *episode_files]
    return {
        'status': 'passed' if not issues else 'failed',
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'Independent post-run arithmetic, recorded-state reconstruction and exact optimal-continuation action scoring; no API requests, no controller inputs or policy adaptations.',
        'issues': issues, 'source_hashes_match': source_checks, 'case_counts': dict(counts),
        'call_status_counts': dict(Counter(row['status'] for row in rows)),
        'reported_usage_tokens': usage, 'usage_priced_usd': known,
        'unknown_usage_reserved_usd': unknown_reserved, 'api_wait_polling_seconds': elapsed,
        'latency_scope': 'active_seconds includes initial request, polling sleeps and response retrieval; it is not pure model compute time.',
        'completed_call_latency': {'count': len(durations),
                                  'mean': mean(durations) if durations else None,
                                  'median': median(durations) if durations else None,
                                  'min': min(durations) if durations else None,
                                  'max': max(durations) if durations else None},
        'provider_error_codes': dict(Counter(row.get('error_code') for row in rows
                                             if row.get('error_code'))),
        'output_token_cap_truncations': sum(row.get('error_code') == 'max_output_tokens'
                                           for row in rows),
        'cases': case_rows,
        'completed_case_aggregates': {
            'count': len(completed),
            'mean_api_usd': mean(case['api_usd'] for case in completed) if completed else None,
            'mean_episode_wall_seconds': mean(case['episode_wall_seconds'] for case in completed) if completed else None,
            'mean_realized_terminal_cost': mean(case['realized_terminal_cost'] for case in completed) if completed else None,
            'mean_pathwise_action_regret_sum': mean(case['pathwise_action_regret_sum'] for case in completed) if completed else None,
            'valid_choices': sum(case['chosen_count'] for case in completed),
            'optimal_choices': sum(case['optimal_choices'] for case in completed),
        },
        'regret_method': 'At each non-forced committed action in a visited state, compute max(0,Q*(state,action)-V*(state)) with the independent B2 exact Solver, first-inspection failure probability0.3 and observation-time revelation. Sum along the realized path. This is not exact expected whole-LLM-policy loss; real costs use one realized world per case.',
        'limitations': ['Three development cases; no paired live low/model arms here.',
                       'Simulated clock pauses during API deliberation.',
                       'API costs are actual reported token usage multiplied by the recorded price quote, not a billing-invoice reconciliation.'],
        'artifact_sha256': {str(path.relative_to(archive)): sha256(path.read_bytes()).hexdigest()
                            for path in verified_files},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', required=True, type=Path)
    parser.add_argument('--output', type=Path,
                        help='Output JSON path; defaults to ARCHIVE/verification.json.')
    args = parser.parse_args()
    try:
        result = verify(args.archive)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(f'Cannot verify archive: {error}')
    destination = args.output or args.archive / 'verification.json'
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + '.tmp')
    temporary.write_text(json.dumps(result, indent=2) + '\n')
    temporary.replace(destination)
    print(json.dumps({key: result[key] for key in
                      ('status', 'issues', 'case_counts', 'call_status_counts',
                       'reported_usage_tokens', 'usage_priced_usd',
                       'unknown_usage_reserved_usd', 'completed_case_aggregates')}, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    sys.exit(main())
