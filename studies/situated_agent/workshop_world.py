"""Native port-coupled B2 world, with private outcomes and staged reports.

Only transitions change plant state. A physical transition settles every due
completion and arrival, then queues a public snapshot report. Reports are
emitted in a following zero-time phase; outputFnc is pure. Report versions
count visible reports, not hidden physical transitions. A suppressed readiness
notification therefore does not silently invalidate an otherwise legal action.

An agent coupled to this world must use the post-transition-report settling
protocol before emitting a versioned proposal. Remaining stale proposals are
rejected explicitly. All report kinds share the same lossless source sequence.
"""
from copy import deepcopy
from math import inf, isfinite

from pypdevs.DEVS import AtomicDEVS
from studies.workshop_b2.spec import check
from .contracts import Report, report_to_scheduler


class WorkshopWorld(AtomicDEVS):
    def __init__(self, snapshot, *, outcomes, notify='all', horizon=100,
                 unfinished_penalty=100, max_same_time_actions=100, name='workshop_world'):
        super().__init__(name)
        plant = deepcopy(snapshot)
        check(plant)
        if plant['now'] != 0 or not plant['jobs']:
            raise ValueError('world requires a nonempty time-zero snapshot')
        if notify not in ('all', 'readiness_silent'):
            raise ValueError('unknown notification mode')
        if (type(horizon) not in (int, float) or not isfinite(horizon) or horizon <= 0 or
                type(unfinished_penalty) not in (int, float) or not isfinite(unfinished_penalty) or unfinished_penalty < 0):
            raise ValueError('invalid horizon or unfinished penalty')
        if type(max_same_time_actions) is not int or max_same_time_actions < 1:
            raise ValueError('invalid same-time action limit')
        for job in plant['jobs'].values():
            for key in ('release', 'setup', 'process', 'inspect', 'rework', 'due', 'weight'):
                x = job[key]
                if type(x) not in (int, float) or not isfinite(x) or x < 0:
                    raise ValueError('invalid job parameter')
                if key in ('setup', 'process', 'inspect', 'rework') and x == 0:
                    raise ValueError('durations must be positive')
        if not set(outcomes) <= set(plant['jobs']) or any(v not in ('pass', 'fail') for v in outcomes.values()):
            raise ValueError('invalid private outcome stream')
        self._outcomes = deepcopy(outcomes)
        self.notify, self.horizon = notify, horizon
        self.unfinished_penalty = unfinished_penalty
        self.max_same_time_actions = max_same_time_actions
        self.actions_in = self.addInPort('actions_in')
        self.reports_out = self.addOutPort('reports_out')
        self.state = dict(plant=plant, report_version=0, pending_reports=[], trace=[],
                          observed_first_inspections={m['job']: 'fail' for m in plant['machines'] if m['inspections']},
                          released=[j for j, p in plant['jobs'].items() if p['release'] <= 0],
                          terminal=False, finished=False, status='running',
                          action_counter_time=None, same_time_actions=0)
        self._terminal_status()
        self._queue_report('initial')

    def _next_physical_time(self):
        s = self.state
        if s['terminal']:
            return inf
        plant = s['plant']
        times = [self.horizon]
        times += [m['end'] for m in plant['machines'] if m['end'] is not None]
        times += [p['release'] for j, p in plant['jobs'].items()
                  if j not in s['released'] and p['release'] > plant['now']]
        return min(times)

    def timeAdvance(self):
        if self.state['pending_reports']:
            return 0.0
        target = self._next_physical_time()
        return target - self.state['plant']['now']

    def outputFnc(self):
        reports = self.state['pending_reports']
        return {self.reports_out: deepcopy(reports)} if reports else {}

    def _terminal_status(self):
        s = self.state
        if len(s['plant']['done']) == len(s['plant']['jobs']):
            s.update(terminal=True, status='completed')
        elif s['plant']['now'] >= self.horizon:
            s.update(terminal=True, status='unfinished')
        s['finished'] = s['terminal'] and not s['pending_reports']

    def _queue_report(self, kind, *, events=None, reason=None):
        s = self.state
        s['report_version'] += 1
        now = s['plant']['now']
        typed = Report(report_id=f"workshop:{s['report_version']}", kind=kind,
                       observed_at=now, received_at=now, source='workshop',
                       payload=dict(snapshot=deepcopy(s['plant']),
                                    observed_first_inspections=deepcopy(s['observed_first_inspections']),
                                    terminal=s['terminal'], status=s['status'],
                                    world_revision=s['report_version']))
        report = report_to_scheduler(typed, sequence=s['report_version'])
        report['world_revision'] = s['report_version']
        if events:
            report['events'] = deepcopy(events)
        if reason:
            report['reason'] = reason
        s['pending_reports'].append(report)
        s['finished'] = False

    def _trace(self, kind, before, *, action_id=None, native_action=None,
               observed=None, events=None, reason=None, proposal=None):
        s = self.state
        row = dict(seq=len(s['trace']), time=s['plant']['now'], kind=kind,
                   before=deepcopy(before), after=deepcopy(s['plant']), action_id=action_id,
                   native_action=deepcopy(native_action), observed_first_inspections=deepcopy(observed or {}),
                   events=deepcopy(events or []), report_version=s['report_version'])
        if reason:
            row['reason'] = reason
        if proposal is not None:
            row['proposal'] = deepcopy(proposal)
        s['trace'].append(row)

    def _physical(self, target):
        s, plant = self.state, self.state['plant']
        if target < plant['now']:
            raise ValueError('time reversal')
        before = deepcopy(plant)
        plant['now'] = target
        events, observed = [], {}
        # Capture the whole due bag before making any phase changes.
        due = [i for i, m in enumerate(plant['machines']) if m['end'] == target]
        for i in due:
            m = plant['machines'][i]
            job, phase = m['job'], m['phase']
            p = plant['jobs'][job]
            if phase == 'setup':
                m.update(phase='process', end=target + p['process'])
            elif phase in ('process', 'rework'):
                m.update(phase='await_inspection', end=None)
            elif phase == 'inspect':
                first = m['inspections'] == 0
                result = self._outcomes.get(job, 'pass') if first else 'pass'
                if first:
                    observed[job] = result
                    s['observed_first_inspections'][job] = result
                if first and result == 'fail':
                    m.update(phase='rework', end=target + p['rework'], inspections=1)
                else:
                    plant['done'][job] = target
                    m.update(job=None, phase='idle', end=None, inspections=0)
            else:
                raise RuntimeError('unexpected physical phase')
            events.append({'kind': 'phase_completion', 'machine': i, 'job': job, 'from_phase': phase})
        for job, p in sorted(plant['jobs'].items()):
            if job not in s['released'] and p['release'] <= target:
                s['released'].append(job)
                events.append({'kind': 'arrival', 'job': job})
        self._terminal_status()
        check(plant)
        readiness_only = bool(events) and all(e['kind'] == 'phase_completion' and
                                             e['from_phase'] in ('process', 'rework') for e in events)
        if ((events and not (self.notify == 'readiness_silent' and readiness_only)) or s['terminal']):
            self._queue_report('physical', events=events)
        self._trace('physical', before, observed=observed, events=events)

    def _native_action(self, action):
        plant = self.state['plant']
        if not isinstance(action, str) or ':' not in action:
            raise ValueError('unknown action')
        kind, job = action.split(':', 1)
        if kind not in ('start', 'inspect') or job not in plant['jobs']:
            raise ValueError('unknown action')
        if any(m['phase'] in ('setup', 'inspect') for m in plant['machines']):
            raise ValueError('technician busy')
        if kind == 'start':
            if (plant['jobs'][job]['release'] > plant['now'] or job in plant['done'] or
                    any(m['job'] == job for m in plant['machines'])):
                raise ValueError('job unavailable')
            for i, m in enumerate(plant['machines']):
                if m['phase'] == 'idle':
                    return ['start', i, job]
            raise ValueError('no idle machine')
        for i, m in enumerate(plant['machines']):
            if m['job'] == job and m['phase'] == 'await_inspection':
                return ['inspect', i]
        raise ValueError('inspection not ready')

    def _admit(self, inputs):
        s, plant = self.state, self.state['plant']
        for proposal in inputs.get(self.actions_in, []):
            if s['action_counter_time'] != plant['now']:
                s['action_counter_time'], s['same_time_actions'] = plant['now'], 0
            s['same_time_actions'] += 1
            if s['same_time_actions'] > self.max_same_time_actions:
                raise RuntimeError('same-time proposal limit: possible zero-time control loop')
            before = deepcopy(plant)
            action = proposal.get('action') if isinstance(proposal, dict) else '__invalid__'
            if action is None or action == 'wait':
                self._trace('wait', before, action_id='wait', proposal=proposal)
                continue
            reason, native = None, None
            if s['terminal']:
                reason = 'terminal'
            elif (not isinstance(proposal, dict) or type(proposal.get('observation_version')) is not int or
                  proposal['observation_version'] != s['report_version']):
                reason = 'stale_observation_version'
            else:
                try:
                    native = self._native_action(action)
                except ValueError:
                    reason = 'illegal_action'
            if reason:
                self._queue_report('rejection', reason=reason)
                self._trace('action_rejected', before, action_id=action, reason=reason, proposal=proposal)
                continue
            m = plant['machines'][native[1]]
            if native[0] == 'start':
                m.update(job=native[2], phase='setup', end=plant['now'] + plant['jobs'][native[2]]['setup'], inspections=0)
            else:
                m.update(phase='inspect', end=plant['now'] + plant['jobs'][m['job']]['inspect'])
            check(plant)
            self._queue_report('action_receipt', events=[{'kind': 'action_committed', 'action': action}])
            self._trace('action_committed', before, action_id=action, native_action=native, proposal=proposal)

    def intTransition(self):
        if self.state['pending_reports']:
            self.state['pending_reports'] = []
            self._terminal_status()
        else:
            self._physical(self._next_physical_time())
        return self.state

    def extTransition(self, inputs):
        if self.elapsed:
            self._physical(self.state['plant']['now'] + self.elapsed)
        self._admit(inputs)
        return self.state

    def confTransition(self, inputs):
        # If this is the report-output phase, the bag was already emitted. If
        # physical events are due, settle their entire bag before admission.
        self.intTransition()
        self._admit(inputs)
        return self.state

    def outcome(self):
        plant = self.state['plant']
        unfinished = sorted(set(plant['jobs']) - set(plant['done']))
        completed_tardiness = sum(plant['jobs'][j]['weight'] * max(0, t - plant['jobs'][j]['due'])
                                  for j, t in plant['done'].items())
        unfinished_lateness = sum(plant['jobs'][j]['weight'] * max(0, self.horizon - plant['jobs'][j]['due'])
                                  for j in unfinished)
        unfinished_charge = self.unfinished_penalty * len(unfinished)
        return {'status': self.state['status'], 'completed_jobs': len(plant['done']),
                'unfinished_jobs': unfinished, 'completed_tardiness': completed_tardiness,
                'unfinished_lateness': unfinished_lateness, 'unfinished_penalty': unfinished_charge,
                'operating_cost': completed_tardiness + unfinished_lateness + unfinished_charge}
