"""Reproducible no-network Depot-1 calibration and heldout comparison.

Run: python -m studies.depot1.offline --output results/depot1/offline-001
Selections are exhaustive sample-average best-found plans over the stated grid,
not exact stochastic optima. Every comparison is selected before shared heldout
futures are generated. The packet-only engineering reference knows a functional
family; it estimates every unknown numerical parameter from public records.
"""
from argparse import ArgumentParser
from dataclasses import asdict
from itertools import product
from pathlib import Path
from time import perf_counter
import csv
import json
import math

import numpy as np

from .packets import (build_packet, canonical_bytes, evaluator_companion, freeze_packet,
                      records_hash, write_packet)
from .worlds import (DEFERRALS, HOURS, WorldConfig, enumerate_plans, evaluate_plans,
                     fixed_plan, independent_reference, settings)

TUNING_SEEDS = tuple(range(51000, 51064))
SCORING_SEEDS = tuple(range(71000, 72024))
METHODS = ('full_knowledge_best_found', 'packet_only_best_found', 'current_fallback',
           'simple_capacity_reserve', 'averages_only_best_found', 'one_quarter_lookahead',
           'tuned_constant_plan')


def fit_public_packet(packet):
    """Numerical fit from the public packet ONLY: no config, setting lookup or seed.

    Poisson count and lognormal duration moments; failures versus maintenance
    exposure fitted by Bernoulli-binomial likelihood. Incomplete repair duration
    censoring is left visible as a limitation. Clustering estimate uses the
    ordinary arrival share in the first hour of a five-hour weekly window.
    """
    if records_hash(packet['records']) != packet['records_sha256']:
        raise ValueError('evidence has changed')
    records = packet['records']
    orders = [j for r in records for j in r['work_orders']]
    durations = np.array([j['recorded_work_hours'] for j in orders if j['recorded_work_hours'] is not None])
    if len(durations) < 2:
        raise ValueError('insufficient completed repair records')
    mean = float(durations.mean())
    cv = float(durations.std(ddof=1)/mean)
    specification, goals = packet['operating_specification'], packet['goals']
    fleet = int(specification['fleet_units'])
    exposure = np.array([r['opening_maintenance_hours'] for r in records])
    counts = np.array([r['corrective_jobs'] for r in records])
    grid = np.linspace(0.00001, 1.5, 3001)
    p = np.clip(1-np.exp(-grid[:, None]*exposure[None, :]/fleet), 1e-12, 1-1e-12)
    likelihood = (counts*np.log(p)+(fleet-counts)*np.log1p(-p)).sum(axis=1)
    feedback = float(grid[int(likelihood.argmax())])
    ordinary = [j for j in orders if j['category']=='ordinary']
    early = np.mean([j['received_at'] % 5 < 1 for j in ordinary]) if ordinary else 0.2
    clustering = float(np.clip((early-0.2)/0.8, 0, 0.95))
    config = WorldConfig(
        packet_id=packet['packet_id'], label='fit_from_public_records',
        due_hours=float(specification['scheduled_maintenance_hours_each_quarter']),
        opening_maintenance_hours=float(specification['opening_maintenance_hours']),
        ordinary_jobs_per_quarter=sum(r['ordinary_jobs'] for r in records)/len(records),
        repair_mean_hours=mean, repair_cv=cv,
        corrective_rate_per_deferred_hour=feedback, fleet_units=fleet,
        arrival_cluster_probability=clustering,
        **{key: float(goals[key]) for key in (
            'labor_dollars_per_hour','delay_dollars_per_hour',
            'backlog_dollars_per_hour_quarter','terminal_maintenance_dollars_per_hour',
            'terminal_repair_dollars_per_hour')})
    return config, {'fit_source': 'public packet records and published operating account only',
                    'historical_quarters': len(records), 'completed_durations': len(durations),
                    'unresolved_duration_records': len(orders)-len(durations),
                    'estimated_parameters': asdict(config),
                    'structural_advantage': ('Engineered reference knows the queue/stock functional family '
                         'and candidate arrival, repair and failure distributions; only their unknown '
                         'numerical parameters are fitted. It is not an unbiased agent comparator.'),
                    'limitations': ['Completed-only durations can underestimate work when long jobs remain open.',
                                    'Only 24 historical quarters; no fit uncertainty is propagated.',
                                    'Clustering estimate uses within-window timing and can be noisy.']}


