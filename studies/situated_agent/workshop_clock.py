"""Couple a running native workshop to the phased situated-agent scheduler.

All controllers share one supplied action selector and visible report channel.
Forecasts stop before an unobserved first-inspection result; no world outcome
stream or exact action value enters the controller. This is an offline bridge.
"""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
from math import nextafter, inf
from time import perf_counter

from pypdevs.DEVS import CoupledDEVS
from pypdevs.simulator import Simulator

from studies.experiment_design_ed1.policy import fixed_rule, legal_actions, next_event
from studies.workshop_b2.reference import advance
from .adapters import ED1KernelAdapter
from .decision import ComputedDecider, FixedExperimentDesigner
from .scheduler import PhasedAgent


def outcomes_for(snapshot, seed, failure_probability=.3):
    """Host-only world stream; compatible with the historical ED1 world law."""
    result = {}
    for job in sorted(snapshot['jobs']):
        raw = sha256(f'ED1-world-v1:{seed}:{job}'.encode()).digest()
        result[job] = 'fail' if int.from_bytes(raw[:8], 'big') / 2**64 < failure_probability else 'pass'
    return result


def map_report(report, mapped):
    values = report['values']
    return {'snapshot': deepcopy(values['snapshot']),
            'observed_first_inspections': {**mapped.get('observed_first_inspections', {}),
                                           **values.get('observed_first_inspections', {})},
            'terminal': values.get('terminal', False),
            'status': values.get('status'), 'world_revision': report['world_revision']}


def unknown_inspection_time(state, observed):
    times = [m['end'] for m in state['machines']
             if m['phase'] == 'inspect' and m['inspections'] == 0 and m['job'] not in observed]
    return min(times) if times else None


def project_visible(mapped, until):
    """Advance known dynamics only; report an uncertainty barrier explicitly."""
    state = deepcopy(mapped['snapshot'])
    observed = deepcopy(mapped.get('observed_first_inspections', {}))
    if until < state['now']:
        raise ValueError('cannot project before last observation')
    for machine in state['machines']:
        if machine['job'] is not None and machine['inspections']:
            observed[machine['job']] = 'fail'
    barrier = unknown_inspection_time(state, observed)
    target = until
    if barrier is not None and barrier <= until:
        target = max(state['now'], nextafter(barrier, -inf))
    if target > state['now']:
        state = advance(state, None, target, observed)
    return state, barrier if barrier is not None and barrier <= until else None


def next_useful_time(state, observed, delay, *, skip_unchanged):
    """Two supplied timing heuristics; neither optimizes timing over a horizon."""
    state = deepcopy(state)
    current = state['now']
    actions = set(legal_actions(state))
    for _ in range(64):
        event = next_event(state)
        if event is None:
            return None
        unknown = unknown_inspection_time(state, observed)
        if unknown is not None and unknown == event:
            return event  # Do not deliberate on an outcome before it is reported.
        if not skip_unchanged:
            return event - delay
        following = advance(state, None, event, observed)
        if set(legal_actions(following)) != actions:
            return event - delay
        state = following
    raise RuntimeError('timer forecast exceeded event bound')


class WorkshopDecisions:
    """Public-state callbacks; the instance never receives the actual outcomes."""
    def __init__(self, *, delay=0, policy='reactive', failure_probability=.3,
                 selector='rule', planning_seed=0):
        if selector not in ('rule', 'computed'):
            raise ValueError('unknown supplied selector')
        self.delay, self.policy = delay, policy
        self.failure_probability, self.selector = failure_probability, selector
        self.planning_seed = planning_seed
        self.records = []
        self.queries = []
        self.next_rule_wake = None

    def _action(self, state):
        actions = legal_actions(state)
        if not actions:
            return None, 'terminal'
        if self.selector == 'rule':
            chosen = fixed_rule(state, self.failure_probability)
            return None if chosen == 'wait' else chosen, 'supplied_rule'
        kernel = ED1KernelAdapter(state, planning_seed=self.planning_seed,
                                  failure_probability=self.failure_probability, work_limit=100000)
        try:
            decision = ComputedDecider(FixedExperimentDesigner(8), strict=True).decide(state, kernel)
            self.queries.append({'decision': asdict(decision), 'experiments': deepcopy(kernel.ledger)})
            return None if decision.action == 'wait' else decision.action, decision.status
        finally:
            kernel.invalidate()

    def decide(self, now, mapped):
        available = now + self.delay
        if mapped.get('terminal'):
            self.next_rule_wake = None
            return {'action': None, 'next_time': None, 'passivate': True,
                    'effective_at': available, 'predictions': []}
        projected, barrier = project_visible(mapped, available)
        if barrier is not None:
            action, status = None, 'await_observed_inspection'
            timer = barrier if barrier > now else None
            after = projected
        else:
            action, status = self._action(projected)
            after = projected
            if action is not None:
                native = legal_actions(projected)[action]
                after = advance(projected, native, available,
                                mapped.get('observed_first_inspections', {}))
            timer = next_useful_time(after, mapped.get('observed_first_inspections', {}),
                                     self.delay, skip_unchanged=self.policy == 'model_timed')
            if timer is not None and timer <= now:
                # No negative/zero-time idle wake is manufactured. A future
                # physical event or the queued action receipt can supply state.
                event = next_event(after)
                timer = event if event is not None and event > now else None
        result = {'action': action, 'next_time': timer, 'effective_at': available,
                  'status': status, 'input_revision': mapped['world_revision'],
                  'predictions': [{'kind': 'inspection_information_barrier', 'at': barrier}]
                                 if barrier is not None else [],
                  'passivate': not legal_actions(after) and barrier is None}
        self.next_rule_wake = timer
        self.records.append({'time': now, 'available_at': available, 'action': action,
                             'status': status, 'barrier': barrier, 'next_time': timer,
                             'input_revision': mapped['world_revision']})
        return result

    def revalidate(self, decision, mapped):
        if mapped.get('terminal'):
            return decision['action'] is None
        state, barrier = project_visible(mapped, decision['effective_at'])
        if barrier is not None:
            return decision['action'] is None
        action = decision['action']
        if action is not None and action not in legal_actions(state):
            return False
        if self.selector == 'rule':
            current, _ = self._action(state)
            return current == action
        # A computed decision remains admissible when intervening deterministic
        # reports confirm legality. New unresolved outcomes blocked its issue.
        if mapped['world_revision'] == decision['input_revision']:
            return True
        # New evidence can change a numerical ranking even if legality holds.
        # Replan explicitly rather than silently replacing the computed choice.
        return False

    def rule_timer(self, now, mapped):
        # Same projected post-action state as the model timer; only the event
        # filtering rule differs. Do not discard the agent's proposed commitment
        # by recomputing from the pre-action observation before its receipt.
        return None if mapped.get('terminal') else self.next_rule_wake


