"""Evaluator-only comparison policies, run on the same past and future.

The conventional controllers are the ones confirmed in studies/depot2_confirmatory,
used unchanged: a model-tuned rule and a rollout planner, both refitted every eight
weeks. Here they are fitted to the same 52 past weeks the agent studies. They were
given the depot's structure by their author and receive the pm_exposure statistic.
They assume the original prices, so they are left out at other prices.

The informed planner (informed.py) is told the true law and runs at any price.
"""
from studies.depot2_confirmatory.design import SYNTHETIC_SEEDS
from studies.depot2_confirmatory.policies import make_policy, tune_model
from studies.depot2_rebuild.baselines import fit_law
from studies.depot2_rebuild.world import public_state

from .informed import InformedPlanner
from .native_depot import CURRENT_PLAN, Depot, Overloaded


def fixed(hours, pm_starts):
    return lambda depot, state: dict(hours=hours, pm_starts=pm_starts)


class Conventional:
    def __init__(self, arm):
        self.arm, self.policy, self.seen = arm, None, 0

    def __call__(self, depot, state):
        raw = state['raw']
        if self.policy is None:
            model = fit_law(raw)
            tuning = tune_model(model, seeds=SYNTHETIC_SEEDS, weeks=104)
            self.policy = make_policy(self.arm, dict(initial_model=model, model_tuning=tuning,
                                                     real_rule_params=tuning['params']), raw)
            self.seen = len(raw)
        for record in raw[self.seen:]:
            self.policy.observe(record)
        self.seen = len(raw)
        (hours, starts), _ = self.policy(public_state(state['native']))
        return dict(hours=hours, pm_starts=starts)


def policies(prices, condition):
    found = dict(usual_plan=fixed(**CURRENT_PLAN), fixed_48_4=fixed(48, 4), informed_planner=InformedPlanner(condition))
    if prices == 'original':
        found.update(model_rule=Conventional('rule_model_refit'), planner=Conventional('planner_refit'))
    return found


def operate(policy, *, condition, seed, future=None, prices='original', weeks=104):
    """Weekly costs. Shorter than `weeks` only if the depot was overloaded."""
    depot, future, costs = Depot(prices), seed if future is None else future, []
    state, _ = depot.history(seed)
    for _ in range(weeks):
        try:
            costs.append(depot.live(state, policy(depot, state), condition, future)['cost']['total'])
        except Overloaded:
            break
    return costs


def compare(*, condition, seed, future=None, prices='original', weeks=104):
    found = {}
    for name, policy in policies(prices, condition).items():
        costs = operate(policy, condition=condition, seed=seed, future=future, prices=prices, weeks=weeks)
        found[name] = round(sum(costs)) if len(costs) == weeks else f'overloaded in week {len(costs)}'
    return found