def select_sample_average(config, *, plans=None, seeds=TUNING_SEEDS):
    plans = enumerate_plans() if plans is None else plans
    means = evaluate_plans(config, plans, seeds)['cost'].mean(axis=1)
    index = int(means.argmin())
    return plans[index], {'selection_label': 'exhaustive sample-average best found',
                         'feasible_plans_searched': len(plans), 'tuning_futures': len(seeds),
                         'tuning_mean_cost': float(means[index]), 'selected_plan_index': index,
                         'exact_scope': 'minimum on this finite tuning sample and authorized open-loop grid',
                         'not_claimed': 'expected-cost optimum, confidence bound on optimality, or adaptive-policy optimum'}


def mean_balance_cost(config, plans):
    """Mean workload check: no event timing, stochastic dispersion or queue delay."""
    n = len(plans)
    b = np.full(n, config.opening_maintenance_hours, dtype=float)
    repair = np.zeros(n)
    result = np.zeros(n)
    for q in range(4):
        h = np.array([p['quarters'][q]['technician_hours'] for p in plans])
        d = np.array([p['quarters'][q]['deferral_fraction'] for p in plans])
        failures = config.fleet_units * (1-np.exp(-config.corrective_rate_per_deferred_hour*b/config.fleet_units))
        incoming = (config.ordinary_jobs_per_quarter+failures)*config.repair_mean_hours
        repair += incoming
        spare = np.maximum(0, h-repair)
        repair = np.maximum(0, repair-h)
        b += config.due_hours
        pm = np.minimum((1-d)*b, spare)
        b -= pm
        result += h*config.labor_dollars_per_hour + b*config.backlog_dollars_per_hour_quarter
        result += incoming*config.delay_dollars_per_hour  # service only; no queueing prediction
    return result+b*config.terminal_maintenance_dollars_per_hour+repair*config.terminal_repair_dollars_per_hour


def select_baselines(packet, fitted, seeds=TUNING_SEEDS):
    plans = enumerate_plans()
    mean_costs = mean_balance_cost(fitted, plans)
    averages = plans[int(mean_costs.argmin())]
    ordinary_work = fitted.ordinary_jobs_per_quarter*fitted.repair_mean_hours
    # A fixed operational reserve rule, not tuned on future outcomes.
    target = fitted.due_hours + 1.2*ordinary_work
    cover = next((h for h in HOURS if h >= target), max(HOURS))
    simple = fixed_plan(cover, 0.0)
    prefix = []
    myopic_details = []
    for q in range(4):
        candidates = []
        for h, d in product(HOURS, DEFERRALS):
            choices = prefix + [{'technician_hours': h, 'deferral_fraction': d}]
            choices += fixed_plan()['quarters'][len(choices):]
            candidates.append({'quarters': choices})
        values = evaluate_plans(fitted, candidates, seeds)
        costs = (np.array([p['quarters'][q]['technician_hours'] for p in candidates])[:, None]*fitted.labor_dollars_per_hour
                 + values['quarter_accrued_delay_hours'][:, :, q]*fitted.delay_dollars_per_hour
                 + values['quarter_maintenance_hours'][:, :, q]*fitted.backlog_dollars_per_hour_quarter)
        if q == 3:
            costs += values['terminal_cost']
        chosen = int(costs.mean(axis=1).argmin())
        prefix.append(candidates[chosen]['quarters'][q])
        myopic_details.append(float(costs[chosen].mean()))
    constant_candidates = [fixed_plan(h,d) for h,d in product(HOURS,DEFERRALS)]
    constant_costs = evaluate_plans(fitted,constant_candidates,seeds)['cost'].mean(axis=1)
    constant = constant_candidates[int(constant_costs.argmin())]
    return {'current_fallback': packet['current_plan'], 'tuned_constant_plan': constant, 'simple_capacity_reserve': simple,
            'averages_only_best_found': averages, 'one_quarter_lookahead': {'quarters': prefix}}, {
        'simple_capacity_reserve': 'Smallest cover >= scheduled work plus 120% of observed mean ordinary repair work; no deferral.',
        'averages_only_best_found': 'Exhaustively minimize mean quarterly workload balances, service-only delay, and published charges; no timing/dispersion.',
        'one_quarter_lookahead': ('Choose each quarter using fitted stochastic dynamics and the chosen prefix, '
                                'minimizing that quarter accrued labor, delay and carrying charges only. '
                                'No continuation value in quarters 1–3; quarter 4 includes the published year-end terminal charges. '
                                'All choices committed before scoring.'),
        'one_quarter_tuning_costs': myopic_details,
        'tuned_constant_plan': ('Select the best of all nine constant four-quarter plans on the same '
                                'packet-fitted model and tuning futures. This strengthens the simple comparison '
                                'and separates dynamics information from multiquarter search value.'),
        'current_fallback': 'Existing medium cover with half of maintenance deferred in every quarter.'}


def _ci(values):
    values = np.asarray(values, dtype=float)
    mean = float(values.mean())
    radius = 1.96*float(values.std(ddof=1))/math.sqrt(len(values)) if len(values)>1 else 0
    return mean, mean-radius, mean+radius


