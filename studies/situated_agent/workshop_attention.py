"""C2-WORKSHOP-1: supplied attention gates over the frozen running workshop.

Report assimilation is unconditional. Gates act only at a fresh decision-start
opportunity, never interrupt computation, and preserve each clock's privileges.
Both timer representations target the same legal-action-set milestone.
"""
from copy import deepcopy
from time import perf_counter

from pypdevs.DEVS import CoupledDEVS
from pypdevs.simulator import Simulator

from studies.experiment_design_ed1.policy import legal_actions, next_event
from studies.workshop_b2.reference import advance
from .scheduler import PhasedAgent
from .workshop_clock import WorkshopDecisions, map_report, project_visible, next_useful_time
from .workshop_world import WorkshopWorld
from .resource_timer import resource_alarm


class AttentionDecisions(WorkshopDecisions):
    """Same supplied action rule; optional proof of forced wait before selection."""
    def __init__(self, *, delay, policy):
        super().__init__(delay=delay, policy=policy, selector='rule')
        self.forecast_metrics = dict(projection_calls=0, projection_host_seconds=0.,
                                     alarm_calls=0, alarm_host_seconds=0.,
                                     resource_alarm_calls=0, model_alarm_calls=0,
                                     simple_alarm_calls=0)
        # Projection metrics cover gate/selection preparation only; inherited
        # revalidation and action application are outside this measured scope.
        # Gate wall time includes any forecast work inside fast_check and must
        # not be added to these overlapping host-time measures.
        self._cached_key, self._cached_projection = None, None

    def projection(self, now, mapped):
        key = (now, now + self.delay, mapped['world_revision'])
        if key != self._cached_key:
            started = perf_counter()
            self._cached_projection = project_visible(mapped, now + self.delay)
            self.forecast_metrics['projection_host_seconds'] += perf_counter() - started
            self.forecast_metrics['projection_calls'] += 1
            self._cached_key = key
        return deepcopy(self._cached_projection)

    def alarm(self, state, observed):
        started = perf_counter()
        if self.policy == 'resource_timer':
            target = resource_alarm(state, observed, self.delay)
            kind = 'resource'
        else:
            target = next_useful_time(state, observed, self.delay,
                                      skip_unchanged=self.policy == 'model_timed')
            kind = 'model' if self.policy == 'model_timed' else 'simple'
        self.forecast_metrics['alarm_calls'] += 1
        self.forecast_metrics[kind + '_alarm_calls'] += 1
        self.forecast_metrics['alarm_host_seconds'] += perf_counter() - started
        return target

    def finish_decision(self, now, mapped, projected, barrier, action, status, *, fast=False):
        available = now + self.delay
        if barrier is not None:
            after = projected
            target = barrier if barrier > now else None
        else:
            after = projected
            if action is not None:
                after = advance(projected, legal_actions(projected)[action], available,
                                mapped.get('observed_first_inspections', {}))
            target = self.alarm(after, mapped.get('observed_first_inspections', {}))
            if target is not None and target <= now:
                event = next_event(after)
                target = event if event is not None and event > now else None
        result = dict(action=action, next_time=target, effective_at=available,
                      status=status, input_revision=mapped['world_revision'],
                      predictions=[{'kind': 'inspection_information_barrier', 'at': barrier}]
                                  if barrier is not None else [],
                      passivate=not legal_actions(after) and barrier is None)
        self.next_rule_wake = target
        self.records.append(dict(time=now, available_at=available, action=action,
                                 status=status, barrier=barrier, next_time=target,
                                 input_revision=mapped['world_revision'], fast=fast))
        return result

    def terminal_decision(self, now):
        self.next_rule_wake = None
        return dict(action=None, next_time=None, passivate=True,
                    effective_at=now + self.delay, predictions=[])

    def decide(self, now, mapped):
        if mapped.get('terminal'):
            return self.terminal_decision(now)
        state, barrier = self.projection(now, mapped)
        action, status = (None, 'await_observed_inspection') if barrier is not None else self._action(state)
        return self.finish_decision(now, mapped, state, barrier, action, status)

    def fast_check(self, now, mapped):
        """Return a no-action proof, never the rule's choice among alternatives."""
        if mapped.get('terminal'):
            return 'terminal', self.terminal_decision(now)
        state, barrier = self.projection(now, mapped)
        if barrier is not None:
            reason = 'inspection_barrier'
        elif not (set(legal_actions(state)) - {'wait'}):
            reason = 'forced_wait'
        else:
            return 'charged', None
        decision = self.finish_decision(now, mapped, state, barrier, None, reason, fast=True)
        return reason, decision


