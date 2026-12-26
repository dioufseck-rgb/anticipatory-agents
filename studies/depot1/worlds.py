"""Evaluator-only Depot-1 stochastic maintenance and repair world.

Formalism: a continuous-time queue with explicit weekly service calendars,
combined with a quarterly maintenance-work stock. This is an event/calendar
implementation, not a DEVS implementation or a PythonPDEVS claim. The independent
reference below uses a FIFO of individual jobs and explicit service intervals.
No hidden parameters, random futures or evaluator code belong in public packets.
"""
from dataclasses import asdict, dataclass, replace
from itertools import product
from math import exp, log, sqrt
from typing import Sequence

import numpy as np

HOURS = (36, 48, 60)
DEFERRALS = (0.0, 0.5, 1.0)
QUARTERS = 4
WEEKS = 12
WINDOW = 5.0
HORIZON = 240.0


@dataclass(frozen=True)
class WorldConfig:
    packet_id: str
    label: str
    due_hours: float = 18.0
    opening_maintenance_hours: float = 6.0
    ordinary_jobs_per_quarter: float = 7.0
    repair_mean_hours: float = 3.0
    repair_cv: float = 0.9
    corrective_rate_per_deferred_hour: float = 0.15
    fleet_units: int = 12
    technician_pools: int = 1
    arrival_cluster_probability: float = 0.0
    labor_dollars_per_hour: float = 65.0
    delay_dollars_per_hour: float = 30.0
    backlog_dollars_per_hour_quarter: float = 18.0
    terminal_maintenance_dollars_per_hour: float = 110.0
    terminal_repair_dollars_per_hour: float = 240.0


def settings():
    """Three fixed development settings; names and parameters are evaluator-only."""
    return {
        'D101': WorldConfig('D101', 'easy_slack', due_hours=12, opening_maintenance_hours=3,
                            ordinary_jobs_per_quarter=4, repair_mean_hours=2,
                            repair_cv=0.2, corrective_rate_per_deferred_hour=0.025),
        'D207': WorldConfig('D207', 'variable_load', repair_cv=1.1,
                            arrival_cluster_probability=0.55,
                            corrective_rate_per_deferred_hour=0.12),
        'D319': WorldConfig('D319', 'strong_feedback', ordinary_jobs_per_quarter=6,
                            repair_cv=0.65, corrective_rate_per_deferred_hour=0.40),
    }


def validate_plan(plan):
    if not isinstance(plan, dict) or set(plan) != {'quarters'}:
        raise ValueError('plan must contain exactly quarters')
    quarters = plan['quarters']
    if not isinstance(quarters, list) or len(quarters) != QUARTERS:
        raise ValueError('plan requires exactly four quarters')
    out = []
    for q in quarters:
        if not isinstance(q, dict) or set(q) != {'technician_hours', 'deferral_fraction'}:
            raise ValueError('each quarter requires technician_hours and deferral_fraction')
        h, d = q['technician_hours'], q['deferral_fraction']
        if type(h) is not int or isinstance(d, bool) or h not in HOURS or d not in DEFERRALS:
            raise ValueError('unauthorized hours or deferral fraction')
        out.append({'technician_hours': int(h), 'deferral_fraction': float(d)})
    return {'quarters': out}


def fixed_plan(hours=48, deferral=0.5):
    return validate_plan({'quarters': [{'technician_hours': hours, 'deferral_fraction': deferral}
                                      for _ in range(4)]})


def enumerate_plans(hours_options=None, deferral_options=None):
    hours_options = HOURS if hours_options is None else tuple(hours_options)
    deferral_options = DEFERRALS if deferral_options is None else tuple(deferral_options)
    if not hours_options or not deferral_options or not set(hours_options) <= set(HOURS) or not set(deferral_options) <= set(DEFERRALS):
        raise ValueError('plan-grid dials must be nonempty authorized subsets')
    options = list(product(hours_options, deferral_options))
    return [{'quarters': [{'technician_hours': h, 'deferral_fraction': d} for h, d in choices]}
            for choices in product(options, repeat=QUARTERS)]


def _duration(rng, config):
    sigma = sqrt(log(1 + config.repair_cv ** 2))
    return float(rng.lognormal(log(config.repair_mean_hours) - sigma * sigma / 2, sigma))


