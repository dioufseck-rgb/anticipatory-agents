#!/usr/bin/env python3
"""Re-audit C2-WORKSHOP-2 physics, design, tuning, summaries and every inference.

This evaluator does not import the controller or experiment runner. All contrast
coverage, paired bootstrap endpoints and support flags are recomputed here.
"""
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.audit_workshop_clock_archive import close, load_traces, read_json, require
from studies.situated_agent.contingent_audit import audit_contingent_episode

PERIODS = [.5, 1., 2., 4.]
DELAYS = [.5, 1., 2.]
REGIMES = [('all', True), ('all', False), ('readiness_silent', True)]
SETTINGS = [[notify, gate, delay] for notify, gate in REGIMES for delay in [0., *DELAYS]]
POLICIES = ('reactive', 'periodic', 'rule_timer', 'model_timed')
SEEDS = dict(tuning=745000, development=746000, tuning_world=1745000, development_world=1746000)
SIZES = dict(tuning=12, development=32)
BOOTSTRAP = dict(seed=20261225, draws=10000, family=9)
BRANCH_PRICES = [0., .5, 1.]
MARGIN = .05


def arm_labels(policy, delay):
    timers = policy in ('rule_timer', 'model_timed')
    if delay == 0:
        return ['none'] + (['conditional/lead/b0'] if timers else [])
    labels = ['none', 'conditional/coalesced/b0', 'conditional/coalesced/b1']
    if timers:
        labels += ['likely/lead/b0', 'conditional/lead/b0', 'conditional/lead/b0.5', 'conditional/lead/b1']
    return labels


def cost(row, price=1):
    return row['operating_cost'] + row['wakeups'] + price * row['attention_metrics']['extra_branches']


def label(notify, gates, delay):
    return f'{notify}/g{int(gates)}/d{delay:g}'


def validate_manifest(m):
    require(m['protocol'] == 'C2-WORKSHOP-2-v0.2' and type(m['smoke']) is bool, 'protocol identity differs')
    require(m['periods'] == PERIODS and m['branch_prices'] == BRANCH_PRICES and
            m['bootstrap'] == BOOTSTRAP and m['margin'] == MARGIN, 'frozen analysis settings differ')
    require(m['horizon'] == 100 and m['unfinished_penalty'] == 100 and m['api_calls'] == 0,
            'physical or cost scope differs')
    wanted_arms = {p: {f'{d:g}': arm_labels(p, d) for d in [0., *DELAYS]} for p in POLICIES}
    require(m['arms'] == wanted_arms, 'frozen preparation arms differ')
    settings = [tuple(s) for s in m['settings']]
    require(settings and len(set(settings)) == len(settings) and set(settings) <= set(map(tuple, SETTINGS)),
            'settings are not a unique frozen-design subset')
    require(set(m['inputs']) == {'tuning', 'development'} and set(m['seeds']) == set(SEEDS),
            'input or seed fields differ')
    require(m['sizes'] == {s: len(m['inputs'][s]) for s in SIZES} and
            all(type(n) is int and n > 0 for n in m['sizes'].values()), 'case sizes differ')
    require(all(type(v) is int for v in m['seeds'].values()), 'seed is not an integer')
    require(set(m['outcomes_EVALUATOR_ONLY']) == set(SIZES) and
            all(len(m['outcomes_EVALUATOR_ONLY'][s]) == m['sizes'][s] for s in SIZES), 'world coverage differs')
    if not m['smoke']:
        require(m['worktree_clean'] is True and m['seeds'] == SEEDS and m['sizes'] == SIZES and
                m['settings'] == SETTINGS, 'main run is not the clean frozen design')
    else:
        for key, start in m['seeds'].items():
            length = m['sizes'][key.removesuffix('_world')]
            for frozen_key, frozen_start in SEEDS.items():
                frozen_length = SIZES[frozen_key.removesuffix('_world')]
                require(max(start, frozen_start) >= min(start + length, frozen_start + frozen_length),
                        'smoke seed range overlaps the frozen main run')
    required = {'scripts/audit_workshop_contingent_archive.py', 'scripts/audit_workshop_clock_archive.py',
                'docs/C2_WORKSHOP_CONTINGENT_PROTOCOL.md', 'docs/CONDITIONAL_PLAN_DEVS_SPEC.md',
                'tests/situated_agent/test_workshop_contingent.py',
                'tests/situated_agent/test_contingent_archive_review.py'}
    require(required <= set(m['source_hashes']), 'reviewed audit/protocol/test sources absent from freeze')
    for name, digest in m['source_hashes'].items():
        path = (ROOT / name).resolve()
        require(path.is_relative_to(ROOT) and sha256(path.read_bytes()).hexdigest() == digest, 'source changed: ' + name)
        if not m['smoke']:
            stored = subprocess.run(['git', 'show', m['local_runtime_commit'] + ':' + name], cwd=ROOT,
                                    capture_output=True, check=True).stdout
            require(sha256(stored).hexdigest() == digest, 'source absent/different in frozen commit: ' + name)


