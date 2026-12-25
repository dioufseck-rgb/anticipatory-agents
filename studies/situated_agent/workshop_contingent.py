"""C2-WORKSHOP-2: plans prepared for an inspection result before it is known.

A first inspection occupies the technician, so no operational action is legal
until it ends. The earlier agents wait for the result and only then deliberate.
Here an agent may spend that interval preparing one action per possible result.
The prepared branch is chosen only after the result has been reported.

Branches are hypothetical inputs to the public planning model. The actual
outcome stream stays in WorkshopWorld and never reaches this module.
"""
from copy import deepcopy
from math import isfinite
from time import perf_counter

from pypdevs.DEVS import CoupledDEVS
from pypdevs.simulator import Simulator

from studies.experiment_design_ed1.policy import legal_actions, next_event
from studies.workshop_b2.reference import advance
from .scheduler import PhasedAgent
from .workshop_attention import AttentionAgent, AttentionDecisions
from .workshop_clock import map_report, project_visible, unknown_inspection_time
from .workshop_world import WorkshopWorld

POLICIES = ('reactive', 'periodic', 'rule_timer', 'resource_timer', 'model_timed')
TIMERS = ('rule_timer', 'resource_timer', 'model_timed')
# none: wait for the result. likely: prepare the more probable result only.
# conditional: prepare both results.
PREPARE = ('none', 'likely', 'conditional')


class ContingentDecisions(AttentionDecisions):
    """Same supplied rule, applied once per prepared result.

    lead=False: prepare only if some other wake falls inside the window.
    lead=True: a timer policy also schedules the preparation itself.
    branch_time: extra computing time per extra branch, as a fraction of delay.
    """
    def __init__(self, *, delay, policy, prepare='none', lead=False, branch_time=0.):
        if prepare not in PREPARE:
            raise ValueError('unknown preparation mode')
        if type(lead) is not bool or (lead and (prepare == 'none' or policy not in TIMERS)):
            raise ValueError('lead alarms need a preparation mode and a timer policy')
        if type(branch_time) not in (int, float) or not isfinite(branch_time) or branch_time < 0:
            raise ValueError('branch_time must be finite and nonnegative')
        if branch_time and prepare != 'conditional':
            raise ValueError('branch_time applies to conditional preparation only')
        super().__init__(delay=delay, policy=policy)
        self.prepare, self.lead = prepare, lead
        self.outcomes = {'none': (), 'conditional': ('pass', 'fail'),
                         'likely': ('fail' if self.failure_probability > .5 else 'pass',)}[prepare]
        self.prepare_time = delay * (1 + branch_time * max(0, len(self.outcomes) - 1))
        self.last_duration = delay

    def duration(self, now, mapped):
        """Declared computing time of the decision just returned by decide()."""
        return self.last_duration

    def certificate_contract(self):
        """Bound public configuration; frozen source hashes identify its implementation."""
        return dict(serialization='public_state_v1', model='workshop_b2.reference.v1',
                    rule='fixed_rule_v1', failure_probability=self.failure_probability,
                    delay=self.delay, prepare_time=self.prepare_time,
                    prepare=self.prepare, policy=self.policy, lead=self.lead)

    def alarm(self, state, observed):
        target = super().alarm(state, observed)
        # The inherited clocks target the result itself; leave time to prepare.
        if self.lead and target is not None and target == unknown_inspection_time(state, observed):
            target -= self.prepare_time
        return target

    def window(self, now, mapped):
        """Return (job, result time) if preparing now beats waiting, else None.

        Prepared work is ready at now+prepare_time; waiting is ready at
        result+delay. Ties wait, because waiting computes only one branch.
        """
        if self.prepare == 'none' or mapped.get('terminal'):
            return None
        observed = mapped.get('observed_first_inspections', {})
        pending = [(m['end'], m['job']) for m in mapped['snapshot']['machines']
                   if m['phase'] == 'inspect' and m['inspections'] == 0 and m['job'] not in observed]
        if not pending:
            return None
        at, job = min(pending)
        ready = now + self.prepare_time
        return (job, at) if at <= ready < at + self.delay else None

    def branch(self, now, mapped, job, outcome, available):
        observed = {**mapped.get('observed_first_inspections', {}), job: outcome}
        state = advance(deepcopy(mapped['snapshot']), None, available, observed)
        action, status = self._action(state)
        after = state if action is None else advance(state, legal_actions(state)[action], available, observed)
        target = self.alarm(after, observed)
        if target is not None and target <= now:
            event = next_event(after)
            target = event if event is not None and event > now else None
        return dict(action=action, next_time=target, effective_at=available, status='prepared_' + status,
                    input_revision=mapped['world_revision'], predictions=[],
                    passivate=not legal_actions(after) and unknown_inspection_time(after, observed) is None,
                    prepared_certificate=dict(valid_at=available, state=deepcopy(state),
                                              observed=deepcopy(observed),
                                              contract=self.certificate_contract()))

    def decide(self, now, mapped):
        found = self.window(now, mapped)
        self.last_duration = self.delay
        if found is None:
            return super().decide(now, mapped)
        job, at = found
        available = now + self.prepare_time
        self.last_duration = self.prepare_time
        branches = {o: self.branch(now, mapped, job, o, available) for o in self.outcomes}
        self.records.append(dict(time=now, available_at=available, action=None, status='prepared',
                                 barrier=at, next_time=None, input_revision=mapped['world_revision'],
                                 fast=False, job=job,
                                 branches={o: dict(action=b['action'], next_time=b['next_time'])
                                           for o, b in branches.items()}))
        return dict(action=None, next_time=at, effective_at=available, status='prepared',
                    input_revision=mapped['world_revision'], passivate=False,
                    predictions=[dict(kind='first_inspection_result', job=job, at=at,
                                      outcomes=list(self.outcomes))],
                    prepared_job=job, prepared_for=at, branches=branches)

    def fast_check(self, now, mapped):
        found = self.window(now, mapped)
        if found is None:
            return super().fast_check(now, mapped)
        job, at = found
        for outcome in self.outcomes:
            state = advance(deepcopy(mapped['snapshot']), None, now + self.prepare_time,
                            {**mapped.get('observed_first_inspections', {}), job: outcome})
            if set(legal_actions(state)) - {'wait'}:
                return 'charged', None
        # Nothing operational would be available after any prepared result.
        state, barrier = self.projection(now, mapped)
        decision = self.finish_decision(now, mapped, state, at, None, 'forced_wait_prepared', fast=True)
        return 'forced_wait_prepared', decision

    def revalidate(self, decision, mapped):
        if 'branches' in decision:
            return False  # The reported result was not prepared: deliberate again.
        certificate = decision.get('prepared_certificate')
        if certificate is not None:
            # Confirm the frozen public-state hypothesis, not a freshly evaluated
            # rule choice. A changed but still-legal action needs paid replanning.
            if (decision['effective_at'] != certificate['valid_at'] or
                    certificate['contract'] != self.certificate_contract() or
                    mapped.get('observed_first_inspections', {}) != certificate['observed']):
                return False
            try:
                state, barrier = project_visible(mapped, certificate['valid_at'])
            except ValueError:
                return False  # A later report cannot retime the certificate.
            return barrier is None and state == certificate['state']
        return super().revalidate(decision, mapped)