def paired_report(values, selected):
    anchor = METHODS.index('full_knowledge_best_found')
    rows = []
    for i, method in enumerate(METHODS):
        mean, low, high = _ci(values['cost'][i])
        gap, gap_low, gap_high = _ci(values['cost'][i]-values['cost'][anchor])
        row = {'method': method, 'mean_cost_usd': mean, 'mean_ci95_low_usd': low,
               'mean_ci95_high_usd': high, 'gap_to_full_knowledge_usd': gap,
               'paired_gap_ci95_low_usd': gap_low, 'paired_gap_ci95_high_usd': gap_high,
               'mean_delay_operating_hours': float(values['delay_hours'][i].mean()),
               'mean_terminal_maintenance_hours': float(values['terminal_maintenance_hours'][i].mean()),
               'mean_terminal_repair_hours': float(values['terminal_repair_hours'][i].mean()),
               'mean_corrective_jobs': float(values['corrective_jobs'][i].mean()),
               'plan': selected[method]}
        rows.append(row)
    pairwise = []
    for i, left in enumerate(METHODS):
        for j in range(i+1, len(METHODS)):
            right = METHODS[j]
            mean, low, high = _ci(values['cost'][i]-values['cost'][j])
            pairwise.append({'left': left, 'right': right, 'mean_left_minus_right_usd': mean,
                             'paired_ci95_low_usd': low, 'paired_ci95_high_usd': high})
    return rows, pairwise


def independent_audit(config, selected):
    maximum = 0.0
    checks = 0
    for plan in list(selected.values()) + [enumerate_plans()[i] for i in (0, 73, 628, 3000, 6560)]:
        seeds = (91001, 91007, 91031)
        result = evaluate_plans(config, [plan], seeds)
        for col, seed in enumerate(seeds):
            reference = independent_reference(config, plan, seed)
            for key in ('cost','delay_hours','terminal_maintenance_hours','terminal_repair_hours',
                        'maintenance_completed_hours','backlog_area_hours','corrective_jobs'):
                error = abs(float(result[key][0,col])-reference[key])
                maximum = max(maximum,error)
                checks += 1
                if error > 1e-7:
                    raise AssertionError((config.packet_id,key,error))
    return {'independent_scalar_fifo_checks': checks, 'maximum_absolute_error': maximum,
            'tolerance': 1e-7, 'formalism': 'continuous-time event/calendar queue plus quarterly maintenance stock; not a DEVS implementation'}


def run(output, tuning_seeds=TUNING_SEEDS, scoring_seeds=SCORING_SEEDS):
    if set(tuning_seeds) & set(scoring_seeds):
        raise ValueError('tuning and scoring futures must be disjoint')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    rows, cases, manifest = [], {}, []
    began = perf_counter()
    for setting_id, config in settings().items():
        packet = build_packet(setting_id)
        manifest.append(write_packet(setting_id, output/'packets'))
        fitted, fit = fit_public_packet(packet)
        selected, selection = {}, {}
        for method, model in [('full_knowledge_best_found', config), ('packet_only_best_found', fitted)]:
            selected[method], selection[method] = select_sample_average(model, seeds=tuning_seeds)
        baseline_plans, baseline_definitions = select_baselines(packet, fitted, tuning_seeds)
        selected.update(baseline_plans)
        # The first call with scoring seeds occurs only after every plan is frozen.
        values = evaluate_plans(config, [selected[m] for m in METHODS], scoring_seeds)
        table, pairwise = paired_report(values, selected)
        for row in table:
            row['packet_id'] = setting_id
            rows.append(row)
        np.savez_compressed(output/f'{setting_id}_heldout_PRIVATE.npz', **values)
        cases[setting_id] = {
            'companion_PRIVATE': evaluator_companion(setting_id, tuning_seeds=tuning_seeds, scoring_seeds=scoring_seeds),
            'fit': fit, 'selections': selection, 'selected_plans': selected,
            'baselines': baseline_definitions, 'comparison': table, 'pairwise_comparisons': pairwise,
            'audit': independent_audit(config, selected),
            'business_scale': {'one_quarter_cover_increment_hours': 12,
                               'one_quarter_cover_increment_usd': 12*config.labor_dollars_per_hour,
                               'one_extra_delay_operating_hour_usd': config.delay_dollars_per_hour,
                               'one_terminal_maintenance_hour_usd': config.terminal_maintenance_dollars_per_hour,
                               'materiality_rule': 'Report dollars and physical units relative to roster and unfinished-work charges. No universal percentage pass/fail threshold.'}}
        print(setting_id, [(r['method'], round(r['mean_cost_usd'],2)) for r in table], flush=True)
    report = {'study': 'Depot-1 offline-001', 'paid_calls': 0, 'network_calls': 0,
              'tuning_seed_count': len(tuning_seeds), 'scoring_seed_count': len(scoring_seeds),
              'plan_count': len(enumerate_plans()), 'elapsed_seconds': perf_counter()-began,
              'uncertainty': ('Normal-approximation 95% intervals across independent heldout futures; '
                              'paired differences use the same future for all plans. Intervals are Monte Carlo '
                              'uncertainty conditional on fitted models and selections, not model-fit or optimality bounds.'),
              'cases': cases}
    (output/'comparison_PRIVATE.json').write_bytes(canonical_bytes(report))
    (output/'packet_manifest.json').write_bytes(canonical_bytes(manifest))
    scalar_rows = [{k:v for k,v in row.items() if k!='plan'} for row in rows]
    with (output/'comparison.csv').open('w',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=list(scalar_rows[0]));writer.writeheader();writer.writerows(scalar_rows)
    write_markdown(report, output/'REPORT.md')
    return report