class AttentionAgent(PhasedAgent):
    def __init__(self, *, callbacks, gate_report=False, gate_timer=False, **kwargs):
        if type(gate_report) is not bool or type(gate_timer) is not bool:
            raise ValueError('gate switches must be boolean')
        self.callbacks = callbacks
        self.gate_report, self.gate_timer = gate_report, gate_timer
        super().__init__(**kwargs)
        self.state.update(wake_origins=[], report_count=0, wake_opportunities=0,
                          gate_checks=0, fast_skips=0, gate_host_seconds=0.)

    @staticmethod
    def origins(reason):
        if reason == 'invalidated_result':
            return ['revalidation']
        return sorted([x for x in ('report', 'timer') if x in reason])

    def _wake(self, reason):
        self.state['wake_origins'] = self.origins(reason)
        self._record('wake_requested', reason=reason, origins=self.state['wake_origins'])
        super()._wake(reason)

    def _map(self, inputs):
        report_count = len(inputs.get(self.reports_in, []))
        got_report = super()._map(inputs)
        self.state['report_count'] += report_count
        if got_report and self.state['phase'] == 'waking' and 'report' not in self.state['wake_origins']:
            self.state['wake_origins'] = sorted([*self.state['wake_origins'], 'report'])
            self._record('wake_origin_added', origin='report', origins=self.state['wake_origins'])
        return got_report

    def _start(self, reason):
        s = self.state
        origins = self.origins(reason) if reason == 'invalidated_result' else s['wake_origins']
        if not origins:
            raise RuntimeError('decision opportunity has no declared origin')
        enabled = {'report': self.gate_report, 'timer': self.gate_timer, 'revalidation': False}
        eligible = all(enabled[o] for o in origins)
        s['wake_opportunities'] += 1
        outcome, decision = 'charged', None
        if eligible:
            started = perf_counter()
            outcome, decision = self.callbacks.fast_check(s['now'], deepcopy(s['mapped_state']))
            s['gate_host_seconds'] += perf_counter() - started
            s['gate_checks'] += 1
        self._record('wake_check', origins=origins, gate_eligible=eligible,
                     gate_checked=eligible, outcome=outcome,
                     available_at=s['now'] + self.callbacks.delay,
                     observation_version=s['observation_version'])
        if decision is None:
            super()._start(reason)
        else:
            s['fast_skips'] += 1
            self._record('attention_skip', reason=outcome, origins=origins,
                         next_time=decision.get('next_time'))
            self._schedule_idle(decision)


class AttentionSystem(CoupledDEVS):
    def __init__(self, snapshot, *, outcomes, policy, period=None, delay=0,
                 notify='all', gate_report=False, gate_timer=False,
                 horizon=100, unfinished_penalty=100):
        super().__init__('workshop_attention_system')
        if policy not in ('reactive', 'periodic', 'rule_timer', 'resource_timer', 'model_timed'):
            raise ValueError('unknown attention-study clock')
        self.callbacks = AttentionDecisions(delay=delay, policy=policy)
        self.world = self.addSubModel(WorkshopWorld(snapshot, outcomes=outcomes, notify=notify,
                                                    horizon=horizon, unfinished_penalty=unfinished_penalty))
        scheduler_policy = 'rule_timer' if policy == 'resource_timer' else policy
        self.agent = self.addSubModel(AttentionAgent(
            callbacks=self.callbacks, gate_report=gate_report, gate_timer=gate_timer,
            assimilate=map_report, decide=self.callbacks.decide, wake_policy=scheduler_policy,
            period=period, initial_wake=None, delay=delay, settle_reports=True,
            timer=self.callbacks.rule_timer if scheduler_policy == 'rule_timer' else None,
            revalidate=self.callbacks.revalidate))
        self.connectPorts(self.world.reports_out, self.agent.reports_in)
        self.connectPorts(self.agent.proposals_out, self.world.actions_in)


def run_attention_episode(snapshot, *, outcomes, policy='reactive', period=None, delay=0,
                          notify='all', gate_report=False, gate_timer=False,
                          attention_cost=1, horizon=100, unfinished_penalty=100):
    root = AttentionSystem(snapshot, outcomes=outcomes, policy=policy, period=period, delay=delay,
                           notify=notify, gate_report=gate_report, gate_timer=gate_timer,
                           horizon=horizon, unfinished_penalty=unfinished_penalty)
    sim = Simulator(root)
    sim.setClassicDEVS(False); sim.loglevel = None
    sim.setTerminationCondition(lambda clock, model: model.world.state['finished'])
    started = perf_counter()
    try:
        sim.simulate()
    except Exception as exc:
        exc.partial_record = dict(status='simulation_error', policy=policy,
                                 final_state=deepcopy(root.world.state['plant']),
                                 world_trace=deepcopy(root.world.state['trace']),
                                 agent_trace=deepcopy(root.agent.state['history']),
                                 decision_trace=deepcopy(root.callbacks.records), model_queries=[])
        raise
    outcome, s = root.world.outcome(), root.agent.state
    metrics = {k: s[k] for k in ('report_count', 'wake_opportunities', 'gate_checks', 'fast_skips', 'gate_host_seconds')}
    metrics['charged_decisions'] = s['wake_count']
    return dict(policy=policy, period=period, delay=delay, notify=notify,
                gate_report=gate_report, gate_timer=gate_timer, selector='rule',
                status=root.world.state['status'], final_state=deepcopy(root.world.state['plant']),
                wakeups=s['wake_count'], attention_metrics=metrics,
                forecast_metrics=deepcopy(root.callbacks.forecast_metrics),
                operating_cost=outcome['operating_cost'], outcome=outcome,
                attention_cost=attention_cost * s['wake_count'],
                total_cost=outcome['operating_cost'] + attention_cost * s['wake_count'],
                unfinished_jobs=outcome['unfinished_jobs'], wall_seconds=perf_counter() - started,
                invalidated_decisions=sum(x['event'] == 'decision_invalidated' for x in s['history']),
                llm_calls=0, world_trace=deepcopy(root.world.state['trace']),
                agent_trace=deepcopy(s['history']), decision_trace=deepcopy(root.callbacks.records), model_queries=[])