def draw_future(config, seed):
    """Exogenous random tape, independent of a plan. Corrective slots are thinned.

    One failure opportunity per fleet unit per quarter. Its probability is
    1-exp(-rate * opening overdue maintenance / fleet size). Each possible
    failure has its own uniform mark, arrival and repair duration. This bounds
    failures by the fleet size and allows all plans to share common futures.
    """
    rng = np.random.default_rng(int(seed))
    quarters = []
    for q in range(4):
        events = []
        n = int(rng.poisson(config.ordinary_jobs_per_quarter))
        cluster_week = int(rng.integers(0, 12))
        for j in range(n):
            clustered = rng.random() < config.arrival_cluster_probability
            arrival = (cluster_week * 5 + rng.uniform(0, 1)) if clustered else rng.uniform(0, 60)
            events.append({'job': f'Q{q+1}R{j+1:03d}', 'kind': 'ordinary',
                           'arrival': float(arrival), 'work_hours': _duration(rng, config), 'mark': -1.0})
        for j in range(config.fleet_units):
            events.append({'job': f'Q{q+1}C{j+1:03d}', 'kind': 'corrective',
                           'arrival': float(rng.uniform(0, 60)),
                           'work_hours': _duration(rng, config), 'mark': float(rng.random())})
        quarters.append(sorted(events, key=lambda e: (e['arrival'], e['job'])))
    return quarters


def _calendar_finish(work_coordinate, hours):
    """Inverse cumulative technician calendar; tail censored at year end."""
    shape = work_coordinate.shape
    result = np.full(shape, HORIZON)
    previous = np.zeros((hours.shape[0], 1))
    for q in range(4):
        end = previous + hours[:, q:q+1]
        inside = (work_coordinate > previous + 1e-10) & (work_coordinate <= end + 1e-10)
        x = np.maximum(0, work_coordinate - previous)
        weekly = hours[:, q:q+1] / WEEKS
        week = np.clip(np.ceil(x / weekly - 1e-12) - 1, 0, WEEKS-1)
        t = q * 60 + week * WINDOW + x - week * weekly
        result = np.where(inside, t, result)
        previous = end
    return result


def _evaluate_single_pool(config, plans: Sequence[dict], seeds: Sequence[int], *, futures=None):
    """Exact sample evaluation, arrays indexed [plan, future].

    At each weekly window, carryover repairs have first claim on technician
    time. A previously booked maintenance block follows, then newly arriving
    repairs FCFS. Booked blocks are not interrupted by new arrivals. Maintenance
    that cannot fit is carried into the next quarter. A job arriving after the
    technician leaves joins next week's opening queue. Repairs can resume over
    closures; there is no lost partial work.
    """
    plans = [validate_plan(p) for p in plans]
    if not plans or not seeds:
        raise ValueError('at least one plan and future required')
    hours = np.array([[q['technician_hours'] for q in p['quarters']] for p in plans], float)
    deferred = np.array([[q['deferral_fraction'] for q in p['quarters']] for p in plans], float)
    tapes = futures if futures is not None else [draw_future(config, seed) for seed in seeds]
    if len(tapes) != len(seeds):
        raise ValueError('future count mismatch')
    n, s = len(plans), len(seeds)
    backlog = np.zeros((n, s))
    maintenance = np.full((n, s), config.opening_maintenance_hours, dtype=float)
    delay = np.zeros((n, s))
    area = np.zeros((n, s))
    corrective_count = np.zeros((n, s))
    ordinary_count = np.zeros((n, s))
    work_received = np.zeros((n, s))
    completed_maintenance = np.zeros((n, s))
    quarter_maintenance, quarter_repairs, quarter_delay = [], [], []
    accrued_delay = np.zeros((n, s, 4))
    before = np.zeros((n, 1))
    for q in range(4):
        probability = 1 - np.exp(-config.corrective_rate_per_deferred_hour * maintenance / config.fleet_units)
        quota = (1 - deferred[:, q:q+1]) * (maintenance + config.due_hours) / WEEKS
        maintenance = maintenance + config.due_hours
        hw = hours[:, q:q+1] / WEEKS
        q_delay_before = delay.copy()
        for week in range(WEEKS):
            served_pm = np.minimum(quota, np.maximum(0, hw - backlog))
            maintenance -= served_pm
            completed_maintenance += served_pm
            cursor = backlog + served_pm
            buckets = [[e for e in tape[q] if week * 5 <= e['arrival'] < (week+1) * 5] for tape in tapes]
            for k in range(max(map(len, buckets), default=0)):
                present = np.array([k < len(b) for b in buckets])
                arrivals = np.array([b[k]['arrival']-week*5 if k < len(b) else 0 for b in buckets])
                durations = np.array([b[k]['work_hours'] if k < len(b) else 0 for b in buckets])
                marks = np.array([b[k]['mark'] if k < len(b) else 2 for b in buckets])
                corrective = marks >= 0
                accepted = present[None, :] & ((~corrective)[None, :] | (marks[None, :] < probability))
                finish_coordinate = np.maximum(cursor, np.minimum(arrivals[None, :], hw)) + durations[None, :]
                finish = _calendar_finish(before + week * hw + finish_coordinate, hours)
                arrival_absolute = q*60 + week*5 + arrivals[None, :]
                delay += np.where(accepted, finish - arrival_absolute, 0)
                for charge_q in range(q, 4):
                    accrual = np.maximum(0, np.minimum(finish, (charge_q+1)*60) - np.maximum(arrival_absolute, charge_q*60))
                    accrued_delay[:, :, charge_q] += np.where(accepted, accrual, 0)
                cursor = np.where(accepted, finish_coordinate, cursor)
                corrective_count += accepted & corrective[None, :]
                ordinary_count += accepted & (~corrective)[None, :]
                work_received += np.where(accepted, durations[None, :], 0)
            backlog = np.maximum(0, cursor - hw)
        # Quarter-end register used for the carrying charge (not a time integral).
        maintenance = np.maximum(0, maintenance)
        area += maintenance
        quarter_maintenance.append(maintenance.copy())
        quarter_repairs.append(backlog.copy())
        quarter_delay.append(delay-q_delay_before)
        before += hours[:, q:q+1]
    labor = np.repeat((hours.sum(axis=1) * config.labor_dollars_per_hour)[:, None], s, axis=1)
    delay_cost = delay * config.delay_dollars_per_hour
    holding = area * config.backlog_dollars_per_hour_quarter
    terminal = (maintenance * config.terminal_maintenance_dollars_per_hour +
                backlog * config.terminal_repair_dollars_per_hour)
    return {'cost': labor + delay_cost + holding + terminal,
            'labor_cost': labor, 'delay_cost': delay_cost, 'backlog_cost': holding,
            'terminal_cost': terminal, 'delay_hours': delay,
            'terminal_maintenance_hours': maintenance, 'terminal_repair_hours': backlog,
            'backlog_area_hours': area, 'maintenance_completed_hours': completed_maintenance,
            'repair_work_received_hours': work_received, 'corrective_jobs': corrective_count,
            'ordinary_jobs': ordinary_count,
            'quarter_maintenance_hours': np.stack(quarter_maintenance, axis=2),
            'quarter_repair_hours': np.stack(quarter_repairs, axis=2),
            'quarter_delay_hours': np.stack(quarter_delay, axis=2),
            'quarter_accrued_delay_hours': accrued_delay}


