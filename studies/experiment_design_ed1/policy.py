"""Public legality and fixed_rule_v1. No optimizer or hidden-world inputs.

Native minutes adapter of the B2 Use rule (0.75, 2, 16). Machine order and
alphabetical job order also fix ties. Phase evolution belongs to PythonPDEVS.
"""
from math import exp


def next_event(state):
    occupied = set(state['done']) | {m['job'] for m in state['machines']}
    times = [m['end'] for m in state['machines'] if m['end'] is not None]
    times += [p['release'] for j, p in state['jobs'].items()
              if j not in occupied and p['release'] > state['now']]
    return min(times) if times else None


def legal_actions(state):
    """Public IDs map to native interventions; identical idle machines collapse."""
    actions = {}
    occupied = set(state['done']) | {m['job'] for m in state['machines']}
    if not any(m['phase'] in ('setup', 'inspect') for m in state['machines']):
        used_idle = False
        for i, m in enumerate(state['machines']):
            if m['phase'] == 'await_inspection':
                actions['inspect:' + m['job']] = ['inspect', i]
            if m['phase'] == 'idle' and not used_idle:
                used_idle = True
                for j in sorted(state['jobs']):
                    if j not in occupied and state['jobs'][j]['release'] <= state['now']:
                        actions['start:' + j] = ['start', i, j]
    if next_event(state) is not None:
        actions['wait'] = None
    return actions


def fixed_rule(state, failure_probability):
    actions = legal_actions(state)
    if not actions:
        raise ValueError('no legal action in nonterminal state')
    if len(actions) == 1:
        return next(iter(actions))
    jobs, t = state['jobs'], state['now']
    k, g, h = 0.75, 2.0, 16.0
    mean_work = sum(p['setup'] + p['process'] + p['inspect'] for p in jobs.values()) / len(jobs)

    def priority(p, work, wait=0):
        return p['weight'] / (work + h * wait) * exp(
            -max(0.0, p['due'] - work - t - wait) / (k * mean_work))

    def start_work(p):
        return p['setup'] + p['process'] + p['inspect'] + failure_probability * (p['rework'] + p['inspect'])

    best, score, can_start = 'wait', -1.0, False
    for name, action in actions.items():
        value = -1.0
        if name.startswith('inspect:'):
            m = state['machines'][action[1]]
            p = jobs[m['job']]
            work = p['inspect'] + (0 if m['inspections'] else failure_probability * (p['rework'] + p['inspect']))
            value = priority(p, work)
        elif name.startswith('start:'):
            can_start = True
            p = jobs[action[2]]
            value = g * priority(p, start_work(p))
        if value > score:
            best, score = name, value
    if can_start:
        occupied = set(state['done']) | {m['job'] for m in state['machines']}
        for j in sorted(jobs):
            p = jobs[j]
            if j not in occupied and p['release'] > t:
                value = g * priority(p, start_work(p), p['release'] - t)
                if value > score:
                    best, score = 'wait', value
    return best
