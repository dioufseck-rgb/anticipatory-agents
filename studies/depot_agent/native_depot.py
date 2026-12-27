"""The rebuilt native Depot-2 world, as the depot agents see it.

Physics, hidden changes and random streams come unchanged from
studies/depot2_rebuild. This file only
- keeps the simulator's state away from the agent and renames its records,
- shifts time so that the takeover is week 0, after 52 past weeks,
- prices booked hours. 'original' is the rebuilt study's price.

Left out of the agent's records: the law, the condition, seeds, and pm_exposure,
a statistic that would give away how breakdown risk depends on lateness.
Conventional controllers in references.py do receive pm_exposure.
"""
import random

from studies.depot2_rebuild import world as native

HOURS, PM_STARTS = (32, 40, 48), (0, 2, 4)
CURRENT_PLAN = {'hours': 40, 'pm_starts': 4}
CONDITIONS = ('no_change', 'workload', 'capacity', 'failure', 'new_type')
PRICES = dict(original=1, higher_labor=2)      # multiplies both hourly rates
PAST, ONSET, MAX_OPEN_JOBS = 52, 48, 2000      # onset counts from the takeover
HISTORY_SEEDS, LIVE_SEEDS = 2_100_000, 2_200_000   # unused by the earlier Depot-2 studies
KIND = dict(pm='preventive', repair='repair', corrective='corrective')
FAMILY = dict(ordinary='A', new='B')


class Overloaded(RuntimeError):
    pass


def valid_action(action):
    return (isinstance(action, dict) and set(action) == {'hours', 'pm_starts'} and
            all(type(v) is int for v in action.values()) and
            action['hours'] in HOURS and action['pm_starts'] in PM_STARTS)


def law_at(condition, week):
    return native.current_law(condition, week + PAST, onset=ONSET + PAST)


class Depot:
    def __init__(self, prices='original'):
        self.prices, self.multiplier = prices, PRICES[prices]
        self.regular, self.overtime = 60 * self.multiplier, 90 * self.multiplier

    def _time(self, t):
        return round(t - PAST * 168, 2)

    def _job(self, state, job):
        number = state['numbers'].setdefault(job['id'], len(state['numbers']) + 1)
        out = dict(id=number, kind=KIND[job['kind']], released=self._time(job['release']), due=self._time(job['due']),
                   work=round(job['work'], 3))
        if job['kind'] == 'repair':
            out['family'] = FAMILY[job['job_type']]
        if job['kind'] == 'corrective':
            out['source'] = state['numbers'][job['source_id']]
        return out

    def public_state(self, state):
        jobs = [dict(self._job(state, j), remaining=round(j['remaining'], 3), in_progress=j['id'] == state['native']['active'])
                for j in state['native']['jobs']]
        return dict(week=state['week'], jobs=jobs)

    def step(self, state, action, law, seed):
        """Advance the real depot one week. Returns the record the agent may see."""
        if not valid_action(action):
            raise ValueError('action outside authority')
        after, raw = native.step(state['native'], (action['hours'], action['pm_starts']), law, seed)
        state['native'], state['week'] = after, after['week'] - PAST
        state['raw'].append(raw)
        arrivals = [self._job(state, j) for j in raw['arrivals']]
        parts = raw['cost_components']
        cost = dict(labor=parts['labor'] * self.multiplier, late_jobs=parts['delay'], incidents=parts['incident'])
        record = dict(week=raw['week'] - PAST, hours=action['hours'], pm_starts=action['pm_starts'], arrivals=arrivals,
                      completed=[dict(id=state['numbers'][j['id']], started=self._time(j['start']), time=self._time(j['time']))
                                 for j in raw['completions']],
                      incidents=[dict(time=j['released'], source=j['source']) for j in arrivals if j['kind'] == 'corrective'],
                      busy_hours=round(raw['busy_hours'], 3), work_done=round(raw['productive_work'], 3),
                      open_at_end=[dict(id=state['numbers'][j['id']], kind=KIND[j['kind']], remaining=round(j['remaining'], 3))
                                   for j in after['jobs']],
                      cost={k: round(v, 2) for k, v in cost.items()})
        record['cost']['total'] = round(sum(cost.values()), 2)
        if len(after['jobs']) > MAX_OPEN_JOBS:
            raise Overloaded(f"more than {MAX_OPEN_JOBS} open jobs in week {record['week']}")
        return record

    def history(self, seed):
        """Past operation under changing management choices, ending at the takeover."""
        state, records = dict(week=-PAST, native=native.initial_state(), numbers={}, raw=[]), []
        r, action = random.Random(HISTORY_SEEDS + seed), dict(CURRENT_PLAN)
        for week in range(PAST):
            if week % 3 == 0:
                action = dict(hours=r.choice(HOURS), pm_starts=r.choice((2, 4, 4, 0)))
            if sum(j['remaining'] for j in state['native']['jobs']) > 24:
                action = dict(hours=48, pm_starts=4)  # past managers reacted to visible trouble
            records.append(self.step(state, action, native.default_law(), HISTORY_SEEDS + seed))
        return state, records

    def live(self, state, action, condition, future):
        return self.step(state, action, law_at(condition, state['week']), LIVE_SEEDS + future)
