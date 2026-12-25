"""Frozen C2-WORKSHOP-2 design: preparing for an inspection result in advance."""
import argparse
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import random
from statistics import mean
import subprocess
from time import perf_counter

from studies.experiment_design_ed1.run import cases
from .contingent_audit import audit_contingent_episode
from .workshop_attention_experiment import AttentionArchive
from .workshop_clock import outcomes_for
from .workshop_clock_experiment import dump, freeze_sources as inherited_sources, write_csv
from .workshop_contingent import run_contingent_episode

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = 'docs/C2_WORKSHOP_CONTINGENT_PROTOCOL.md'
PERIODS = (.5, 1., 2., 4.)
DELAYS = (.5, 1., 2.)
REGIMES = (('all', True), ('all', False), ('readiness_silent', True))  # (reports, both gates)
SETTINGS = tuple((notify, gates, d) for notify, gates in REGIMES for d in (0., *DELAYS))
BRANCH_TIMES = (0., .5, 1.)
BRANCH_PRICES = (0., .5, 1.)
SEEDS = dict(tuning=745000, development=746000, tuning_world=1745000, development_world=1746000)
SIZES = dict(tuning=12, development=32)
BOOTSTRAP = dict(seed=20261225, draws=10000, family=9)
MARGIN = .05


def arm_id(prepare, lead, branch_time):
    return prepare if prepare == 'none' else f"{prepare}/{'lead' if lead else 'coalesced'}/b{branch_time:g}"


NONE, LIKELY = ('none', False, 0.), ('likely', True, 0.)


def arms(policy, delay):
    """(prepare, lead, branch_time). At zero delay preparation must be inert."""
    timer = policy in ('rule_timer', 'model_timed')
    if delay == 0:
        return [NONE] + ([('conditional', True, 0.)] if timer else [])
    found = [NONE, ('conditional', False, 0.), ('conditional', False, 1.)]
    return found + ([LIKELY] + [('conditional', True, b) for b in BRANCH_TIMES] if timer else [])


POLICIES = ('reactive', 'periodic', 'rule_timer', 'model_timed')


def setting_id(notify, gates, delay):
    return f'{notify}/g{int(gates)}/d{delay:g}'


def priced(row, price=1.):
    """Operating loss + one unit per deliberation + price per extra branch."""
    return row['total_cost'] + price * row['attention_metrics']['extra_branches']


def freeze_sources():
    hashes = inherited_sources()
    for name in (PROTOCOL, 'docs/CONDITIONAL_PLAN_DEVS_SPEC.md', 'docs/C2_WORKSHOP_ATTENTION_PROTOCOL.md',
                 'studies/experiment_design_ed1/qualify.py',
                 'scripts/audit_workshop_contingent_archive.py', 'scripts/audit_workshop_clock_archive.py',
                 'tests/situated_agent/test_workshop_contingent.py',
                 'tests/situated_agent/test_contingent_archive_review.py'):
        hashes[name] = sha256((ROOT / name).read_bytes()).hexdigest()
    return hashes


def interval(differences, *, family=1):
    """Paired percentile bootstrap, Bonferroni-adjusted within a declared family."""
    rng = random.Random(BOOTSTRAP['seed'])
    n, draws = len(differences), BOOTSTRAP['draws']
    means = sorted(sum(rng.choices(differences, k=n)) / n for _ in range(draws))
    tail = .05 / family / 2
    return means[int(tail * draws)], means[min(draws - 1, int((1 - tail) * draws))]


def contrast(label, base, other, *, family=1, **fields):
    """other minus base: negative favors 'other'."""
    if len(base) != len(other) or not base:
        raise ValueError('paired contrasts need equal nonempty case lists')
    diff = [priced(o) - priced(b) for b, o in zip(base, other)]
    reference = mean(priced(b) for b in base)
    low, high = interval(diff, family=family)
    relative = mean(diff) / reference if reference > 0 else None
    return dict(contrast=label, **fields, cases=len(diff), mean_difference=mean(diff), relative=relative,
                low=low, high=high, wins=sum(d < -1e-9 for d in diff), ties=sum(abs(d) <= 1e-9 for d in diff),
                losses=sum(d > 1e-9 for d in diff),
                mean_operating_difference=mean(o['operating_cost'] - b['operating_cost'] for b, o in zip(base, other)),
                mean_deliberation_difference=mean(o['wakeups'] - b['wakeups'] for b, o in zip(base, other)),
                supported=bool(high < 0 and relative is not None and relative <= -MARGIN))