def interval(values, family):
    rng = random.Random(BOOTSTRAP['seed'])
    sample = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(BOOTSTRAP['draws']))
    tail = .025 / family
    return sample[int(tail * len(sample))], sample[min(len(sample) - 1, int((1 - tail) * len(sample)))]


def expected_contrasts(cells, settings):
    """Independent contrast enumeration; no imports from the analysis implementation."""
    if settings != SETTINGS:
        return []
    result = []

    def append(kind, base, other, *, notify, gates, delay, policy, arm, family=1, primary=False, zero=None):
        ids = sorted(base)
        require(ids == sorted(other) and ids, 'paired case identities differ')
        differences = [cost(other[i]) - cost(base[i]) for i in ids]
        difference = mean(differences)
        denominator = mean(cost(base[i]) for i in ids)
        relative = difference / denominator if denominator > 0 else None
        low, high = interval(differences, family)
        row = dict(contrast=kind, notify=notify, gates=gates, delay=delay, policy=policy, arm=arm,
                   primary=primary, cases=len(ids), mean_difference=difference, relative=relative,
                   low=low, high=high, wins=sum(x < -1e-9 for x in differences),
                   ties=sum(abs(x) <= 1e-9 for x in differences), losses=sum(x > 1e-9 for x in differences),
                   mean_operating_difference=mean(other[i]['operating_cost'] - base[i]['operating_cost'] for i in ids),
                   mean_deliberation_difference=mean(other[i]['wakeups'] - base[i]['wakeups'] for i in ids),
                   supported=bool(high < 0 and relative is not None and relative <= -MARGIN))
        if zero is not None:
            lost = mean(base[i]['operating_cost'] for i in ids) - mean(zero[i]['operating_cost'] for i in ids)
            row['delay_loss_recovered'] = -row['mean_operating_difference'] / lost if lost > 0 else None
        result.append(row)

    for notify, gates in REGIMES:
        for delay in DELAYS:
            setting = label(notify, gates, delay)
            for policy in ('model_timed', 'rule_timer'):
                family = 9 if (notify, gates, policy) == ('all', True, 'model_timed') else 1
                fields = dict(notify=notify, gates=gates, delay=delay, policy=policy)
                none = cells[setting, policy, 'none']
                likely = cells[setting, policy, 'likely/lead/b0']
                zero = cells[label(notify, gates, 0), policy, 'none']
                for arm in ['likely/lead/b0', 'conditional/lead/b0', 'conditional/lead/b0.5', 'conditional/lead/b1']:
                    is_likely = arm.startswith('likely/')
                    append('preparation_vs_waiting', none, cells[setting, policy, arm], arm=arm,
                           family=1 if is_likely else family, primary=family == 9 and not is_likely,
                           zero=zero, **fields)
                for b in (0., .5, 1.):
                    arm = f'conditional/lead/b{b:g}'
                    append('two_results_vs_likely_only', likely, cells[setting, policy, arm], arm=arm,
                           family=family, primary=family == 9, **fields)
                for b in (0., 1.):
                    arm = f'conditional/lead/b{b:g}'
                    append('lead_alarm_vs_coalesced', cells[setting, policy, arm.replace('/lead/', '/coalesced/')],
                           cells[setting, policy, arm], arm=arm, **fields)
            for arm in arm_labels('model_timed', delay):
                append('model_clock_vs_simple_alarm', cells[setting, 'rule_timer', arm],
                       cells[setting, 'model_timed', arm], notify=notify, gates=gates, delay=delay,
                       policy='both', arm=arm)
    return result