def _independent_single_pool(config, plan, seed, *, future=None):
    """Independent scalar FIFO/interval implementation, including ordinary logs.

    This implementation never calls the vector engine, its calendar inverse or
    its backlog recurrence. It services individual remaining-work records over
    actual on-duty intervals and derives delay from observed completion times.
    """
    plan = validate_plan(plan)
    future = draw_future(config, seed) if future is None else future
    maintenance = float(config.opening_maintenance_hours)
    queue, all_jobs, periods = [], [], []
    area = 0.0
    for q, action in enumerate(plan['quarters']):
        opening = maintenance
        probability = 1 - exp(-config.corrective_rate_per_deferred_hour * opening / config.fleet_units)
        events = [dict(e, remaining=e['work_hours'], received_at=q*60+e['arrival'],
                       started_at=None, finished_at=None) for e in future[q]
                  if e['kind'] == 'ordinary' or e['mark'] < probability]
        all_jobs.extend(events)
        quota = (1-action['deferral_fraction']) * (maintenance+config.due_hours) / WEEKS
        maintenance += config.due_hours
        opening_repairs = sum(j['remaining'] for j in queue)
        completed_pm = 0.0
        for week in range(WEEKS):
            start = q*60 + week*5
            stop = start + action['technician_hours']/12
            old = list(queue)
            queue = []
            now = start
            # Finish or partly work the queue present before this window opens.
            for j in old:
                if now < stop:
                    if j['started_at'] is None:
                        j['started_at'] = now
                    amount = min(j['remaining'], stop-now)
                    j['remaining'] -= amount
                    now += amount
                    if j['remaining'] <= 1e-10:
                        j['remaining'] = 0.0
                        j['finished_at'] = now
                if j['remaining'] > 1e-10:
                    queue.append(j)
            amount = min(quota, max(0, stop-now))
            maintenance -= amount
            completed_pm += amount
            now += amount
            for j in [e for e in events if start <= e['received_at'] < start+5]:
                now = max(now, j['received_at'])
                if now < stop:
                    j['started_at'] = now
                    amount = min(j['remaining'], stop-now)
                    j['remaining'] -= amount
                    now += amount
                    if j['remaining'] <= 1e-10:
                        j['remaining'] = 0.0
                        j['finished_at'] = now
                if j['remaining'] > 1e-10:
                    queue.append(j)
        maintenance = max(0, maintenance)
        area += maintenance
        periods.append({'quarter': q+1, 'opening_maintenance_hours': opening,
                        'opening_repair_hours': opening_repairs,
                        'scheduled_maintenance_hours': config.due_hours,
                        'technician_hours': action['technician_hours'],
                        'deferral_fraction': action['deferral_fraction'],
                        'maintenance_completed_hours': completed_pm,
                        'closing_maintenance_hours': maintenance,
                        'closing_repair_hours': sum(j['remaining'] for j in queue),
                        'ordinary_jobs': sum(j['kind']=='ordinary' for j in events),
                        'corrective_jobs': sum(j['kind']=='corrective' for j in events),
                        'work_orders': events})
    delay = sum((j['finished_at'] if j['finished_at'] is not None else HORIZON)-j['received_at'] for j in all_jobs)
    repair = sum(j['remaining'] for j in queue)
    labor = sum(q['technician_hours'] for q in plan['quarters'])*config.labor_dollars_per_hour
    holding = area*config.backlog_dollars_per_hour_quarter
    terminal = maintenance*config.terminal_maintenance_dollars_per_hour+repair*config.terminal_repair_dollars_per_hour
    return {'cost': labor+delay*config.delay_dollars_per_hour+holding+terminal,
            'labor_cost': labor, 'delay_cost': delay*config.delay_dollars_per_hour,
            'backlog_cost': holding, 'terminal_cost': terminal,
            'delay_hours': delay, 'terminal_maintenance_hours': maintenance,
            'terminal_repair_hours': repair, 'backlog_area_hours': area,
            'repair_work_received_hours': sum(j['work_hours'] for j in all_jobs),
            'maintenance_completed_hours': sum(p['maintenance_completed_hours'] for p in periods),
            'corrective_jobs': sum(j['kind']=='corrective' for j in all_jobs),
            'ordinary_jobs': sum(j['kind']=='ordinary' for j in all_jobs),
            'quarter_maintenance_hours': [p['closing_maintenance_hours'] for p in periods],
            'quarter_repair_hours': [p['closing_repair_hours'] for p in periods],
            'records': periods}