def write_markdown(report, path):
    lines = ['# Depot-1 offline comparison', '',
             f"Four-quarter open-loop decisions, {report['plan_count']:,} feasible plans, {report['tuning_seed_count']} tuning futures and {report['scoring_seed_count']} common heldout scoring futures per setting. No paid calls or network access.", '',
             'The two engineered searches exhaust the finite tuning sample. They are **sample-average best found**, not exact expected-cost oracles. A heldout comparator may beat the full-knowledge selection. Historical programmes use fixed imperfect policies, independent of future outcomes. Packet-only fitting receives only public evidence, with an acknowledged advantage from knowing the functional family.', '',
             '| Packet | Plan source | Mean cost (USD) | Paired gap to full knowledge, 95% CI (USD) | Delay hours | Terminal maintenance / repair hours |',
             '|---|---|---:|---:|---:|---:|']
    for setting, case in report['cases'].items():
        for row in case['comparison']:
            lines.append(f"| {setting} | {row['method']} | {row['mean_cost_usd']:,.0f} | {row['gap_to_full_knowledge_usd']:,.0f} [{row['paired_gap_ci95_low_usd']:,.0f}, {row['paired_gap_ci95_high_usd']:,.0f}] | {row['mean_delay_operating_hours']:.1f} | {row['mean_terminal_maintenance_hours']:.1f} / {row['mean_terminal_repair_hours']:.1f} |")
    lines += ['', 'Dollar effects are interpreted against one additional quarterly cover step: 12 technician-hours, costing $780. Waiting costs $30 per operating-window hour; unfinished maintenance costs $110 per hour at year end. These are synthetic accounts, not real-world prices. There is no universal percentage threshold and every setting and baseline is retained.', '',
              'In this retained run, the packet-fitted best constant plan exactly matches the full four-quarter search in all three settings. Thus the result does not establish value from searching a time-varying annual plan. The stochastic dynamics inform constant cover selection, but the difficult settings also admit a simple maximum-cover, zero-deferral rule. This does not establish headroom for searching a varying annual plan, or evidence that complex quarterly planning is needed. A separately approved three-run development pricing probe could test whether direct LLM reasoning selects these fixed policies; this offline result is not a new approval gate. The easy setting tests whether richer calculation changes a cheap, obvious plan. The difficult settings combine arrival/service variation, one shared technician, and maintenance-induced corrective work. These are designed synthetic settings, not sampled operations or transfer evidence.', '',
              'The world is a continuous-time event/calendar queue coupled to quarterly maintenance stock. At each weekly opening old repairs precede a booked maintenance block; new arrivals wait behind that block and use the same technician. The independent reference services individual FIFO jobs over explicit intervals; it does not call the vector calendar or stock recurrence. No DEVS or PythonPDEVS claim is made.', '',
              report['uncertainty'], '',
              'Limits: only six historical programmes; completed-only duration fitting can censor long unfinished repairs; model-fit uncertainty is not propagated; the packet-only planner is engineered with family knowledge; plans cannot adapt after the first quarter; the annual terminal charges and booking policy are assumptions. More trials or a richer search can change selected plans. No setting or scoring seed was selected after seeing its comparison outcome.', '',
              f"Elapsed offline calculation: {report['elapsed_seconds']:.2f} seconds. Artifacts: `comparison.csv`, `comparison_PRIVATE.json`, `packet_manifest.json`, `packets/*.json`, and common-future arrays in `*_heldout_PRIVATE.npz`.", '']
    path.write_text('\n'.join(lines))


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('--output',default='results/depot1/offline-001')
    args=parser.parse_args()
    run(args.output)