class ContingentAgent(AttentionAgent):
    """Hold prepared branches while computing; select one from delivered reports."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.state.update(prepared_plans=0, branches_prepared=0, branches_selected=0, branch_misses=0)

    def _start(self, reason):
        if self.callbacks.prepare == 'none':
            return super()._start(reason)
        s, cb = self.state, self.callbacks
        origins = self.origins(reason) if reason == 'invalidated_result' else s['wake_origins']
        if not origins:
            raise RuntimeError('decision opportunity has no declared origin')
        enabled = {'report': self.gate_report, 'timer': self.gate_timer, 'revalidation': False}
        eligible = all(enabled[o] for o in origins)
        s['wake_opportunities'] += 1
        prepared = cb.window(s['now'], s['mapped_state']) is not None
        outcome, decision = 'charged', None
        if eligible:
            started = perf_counter()
            outcome, decision = cb.fast_check(s['now'], deepcopy(s['mapped_state']))
            s['gate_host_seconds'] += perf_counter() - started
            s['gate_checks'] += 1
        self._record('wake_check', origins=origins, gate_eligible=eligible, gate_checked=eligible,
                     outcome=outcome, prepared=prepared,
                     available_at=s['now'] + (cb.prepare_time if prepared else cb.delay),
                     observation_version=s['observation_version'])
        if decision is not None:
            s['fast_skips'] += 1
            self._record('attention_skip', reason=outcome, origins=origins, next_time=decision.get('next_time'))
            self._schedule_idle(decision)
            return
        PhasedAgent._start(self, reason)
        plan = s['pending']['decision']
        if 'branches' in plan:
            s['prepared_plans'] += 1
            s['branches_prepared'] += len(plan['branches'])
            self._record('plan_prepared', decision_number=s['decision_number'], job=plan['prepared_job'],
                         result_time=plan['prepared_for'],
                         branches={o: b['action'] for o, b in plan['branches'].items()},
                         certificates={o: b['prepared_certificate'] for o, b in plan['branches'].items()})

    def _complete(self):
        s = self.state
        plan = s['pending']['decision']
        if 'branches' in plan:
            job = plan['prepared_job']
            result = s['mapped_state'].get('observed_first_inspections', {}).get(job)
            if result in plan['branches'] and s['now'] == plan['effective_at']:
                chosen = plan['branches'][result]
                s['pending']['decision'] = chosen
                self.callbacks.next_rule_wake = chosen['next_time']
                s['branches_selected'] += 1
                self._record('branch_selected', decision_number=s['pending']['decision_number'],
                             job=job, result=result, action=chosen['action'])
            else:
                s['branch_misses'] += 1
                self._record('branch_missing', decision_number=s['pending']['decision_number'],
                             job=job, result=result)
        super()._complete()


class ContingentSystem(CoupledDEVS):
    def __init__(self, snapshot, *, outcomes, policy, period=None, delay=0, notify='all',
                 gates=False, prepare='none', lead=False, branch_time=0.,
                 horizon=100, unfinished_penalty=100):
        super().__init__('workshop_contingent_system')
        if policy not in POLICIES:
            raise ValueError('unknown clock')
        self.callbacks = ContingentDecisions(delay=delay, policy=policy, prepare=prepare,
                                             lead=lead, branch_time=branch_time)
        self.world = self.addSubModel(WorkshopWorld(snapshot, outcomes=outcomes, notify=notify,
                                                    horizon=horizon, unfinished_penalty=unfinished_penalty))
        clock = 'rule_timer' if policy == 'resource_timer' else policy
        self.agent = self.addSubModel(ContingentAgent(
            callbacks=self.callbacks, gate_report=gates, gate_timer=gates,
            assimilate=map_report, decide=self.callbacks.decide, wake_policy=clock,
            period=period, initial_wake=None, settle_reports=True,
            delay=delay if prepare == 'none' else self.callbacks.duration,
            timer=self.callbacks.rule_timer if clock == 'rule_timer' else None,
            revalidate=self.callbacks.revalidate))
        self.connectPorts(self.world.reports_out, self.agent.reports_in)
        self.connectPorts(self.agent.proposals_out, self.world.actions_in)


def run_contingent_episode(snapshot, *, outcomes, policy='model_timed', period=None, delay=0,
                           notify='all', gates=False, prepare='none', lead=False, branch_time=0.,
                           horizon=100, unfinished_penalty=100):
    """total_cost charges one unit per deliberation; extra branches stay separate."""
    root = ContingentSystem(snapshot, outcomes=outcomes, policy=policy, period=period, delay=delay,
                            notify=notify, gates=gates, prepare=prepare, lead=lead,
                            branch_time=branch_time, horizon=horizon, unfinished_penalty=unfinished_penalty)
    sim = Simulator(root)
    sim.setClassicDEVS(False); sim.loglevel = None
    sim.setTerminationCondition(lambda clock, model: model.world.state['finished'])
    started = perf_counter()

    def traces():
        return dict(final_state=deepcopy(root.world.state['plant']),
                    world_trace=deepcopy(root.world.state['trace']),
                    agent_trace=deepcopy(root.agent.state['history']),
                    decision_trace=deepcopy(root.callbacks.records), model_queries=[])
    try:
        sim.simulate()
    except Exception as exc:
        exc.partial_record = dict(status='simulation_error', policy=policy, **traces())
        raise
    outcome, s = root.world.outcome(), root.agent.state
    metrics = {k: s[k] for k in ('report_count', 'wake_opportunities', 'gate_checks', 'fast_skips',
                                 'gate_host_seconds', 'prepared_plans', 'branches_prepared',
                                 'branches_selected', 'branch_misses')}
    metrics['charged_decisions'] = s['wake_count']
    metrics['extra_branches'] = s['branches_prepared'] - s['prepared_plans']
    return dict(policy=policy, period=period, delay=delay, notify=notify, gate_report=gates, gate_timer=gates,
                prepare=prepare, lead=lead, branch_time=branch_time, selector='rule',
                status=root.world.state['status'], wakeups=s['wake_count'], attention_metrics=metrics,
                forecast_metrics=deepcopy(root.callbacks.forecast_metrics),
                operating_cost=outcome['operating_cost'], outcome=outcome, attention_cost=s['wake_count'],
                total_cost=outcome['operating_cost'] + s['wake_count'],
                unfinished_jobs=outcome['unfinished_jobs'], wall_seconds=perf_counter() - started,
                invalidated_decisions=sum(x['event'] == 'decision_invalidated' for x in s['history']),
                llm_calls=0, **traces())
