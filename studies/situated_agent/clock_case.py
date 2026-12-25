"""A small native-DEVS clock qualification, not the workshop E3 experiment.

One preparatory commitment ends at a known time. Its completion can be silent.
A second, non-preemptive operation must then be started by the agent. All four
controllers know the same mechanism and receive the same report stream. A
simple deadline alarm is intentionally sufficient to match a model timer.
"""
from copy import deepcopy
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from math import inf, isfinite
import random
from time import perf_counter

from pypdevs.DEVS import AtomicDEVS, CoupledDEVS
from pypdevs.simulator import Simulator
from .contracts import TraceRow


@dataclass(frozen=True)
class ClockCase:
    case_id: str
    ready_at: float
    duration: float
    slack: float
    weight: float
    announced: bool = False
    attention_cost: float = 0.0
    decision_delay: float = 0.0
    horizon: float = 32.0
    failure_penalty: float = 20.0

    def __post_init__(self):
        values = (self.ready_at, self.duration, self.slack, self.weight,
                  self.attention_cost, self.decision_delay, self.horizon,
                  self.failure_penalty)
        if any(isinstance(v, bool) or not isfinite(v) or v < 0 for v in values):
            raise ValueError('clock parameters must be finite and nonnegative')
        if self.duration == 0 or self.weight == 0 or self.horizon <= self.ready_at + self.duration:
            raise ValueError('positive duration/weight and sufficient horizon required')
        if type(self.announced) is not bool:
            raise ValueError('announced must be boolean')

    @property
    def due(self):
        return self.ready_at + self.duration + self.slack


def generated_cases(seed, count):
    """Independent seed per case; no result-dependent case selection."""
    result = []
    for index in range(count):
        rng = random.Random(seed + index)
        result.append(ClockCase(
            case_id=f'clock-{seed + index}', ready_at=rng.randrange(12, 29) / 2,
            duration=float(rng.randrange(1, 5)),
            slack=rng.choice((0.0, 1.0, 3.0)), weight=rng.choice((1.0, 4.0, 10.0))))
    return result


class PreparationForecast(AtomicDEVS):
    """Supplied one-transition mechanism, initialized from public information.

    The constructor copies state only. Readiness is derived when the simulator
    executes intTransition. There is no stored future schedule to replay.
    """
    def __init__(self, now, ready_at):
        super().__init__('preparation_forecast')
        self.state = {'now': now, 'remaining': max(0.0, ready_at - now),
                      'phase': 'preparing', 'ready_time': None}

    def timeAdvance(self):
        return self.state['remaining'] if self.state['phase'] == 'preparing' else inf

    def outputFnc(self):
        return {}

    def intTransition(self):
        self.state = {**self.state, 'now': self.state['now'] + self.state['remaining'],
                      'remaining': 0.0, 'phase': 'ready',
                      'ready_time': self.state['now'] + self.state['remaining']}
        return self.state


def forecast_ready(now, public_state):
    model = PreparationForecast(now, public_state['ready_at'])
    sim = Simulator(model)
    sim.setClassicDEVS(False)
    sim.loglevel = None
    sim.setTerminationCondition(lambda clock, root: root.state['phase'] == 'ready')
    sim.simulate()
    return model.state['ready_time']


class ClockWorld(AtomicDEVS):
    """Physical state, incoming action admission and the common report channel."""
    def __init__(self, case):
        super().__init__('clock_world')
        self.case = case
        self.actions_in = self.addInPort('actions')
        self.reports_out = self.addOutPort('reports')
        self.state = {'now': 0.0, 'phase': 'initial', 'report_version': 0,
                      'started_at': None, 'completion': None, 'events': [], 'rejections': []}

    def timeAdvance(self):
        state = self.state
        if state['phase'] == 'initial':
            return 0.0
        if state['phase'] == 'preparing':
            return self.case.ready_at - state['now']
        if state['phase'] == 'working':
            return state['started_at'] + self.case.duration - state['now']
        if state['phase'] == 'ready':
            return self.case.horizon - state['now']
        return inf

    def outputFnc(self):
        state = self.state
        if state['phase'] == 'initial':
            report = {'kind': 'initial', 'event_time': 0.0, 'received_time': 0.0,
                      'source': 'world', 'values': {
                          'ready_at': self.case.ready_at, 'duration': self.case.duration,
                          'due': self.case.due, 'weight': self.case.weight,
                          'horizon': self.case.horizon, 'announced': self.case.announced,
                          'decision_delay': self.case.decision_delay,
                          'phase': 'preparing'}}
            return {self.reports_out: [report]}
        if state['phase'] == 'preparing' and self.case.announced:
            report = {'kind': 'readiness', 'event_time': self.case.ready_at,
                      'received_time': self.case.ready_at, 'source': 'world',
                      'values': {'phase': 'ready'}}
            return {self.reports_out: [report]}
        return {}

    def intTransition(self):
        state = self.state
        state['now'] += self.timeAdvance()
        phase = state['phase']
        if phase == 'initial':
            state.update(phase='preparing', report_version=1)
        elif phase == 'preparing':
            state['phase'] = 'ready'
            if self.case.announced:
                state['report_version'] += 1
        elif phase == 'working':
            state.update(phase='done', completion=state['now'])
        elif phase == 'ready':
            state['phase'] = 'unfinished'
        state['events'].append({'time': state['now'], 'kind': phase + '_ended',
                                'phase': state['phase']})
        return state

    def _admit(self, inputs):
        state = self.state
        for proposal in inputs.get(self.actions_in, []):
            reason = None
            if proposal.get('observation_version') != state['report_version']:
                reason = 'stale_observation_version'
            elif proposal.get('action') != 'start':
                reason = 'unknown_action'
            elif state['phase'] != 'ready':
                reason = 'not_ready_or_already_committed'
            if reason:
                state['rejections'].append({'time': state['now'], 'reason': reason,
                                            'proposal': deepcopy(proposal)})
            else:
                state.update(phase='working', started_at=state['now'])
                state['events'].append({'time': state['now'], 'kind': 'action_committed',
                                        'action': 'start', 'proposal': deepcopy(proposal)})
        return state

    def extTransition(self, inputs):
        self.state['now'] += self.elapsed
        return self._admit(inputs)

    def confTransition(self, inputs):
        # Physical completion/readiness at this time precedes action admission.
        self.intTransition()
        return self._admit(inputs)


