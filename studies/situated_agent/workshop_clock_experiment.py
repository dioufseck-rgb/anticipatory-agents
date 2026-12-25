"""C2-WORKSHOP-0: offline running-clock integration and exploratory probe."""
import argparse
import csv
from datetime import datetime, timezone
import gzip
from importlib.metadata import version
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from statistics import mean
import subprocess
import platform
from time import perf_counter

from studies.experiment_design_ed1.run import cases
from .workshop_clock import outcomes_for, run_episode
from .workshop_clock_audit import audit_episode_result, legacy_episode, compare_legacy_zero_delay

ROOT = Path(__file__).resolve().parents[2]
POLICIES = ('reactive', 'periodic', 'rule_timer', 'model_timed')
PERIODS = (.5, 1.0, 2.0, 4.0)
DIALS = tuple(product(('all', 'readiness_silent'), (0.0, .1, 1.0), (0.0, .5, 2.0)))
WORLD_TUNE_SEED, WORLD_TEST_SEED = 1733000, 1734000


def dump(path, value):
    path = Path(path)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n', encoding='utf-8')
    temp.replace(path)


def freeze_sources():
    paths = sorted((ROOT / 'studies/situated_agent').glob('*.py'))
    paths += [ROOT / 'docs/C2_WORKSHOP_CLOCK_PROTOCOL.md', ROOT / 'docs/WORKSHOP_CLOCK_SPEC.md']
    for name in ('studies/workshop_b2/reference.py', 'studies/workshop_b2/oracle.py',
                 'studies/workshop_b2/spec.py', 'studies/workshop_b2_use/b2_use.py',
                 'studies/experiment_design_ed1/service.py', 'studies/experiment_design_ed1/policy.py',
                 'studies/experiment_design_ed1/run.py', 'studies/experiment_design_ed1/controller.py',
                 'studies/experiment_design_ed1/provider.py', 'studies/model_lifetime_l1/lifecycle.py',
                 'studies/workshop_b2/validation.py', 'ED1_EXPERIMENT_CONTRACT.schema.json'):
        paths.append(ROOT / name)
    return {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in paths}


