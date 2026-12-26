"""Private scorer: final decision only. No rationale or method receives credit."""
from .worlds import actions, family, reference

FALLBACK = {'queue': 'keep_one', 'backlog': 'retain_plan'}


def score_final(packet_id, final, *, failure=None):
    """An invalid/no final is retained, with a declared operational fallback.

    Best action means best of the two authorized choices in the supplied hidden
    world. An optimal fallback never turns an invalid run into a valid success.
    Extra narrative fields, code artifacts and method labels cannot change score.
    """
    choice = final.get('decision') if isinstance(final,dict) else None
    valid = failure is None and type(choice) is str and choice in actions(packet_id)
    executed = choice if valid else FALLBACK[family(packet_id)]
    truth=reference(packet_id)
    value=truth['action_costs'][executed]
    best=truth['best_cost']
    return {'packet_id':packet_id,'status':'valid' if valid else 'failed' if failure else 'invalid_final',
            'valid_decision':valid,'requested_decision':choice if type(choice) is str else None,
            'executed_decision':executed,'fallback_used':not valid,
            'business_cost':value,'best_available_cost':best,'regret':value-best,
            'optimal_valid_decision':valid and abs(value-best)<=1e-8,
            'failure':failure,'scope':truth['scope']}