class WorkshopClockSystem(CoupledDEVS):
    def __init__(self, snapshot, *, outcomes, policy, period=None, delay=0,
                 notify='all', horizon=100, unfinished_penalty=100,
                 selector='rule', planning_seed=0):
        from .workshop_world import WorkshopWorld
        super().__init__('workshop_clock_system')
        self.callbacks = WorkshopDecisions(delay=delay, policy=policy, selector=selector,
                                           planning_seed=planning_seed)
        self.world = self.addSubModel(WorkshopWorld(snapshot, outcomes=outcomes, notify=notify,
                                                    horizon=horizon, unfinished_penalty=unfinished_penalty))
        self.agent = self.addSubModel(PhasedAgent(
            assimilate=map_report, decide=self.callbacks.decide,
            wake_policy=policy, period=period, initial_wake=None, delay=delay,
            timer=self.callbacks.rule_timer if policy == 'rule_timer' else None,
            revalidate=self.callbacks.revalidate, settle_reports=True))
        self.connectPorts(self.world.reports_out, self.agent.reports_in)
        self.connectPorts(self.agent.proposals_out, self.world.actions_in)


def run_episode(snapshot, *, outcomes, policy='reactive', period=None, delay=0,
                notify='all', attention_cost=0, horizon=100, unfinished_penalty=100,
                selector='rule', planning_seed=0, retain_trace=True):
    root = WorkshopClockSystem(snapshot, outcomes=outcomes, policy=policy, period=period,
                               delay=delay, notify=notify, horizon=horizon,
                               unfinished_penalty=unfinished_penalty, selector=selector,
                               planning_seed=planning_seed)
    sim = Simulator(root)
    sim.setClassicDEVS(False)
    sim.loglevel = None
    sim.setTerminationCondition(lambda clock, model: model.world.state['finished'])
    started = perf_counter()
    try:
        sim.simulate()
    except Exception as exc:
        exc.partial_record = {'status': 'simulation_error', 'policy': policy,
                              'final_state': deepcopy(root.world.state['plant']),
                              'world_trace': deepcopy(root.world.state['trace']),
                              'agent_trace': deepcopy(root.agent.state['history']),
                              'decision_trace': deepcopy(root.callbacks.records),
                              'model_queries': deepcopy(root.callbacks.queries)}
        raise
    elapsed = perf_counter() - started
    state = root.world.state
    outcome = root.world.outcome()
    result = {'policy': policy, 'period': period, 'delay': delay, 'notify': notify,
              'selector': selector, 'status': state['status'],
              'final_state': deepcopy(state['plant']),
              'wakeups': root.agent.state['wake_count'],
              'operating_cost': outcome['operating_cost'],
              'outcome': deepcopy(outcome),
              'attention_cost': attention_cost * root.agent.state['wake_count'],
              'total_cost': outcome['operating_cost'] + attention_cost * root.agent.state['wake_count'],
              'unfinished_jobs': outcome['unfinished_jobs'], 'wall_seconds': elapsed,
              'invalidated_decisions': sum(x['event'] == 'decision_invalidated' for x in root.agent.state['history']),
              'llm_calls': 0}
    if retain_trace:
        result.update(world_trace=deepcopy(state['trace']), agent_trace=deepcopy(root.agent.state['history']),
                      decision_trace=deepcopy(root.callbacks.records),
                      model_queries=deepcopy(root.callbacks.queries))
    return result