class TraceArchive:
    """Retain exact canonical traces once; repeated assignments reference a hash."""
    def __init__(self, out):
        self.out, self.pending, self.index, self.chunk = out, {}, {}, 0

    def add(self, result):
        trace = {k: result.pop(k) for k in ('world_trace', 'agent_trace', 'decision_trace', 'model_queries')}
        raw = json.dumps(trace, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
        key = sha256(raw).hexdigest()
        if key not in self.index and key not in self.pending:
            self.pending[key] = trace
        if len(self.pending) >= 16:
            self.flush()
        return key

    def flush(self):
        if not self.pending:
            return
        name = f'traces-{self.chunk:03d}.json.gz'
        raw = json.dumps(self.pending, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
        (self.out / name).write_bytes(gzip.compress(raw, mtime=0))
        for key in self.pending:
            self.index[key] = name
        self.pending = {}; self.chunk += 1

    def checkpoint(self):
        name = 'pending_traces.json.gz'
        path = self.out / name
        if self.pending:
            raw = json.dumps(self.pending, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
            temp = path.with_suffix('.tmp')
            temp.write_bytes(gzip.compress(raw, mtime=0)); temp.replace(path)
        elif path.exists():
            path.unlink()
        dump(self.out / 'trace_index.json', {**self.index, **dict.fromkeys(self.pending, name)})


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)


def report(out, summaries, verification, parity, diagnostics):
    indexed = {(r['setting'], r['policy']): r for r in summaries}
    lines = ['# C2-WORKSHOP-0: clocks connected to the coupled workshop', '',
             '25 December 2026. Offline development probe. **No LLM calls; API expenditure USD 0.**', '',
             'The native two-machine workshop now runs while agent decisions are pending. The same supplied '
             'priority rule selects actions for all four clock policies. Planning stops at an unknown first-'
             'inspection outcome until the real completion report arrives. This tests clock integration and '
             'the declared timing heuristics, not LLM competence, model building or repair.', '',
             f"The report-driven zero-delay controller matched the original workshop on **{len(parity)}/{len(parity)} cases**, "
             'including exact committed actions, action times and completion states. Every retained run passed '
             'independent checks of its physical trace, outcome-revelation timing, commitment continuity and norm.', '',
             '## Mean attention-inclusive cost', '',
             'Eight tuning cases select the periodic setting, then twelve distinct development cases compare '
             'the policies. Attention is charged on every decision, including action-receipt reactions and '
             'invalidated work. It uses synthetic operating-loss units, not dollars. The period appears in '
             'parentheses. All settings, failures and ties are retained.', '',
             '| Notifications | Charge | Delay | Report-driven | Periodic (period) | Simple timer | Model timer |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for notify, attention, delay in DIALS:
        setting = f'{notify}/c{attention:g}/d{delay:g}'
        r = [indexed[setting, p] for p in POLICIES]
        lines.append(f"| {notify} | {attention:g} | {delay:g} | {r[0]['mean_total_cost']:.3f} | "
                     f"{r[1]['mean_total_cost']:.3f} ({r[1]['period']:g}) | "
                     f"{r[2]['mean_total_cost']:.3f} | {r[3]['mean_total_cost']:.3f} |")
    lines += ['', '## Model timer versus the strong simple timer', '',
              '| Notifications | Delay | Charge | Model wins | Ties | Model losses | Mean model − simple cost |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for row in verification['model_simple_pairs']:
        lines.append(f"| {row['notify']} | {row['delay']:g} | {row['attention']:g} | "
                     f"{row['wins']} | {row['ties']} | {row['losses']} | {row['mean_difference']:.3f} |")
    lines += ['', '## Interpretation and limits', '',
              '- Both timers use the same projected post-action state and known deliberation delay. '
              'The simple timer alarms at the next known event. The model timer skips deterministic '
              'events that leave the legal-action set unchanged. Both stop at unseen inspection results.',
              '- The model timer is a supplied heuristic, not an optimal timing policy. A legal-action '
              'set can stay unchanged while action values change. Losing settings count against this implementation.',
              '- Silent readiness can strand a report-only controller. Its large terminal loss is disclosed '
              'alongside completion counts in `summary.csv`, not interpreted as a general LLM disadvantage.',
              '- Deliberation is a controlled constant service time on every decision, not measured API latency. '
              'A fast path for forced decisions is a future ablation.',
              '- Repeated applications of eighteen settings do not create new independent case families. '
              'Twelve development cases support engineering diagnosis, not a conclusive superiority estimate.',
              '- No matching exact optimizer was built for the charged, running-clock controller class. '
              'The program\'s 10%/5% headroom gates are therefore not certified by this probe.', '',
              '## Qualification and artifacts', '',
              f"- Primary grid: {verification['primary_assignments']} native runs (576 tuning, 864 development).",
              f"- Legacy-equivalence episodes: {len(parity)}; computed-selector diagnostics: {len(diagnostics)}.",
              f"- Physical/action trace records independently checked: {verification['physical_records_checked']}.",
              f"- Unique losslessly retained traces: {verification['unique_traces']}.",
              '- `manifest.json` binds source hashes, job descriptions and actual outcome streams before tuning. '
              'Those outcome streams are evaluator inputs only; controllers receive reports.',
              '- `records.json.gz` retains every assignment and its trace identity. `trace_index.json` maps '
              'each identity to a compressed trace chunk; identical traces are stored once, never discarded.',
              '- `tuning.json`, `summary.csv`, `parity.json`, `computed_diagnostics.json` and `audit.json` '
              'retain selection, accounting, parity and diagnostic results separately.', '',
              'The next research step is to inspect the clock-policy failures and freeze an improved '
              'comparison on fresh cases before adding live LLM interpretation or model revision.', '']
    (out / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')


def run(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=False)
    tuning_inputs, development_inputs = cases(733000, 8), cases(734000, 12)
    truth_tune = [outcomes_for(s, WORLD_TUNE_SEED+i) for i, s in enumerate(tuning_inputs)]
    truth_test = [outcomes_for(s, WORLD_TEST_SEED+i) for i, s in enumerate(development_inputs)]
    manifest = {'protocol': 'C2-WORKSHOP-0-v0.1', 'date': '2026-12-25',
                'frozen_at_utc': datetime.now(timezone.utc).isoformat(),
                'local_runtime_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'source_hashes': freeze_sources(), 'selector': 'fixed_rule_v1',
                'runtime_versions': {'python': platform.python_version(), 'pypdevs': version('pypdevs'),
                                     'jsonschema': version('jsonschema')},
                'tuning_inputs': tuning_inputs, 'development_inputs': development_inputs,
                'tuning_outcomes_EVALUATOR_ONLY': truth_tune, 'development_outcomes_EVALUATOR_ONLY': truth_test,
                'periods': PERIODS, 'period_tie_rule': 'lowest mean cost, fewest mean wakes, largest period',
                'dials': list(DIALS), 'horizon': 100, 'unfinished_penalty': 100,
                'computed_diagnostics': {'cases': [0, 1], 'policies': ['reactive', 'model_timed'],
                                         'delay': 0, 'notify': 'all', 'replications': 8,
                                         'planning_seed_start': 2734000},
                'api_calls': 0, 'trace_storage': 'identical canonical traces deduplicated by SHA256, all native runs retained'}
    dump(out / 'manifest.json', manifest)
    archive, records, parity, diagnostics = TraceArchive(out), [], [], []
    checked, primary = 0, 0
    started = perf_counter()

    def checkpoint_failure(exc, assignment, result=None):
        archive.flush()
        archive.checkpoint()
        diagnostic = {'status': 'failed', 'assignment': assignment,
                      'error_type': type(exc).__name__, 'error': str(exc),
                      'completed_assignments': len(records)}
        dump(out / 'failure.json', diagnostic)
        partial = result if result is not None else getattr(exc, 'partial_record', None)
        if partial is not None:
            raw = json.dumps(partial, allow_nan=False).encode()
            (out / 'failed_assignment.json.gz').write_bytes(gzip.compress(raw, mtime=0))

    def execute(snapshot, truth, *, split, index, policy, notify, delay, attention, period=None, selector='rule'):
        nonlocal checked
        assignment = dict(split=split, index=index, policy=policy, period=period, delay=delay,
                          notify=notify, attention=attention, selector=selector)
        result = None
        try:
            result = run_episode(snapshot, outcomes=truth, policy=policy, period=period, delay=delay,
                                 notify=notify, attention_cost=attention, selector=selector, planning_seed=2734000+index)
            audit = audit_episode_result(snapshot, truth, result, attention_rate=attention)
        except Exception as exc:
            checkpoint_failure(exc, assignment, result)
            raise
        checked += audit['records_checked']
        result.update(split=split, case_index=index, attention_rate=attention,
                      independent_audit=audit, rejected_actions=sum(r['kind'] == 'action_rejected' for r in result['world_trace']))
        return result

    def retain(result):
        result['trace_key'] = archive.add(result)
        records.append(result)
        # Protect not-yet-full chunks without creating a file for every trace.
        archive.checkpoint()
        with (out / 'assignment_journal.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(result, separators=(',', ':'), allow_nan=False) + '\n')

    for index, (snapshot, truth) in enumerate(zip(development_inputs, truth_test)):
        result = execute(snapshot, truth, split='legacy_parity', index=index, policy='reactive',
                         notify='all', delay=0, attention=0)
        try:
            old = legacy_episode(snapshot, truth)
            parity.append({'case_index': index, **compare_legacy_zero_delay(snapshot, truth, result['world_trace'], old)})
        except Exception as exc:
            checkpoint_failure(exc, {'split': 'legacy_parity', 'index': index}, result)
            raise
        retain(result)
    dump(out / 'parity.json', parity)
    print('legacy gate passed', len(parity), flush=True)

    summaries, tuning, comparisons = [], [], []
    for notify, attention, delay in DIALS:
        setting = f'{notify}/c{attention:g}/d{delay:g}'
        period_scores = []
        for period in PERIODS:
            rows = []
            for index, (snapshot, truth) in enumerate(zip(tuning_inputs, truth_tune)):
                result = execute(snapshot, truth, split='tuning', index=index, policy='periodic',
                                 notify=notify, delay=delay, attention=attention, period=period)
                result['setting'] = setting; rows.append(result); retain(result); primary += 1
            period_scores.append({'period': period, 'mean_cost': mean(r['total_cost'] for r in rows),
                                  'mean_wakes': mean(r['wakeups'] for r in rows)})
        selected = min(period_scores, key=lambda r: (r['mean_cost'], r['mean_wakes'], -r['period']))['period']
        tuning.append({'setting': setting, 'selected_period': selected, 'scores': period_scores})
        by_policy = {}
        for policy in POLICIES:
            rows = []
            for index, (snapshot, truth) in enumerate(zip(development_inputs, truth_test)):
                result = execute(snapshot, truth, split='development', index=index, policy=policy,
                                 notify=notify, delay=delay, attention=attention,
                                 period=selected if policy == 'periodic' else None)
                result['setting'] = setting; rows.append(result); retain(result); primary += 1
            by_policy[policy] = rows
            summaries.append({'setting': setting, 'notify': notify, 'attention': attention, 'delay': delay,
                              'policy': policy, 'period': selected if policy == 'periodic' else None,
                              'cases': len(rows), 'completed': sum(r['status'] == 'completed' for r in rows),
                              'mean_operating_cost': mean(r['operating_cost'] for r in rows),
                              'mean_attention_cost': mean(r['attention_cost'] for r in rows),
                              'mean_total_cost': mean(r['total_cost'] for r in rows),
                              'mean_wakes': mean(r['wakeups'] for r in rows),
                              'rejected_actions': sum(r['rejected_actions'] for r in rows),
                              'invalidated_decisions': sum(r['invalidated_decisions'] for r in rows)})
        differences = [m['total_cost'] - s['total_cost'] for m, s in zip(by_policy['model_timed'], by_policy['rule_timer'])]
        comparisons.append({'notify': notify, 'delay': delay, 'attention': attention,
                            'wins': sum(d < -1e-8 for d in differences),
                            'ties': sum(abs(d) <= 1e-8 for d in differences),
                            'losses': sum(d > 1e-8 for d in differences), 'mean_difference': mean(differences)})
        print(setting, 'native assignments', primary, flush=True)

    for index in (0, 1):
        for policy in ('reactive', 'model_timed'):
            result = execute(development_inputs[index], truth_test[index], split='computed_diagnostic',
                             index=index, policy=policy, notify='all', delay=0, attention=0, selector='computed')
            detail = {k: result[k] for k in ('case_index', 'policy', 'status', 'operating_cost', 'wakeups', 'rejected_actions')}
            detail['model_decisions'] = len(result['model_queries'])
            detail['simulation_queries'] = sum(len(q['experiments']) for q in result['model_queries'])
            if policy == 'reactive':
                try:
                    old = legacy_episode(development_inputs[index], truth_test[index], selector='computed', planning_seed=2734000+index)
                    detail['legacy_parity'] = compare_legacy_zero_delay(development_inputs[index], truth_test[index], result['world_trace'], old)
                except Exception as exc:
                    checkpoint_failure(exc, {'split': 'computed_parity', 'index': index}, result)
                    raise
            diagnostics.append(detail); retain(result)
    archive.flush()
    archive.checkpoint()
    if freeze_sources() != manifest['source_hashes']:
        error = RuntimeError('source changed during frozen probe')
        checkpoint_failure(error, {'split': 'source_verification'})
        raise error
    dump(out / 'trace_index.json', archive.index)
    raw = json.dumps(records, separators=(',', ':'), allow_nan=False).encode()
    (out / 'records.json.gz').write_bytes(gzip.compress(raw, mtime=0))
    journal = out / 'assignment_journal.jsonl'
    journal_raw = journal.read_bytes()
    assert [json.loads(line) for line in journal_raw.splitlines()] == records
    (out / 'assignment_journal.jsonl.gz').write_bytes(gzip.compress(journal_raw, mtime=0))
    journal.unlink()
    write_csv(out / 'summary.csv', summaries)
    dump(out / 'tuning.json', tuning); dump(out / 'computed_diagnostics.json', diagnostics)
    verification = {'status': 'passed', 'primary_assignments': primary, 'legacy_parity_cases': len(parity),
                    'computed_diagnostics': len(diagnostics), 'physical_records_checked': checked,
                    'unique_traces': len(archive.index), 'retained_assignments': len(records),
                    'model_simple_pairs': comparisons, 'elapsed_seconds': perf_counter() - started,
                    'source_hashes_unchanged': True, 'api_calls': 0, 'api_usd': 0}
    dump(out / 'audit.json', verification)
    report(out, summaries, verification, parity, diagnostics)
    return verification


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.out), indent=2))
