"""STAND-IN depot world. Replace with the qualified native Depot-2 world.

Written from the Depot-2 review report because its code is not yet in this
repository. Due times, failure rates and demand are guesses. It is not DEVS and
its results are engineering evidence only. The agent never sees this file.

Interface expected from any world: new_state(), public_state(state),
step(state, action, law, seed) -> public record. Time is in hours.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
import math
import random

HOURS, PM_STARTS = (32, 40, 48), (0, 2, 4)
CURRENT_PLAN = {'hours': 40, 'pm_starts': 4}
COSTS = dict(regular_hour=60, overtime_hour=90, regular_hours_per_week=40, late_repair_per_hour=8,
             late_corrective_per_hour=12, late_preventive_per_hour=.1, corrective_incident=200)
SEASON = (.7, 1., 1.3, 1.)


@dataclass(frozen=True)
class Law:
    arrivals: float = 4.5
    productivity: float = 1.
    failure: float = .1
    big_family: float = 0.


# Hidden interventions: (first changed week, replacement law fields).
CONDITIONS = dict(none=None, workload=(40, dict(arrivals=6.5)), capacity=(48, dict(productivity=.7)),
                  new_family=(48, dict(big_family=.4)))


def law_at(condition, week):
    change = CONDITIONS[condition]
    return replace(Law(), **change[1]) if change and week >= change[0] else Law()


def rng(*key):
    return random.Random(int.from_bytes(sha256(repr(key).encode()).digest()[:8], 'big'))


def new_state():
    return dict(week=0, next_id=1, jobs=[], active=None, last_failure={})


def public_state(state):
    return dict(week=state['week'], jobs=[dict(j, in_progress=j['id'] == state['active']) for j in state['jobs']])


def valid_action(action):
    return (isinstance(action, dict) and set(action) == {'hours', 'pm_starts'} and
            all(type(v) is int for v in action.values()) and
            action['hours'] in HOURS and action['pm_starts'] in PM_STARTS)


def step(state, action, law, seed):
    if not valid_action(action):
        raise ValueError('action outside authority')
    week, start = state['week'], state['week'] * 168
    r = rng(seed, week, 'arrivals')
    productivity = law.productivity * max(.4, 1 + .15 * rng(seed, week, 'productivity').gauss(0, 1))
    arrivals = [dict(kind='preventive', released=start + 8, due=start + 176, work=6.) for _ in range(2)]
    n, limit, product = 0, math.exp(-law.arrivals * SEASON[week % 4]), r.random()
    while product > limit:
        n += 1; product *= r.random()
    for k in range(n):
        q = rng(seed, week, 'job', k)
        released, work = start + int(168 * q.random()), 2. * (1 + int(3 * q.random()))
        family = 'standard'
        if q.random() < law.big_family:
            family, work = 'heavy', 10.
        arrivals.append(dict(kind='repair', released=released, due=released + 72, work=work, family=family))
    arrivals.sort(key=lambda j: j['released'])
    record = dict(week=week, hours=action['hours'], pm_starts=action['pm_starts'], arrivals=[], completed=[],
                  incidents=[], busy_hours=0., work_done=0.)
    cost = dict(labor=COSTS['regular_hour'] * min(action['hours'], 40) + COSTS['overtime_hour'] * max(0, action['hours'] - 40),
                late_repair=0., late_corrective=0., late_preventive=0., incidents=0.)
    jobs, quota, days = state['jobs'], action['pm_starts'], action['hours'] // 8

    def add(job):
        job = dict(id=state['next_id'], **job, remaining=job['work'])
        state['next_id'] += 1; jobs.append(job)
        record['arrivals'].append({k: v for k, v in job.items() if k != 'remaining'})
    for hour in range(168):
        now, day = start + hour, hour // 24
        while arrivals and arrivals[0]['released'] <= now:
            add(arrivals.pop(0))
        if hour % 24 == 0:
            for job in list(jobs):
                if job['kind'] == 'preventive' and now > job['due'] and state['last_failure'].get(job['id']) != week:
                    chance = min(.6, law.failure * (now - job['due']) / 168 + .02)
                    if rng(seed, week, 'failure', day, job['id']).random() < chance:
                        state['last_failure'][job['id']] = week
                        cost['incidents'] += COSTS['corrective_incident']
                        add(dict(kind='corrective', released=now, due=now + 48, work=4., source=job['id']))
                        record['incidents'].append(dict(time=now, source=job['id']))
        if day < days and 8 <= hour % 24 < 16:
            capacity = productivity
            while capacity > 1e-9:
                if state['active'] is None:
                    pm = [j for j in jobs if j['kind'] == 'preventive'] if quota else []
                    pool = pm or [j for j in jobs if j['kind'] != 'preventive']
                    if not pool:
                        break
                    quota -= bool(pm)
                    state['active'] = min(pool, key=lambda j: (j['released'], j['id']))['id']
                job = next(j for j in jobs if j['id'] == state['active'])
                done = min(capacity, job['remaining'])
                capacity -= done; job['remaining'] -= done
                record['work_done'] += done; record['busy_hours'] += done / productivity
                if job['remaining'] <= 1e-9:
                    jobs.remove(job); state['active'] = None
                    record['completed'].append(dict(id=job['id'], time=now + 1))
        for job in jobs:
            if now >= job['due']:
                key = dict(repair='late_repair', corrective='late_corrective', preventive='late_preventive')[job['kind']]
                cost[key] += COSTS[key + '_per_hour']
    state['week'] += 1
    record['busy_hours'], record['work_done'] = round(record['busy_hours'], 3), round(record['work_done'], 3)
    record['open_at_end'] = [dict(id=j['id'], kind=j['kind'], remaining=round(j['remaining'], 3)) for j in jobs]
    record['cost'] = {k: round(v, 2) for k, v in cost.items()}
    record['cost']['total'] = round(sum(cost.values()), 2)
    return record


def _shift(value, weeks):
    """Move the takeover to week 0 without clearing any unfinished work."""
    for key in ('released', 'due', 'time'):
        if key in value:
            value[key] -= weeks * 168


def history(seed, weeks=52):
    """Past operation under changing management choices, ending at takeover."""
    if weeks % len(SEASON):
        raise ValueError('history must end on a full demand cycle')
    state, records, r = new_state(), [], rng(seed, 'managers')
    action = dict(CURRENT_PLAN)
    for week in range(weeks):
        if week % 3 == 0:
            action = dict(hours=r.choice(HOURS), pm_starts=r.choice((2, 4, 4, 0)))
        if sum(j['remaining'] for j in state['jobs']) > 24:
            action = dict(hours=48, pm_starts=4)  # past managers reacted to visible trouble
        records.append(step(state, action, Law(), (seed, 'history')))
    for record in records:
        record['week'] -= weeks
        for item in record['arrivals'] + record['completed'] + record['incidents']:
            _shift(item, weeks)
    for job in state['jobs']:
        _shift(job, weeks)
    state.update(week=0, last_failure={})
    return state, records