def analyze(records):
    cells = {}
    for r in records:
        if r['split'] == 'development':
            cells.setdefault((r['notify'], r['gate_report'], r['delay'], r['policy'], r['arm']), []).append(r)
    for rows in cells.values():
        rows.sort(key=lambda r: r['case_index'])
    out = []
    for notify, gates in REGIMES:
        primary = (notify, gates) == REGIMES[0]
        for d in DELAYS:
            def get(policy, arm):
                return cells[notify, gates, d, policy, arm_id(*arm)]
            for policy in ('model_timed', 'rule_timer'):
                fields = dict(notify=notify, gates=gates, delay=d, policy=policy)
                family = BOOTSTRAP['family'] if primary and policy == 'model_timed' else 1
                none = get(policy, NONE)
                zero = cells[notify, gates, 0., policy, 'none']
                lost = mean(r['operating_cost'] for r in none) - mean(r['operating_cost'] for r in zero)
                for arm in [LIKELY] + [('conditional', True, b) for b in BRANCH_TIMES]:
                    row = contrast('preparation_vs_waiting', none, get(policy, arm), arm=arm_id(*arm),
                                   family=1 if arm == LIKELY else family,
                                   primary=family > 1 and arm != LIKELY, **fields)
                    row['delay_loss_recovered'] = -row['mean_operating_difference'] / lost if lost > 0 else None
                    out.append(row)
                for b in BRANCH_TIMES:
                    arm = ('conditional', True, b)
                    out.append(contrast('two_results_vs_likely_only', get(policy, LIKELY), get(policy, arm),
                                        arm=arm_id(*arm), family=family, primary=family > 1, **fields))
                for b in (0., 1.):
                    out.append(contrast('lead_alarm_vs_coalesced', get(policy, ('conditional', False, b)),
                                        get(policy, ('conditional', True, b)), arm=arm_id('conditional', True, b),
                                        primary=False, **fields))
            for arm in arms('model_timed', d):
                out.append(contrast('model_clock_vs_simple_alarm', get('rule_timer', arm), get('model_timed', arm),
                                    arm=arm_id(*arm), primary=False, notify=notify, gates=gates, delay=d, policy='both'))
    return out


def summarize(records):
    groups = {}
    for r in records:
        if r['split'] == 'development':
            groups.setdefault((r['setting'], r['policy'], r['arm']), []).append(r)
    rows = []
    for (setting, policy, arm), found in groups.items():
        m = [r['attention_metrics'] for r in found]
        rows.append(dict(setting=setting, notify=found[0]['notify'], gates=found[0]['gate_report'],
                         delay=found[0]['delay'], policy=policy, period=found[0]['period'], arm=arm, cases=len(found),
                         completed=sum(r['status'] == 'completed' for r in found),
                         mean_operating_cost=mean(r['operating_cost'] for r in found),
                         mean_deliberations=mean(r['wakeups'] for r in found),
                         mean_extra_branches=mean(x['extra_branches'] for x in m),
                         mean_branch_misses=mean(x['branch_misses'] for x in m),
                         mean_invalidated=mean(r['invalidated_decisions'] for r in found),
                         **{f'mean_total_price_{p:g}': mean(priced(r, p) for r in found) for p in BRANCH_PRICES}))
    return rows


