"""Informed planner: an evaluator-only reference at any labor price.

It is told the true law every week, including a hidden change from the week it
starts. It does not see the real future: its forecasts use their own seed pool.
Each Monday it scores all nine actions over 64 futures and 6 weeks, continuing
with a simple load rule, and takes the cheapest. It is a strong reference, not
the best possible plan, and an agent can beat it.
"""
import numpy as np
from numba import njit

from studies.depot2_rebuild import independent as engine

from .native_depot import law_at

ACTIONS = np.array(engine.ACTIONS)
FUTURES, HORIZON, MARGIN, FORECAST_SEEDS = 64, 6, 1.2, 2_300_000


@njit(cache=True)
def _continue(jobs, law, week):
    load = 0.
    for i in range(len(jobs)):
        load += jobs[i, 6]
    expected = 12. + law[0] * law[6 + week % 4] * (law[10] * (1 - law[5]) + law[11] * law[5])
    need = MARGIN * (load + expected) / law[1]
    return (32 if need <= 32 else 40 if need <= 40 else 48), 4


@njit(cache=True)
def _choose(jobs, active, law, week, labor_price):
    best, chosen = 1e300, 0
    for a in range(len(ACTIONS)):
        total = 0.
        for f in range(FUTURES):
            now, owner = jobs.copy(), active
            for h in range(HORIZON):
                hours, starts = (ACTIONS[a, 0], ACTIONS[a, 1]) if h == 0 else _continue(now, law, week + h)
                now, owner, m, _, _ = engine._week(now, owner, law, FORECAST_SEEDS + f, week + h, hours, starts)
                total += m[0] * labor_price + m[1] + m[2]
            left = 0.
            for i in range(len(now)):
                left += now[i, 6]
            total += 60. * labor_price * left / law[1]
        if total < best:
            best, chosen = total, a
    return chosen


class InformedPlanner:
    def __init__(self, condition):
        self.condition = condition

    def __call__(self, depot, state):
        native = state['native']
        law = engine.law_array(law_at(self.condition, state['week']))
        a = _choose(engine.pack(native), -1 if native['active'] is None else native['active'], law, native['week'],
                    float(depot.multiplier))
        return dict(hours=int(ACTIONS[a, 0]), pm_starts=int(ACTIONS[a, 1]))
