"""Evaluator-only synthetic Depot-0 worlds. Never agent input.

Queue outcomes are a finite stochastic mixture, not supplied future arrivals.
Maintenance is an aggregate monthly stock-flow world. References enumerate the
entire two-action set. No effect-size threshold decides whether to proceed.
"""
from copy import deepcopy
from functools import lru_cache
from random import Random

from studies.depot_entry_d1.worlds import (
    queue_native, queue_calendar, backlog_trajectory, backlog_independent,
)

PACKET_IDS = ('P104', 'P217', 'P308', 'P429')
PRIVATE_MAPPING = {
    'P104': ('queue', 'dispersed'),
    'P217': ('backlog', 'additional_work'),
    'P308': ('queue', 'clustered'),
    'P429': ('backlog', 'waiting_only'),
}
QUEUE_ACTIONS = ('keep_one', 'add_second')
BACKLOG_ACTIONS = ('retain_plan', 'defer_quarter')


def family(packet_id):
    return PRIVATE_MAPPING[packet_id][0]


def actions(packet_id):
    return QUEUE_ACTIONS if family(packet_id) == 'queue' else BACKLOG_ACTIONS


def queue_scenarios(packet_id):
    """Four equiprobable complete arrival schedules, private to the evaluator.

    Both worlds have eight one-hour jobs and twelve technician-hours. Only the
    distribution of arrivals differs. No target schedule enters public evidence.
    """
    kind, variant = PRIVATE_MAPPING[packet_id]
    if kind != 'queue':
        raise ValueError('not a queue case')
    if variant == 'dispersed':
        arrivals = [[k*1.25+offset for k in range(8)] for offset in (0., .125, .25, .375)]
    else:
        arrivals = [
            [0., 0., 0., 0., 1., 1., 1., 1.],
            [0., 0., 0., .25, .25, .25, .5, .5],
            [1., 1., 1., 1., 1., 1., 1., 1.],
            [0., 0., 0., 0., 3., 3., 3., 3.],
        ]
    return [{'probability': .25, 'jobs': [
        {'job': f'J{k+1:02d}', 'arrival': t, 'duration': 1., 'due': t+3.25, 'weight': 10.}
        for k, t in enumerate(times)]} for times in arrivals]


def queue_calendars(action, opening=0.):
    if action not in QUEUE_ACTIONS:
        raise ValueError('unknown staffing decision')
    calendars = {'T1': [[opening, 12.]]}
    if action == 'add_second':
        calendars['T2'] = [[opening, 12.]]
    return calendars


def queue_cost(jobs, completions, action):
    """One representative shift, synthetic business-cost units."""
    return (24. if action == 'add_second' else 0.) + sum(
        j['weight']*max(0., completions.get(j['job'], 12.)-j['due']) +
        (1000. if j['job'] not in completions else 0.) for j in jobs)


def maintenance_case(packet_id):
    kind, variant = PRIVATE_MAPPING[packet_id]
    if kind != 'backlog':
        raise ValueError('not a maintenance case')
    return {'private': {
        'initial_backlog': 1., 'monthly_due_work': [10.]*12,
        'monthly_capacity': 12.,
        'revisit_rate': .15 if variant == 'additional_work' else 0.,
        'staff_cost': 2., 'holding_cost': .05,
        'revisit_cost': 1., 'terminal_cost': .5,
    }}


