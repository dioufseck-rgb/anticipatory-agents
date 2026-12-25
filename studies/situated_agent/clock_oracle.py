"""Independent algebraic check for C2-CLOCK-0; never imported by an agent.

No native-DEVS code, policy callbacks, or simulation outputs are used here.
This is exact for the protocol's parameter range and common decision skeleton,
not an unrestricted-policy optimizer or a reference for the coupled workshop.
"""
from math import ceil, floor


def reference(case, policy, period=None):
    r, delay = case['ready_at'], case['decision_delay']
    if r <= 2 * delay:
        raise ValueError('reference is restricted to readiness > 2 * decision delay')
    if policy == 'reactive':
        start = r + delay if case['announced'] else None
        wakes = 2 if case['announced'] else 1
    elif policy in ('model_timed', 'rule_timer'):
        start, wakes = r, 2
    elif policy == 'periodic':
        if period is None or period <= 0:
            raise ValueError('positive period required')
        # A decision started on a grid point finishes after delay. The next
        # decision uses the first strictly later grid point; busy ticks vanish.
        spacing = (floor(delay / period) + 1) * period
        index = ceil((r - delay) / spacing)
        start, wakes = index * spacing + delay, index + 1
        if case['announced']:
            start = min(start, r + delay)
    else:
        raise ValueError('unknown policy')
    completion = None if start is None else start + case['duration']
    if completion is not None and completion > case['horizon']:
        raise ValueError('case outside the reference completion horizon')
    due = r + case['duration'] + case['slack']
    loss = (case['weight'] * max(0, case['horizon'] - due) + case['failure_penalty']
            if completion is None else case['weight'] * max(0, completion - due))
    return {'status': 'unfinished' if completion is None else 'completed',
            'started_at': start, 'completion': completion, 'wakeups': wakes,
            'operating_cost': loss, 'attention_cost': wakes * case['attention_cost'],
            'total_cost': loss + wakes * case['attention_cost'], 'rejected_actions': 0}


def assert_matches(actual, expected, tolerance=1e-9):
    for key, value in expected.items():
        observed = actual[key]
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if observed is None or abs(observed - value) > tolerance:
                raise AssertionError(f'{key}: native={observed!r}, reference={value!r}')
        elif observed != value:
            raise AssertionError(f'{key}: native={observed!r}, reference={value!r}')