def contrast_key(row):
    return tuple(row[k] for k in ('contrast', 'notify', 'gates', 'delay', 'policy', 'arm'))


def verify_contrasts(rows, expected):
    keys = [contrast_key(r) for r in rows]
    desired = {contrast_key(r): r for r in expected}
    require(len(keys) == len(set(keys)) and set(keys) == set(desired), 'contrast coverage differs')
    for row in rows:
        want = desired[contrast_key(row)]
        require(set(row) == set(want), 'contrast fields differ')
        for key, value in want.items():
            if type(value) in (int, float):
                close(row[key], value, 'contrast ' + key)
            else:
                require(row[key] == value, 'contrast differs: ' + key)


def verify(archive):
    archive = Path(archive).resolve()
    manifest, done = read_json(archive / 'manifest.json'), read_json(archive / 'audit.json')
    require(done['status'] == 'passed' and not (archive / 'failure.json').exists(), 'run did not complete')
    validate_manifest(manifest)
    require(done['smoke'] is manifest['smoke'] and done['api_calls'] == 0 and done['source_hashes_unchanged'] is True,
            'audit scope differs')
    index = read_json(archive / 'trace_index.json')
    traces = load_traces(archive, index)
    records = [json.loads(x) for x in gzip.decompress((archive / 'assignment_journal.jsonl.gz').read_bytes()).splitlines()]
    require(len(records) == done['retained_assignments'] and {r['trace_key'] for r in records} == set(index) and
            done['unique_traces'] == len(index), 'coverage differs')
    groups, totals = {}, dict(records_checked=0, branches_checked=0, selections_checked=0, misses_checked=0)
    for r in records:
        require(r['split'] in SIZES and type(r['case_index']) is int and
                0 <= r['case_index'] < manifest['sizes'][r['split']], 'assignment case index differs')
        inputs = manifest['inputs'][r['split']][r['case_index']]
        truth = manifest['outcomes_EVALUATOR_ONLY'][r['split']][r['case_index']]
        checked = audit_contingent_episode(inputs, truth, {**r, **traces[r['trace_key']]},
                                           horizon=manifest['horizon'], unfinished_penalty=manifest['unfinished_penalty'])
        require(checked == r['independent_audit'], 'stored audit differs')
        for key in totals:
            totals[key] += checked[key]
        arm = r['prepare'] if r['prepare'] == 'none' else \
            f"{r['prepare']}/{'lead' if r['lead'] else 'coalesced'}/b{r['branch_time']:g}"
        require(r['arm'] == arm and r['setting'] == label(r['notify'], r['gate_report'], r['delay']) and
                r['gate_timer'] is r['gate_report'] and r['selector'] == 'rule' and r['llm_calls'] == 0,
                'assignment label or policy scope differs')
        key = (r['split'], r['setting'], r['policy'], r['arm'], r['period'])
        found = groups.setdefault(key, {})
        require(r['case_index'] not in found, 'duplicate assignment')
        found[r['case_index']] = r
    require(all(done[key] == value for key, value in totals.items()), 'audit aggregate totals differ')

    tuning = read_json(archive / 'tuning.json')
    expected_tuning = {(label(n, g, d), a) for n, g, d in manifest['settings'] for a in arm_labels('periodic', d)}
    keys = [(r['setting'], r['arm']) for r in tuning]
    require(len(keys) == len(set(keys)) and set(keys) == expected_tuning, 'tuning coverage differs')
    selected = {}
    for row in tuning:
        scores = []
        for period in PERIODS:
            found = groups['tuning', row['setting'], 'periodic', row['arm'], period]
            scores.append(dict(period=period, mean_cost=mean(map(cost, found.values())),
                               mean_deliberations=mean(r['wakeups'] for r in found.values())))
        require(len(row['scores']) == len(scores), 'tuning score coverage differs')
        for actual, wanted in zip(row['scores'], scores):
            require(set(actual) == set(wanted), 'tuning score fields differ')
            for field, value in wanted.items():
                close(actual[field], value, 'tuning ' + field)
        chosen = min(scores, key=lambda s: (s['mean_cost'], s['mean_deliberations'], -s['period']))['period']
        require(chosen == row['selected_period'], 'tuned interval differs')
        selected[row['setting'], row['arm']] = chosen
    expected = set()
    for notify, gates, delay in manifest['settings']:
        setting = label(notify, gates, delay)
        for policy in POLICIES:
            for arm in arm_labels(policy, delay):
                if policy == 'periodic':
                    expected |= {('tuning', setting, policy, arm, p) for p in PERIODS}
                expected.add(('development', setting, policy, arm, selected[setting, arm] if policy == 'periodic' else None))
    require(expected == set(groups), 'design cells differ')
    for key, found in groups.items():
        require(sorted(found) == list(range(manifest['sizes'][key[0]])), 'case coverage differs')
    require(sum(map(len, groups.values())) == len(records), 'assignment coverage differs')
    if not manifest['smoke']:
        require(len(records) == 7776, 'main assignment count differs')

    cells = {(s, p, a): found for (split, s, p, a, _), found in groups.items() if split == 'development'}
    with (archive / 'summary.csv').open(newline='', encoding='utf-8') as stream:
        table = list(csv.DictReader(stream))
    keys = [(r['setting'], r['policy'], r['arm']) for r in table]
    require(len(keys) == len(set(keys)) and set(keys) == set(cells), 'summary coverage differs')
    for row in table:
        found = cells[row['setting'], row['policy'], row['arm']].values()
        exemplar = next(iter(found))
        require(row['notify'] == exemplar['notify'] and row['gates'] == str(exemplar['gate_report']),
                'summary setting labels differ')
        close(float(row['delay']), exemplar['delay'], 'summary delay')
        close(float(row['mean_operating_cost']), mean(r['operating_cost'] for r in found), 'operating cost')
        close(float(row['mean_deliberations']), mean(r['wakeups'] for r in found), 'deliberations')
        require((int(row['cases']), int(row['completed'])) ==
                (len(found), sum(r['status'] == 'completed' for r in found)), 'case or completion count differs')
        require((float(row['period']) if row['period'] else None) == exemplar['period'], 'period differs')
        close(float(row['mean_invalidated']), mean(r['invalidated_decisions'] for r in found), 'invalidated')
        for name in ('extra_branches', 'branch_misses'):
            close(float(row['mean_' + name]), mean(r['attention_metrics'][name] for r in found), name)
        for price in BRANCH_PRICES:
            close(float(row[f'mean_total_price_{price:g}']), mean(cost(r, price) for r in found), 'total cost')
    contrasts = read_json(archive / 'contrasts.json')
    regenerated = expected_contrasts(cells, manifest['settings'])
    verify_contrasts(contrasts, regenerated)
    return dict(status='passed', smoke=manifest['smoke'], assignments_reaudited=len(records), traces=len(index),
                summary_rows=len(table), contrasts=len(contrasts), tuned_intervals=len(selected),
                interval_scope='every paired bootstrap endpoint independently redrawn from frozen seed',
                contrast_coverage_exact=True, source_commit_verified=not manifest['smoke'])


if __name__ == '__main__':
    require(len(sys.argv) == 2, 'usage: audit_workshop_contingent_archive.py ARCHIVE')
    print(json.dumps(verify(sys.argv[1]), indent=2))
