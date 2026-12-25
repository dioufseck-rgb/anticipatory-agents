#!/usr/bin/env python3
"""Offline audit and aggregate report for the matched three-case E1 pilot.

Never imports an API client or submits/retrieves a response. Replays stored JSON
through the frozen controller, independently replays physical events through the
calendar oracle, and privately scores actions with the B2 dynamic program.
"""
import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies.experiment_design_ed1.controller import Controller, ControllerConfig
from studies.experiment_design_ed1.provider import EpisodeFailure, HaltRun, canonical
from studies.experiment_design_ed1.qualify import to_use
from studies.experiment_design_ed1.service import snapshot_id
from studies.workshop_b2 import oracle
from studies.workshop_b2_use.b2_use import Solver, actions
from scripts.verify_e1_high import verify as verify_high


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def stable(value):
    """Remove measurement noise, never model values or logical work counts."""
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in ('wall_seconds', 'cpu_seconds')}
    if isinstance(value, list):
        return [stable(v) for v in value]
    return value


class ReplayProvider:
    def __init__(self, rows, check):
        self.rows, self.check, self.used = rows, check, set()

    def complete(self, call_id, call):
        self.check(call_id in self.rows, 'Missing journal call: ' + call_id)
        if call_id not in self.rows:
            raise HaltRun('missing_journal_call')
        row = self.rows[call_id]
        self.used.add(call_id)
        self.check(row['request'] == asdict(call), 'Replayed request differs: ' + call_id)
        if row.get('http_status') in (401, 403, 429):
            raise HaltRun('provider_access_or_rate_limit_rejected; no further submissions')
        if row['status'] in ('queued', 'in_progress', 'submitting', 'uncertain_submission'):
            raise HaltRun('unresolved_journal_response')
        if row['status'] != 'completed':
            raise EpisodeFailure('provider_' + row['status'])
        try:
            def unique(pairs):
                result = {}
                for k, v in pairs:
                    if k in result:
                        raise ValueError('duplicate JSON key')
                    result[k] = v
                return result
            def no_constant(value):
                raise ValueError('nonfinite JSON constant')
            return json.loads(row['output_text'], object_pairs_hook=unique, parse_constant=no_constant)
        except (ValueError, TypeError):
            raise EpisodeFailure('invalid_json_output') from None


def public_actions(state):
    converted, jobs = to_use(state)
    names = sorted(state['jobs'])
    available = actions(converted, jobs)
    return {'wait' if a[0] == 'wait' else a[0] + ':' + names[a[2]]: a for a in available}


def calendar_step(state, action_id, outcomes):
    """Independent calendar implementation; no native-world transition calls."""
    action = public_actions(state)[action_id]
    native = (['start', action[1], sorted(state['jobs'])[action[2]]] if action[0] == 'start'
              else ['inspect', action[1]] if action[0] == 'inspect' else None)
    committed = oracle.advance(state, native, state['now'], outcomes)
    occupied = set(committed['done']) | {m['job'] for m in committed['machines']}
    times = [m['end'] for m in committed['machines'] if m['end'] is not None]
    times += [p['release'] for j, p in committed['jobs'].items()
              if j not in occupied and p['release'] > committed['now']]
    at = min(times)
    result = oracle.advance(committed, None, at, outcomes)
    revealed = {m['job']: outcomes[m['job']] for m in committed['machines']
                if m['phase'] == 'inspect' and m['inspections'] == 0 and m['end'] == at}
    observation = dict(time=at, machines=deepcopy(result['machines']),
        technician_busy=any(m['phase'] in ('setup', 'inspect') for m in result['machines']),
        ready_for_inspection=[m['job'] for m in result['machines'] if m['phase'] == 'await_inspection'],
        job_completion_times=deepcopy(result['done']), committed_action=action_id,
        observed_first_inspections=revealed)
    return result, observation


