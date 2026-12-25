"""Frozen offline C2-CLOCK-0 development sweep; no network or LLM provider.

Run from the repository root:
  python -m studies.situated_agent.clock_experiment --out results/architecture/clock-001
"""
import argparse
import csv
from dataclasses import asdict, replace
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform
from statistics import mean
import subprocess
from time import perf_counter

from .clock_case import generated_cases, run_case
from .clock_oracle import assert_matches, reference

POLICIES = ('reactive', 'periodic', 'model_timed', 'rule_timer')
PERIODS = (.25, .5, 1.0, 2.0, 4.0)
DIALS = tuple(product((False, True), (0.0, .1, 1.0), (0.0, .5, 2.0)))
ROOT = Path(__file__).resolve().parents[2]


def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n', encoding='utf-8')


def sources():
    paths = sorted((ROOT / 'studies/situated_agent').glob('*.py'))
    paths += [ROOT / 'docs/C2_CLOCK_PROTOCOL.md', ROOT / 'docs/AGENT_DEVS_SPEC.md']
    return {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in paths}


def git_identity():
    try:
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def dial_id(announced, attention, delay):
    return f'announced-{int(announced)}_attention-{attention:g}_delay-{delay:g}'


def export_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_report(out, manifest, summaries, tuning, checked, elapsed):
    indexed = {(r['dial_id'], r['policy']): r for r in summaries}
    lines = [
        '# C2-CLOCK-0: native decision-clock qualification', '',
        '25 December 2026. Offline development experiment. **No LLM calls and no API expenditure.**', '',
        'The model timer and a simple deadline timer receive the same information and share the same '
        'action selector. The experiment isolates when to decide. It does not test model construction, '
        'repair, or a model-free action selector.', '',
        f'All **{checked:,} native runs** agreed with an independent algebraic reference on action timing, '
        'completion, failure status, decision count and costs. Tuning used 32 cases, then development '
        'used 64 different cases at each of 18 predeclared dial settings. Periods were selected on tuning '
        'cases only. The model timer and simple timer tied on every development case.', '',
        '## Mean attention-inclusive cost', '',
        'The attention charge is in synthetic operating-loss units, not dollars. All arms pay for their '
        'initial decision. A successful model/simple timer uses two decisions. The parenthesized period '
        'is the fixed tuning-selected period, not a per-test-case choice.', '',
        '| Ready report | Charge | Decision delay | Report-driven | Periodic (period) | Model timer | Simple timer |',
        '|---|---:|---:|---:|---:|---:|---:|',
    ]
    for announced, attention, delay in DIALS:
        key = dial_id(announced, attention, delay)
        rows = [indexed[key, p] for p in POLICIES]
        lines.append(f"| {'Yes' if announced else 'No'} | {attention:g} | {delay:g} | "
                     f"{rows[0]['mean_total_cost']:.3f} | {rows[1]['mean_total_cost']:.3f} "
                     f"({rows[1]['period']:g}) | {rows[2]['mean_total_cost']:.3f} | "
                     f"{rows[3]['mean_total_cost']:.3f} |")
    lines += ['', '## What the result means', '',
              '- Report-driven attention cannot act on silent readiness in this case: the job stays unfinished. '
              'Its declared terminal loss and failure indicator are both retained. This is an engineered '
              'boundary, not an estimate of general reactive-agent performance.',
              '- Deliberation consumes simulated time. A model-derived alarm can start computation before '
              'the physical readiness time and have the action available when it is needed.',
              '- A simple supplied alarm captures the same benefit. This case therefore provides no '
              'evidence that complex modeling or an LLM is necessary for the timing gain.',
              '- With announced readiness, free attention and zero deliberation delay, all four policies '
              'have zero operating loss. That negative-control region remains in the table.',
              '- These are exact checks for the fixed small world and policy skeleton. They do not establish '
              'C1–C8, the workshop headroom gate, or statistical generalization to other domains.', '',
              '## Accounting and reproducibility', '',
              f"- Native run count: {checked:,}; elapsed sweep time: {elapsed:.2f} seconds.",
              '- 2,880 tuning runs (18 settings × 5 periods × 32 cases).',
              '- 4,608 development runs (18 settings × 4 policies × 64 cases).',
              '- Source hashes and all generated cases were recorded in `manifest.json` before the sweep.',
              '- `summary.csv` contains separate operating loss, attention cost, wake counts and failures.',
              '- `records.json.gz` retains every tuning and development run. `traces.json.gz` retains '
              'one full native trace per arm and dial setting.',
              '- The independent reference is constrained to readiness later than twice the deliberation '
              'delay. It is not an unrestricted optimal-policy solver.',
              '- At zero reference cost, percentage regret is undefined; the report uses absolute costs.', '',
              '## Next gate', '',
              'Port the common clock and running-time semantics into the coupled B2 workshop. Preserve '
              'the strong simple timer, equal information, independent checks and negative-control settings. '
              'Only that experiment can establish whether the coupled workshop has additional C2 headroom.', '']
    (out / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')


def run(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    tune_cases, test_cases = generated_cases(731000, 32), generated_cases(732000, 64)
    manifest = {
        'protocol': 'C2-CLOCK-0-v0.1', 'report_date': '2026-12-25',
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'offline scheduler qualification; not workshop E3 or confirmatory evidence',
        'git_commit': git_identity(), 'source_hashes': sources(), 'python': platform.python_version(),
        'period_candidates': PERIODS,
        'tuning_tie_rule': 'lowest mean total cost, then fewest mean decisions, then largest period',
        'dial_order': [{'announced': a, 'attention_cost': c, 'decision_delay': d} for a, c, d in DIALS],
        'tuning_cases': [asdict(c) for c in tune_cases],
        'development_cases': [asdict(c) for c in test_cases],
        'llm_calls_authorized': 0,
    }
    dump(out / 'manifest.json', manifest)
    started = perf_counter()
    records, traces, summaries, tuning = [], [], [], []
    checked = 0
    for announced, attention, delay in DIALS:
        key = dial_id(announced, attention, delay)
        period_scores = []
        for period in PERIODS:
            costs, wakes = [], []
            for base in tune_cases:
                case = replace(base, announced=announced, attention_cost=attention, decision_delay=delay)
                actual = run_case(case, 'periodic', period=period)
                expected = reference(asdict(case), 'periodic', period)
                assert_matches(actual, expected)
                checked += 1
                records.append({'split': 'tuning', 'dial_id': key, **actual})
                costs.append(actual['total_cost'])
                wakes.append(actual['wakeups'])
            period_scores.append({'period': period, 'mean_total_cost': mean(costs), 'mean_wakeups': mean(wakes)})
        selected = min(period_scores, key=lambda r: (r['mean_total_cost'], r['mean_wakeups'], -r['period']))['period']
        tuning.append({'dial_id': key, 'selected_period': selected, 'candidates': period_scores})
        timer_rows = {}
        for policy in POLICIES:
            rows = []
            for index, base in enumerate(test_cases):
                case = replace(base, announced=announced, attention_cost=attention, decision_delay=delay)
                period = selected if policy == 'periodic' else None
                actual = run_case(case, policy, period=period, retain_trace=index == 0)
                expected = reference(asdict(case), policy, period)
                assert_matches(actual, expected)
                checked += 1
                if index == 0:
                    traces.append({'dial_id': key, **deepcopy_record(actual)})
                    for field in ('agent_trace', 'world_trace', 'rejections', 'trace_rows'):
                        actual.pop(field)
                records.append({'split': 'development', 'dial_id': key, **actual})
                rows.append(actual)
                if policy == 'model_timed':
                    timer_rows[case.case_id] = actual
                elif policy == 'rule_timer':
                    for field in expected:
                        if actual[field] != timer_rows[case.case_id][field]:
                            raise AssertionError('simple/model timer divergence: ' + field)
            summaries.append({'dial_id': key, 'announced': announced, 'attention_unit_cost': attention,
                              'decision_delay': delay, 'policy': policy,
                              'period': selected if policy == 'periodic' else None,
                              'cases': len(rows),
                              'completed': sum(r['status'] == 'completed' for r in rows),
                              'unfinished': sum(r['status'] == 'unfinished' for r in rows),
                              'mean_operating_cost': mean(r['operating_cost'] for r in rows),
                              'mean_attention_cost': mean(r['attention_cost'] for r in rows),
                              'mean_total_cost': mean(r['total_cost'] for r in rows),
                              'mean_wakeups': mean(r['wakeups'] for r in rows),
                              'rejected_actions': sum(r['rejected_actions'] for r in rows)})
        print(key, 'checked', checked, flush=True)
    if sources() != manifest['source_hashes']:
        raise RuntimeError('source changed during sweep; retain directory but do not interpret results')
    for filename, values in [('records.json.gz', records), ('traces.json.gz', traces)]:
        with gzip.open(out / filename, 'wt', encoding='utf-8') as stream:
            json.dump(values, stream, separators=(',', ':'), allow_nan=False)
    dump(out / 'tuning.json', tuning)
    export_csv(out / 'summary.csv', summaries)
    elapsed = perf_counter() - started
    audit = {'status': 'passed', 'native_reference_comparisons': checked,
             'development_model_simple_timer_pairs_equal': len(test_cases) * len(DIALS),
             'llm_calls': 0, 'api_usd': 0, 'elapsed_seconds': elapsed,
             'source_hashes_unchanged': True}
    dump(out / 'audit.json', audit)
    write_report(out, manifest, summaries, tuning, checked, elapsed)
    return audit


def deepcopy_record(value):
    return json.loads(json.dumps(value, allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.out), indent=2))


if __name__ == '__main__':
    main()
