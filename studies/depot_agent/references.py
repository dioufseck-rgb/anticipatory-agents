"""Evaluator-only references: usual plan, best fixed plan and tuned backlog rule."""
from itertools import product

from . import standin_depot as world

GRID = [(a, b) for a, b in product((-1, 0, 4, 8, 12, 16, 20), (-1, 4, 8, 12, 16, 20, 26, 1e9)) if b >= a]


def backlog_rule(a, b):
    def decide(state, records):
        load = sum(j['remaining'] for j in state['jobs'])
        return dict(hours=48 if load > b else 40 if load > a else 32, pm_starts=4)
    return decide


def fixed(hours, pm_starts):
    return lambda state, records: dict(hours=hours, pm_starts=pm_starts)


def operate(decide, *, condition, seed, weeks=104):
    state, records = world.history(seed)
    return sum(world.step(state, decide(world.public_state(state), records), world.law_at(condition, w),
                          (seed, 'live'))['cost']['total'] for w in range(weeks))


def tune_on_real_trials(seeds, *, condition='none', weeks=104):
    """Privileged: spends len(GRID) x len(seeds) x weeks of real operation."""
    score = {g: sum(operate(backlog_rule(*g), condition=condition, seed=s, weeks=weeks) for s in seeds) for g in GRID}
    return min(score, key=score.get)