def assimilate(report, state):
    return {**state, **deepcopy(report['values'])}


def clock_decide(now, state):
    """The identical supplied action selector for every wake-up policy."""
    ready = forecast_ready(now, state)
    available = now + state['decision_delay']
    start = available >= ready
    return {'action': 'start' if start else None,
            'next_time': None if start else ready - state['decision_delay'],
            'predictions': [{'kind': 'readiness', 'at': ready},
                            {'kind': 'completion', 'at': available + state['duration']}]
                           if start else [{'kind': 'readiness', 'at': ready}],
            'passivate': start}


def deadline_timer(now, state):
    """Simple non-simulating comparator using the same public mechanism facts."""
    at = state['ready_at'] - state['decision_delay']
    return at if at > now else None


class ClockSystem(CoupledDEVS):
    def __init__(self, case, policy, period=None):
        from .scheduler import PhasedAgent
        super().__init__('clock_system')
        self.world = self.addSubModel(ClockWorld(case))
        self.agent = self.addSubModel(PhasedAgent(
            assimilate=assimilate, decide=clock_decide, wake_policy=policy,
            period=period, initial_wake=0.0, delay=case.decision_delay,
            timer=deadline_timer if policy == 'rule_timer' else None,
            # Only initial facts and confirming readiness reports exist here.
            # This permissive supplied check is NOT a general model evaluator.
            revalidate=lambda result, state: True))
        self.connectPorts(self.world.reports_out, self.agent.reports_in)
        self.connectPorts(self.agent.proposals_out, self.world.actions_in)


def operating_cost(case, completion):
    if completion is None:
        return case.weight * max(0.0, case.horizon - case.due) + case.failure_penalty
    return case.weight * max(0.0, completion - case.due)


def run_case(case, policy, *, period=None, retain_trace=False):
    root = ClockSystem(case, policy, period)
    simulator = Simulator(root)
    simulator.setClassicDEVS(False)
    simulator.loglevel = None
    simulator.setTerminationCondition(lambda clock, model:
                                     model.world.state['phase'] in ('done', 'unfinished'))
    started = perf_counter()
    simulator.simulate()
    wall = perf_counter() - started
    state = root.world.state
    history = root.agent.state['history']
    wakes = root.agent.state['wake_count']
    loss = operating_cost(case, state['completion'])
    result = {'case': asdict(case), 'policy': policy, 'period': period,
              'status': 'completed' if state['phase'] == 'done' else 'unfinished',
              'started_at': state['started_at'], 'completion': state['completion'],
              'wakeups': wakes, 'operating_cost': loss,
              'attention_cost': case.attention_cost * wakes,
              'total_cost': loss + case.attention_cost * wakes,
              'rejected_actions': len(state['rejections']), 'wall_seconds': wall,
              'llm_calls': 0}
    if retain_trace:
        result['agent_trace'] = deepcopy(history)
        result['world_trace'] = deepcopy(state['events'])
        result['rejections'] = deepcopy(state['rejections'])
        case_hash = sha256(json.dumps(asdict(case), sort_keys=True).encode()).hexdigest()
        result['trace_rows'] = []
        for source, events in (('agent', history), ('world', state['events'])):
            for index, event in enumerate(events):
                result['trace_rows'].append(asdict(TraceRow(
                    time=event['time'], kind=event.get('event', event.get('kind')),
                    source=source, model_version='clock-preparation-v1', snapshot_id=case_hash,
                    payload={'source_sequence': index, 'record': deepcopy(event),
                             'ordering_scope': 'within_source; do not infer cross-source microstep order'})))
    return result