def verify(archive, *, allow_dry=False):
    archive = Path(archive).resolve()
    protocol, manifest, summary = (read(archive / p) for p in
                                   ('pilot_protocol.json', 'manifest.json', 'summary.json'))
    if not protocol['live'] and not allow_dry:
        raise ValueError('Expected live archive; --allow-dry permits engineering checks only.')
    baseline = ROOT / protocol['historical_baseline']
    high_manifest, high_summary = read(baseline / 'manifest.json'), read(baseline / 'summary.json')
    issues = []
    def check(condition, message):
        if not condition:
            issues.append(message)
    def close(a, b, message):
        check(math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9), message)
    check(digest(baseline / 'manifest.json') == protocol['historical_baseline_manifest_sha256'], 'High manifest changed')
    check(digest(baseline / 'summary.json') == protocol['historical_baseline_summary_sha256'], 'High summary changed')
    check(manifest['snapshots'] == high_manifest['cases'], 'Matched inputs differ')
    check(manifest['world_seed_start_PRIVATE'] == high_manifest['world_seed'] == protocol['world_seed'], 'World seeds differ')
    check(manifest['planning_seed_start_PRIVATE'] == high_manifest['planning_seed'] == protocol['planning_seed'], 'Planning seeds differ')
    check(manifest['controller_config'] == protocol['config'], 'Low controller configuration differs')
    check(protocol['config']['reasoning'] == 'low', 'Low arms reasoning differs')
    check(protocol['config']['selector_tokens'] == high_manifest['config']['selector_tokens'], 'Selector caps differ')
    check(manifest['arms'] == ['D', 'F', 'A'], 'Arm coverage differs')
    wanted = [dict(case=i, arm=a) for i in range(3) for a in ('D', 'F', 'A')]
    check(protocol['planned_assignments'] == wanted, 'Assignment protocol differs')
    source_checks = {p: digest(ROOT / p) == h for p, h in protocol['source_sha256'].items()}
    check(all(source_checks.values()), 'Frozen sources changed')
    check((archive / 'runner_source.py').read_bytes() == (ROOT / 'scripts/run_e1_matched_live.py').read_bytes(), 'Runner snapshot differs')
    for filename, h in manifest['source_sha256'].items():
        check(digest(ROOT / 'studies/experiment_design_ed1' / filename) == h, 'Runtime source differs: ' + filename)
    files = sorted((archive / 'provider').glob('call-*.json'))
    all_rows = [read(p) for p in files]
    rows = {r['call_id']: r for r in all_rows}
    check(len(rows) == len(all_rows), 'Duplicate call IDs')
    prices = protocol['price_quote']['per_million']
    usage = Counter(); known = unknown = seconds = 0.0
    for row in all_rows:
        request = row['request']; call_id = row['call_id']
        check(sha256(canonical(request).encode()).hexdigest() == row['request_sha256'], 'Request hash differs: ' + call_id)
        check(request['model'] == protocol['config']['model'] and request['reasoning'] == 'low', 'Model/effort differs: ' + call_id)
        cap = protocol['config']['designer_tokens'] if request['role'] == 'designer' else protocol['config']['selector_tokens']
        check(request['max_output_tokens'] == cap, 'Call cap differs: ' + call_id)
        if row.get('usage') is None:
            unknown += row['reservation_usd']
            check(row.get('estimated_usd') is None, 'Unknown usage priced: ' + call_id)
        else:
            u = row['usage']; usage.update(u)
            price = ((u['input'] - u['cached_input']) * prices['input'] + u['cached_input'] * prices['cached_input']
                     + u['output'] * prices['output']) / 1e6 if protocol['live'] else 0
            close(price, row['estimated_usd'], 'Per-call price differs: ' + call_id)
            known += price
        seconds += row.get('active_seconds', 0)
    billing = summary['provider']
    close(known, billing['estimated_known_usd'], 'Aggregate billing differs')
    close(unknown, billing['unknown_usage_reserved_usd'], 'Aggregate unknown reservation differs')
    close(seconds, billing['active_provider_seconds'], 'Aggregate provider time differs')
    check(dict(usage) == billing['tokens_with_reported_usage'] or
          {k: usage[k] for k in ('input', 'cached_input', 'output')} == billing['tokens_with_reported_usage'], 'Usage aggregate differs')
    check(billing['generation_submissions'] == len(all_rows) <= protocol['max_calls'], 'Call count differs/exceeds ceiling')
    check(known + unknown <= protocol['incremental_ceiling_usd'] + 1e-9, 'Incremental ceiling exceeded')
    close(protocol['prior_spend_usd'], high_summary['accounting']['estimated_known_usd'], 'Prior spend differs')
    check(protocol['prior_spend_usd'] + known + unknown <= protocol['combined_ceiling_usd'] + 1e-9, 'Combined ceiling exceeded')

    replay = ReplayProvider(rows, check)
    config = ControllerConfig(**protocol['config'])
    cases = []; physical_steps = 0; query_entries = 0; choices = 0
    for assignment in wanted:
        i, arm = assignment['case'], assignment['arm']
        path = archive / f'case-{i}-{arm}.json'
        if not path.exists():
            cases.append(dict(case=i, arm=arm, status='unstarted')); continue
        episode = read(path); state = deepcopy(manifest['snapshots'][i]); worksheet = ''; observations = []
        check(episode['assignment_id'] == f'case-{i}/{arm}' and episode['arm'] == arm, 'Episode identity differs')
        names = sorted(state['jobs'])
        outcomes = {j: 'fail' if int.from_bytes(sha256(f'ED1-world-v1:{protocol["world_seed"] + i}:{j}'.encode()).digest()[:8], 'big') / 2**64 < .3 else 'pass' for j in names}
        initial, jobs = to_use(state); solver = Solver(jobs, .3)
        decision_rows = []; decision_index = 0; controller = Controller(replay, arm, config)

        def replay_decision(record):
            nonlocal query_entries
            selection = None
            try:
                selection = controller.decide(state, decision_id=record['decision_id'],
                    planning_seed=protocol['planning_seed'] + i, case_index=i, decision_index=decision_index,
                    worksheet=worksheet, observations=observations, failure_probability=.3)
            except (EpisodeFailure, HaltRun):
                check(record['status'] == 'failed', 'Replayed decision unexpectedly failed: ' + record['decision_id'])
            got, expected = stable(controller.last_record), stable(record)
            # Pending transport detail can change on replay, but never creates a result.
            if got.get('status') == 'failed' and expected.get('status') == 'failed':
                for key in ('error', 'error_type'):
                    got.pop(key, None); expected.pop(key, None)
            check(got == expected, 'Native query/decision replay differs: ' + record['decision_id'])
            query_entries += len(record['experiments'])
            if arm == 'D':
                check(record['experiments'] == [] and record['model_work'] == 0 and record['native_simulator_calls'] == 0,
                      'Direct arm used model: ' + record['decision_id'])
            return selection

        for step_index, step in enumerate(episode['steps']):
            check(step['step'] == step_index and step['snapshot_id_before'] == snapshot_id(state), 'State/step identity differs')
            available = public_actions(state)
            check(step['action'] in available, 'Illegal committed action')
            check(step['forced'] == (len(available) == 1), 'Forced-action label differs')
            if not step['forced']:
                record = episode['decisions'][decision_index]
                selection = replay_decision(record)
                check(selection is not None and selection['action'] == step['action'], 'Selected and committed actions differ')
                if selection:
                    worksheet = selection['worksheet']
                converted, _ = to_use(state)
                q, v = solver.q(converted, available[step['action']]), solver.v(converted)
                decision_rows.append(dict(at=state['now'], action=step['action'], q_optimal_continuation=q,
                    v_optimal_continuation=v, action_regret=max(0, q-v)))
                choices += 1; decision_index += 1
            state, observed = calendar_step(state, step['action'], outcomes)
            check(step['observation'] == observed, f'Calendar world/report differs: {i}/{arm}/{step_index}')
            observations.append(observed); physical_steps += 1
        for record in episode['decisions'][decision_index:]:
            check(record['status'] == 'failed', 'Uncommitted selected decision')
            replay_decision(record); decision_index += 1
        check(state == episode['final_state'], 'Final state differs')
        norm = sum(state['jobs'][j]['weight'] * max(0, t-state['jobs'][j]['due']) for j, t in state['done'].items())
        close(norm, episode['accrued_cost'], 'Accrued norm differs')
        if episode['status'] == 'completed':
            check(len(state['done']) == len(names), 'Incomplete operation marked completed')
            close(norm, episode['terminal_cost'], 'Terminal norm differs')
        else:
            check(episode['terminal_cost'] is None, 'Incomplete operation has terminal cost')
        call_rows = [r for r in all_rows if r['call_id'].startswith(f'case-{i}/{arm}/')]
        cases.append(dict(case=i, arm=arm, status=episode['status'], error=episode.get('error'),
            initial_expected_optimum=solver.v(initial), realized_terminal_cost=episode['terminal_cost'],
            accrued_cost=norm, chosen_decisions=decision_rows, chosen_count=len(decision_rows),
            optimal_choices=sum(d['action_regret'] < 1e-9 for d in decision_rows),
            pathwise_action_regret_sum=sum(d['action_regret'] for d in decision_rows),
            failed_decisions_without_choice=len(episode['decisions'])-len(decision_rows),
            api_calls=len(call_rows), api_usd=sum(r.get('estimated_usd') or 0 for r in call_rows),
            episode_wall_seconds=episode['episode_wall_seconds'],
            api_wait_polling_seconds=sum(r.get('active_seconds', 0) for r in call_rows),
            model_transitions=sum(d['model_work'] for d in episode['decisions']),
            native_simulator_calls=sum(d['native_simulator_calls'] for d in episode['decisions']),
            accepted_queries=sum(e['response']['status']=='ok' for d in episode['decisions'] for e in d['experiments']),
            rejected_queries=sum(e['response']['status']=='rejected' for d in episode['decisions'] for e in d['experiments']),
            designer_calls=sum(r['request']['role']=='designer' for r in call_rows)))
    check(replay.used == set(rows), 'Unused or unjournaled replay calls')
    counts = Counter(r['status'] for r in cases)
    check(summary['planned_assignments'] == 9, 'Planned assignment count differs')
    check(summary['completed_assignments'] == counts['completed'], 'Completed count differs')
    check(summary['failed_assignments'] == counts['failed'], 'Failed count differs')
    check(summary['terminal_assignments'] == counts['completed'] + counts['failed'], 'Terminal assignment count differs')
    if summary['halt'] is None:
        check(counts['completed'] + counts['failed'] == 9, 'Unhalted run lacks terminal assignments')
    else:
        check(counts['paused'] == 1, 'Halted run does not retain exactly one paused assignment')
    expected_files = {f'case-{i}-{a}.json' for i in range(3) for a in ('D','F','A')}
    check({p.name for p in archive.glob('case-*-*.json')} <= expected_files, 'Unexpected episode assignment file')
    high = verify_high(baseline)
    check(high['status'] == 'passed', 'Historical high verification failed')
    high_calendar_steps = 0
    for i, initial in enumerate(high_manifest['cases']):
        state = deepcopy(initial)
        outcomes = {j: 'fail' if int.from_bytes(sha256(f'ED1-world-v1:{protocol["world_seed"]+i}:{j}'.encode()).digest()[:8], 'big') / 2**64 < .3 else 'pass' for j in state['jobs']}
        for step in read(baseline/'episodes'/f'case-{i}.json')['steps']:
            state, observed = calendar_step(state, step['action'], outcomes)
            check(step['observation'] == observed, f'High calendar world/report differs: {i}/{step["step"]}')
            high_calendar_steps += 1
    arms = {}
    for arm in ('D', 'F', 'A'):
        selected = [r for r in cases if r['arm'] == arm]
        complete = [r for r in selected if r['status'] == 'completed']
        arms[arm] = dict(assigned=3, status_counts=dict(Counter(r['status'] for r in selected)),
            completed=len(complete), mean_realized_cost=mean(r['realized_terminal_cost'] for r in complete) if complete else None,
            mean_pathwise_action_regret=mean(r['pathwise_action_regret_sum'] for r in complete) if complete else None,
            api_usd=sum(r.get('api_usd',0) for r in selected), api_calls=sum(r.get('api_calls',0) for r in selected),
            episode_wall_seconds=sum(r.get('episode_wall_seconds',0) for r in selected),
            optimal_choices=sum(r.get('optimal_choices',0) for r in selected), chosen_count=sum(r.get('chosen_count',0) for r in selected),
            native_simulator_calls=sum(r.get('native_simulator_calls',0) for r in selected),
            designer_calls=sum(r.get('designer_calls',0) for r in selected))
        reported=summary['arms'][arm]
        check(reported['assigned']==3 and reported['completed']==len(complete) and
              reported['failed']==sum(r['status']=='failed' for r in selected), 'Arm assignment counts differ: '+arm)
        close(reported['known_api_usd'], arms[arm]['api_usd'], 'Arm billing differs: '+arm)
        check(reported['designer_calls']==arms[arm]['designer_calls'], 'Arm designer count differs: '+arm)
        check(reported['selector_calls']+reported['designer_calls']==arms[arm]['api_calls'], 'Arm call counts differ: '+arm)
        if complete:
            close(reported['mean_cost_completed_only'], arms[arm]['mean_realized_cost'], 'Arm norm mean differs: '+arm)
    high_cases = {r['case']: r for r in high['cases']}
    comparisons = []
    for arm, base_arm in [('D','high_D'),('F','high_D'),('A','high_D'),('F','D'),('A','D'),('A','F')]:
        left = {r['case']: r for r in cases if r['arm'] == arm and r['status']=='completed'}
        right = high_cases if base_arm == 'high_D' else {r['case']:r for r in cases if r['arm']==base_arm and r['status']=='completed'}
        ids = sorted(set(left)&set(right)); differences=[]
        for i in ids:
            differences.append(dict(case=i, realized_cost=left[i]['realized_terminal_cost']-right[i]['realized_terminal_cost'],
                pathwise_action_regret=left[i]['pathwise_action_regret_sum']-right[i]['pathwise_action_regret_sum'],
                api_usd=left[i]['api_usd']-right[i]['api_usd'],
                episode_wall_seconds=left[i]['episode_wall_seconds']-right[i]['episode_wall_seconds']))
        comparisons.append(dict(arm=arm, comparator=base_arm, complete_paired_cases=ids, differences=differences,
            mean_differences={k:mean(d[k] for d in differences) for k in ('realized_cost','pathwise_action_regret','api_usd','episode_wall_seconds')} if differences else {}))
    artifacts = [archive/'pilot_protocol.json', archive/'manifest.json', archive/'summary.json', archive/'runner_source.py',
                 *files, *sorted(archive.glob('case-*-*.json'))]
    return dict(status='passed' if not issues else 'failed', checked_at_utc=datetime.now(timezone.utc).isoformat(),
        live=protocol['live'], issues=issues, assigned=9, status_counts=dict(counts), source_hashes_match=source_checks,
        checks=dict(independent_calendar_steps=physical_steps, high_baseline_calendar_steps=high_calendar_steps,
                    replayed_calls=len(replay.used),
                    replayed_query_ledger_entries=query_entries, privately_scored_choices=choices),
        call_status_counts=dict(Counter(r['status'] for r in all_rows)), usage_tokens=dict(usage),
        usage_priced_usd=known, unknown_usage_reserved_usd=unknown,
        combined_with_high_usd=known+protocol['prior_spend_usd'], api_wait_polling_seconds=seconds,
        cases=cases, arms=arms, high_baseline=high['completed_case_aggregates'], comparisons=comparisons,
        artifact_sha256={str(p.relative_to(archive)):digest(p) for p in artifacts},
        limitations=['Three previously observed calibration cases, not a confirmation study.',
            'All clocks pause during API calls; measured times include retrieval and polling.',
            'Pathwise action regret is not exact expected whole-policy regret.',
            'Query replay reuses the frozen model service; independent calendar replay verifies actual physical transitions.',
            'Cost uses returned token usage and the recorded quote, not billing invoices.'])


