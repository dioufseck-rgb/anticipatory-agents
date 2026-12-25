from copy import deepcopy

from pypdevs.DEVS import AtomicDEVS
from pypdevs.simulator import Simulator


INF = float('inf')
BUSY_TECH_PHASES = ('setup', 'inspect')
TIMED_PHASES = ('setup', 'process', 'inspect', 'rework')

__all__ = ['Workshop', 'advance']


class Workshop(AtomicDEVS):
    # Autonomous atomic DEVS for the two-machine workshop.
    #
    # State space in self.state:
    #   plant: public B2 operational snapshot at absolute time plant['now']
    #   pending: one immediate intervention to apply at plant['now'], or None
    #   finished: True once all events through absolute self._until are handled
    #
    # Input and output sets in this interface:
    #   There are no external inputs. outputFnc is pure and returns {}.
    #
    # Time advance:
    #   0 while a pending intervention must be applied immediately.
    #   Otherwise the relative delay to the earlier of:
    #     - the next already-committed physical completion
    #     - the observation barrier at absolute self._until
    #   Infinity after finished.
    #
    # Internal transition:
    #   - applies a pending start/inspect/null intervention at the current time
    #   - or advances to the next completion time / observation barrier
    #   - processes all simultaneous physical completions at that time
    #
    # Settling convention for simultaneous events:
    #   every machine with end equal to the current event time is processed in
    #   the same internal transition before the model may stop at self._until.
    #   Immediate post-completion progression is settled there as well:
    #     setup -> process
    #     process -> await_inspection
    #     inspect(first fail) -> rework
    #     inspect(pass) -> done + idle machine
    #     rework -> await_inspection

    def __init__(self, snapshot, action, until, outcomes):
        super().__init__('Workshop')
        plant = deepcopy(snapshot)
        self.state = {'plant': plant, 'pending': deepcopy(action), 'finished': False}
        self._until = until
        self._outcomes = {} if outcomes is None else deepcopy(outcomes)
        if until < plant['now']:
            raise ValueError('time reversal')

    def timeAdvance(self):
        if self.state['finished']:
            return INF
        if self.state['pending'] is not None:
            return 0.0

        plant = self.state['plant']
        now = plant['now']
        next_time = self._next_completion_time(plant)
        if next_time is None or self._until < next_time:
            return self._until - now
        return next_time - now

    def outputFnc(self):
        return {}

    def extTransition(self, inputs):
        return self.state

    def confTransition(self, inputs):
        return self.intTransition()

    def intTransition(self):
        if self.state['finished']:
            return self.state

        plant = self.state['plant']

        if self.state['pending'] is not None:
            self._apply_pending_action()
            self.state['pending'] = None
            if plant['now'] >= self._until:
                self.state['finished'] = True
            return self.state

        next_time = self._next_completion_time(plant)
        if next_time is None or self._until < next_time:
            plant['now'] = self._until
            self.state['finished'] = True
            return self.state

        plant['now'] = next_time
        self._process_completions_at(next_time)
        if plant['now'] >= self._until:
            self.state['finished'] = True
        return self.state

    def _next_completion_time(self, plant):
        times = []
        for machine in plant['machines']:
            if machine['phase'] in TIMED_PHASES and machine['end'] is not None:
                times.append(machine['end'])
        return min(times) if times else None

    def _technician_busy(self, plant):
        for machine in plant['machines']:
            if machine['phase'] in BUSY_TECH_PHASES:
                return True
        return False

    def _job_active(self, plant, job_id):
        for machine in plant['machines']:
            if machine['phase'] != 'idle' and machine['job'] == job_id:
                return True
        return False

    def _validate_machine_index(self, machine_index):
        if not isinstance(machine_index, int) or isinstance(machine_index, bool):
            raise ValueError('illegal action')
        machines = self.state['plant']['machines']
        if machine_index < 0 or machine_index >= len(machines):
            raise ValueError('illegal action')

    def _apply_pending_action(self):
        action = self.state['pending']
        if action is None:
            return
        if not isinstance(action, list) or not action:
            raise ValueError('illegal action')

        kind = action[0]
        if kind == 'start' and len(action) == 3:
            self._apply_start(action[1], action[2])
            return
        if kind == 'inspect' and len(action) == 2:
            self._apply_inspect(action[1])
            return
        raise ValueError('illegal action')

    def _apply_start(self, machine_index, job_id):
        self._validate_machine_index(machine_index)
        plant = self.state['plant']
        now = plant['now']
        machines = plant['machines']
        jobs = plant['jobs']
        done = plant['done']
        machine = machines[machine_index]

        if machine['phase'] != 'idle':
            raise ValueError('illegal action')
        if self._technician_busy(plant):
            raise ValueError('illegal action')
        if job_id not in jobs:
            raise ValueError('illegal action')
        if jobs[job_id]['release'] > now:
            raise ValueError('illegal action')
        if job_id in done or self._job_active(plant, job_id):
            raise ValueError('illegal action')

        machine['job'] = job_id
        machine['phase'] = 'setup'
        machine['end'] = now + jobs[job_id]['setup']
        machine['inspections'] = 0

    def _apply_inspect(self, machine_index):
        self._validate_machine_index(machine_index)
        plant = self.state['plant']
        machine = plant['machines'][machine_index]

        if machine['phase'] != 'await_inspection':
            raise ValueError('illegal action')
        if self._technician_busy(plant):
            raise ValueError('illegal action')
        if machine['job'] is None:
            raise ValueError('illegal action')

        job_id = machine['job']
        machine['phase'] = 'inspect'
        machine['end'] = plant['now'] + plant['jobs'][job_id]['inspect']

    def _process_completions_at(self, when):
        plant = self.state['plant']
        machines = plant['machines']
        due = []
        for index, machine in enumerate(machines):
            if machine['phase'] in TIMED_PHASES and machine['end'] == when:
                due.append(index)

        for index in due:
            machine = machines[index]
            phase = machine['phase']
            job_id = machine['job']
            job = plant['jobs'][job_id]

            if phase == 'setup':
                machine['phase'] = 'process'
                machine['end'] = when + job['process']
            elif phase == 'process':
                machine['phase'] = 'await_inspection'
                machine['end'] = None
            elif phase == 'inspect':
                failed_before = machine['inspections']
                first_result = self._outcomes.get(job_id, 'pass')
                if failed_before == 0 and first_result == 'fail':
                    machine['inspections'] = 1
                    machine['phase'] = 'rework'
                    machine['end'] = when + job['rework']
                else:
                    plant['done'][job_id] = when
                    machine['job'] = None
                    machine['phase'] = 'idle'
                    machine['end'] = None
                    machine['inspections'] = 0
            elif phase == 'rework':
                machine['phase'] = 'await_inspection'
                machine['end'] = None


def advance(state, action, until, outcomes):
    model = Workshop(state, action, until, outcomes)
    sim = Simulator(model)
    sim.simulate()
    return deepcopy(model.state['plant'])
