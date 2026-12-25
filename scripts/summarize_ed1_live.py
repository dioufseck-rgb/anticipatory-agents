"""Read-only audit/export of ED1 journals. Never sends requests to a provider.

Run the private evaluator separately first if action regret is wanted. Publishing
the resulting directory is an operator action, not a side effect of this script.
"""
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import mean, median


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def table(path, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def summarize(run, out):
    run, out = Path(run), Path(out)
    records = {p.relative_to(run).as_posix(): json.loads(p.read_text())
               for p in sorted(run.rglob('*.json'))}
    manifest = records['manifest.json']
    calls = sorted((v for k, v in records.items() if k.startswith('provider/call-')),
                   key=lambda r: r['submitted_at_unix'])
    if any(c['status'] in ('queued', 'in_progress', 'submitting', 'uncertain_submission') for c in calls):
        raise RuntimeError('Run has unresolved generations; do not export a final archive.')
    episodes = {(int(k.split('-')[1]), v['arm']): v for k, v in records.items()
                if re.fullmatch(r'case-\d+-[DFA]\.json', k)}
    if any(v['status'] == 'running' for v in episodes.values()):
        raise RuntimeError('Run still active; do not export a final archive.')
    evaluation = records.get('evaluation_PRIVATE.json', {})
    scores = {(r['case'], r['arm']): r for r in evaluation.get('cases', [])}
    case_rows, decisions, queries, call_rows = [], [], [], []
    for call in calls:
        usage = call.get('usage') or {}
        request = call['request']
        call_rows.append({'call_id': call['call_id'], 'arm': call['call_id'].split('/')[1],
                          'role': request['role'], 'status': call['status'],
                          'input_tokens': usage.get('input'), 'cached_input_tokens': usage.get('cached_input'),
                          'output_tokens_including_reasoning': usage.get('output'),
                          'known_usd': call.get('estimated_usd'),
                          'unknown_usage_reserved_usd': call['reservation_usd'] if call.get('estimated_usd') is None else 0,
                          'provider_seconds': call.get('active_seconds'),
                          'input_payload_bytes': len(json.dumps(request['payload'], separators=(',', ':')).encode()),
                          'max_output_tokens': request['max_output_tokens']})
    for i, initial in enumerate(manifest['snapshots']):
        for arm in manifest['arms']:
            episode = episodes.get((i, arm), {})
            score = scores.get((i, arm), {})
            es = episode.get('decisions', [])
            cs = [r for r in call_rows if r['call_id'].startswith(f'case-{i}/{arm}/')]
            regret = score.get('sum_action_regret_PRIVATE')
            dscores = {r['snapshot_id']: r for r in score.get('chosen_decisions', [])}
            case_rows.append({'case': i, 'arm': arm, 'status': episode.get('status', 'not_started'),
                              'error': episode.get('error'), 'realized_cost': episode.get('terminal_cost'),
                              'initial_expected_optimum': score.get('initial_optimum_PRIVATE'),
                              'sum_action_regret_along_realized_path': regret,
                              'nontrivial_decisions_attempted': len(es),
                              'selected_decisions': sum(d['status'] == 'selected' for d in es),
                              'model_transitions': sum(d.get('model_work', 0) for d in es),
                              'native_model_calls': sum(d.get('native_simulator_calls', 0) for d in es),
                              'api_submissions': len(cs),
                              'known_usd': sum(c['known_usd'] or 0 for c in cs),
                              'reserved_usd': sum(c['unknown_usage_reserved_usd'] for c in cs),
                              'episode_wall_seconds': episode.get('episode_wall_seconds'),
                              'provider_seconds': sum(c['provider_seconds'] or 0 for c in cs)})
            for d in es:
                accepted = [q for q in d['experiments'] if q['response']['status'] == 'ok']
                s = dscores.get(d['snapshot_id'], {})
                selection = d.get('selection', {})
                paired = [len(q['response']['paired_complete_replications']) for q in accepted]
                decisions.append({'case': i, 'arm': arm, 'decision_id': d['decision_id'],
                                  'status': d['status'], 'action': selection.get('action'),
                                  'action_regret': s.get('action_regret_PRIVATE'),
                                  'design_rounds': len(d['design_rounds']),
                                  'explicit_stop': any(r['status'] == 'stopped' for r in d['design_rounds']),
                                  'accepted_queries': len(accepted),
                                  'rejected_queries': len(d['experiments']) - len(accepted),
                                  'model_transitions': d.get('model_work', 0),
                                  'model_wall_seconds': sum(q['response']['wall_seconds'] for q in accepted),
                                  'queries_with_completed_pair': sum(n > 0 for n in paired),
                                  'chosen_action_simulated': any(selection.get('action') in q['request']['root_actions'] for q in accepted)})
                for q in d['experiments']:
                    request, response = q['request'], q['response']
                    queries.append({'case': i, 'arm': arm, 'decision_id': d['decision_id'],
                                    'query_id': request.get('query_id'), 'status': response['status'],
                                    'error': response.get('error'),
                                    'roots': json.dumps(request.get('root_actions')),
                                    'conditions': json.dumps(request.get('conditions')),
                                    'horizon': json.dumps(request.get('horizon')),
                                    'replications_requested': request.get('replications'),
                                    'outputs': json.dumps(request.get('outputs')),
                                    'condition_probability': response.get('condition_probability'),
                                    'paired_complete_replications': len(response.get('paired_complete_replications', [])),
                                    'paths_completed': sum(p['status'] == 'completed' for p in response.get('paths', [])),
                                    'paths_requested': len(response.get('paths', [])),
                                    'work_used': response.get('work_used'),
                                    'wall_seconds': response.get('wall_seconds')})
    complete = [i for i in range(len(manifest['snapshots']))
                if all(episodes.get((i, arm), {}).get('status') == 'completed' for arm in manifest['arms'])]
    arms = {}
    for arm in manifest['arms']:
        cr = [r for r in case_rows if r['arm'] == arm]
        completed = [r for r in cr if r['status'] == 'completed']
        common = [r for r in completed if r['case'] in complete]
        ds = [r for r in decisions if r['arm'] == arm]
        cs = [r for r in call_rows if r['arm'] == arm]
        aq = [q for q in queries if q['arm'] == arm and q['status'] == 'ok']
        arms[arm] = {'assigned': len(cr), 'status_counts': dict(Counter(r['status'] for r in cr)),
                     'mean_realized_cost_completed_only': mean(r['realized_cost'] for r in completed) if completed else None,
                     'all_three_complete_mean_realized_cost': mean(r['realized_cost'] for r in common) if common else None,
                     'all_three_complete_mean_action_regret': mean(r['sum_action_regret_along_realized_path'] for r in common) if common and all(r['sum_action_regret_along_realized_path'] is not None for r in common) else None,
                     'all_three_complete_mean_provider_seconds': mean(r['provider_seconds'] for r in common) if common else None,
                     'all_three_complete_mean_episode_wall_seconds': mean(r['episode_wall_seconds'] for r in common) if common else None,
                     'all_three_complete_mean_api_usd': mean(r['known_usd'] for r in common) if common else None,
                     'sum_action_regret_completed_only': sum(r['sum_action_regret_along_realized_path'] or 0 for r in completed),
                     'initial_expected_optimum_sum_completed_only': sum(r['initial_expected_optimum'] or 0 for r in completed),
                     'optimal_choices_all_valid': sum(r['action_regret'] is not None and r['action_regret'] < 1e-8 for r in ds),
                     'scored_valid_choices': sum(r['action_regret'] is not None for r in ds),
                     'api_submissions': len(cs), 'designer_submissions': sum(c['role'] == 'designer' for c in cs),
                     'known_usd': sum(c['known_usd'] or 0 for c in cs),
                     'designer_known_usd': sum(c['known_usd'] or 0 for c in cs if c['role'] == 'designer'),
                     'selector_known_usd': sum(c['known_usd'] or 0 for c in cs if c['role'] == 'selector'),
                     'input_tokens_reported': sum(c['input_tokens'] or 0 for c in cs),
                     'cached_input_tokens_reported': sum(c['cached_input_tokens'] or 0 for c in cs),
                     'output_tokens_including_reasoning_reported': sum(c['output_tokens_including_reasoning'] or 0 for c in cs),
                     'unknown_usage_reserved_usd': sum(c['unknown_usage_reserved_usd'] for c in cs),
                     'provider_seconds': sum(c['provider_seconds'] or 0 for c in cs),
                     'episode_wall_seconds_all_started': sum(r['episode_wall_seconds'] or 0 for r in cr),
                     'designer_provider_seconds': sum(c['provider_seconds'] or 0 for c in cs if c['role'] == 'designer'),
                     'selector_provider_seconds': sum(c['provider_seconds'] or 0 for c in cs if c['role'] == 'selector'),
                     'median_provider_seconds_per_submission': median(c['provider_seconds'] or 0 for c in cs) if cs else None,
                     'model_transitions': sum(d['model_transitions'] for d in ds),
                     'model_wall_seconds': sum(d['model_wall_seconds'] for d in ds),
                     'explicit_design_stops': sum(d['explicit_stop'] for d in ds),
                     'accepted_queries': sum(d['accepted_queries'] for d in ds),
                     'conditional_queries': sum(bool(json.loads(q['conditions'])) for q in aq),
                     'short_horizon_queries': sum(json.loads(q['horizon'])['kind'] == 'events' for q in aq),
                     'requested_replications_distribution': dict(Counter(q['replications_requested'] for q in aq)),
                     'rejected_queries': sum(d['rejected_queries'] for d in ds)}
    comparisons = []
    for first, second in [('F', 'D'), ('A', 'D'), ('A', 'F')]:
        if first not in arms or second not in arms:
            continue
        pair_cases = [i for i in range(len(manifest['snapshots']))
                      if all(episodes.get((i, arm), {}).get('status') == 'completed' for arm in (first, second))]
        differences = [episodes[(i, first)]['terminal_cost'] - episodes[(i, second)]['terminal_cost'] for i in pair_cases]
        regrets = [scores[(i, first)]['sum_action_regret_PRIVATE'] - scores[(i, second)]['sum_action_regret_PRIVATE']
                   for i in pair_cases if (i, first) in scores and (i, second) in scores]
        comparisons.append({'comparison': first + '_minus_' + second, 'complete_paired_cases': len(pair_cases),
                            'case_indices': pair_cases,
                            'realized_cost_differences': differences,
                            'sampled_action_regret_differences': regrets,
                            'mean_sampled_action_regret_difference': mean(regrets) if regrets else None,
                            'mean_realized_difference': mean(differences) if differences else None,
                            'wins_ties_losses': [sum(x < 0 for x in differences), sum(x == 0 for x in differences), sum(x > 0 for x in differences)]})
    output = {'run': run.name, 'prompt_version': manifest['prompt_version'],
              'note': 'Development/calibration evidence, not confirmation. Realized cost uses one shared world per case; action regret uses private optimal continuation at visited states, not exact whole-policy expected cost.',
              'complete_paired_cases': complete, 'arms': arms, 'comparisons': comparisons}
    package = {'format': 'ed1-visible-audit-v1', 'files': records}
    encoded = json.dumps(package, sort_keys=True, separators=(',', ':')).encode()
    if re.search(rb'sk-[A-Za-z0-9_-]{16,}|Bearer\s+[A-Za-z0-9_-]{16,}', encoded):
        raise RuntimeError('Potential credential in archive; refusing export.')
    out.mkdir(parents=True, exist_ok=True)
    archive = out / 'visible_records.json.gz'
    archive.write_bytes(gzip.compress(encoded, mtime=0))
    output['evidence_archive_sha256'] = sha256(archive.read_bytes()).hexdigest()
    dump(out / 'metrics.json', output)
    table(out / 'cases.csv', case_rows)
    table(out / 'decisions.csv', decisions)
    table(out / 'queries.csv', queries)
    table(out / 'calls.csv', call_rows)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.run, args.out), indent=2))