def write_report(result, path):
    labels={'D':'Direct, low','F':'Fixed model experiments, low','A':'LLM-designed experiments, low'}
    h=result['high_baseline']
    lines=['# Matched E1 live development pilot','',
        f"Audit: **{result['status']}**. Nine newly assigned low-effort episodes on the three previously observed high-effort calibration cases. This is descriptive development evidence.",'',
        '| Arm | Completed | Mean pathwise action regret | Mean realized loss | API cost, all assignments | Mean episode seconds, completed |',
        '|---|---:|---:|---:|---:|---:|',
        f"| Direct, high (historical) | {h['count']}/3 | {h['mean_pathwise_action_regret_sum']:.6f} | {h['mean_realized_terminal_cost']:.3f} | ${h['mean_api_usd']*h['count']:.6f} | {h['mean_episode_wall_seconds']:.1f} |"]
    for arm,v in result['arms'].items():
        complete=[r for r in result['cases'] if r['arm']==arm and r['status']=='completed']
        metrics=[f"{v['mean_pathwise_action_regret']:.6f}",f"{v['mean_realized_cost']:.3f}",f"{mean(r['episode_wall_seconds'] for r in complete):.1f}"] if complete else ['—']*3
        lines.append(f"| {labels[arm]} | {v['completed']}/3 | {metrics[0]} | {metrics[1]} | ${v['api_usd']:.6f} | {metrics[2]} |")
    lines+=['',f"New API cost: ${result['usage_priced_usd']:.6f}; combined with high: ${result['combined_with_high_usd']:.6f}. Unknown-usage reservations: ${result['unknown_usage_reserved_usd']:.6f}.",'',
        'F uses supplied native PythonPDEVS rollouts under fixed_rule_v1. A chooses actions, conditions, horizon and replication counts for its experiments. Exact action values appear only in this offline evaluator. All arms receive the same clean state, legal actions, rule description and factual worksheet. The model and continuation rule are supplied; no model construction or repair is tested.','',
        'The high arm ran first. Low D/F/A share the same model version, low reasoning and 32,768-token selector cap. API time is measured while simulation time is paused. Three case pairs do not establish general superiority or reliable equivalence. Failed and unstarted assignments remain in the denominator; displayed loss/regret means use completed episodes.','',
        '## Case results','',
        '| Case | Arm | Status | Realized loss | Pathwise action regret | Optimal / chosen | API dollars | Episode seconds |',
        '|---:|---|---|---:|---:|---:|---:|---:|']
    for r in result['cases']:
        if r['status']=='unstarted':
            lines.append(f"| {r['case']} | {r['arm']} | unstarted | — | — | — | — | — |")
        else:
            loss='—' if r['realized_terminal_cost'] is None else f"{r['realized_terminal_cost']:.3f}"
            lines.append(f"| {r['case']} | {r['arm']} | {r['status']} | {loss} | {r['pathwise_action_regret_sum']:.6f} | {r['optimal_choices']}/{r['chosen_count']} | {r['api_usd']:.6f} | {r['episode_wall_seconds']:.1f} |")
    lines+=['','## Verification','',
        'The verifier reconstructs every submitted prompt from recorded outputs and native simulation replay, independently checks real event evolution using the calendar oracle, recomputes usage-priced cost, and privately scores committed decisions with the exact solver. It sends no network requests.','',
        f"Checked {result['checks']['independent_calendar_steps']} physical steps, {result['checks']['replayed_calls']} journaled calls, and {result['checks']['replayed_query_ledger_entries']} query-ledger entries.",'',
        'The JSON verification contains all per-case contrasts and source/artifact hashes. Raw API journals remain local; this report includes no credentials or private reasoning.','']
    Path(path).write_text('\n'.join(lines))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--report',type=Path)
    parser.add_argument('--allow-dry',action='store_true')
    args=parser.parse_args()
    result=verify(args.archive,allow_dry=args.allow_dry)
    output=args.output or args.archive/'verification.json'
    output.write_text(json.dumps(result,indent=2)+'\n')
    if args.report:
        write_report(result,args.report)
    print(json.dumps({k:result[k] for k in ('status','issues','status_counts','checks','usage_priced_usd','combined_with_high_usd','arms')},indent=2))
    raise SystemExit(0 if result['status']=='passed' else 1)