@lru_cache(maxsize=4)
def _reference(packet_id):
    """Native/stock-flow predictions checked against an independent reference."""
    result = {'packet_id': packet_id, 'family_PRIVATE': family(packet_id),
              'action_costs': {}, 'independent_error': 0., 'all_actions_checked': True,
              'scope': 'Exact optimum over the two authorized staffing or maintenance decisions, not over every possible operating policy'}
    if family(packet_id) == 'queue':
        scenarios = queue_scenarios(packet_id)
        records = []
        for action in QUEUE_ACTIONS:
            total = 0.
            for i, scenario in enumerate(scenarios):
                calendars = queue_calendars(action)
                native = queue_native(scenario['jobs'], calendars)
                independent = queue_calendar(scenario['jobs'], calendars)
                if set(native['done']) != set(independent['done']):
                    raise AssertionError('independent completion set mismatch')
                error = max(abs(native['done'][j]-independent['done'][j]) for j in native['done'])
                cost = queue_cost(scenario['jobs'], native['done'], action)
                other = queue_cost(scenario['jobs'], independent['done'], action)
                result['independent_error'] = max(result['independent_error'], error, abs(cost-other))
                total += scenario['probability']*cost
                records.append({'action': action, 'scenario': i, 'probability': scenario['probability'],
                                'cost': cost, 'completions': native['done'], 'events': native['events']})
            result['action_costs'][action] = total
        result['scenario_results_PRIVATE'] = records
        result['decision_horizon'] = 'One next representative twelve-hour shift before its arrivals are known'
    else:
        case = maintenance_case(packet_id)
        result['trajectories_PRIVATE'] = {}
        for action in BACKLOG_ACTIONS:
            model = backlog_trajectory(case, action)
            check = backlog_independent(case, action)
            result['action_costs'][action] = check['cost']
            result['independent_error'] = max(result['independent_error'],
                abs(model['cost']-check['cost']), abs(model['final_backlog']-check['final_backlog']))
            result['trajectories_PRIVATE'][action] = model
        result['decision_horizon'] = 'Twelve months, with first-quarter capacity removed by the deferral choice'
    result['best_cost'] = min(result['action_costs'].values())
    result['best_actions'] = [a for a, c in result['action_costs'].items() if abs(c-result['best_cost']) < 1e-8]
    return result


def reference(packet_id):
    return deepcopy(_reference(packet_id))


def historical_records(packet_id, *, seed=8100, count=None):
    """Run fixed, imperfect historical operations. Return ordinary records only.

    Queue policies vary opening delay, never optimize from outcomes. Historical
    and target scenario draws are distinct; a finite historical sample does not
    reveal exact future probabilities. Maintenance capacity follows a fixed
    alternating programme rather than an optimal schedule.
    """
    if family(packet_id) == 'queue':
        rng = Random(seed)
        scenarios = queue_scenarios(packet_id)
        operations = []
        for day in range(count or 18):
            scenario = scenarios[rng.randrange(len(scenarios))]
            jobs = deepcopy(scenario['jobs'])
            opening = (0., .25, .5)[day % 3]
            got = queue_native(jobs, queue_calendars('keep_one', opening))
            starts = {e['job']: e['at'] for e in got['events'] if e['event'] == 'started'}
            operations.append({'period': day+1, 'technicians_on_duty': 1,
                'desk_opened_at': opening, 'desk_closed_at': 12.,
                'work_orders': [{'job': j['job'], 'received_at': j['arrival'],
                                'started_at': starts[j['job']], 'finished_at': got['done'][j['job']],
                                'promised_by': j['due']} for j in jobs]})
        return operations
    p = maintenance_case(packet_id)['private']
    records = []
    capacity_cycle = [10., 6., 8., 14., 16., 12.]
    # Separate work programmes give observed exposure at several initial levels.
    # Their opening registers are recorded; no undocumented reconciliation is used.
    for campaign in range((count or 24)//6):
        opening = (8., 12., 4., 10.)[campaign % 4]
        for month in range(6):
            capacity = capacity_cycle[month]
            new = 10.
            corrective = p['revisit_rate']*opening
            completed = min(opening+new+corrective, capacity)
            closing = opening+new+corrective-completed
            records.append({'period': campaign*6+month+1, 'programme': f'W{campaign+1:02d}',
                            'opening_work': opening, 'scheduled_work_added': new,
                            'corrective_work_added': corrective, 'capacity_purchased': capacity,
                            'work_finished': completed, 'closing_work': closing})
            opening = closing
    return records