def write_report(out, summaries, contrasts, audit, smoke):
    title = '# C2-WORKSHOP-2: preparing for a result before it is known'
    lines = [title + (' (SMOKE RUN, NOT EVIDENCE)' if smoke else ''), '',
             'Supplied-component offline experiment. **No LLM calls; USD 0 API cost.** Protocol: '
             f'`{PROTOCOL}`. Total cost is operating loss, one unit per deliberation and one unit per extra branch.',
             '', '## Primary contrasts: model clock, all reports, both gates on', '',
             'Negative differences favor preparing both results. Intervals are paired bootstrap, adjusted for nine '
             'cells per question. "Supported" needs an interval below zero and a reduction of at least 5%.', '']
    names = {'preparation_vs_waiting': 'Preparing both results vs waiting',
             'two_results_vs_likely_only': 'Preparing both results vs the likely one only'}
    for key, name in names.items():
        lines += [f'### {name}', '', '| Delay | Extra time per branch | Difference | Interval | Relative | W/T/L | Supported |',
                  '|---:|---:|---:|---|---:|---|---|']
        for r in contrasts:
            if r['contrast'] == key and r['primary']:
                relative = 'n/a' if r['relative'] is None else f"{100 * r['relative']:.1f}%"
                lines.append(f"| {r['delay']:g} | {r['arm'].rsplit('b', 1)[1]} | {r['mean_difference']:.3f} | "
                             f"{r['low']:.3f} to {r['high']:.3f} | {relative} | {r['wins']}/{r['ties']}/{r['losses']} | "
                             f"{'yes' if r['supported'] else 'no'} |")
        lines.append('')
    lines += ['## All cells', '', '| Setting | Clock | Preparation | Operating | Deliberations | Extra branches | Total |',
              '|---|---|---|---:|---:|---:|---:|']
    lines += [f"| {r['setting']} | {r['policy']} | {r['arm']} | {r['mean_operating_cost']:.3f} | "
              f"{r['mean_deliberations']:.2f} | {r['mean_extra_branches']:.2f} | {r['mean_total_price_1']:.3f} |"
              for r in summaries]
    lines += ['', '## Evidence', '',
              f"- {audit['retained_assignments']} episodes retained; {audit['records_checked']} physical records, "
              f"{audit['branches_checked']} prepared actions and {audit['selections_checked']} selections checked independently.",
              '- `contrasts.json` holds every comparison, including secondary settings, clock and alarm effects.',
              '- The supplied rule, known mechanism and synthetic delays bound these results. They do not test LLM '
              'planning, model building or repair.', '']
    (out / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')


def run(out, *, sizes=None, seeds=None, settings=None):
    """The protocol run takes no overrides. Any override is marked as a smoke run."""
    smoke = any(x is not None for x in (sizes, seeds, settings))
    if smoke and seeds is None:
        raise ValueError('a smoke run must not touch the protocol seeds')
    sizes, seeds, settings = sizes or SIZES, seeds or SEEDS, settings or SETTINGS
    if set(sizes) != set(SIZES) or any(type(v) is not int or v <= 0 for v in sizes.values()):
        raise ValueError('positive tuning and development sizes are required')
    if set(seeds) != set(SEEDS) or any(type(v) is not int for v in seeds.values()):
        raise ValueError('explicit integer input and world seeds are required')
    if not settings or len(set(settings)) != len(settings) or not set(settings) <= set(SETTINGS):
        raise ValueError('settings must be a nonempty unique subset of the frozen design')
    if smoke:
        for key, start in seeds.items():
            length = sizes[key.removesuffix('_world')]
            for frozen_key, frozen_start in SEEDS.items():
                frozen_length = SIZES[frozen_key.removesuffix('_world')]
                if max(start, frozen_start) < min(start + length, frozen_start + frozen_length):
                    raise ValueError('a smoke seed range overlaps the frozen protocol seeds')
    dirty = subprocess.run(['git', 'status', '--porcelain'], cwd=ROOT, text=True,
                           capture_output=True, check=True).stdout.strip()
    if not smoke and dirty:
        raise RuntimeError('main collection requires a clean committed worktree; no assignment was run')
    out = Path(out); out.mkdir(parents=True, exist_ok=False)
    inputs = {s: cases(seeds[s], sizes[s]) for s in ('tuning', 'development')}
    truth = {s: [outcomes_for(c, seeds[s + '_world'] + i) for i, c in enumerate(inputs[s])] for s in inputs}
    manifest = dict(protocol='C2-WORKSHOP-2-v0.2', smoke=smoke, frozen_at_utc=datetime.now(timezone.utc).isoformat(),
                    local_runtime_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                    worktree_clean=not dirty, source_hashes=freeze_sources(),
                    runtime_versions=dict(python=platform.python_version(), pypdevs=version('pypdevs')),
                    seeds=seeds, sizes=sizes, inputs=inputs, outcomes_EVALUATOR_ONLY=truth, periods=PERIODS, settings=settings,
                    arms={p: {f'{d:g}': [arm_id(*a) for a in arms(p, d)] for d in (0., *DELAYS)} for p in POLICIES},
                    branch_prices=BRANCH_PRICES, bootstrap=BOOTSTRAP, margin=MARGIN, horizon=100,
                    unfinished_penalty=100, api_calls=0)
    dump(out / 'manifest.json', manifest)
    archive, records, tuning = AttentionArchive(out), [], []
    checked = dict(records_checked=0, branches_checked=0, selections_checked=0, misses_checked=0)
    started = perf_counter()

    def execute(split, index, policy, period, notify, gates, delay, arm):
        prepare, lead, branch_time = arm
        label = dict(split=split, case_index=index, setting=setting_id(notify, gates, delay), arm=arm_id(*arm))
        result = None
        try:
            result = run_contingent_episode(inputs[split][index], outcomes=truth[split][index], policy=policy,
                                            period=period, delay=delay, notify=notify, gates=gates, prepare=prepare,
                                            lead=lead, branch_time=branch_time)
            audit = audit_contingent_episode(inputs[split][index], truth[split][index], result)
        except Exception as exc:
            archive.flush(); archive.checkpoint()
            dump(out / 'failure.json', dict(assignment=dict(label, policy=policy, period=period), error=str(exc),
                                            error_type=type(exc).__name__, completed_assignments=len(records)))
            partial = result if result is not None else getattr(exc, 'partial_record', None)
            if partial is not None:
                (out / 'failed_assignment.json.gz').write_bytes(gzip.compress(json.dumps(partial).encode(), mtime=0))
            raise
        for key in checked:
            checked[key] += audit[key]
        result.update(label, independent_audit=audit)
        result['trace_key'] = archive.add(result)
        records.append(result)
        with (out / 'assignment_journal.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(result, separators=(',', ':'), allow_nan=False) + '\n')
        return result

    for notify, gates, delay in settings:
        for policy in POLICIES:
            for arm in arms(policy, delay):
                period = None
                if policy == 'periodic':  # Each arm receives its own tuned interval.
                    scores = []
                    for candidate in PERIODS:
                        rows = [execute('tuning', i, policy, candidate, notify, gates, delay, arm)
                                for i in range(sizes['tuning'])]
                        scores.append(dict(period=candidate, mean_cost=mean(priced(r) for r in rows),
                                           mean_deliberations=mean(r['wakeups'] for r in rows)))
                    period = min(scores, key=lambda s: (s['mean_cost'], s['mean_deliberations'], -s['period']))['period']
                    tuning.append(dict(setting=setting_id(notify, gates, delay), arm=arm_id(*arm),
                                       selected_period=period, scores=scores))
                for i in range(sizes['development']):
                    execute('development', i, policy, period, notify, gates, delay, arm)
                archive.checkpoint()
        print(setting_id(notify, gates, delay), len(records), 'episodes', round(perf_counter() - started), 's', flush=True)
    archive.flush(); archive.checkpoint()
    if freeze_sources() != manifest['source_hashes']:
        dump(out / 'failure.json', dict(error='source changed during frozen run', completed_assignments=len(records)))
        raise RuntimeError('source changed during frozen run')
    journal = out / 'assignment_journal.jsonl'
    (out / 'assignment_journal.jsonl.gz').write_bytes(gzip.compress(journal.read_bytes(), mtime=0)); journal.unlink()
    summaries = summarize(records)
    contrasts = analyze(records) if tuple(settings) == SETTINGS else []
    write_csv(out / 'summary.csv', summaries); dump(out / 'tuning.json', tuning); dump(out / 'contrasts.json', contrasts)
    audit = dict(status='passed', smoke=smoke, retained_assignments=len(records), unique_traces=len(archive.index),
                 source_hashes_unchanged=True, api_calls=0, elapsed_seconds=perf_counter() - started, **checked)
    dump(out / 'audit.json', audit)
    write_report(out, summaries, contrasts, audit, smoke)
    return audit


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--smoke', action='store_true', help='two cases on non-protocol seeds; not evidence')
    a = parser.parse_args()
    options = dict(sizes=dict(tuning=2, development=2),
                   seeds=dict(tuning=990000, development=991000, tuning_world=1990000, development_world=1991000)) if a.smoke else {}
    print(json.dumps(run(a.out, **options), indent=2))