def evaluate_plans(config, plans: Sequence[dict], seeds: Sequence[int], *, futures=None):
    """Evaluate independent assigned technician pools; main settings use one.

    A pool is one shared technician with its own assigned maintenance register
    and jobs. Hours in the plan are per technician. More pools mean independent
    event streams and additive costs, never a fractional-speed surrogate for
    parallel servers. There is no cross-pool dispatch. Demand dials are per pool.
    """
    if not isinstance(config.technician_pools, int) or config.technician_pools < 1:
        raise ValueError('technician_pools must be a positive integer')
    if config.technician_pools == 1:
        return _evaluate_single_pool(config, plans, seeds, futures=futures)
    if futures is not None:
        raise ValueError('explicit futures require a single pool')
    single = replace(config, technician_pools=1)
    outcomes = [_evaluate_single_pool(single, plans, [int(s)+100000000*p for s in seeds])
                for p in range(config.technician_pools)]
    return {key: sum(outcome[key] for outcome in outcomes) for key in outcomes[0]}


def independent_reference(config, plan, seed, *, future=None):
    if not isinstance(config.technician_pools, int) or config.technician_pools < 1:
        raise ValueError('technician_pools must be a positive integer')
    if config.technician_pools == 1:
        return _independent_single_pool(config, plan, seed, future=future)
    if future is not None:
        raise ValueError('explicit future requires a single pool')
    single = replace(config, technician_pools=1)
    outcomes = [_independent_single_pool(single, plan, int(seed)+100000000*p)
                for p in range(config.technician_pools)]
    result = {key: sum(outcome[key] for outcome in outcomes) for key in outcomes[0]
              if key not in {'records', 'quarter_maintenance_hours', 'quarter_repair_hours'}}
    for key in ('quarter_maintenance_hours', 'quarter_repair_hours'):
        result[key] = [sum(outcome[key][q] for outcome in outcomes) for q in range(4)]
    result['records'] = [dict(record, technician_pool=pool+1)
                         for pool, outcome in enumerate(outcomes) for record in outcome['records']]
    return result


def evaluate_plan(config, plan, seed, trace=False):
    result = independent_reference(config, plan, seed)
    if not trace:
        result.pop('records')
    return result
