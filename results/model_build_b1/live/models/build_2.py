from math import inf
from pypdevs.DEVS import AtomicDEVS, CoupledDEVS
from pypdevs.simulator import Simulator


def _build_schedule(request):
    jobs = {job['id']: job for job in request['jobs']}
    now = float(request['now'])
    current = now
    schedule = []
    for job_id in request['order']:
        job = jobs[job_id]
        start = max(current, float(job['release']))
        finish = start + float(job['duration'])
        schedule.append({'id': job_id, 'start': start, 'finish': finish})
        current = finish
    return schedule


class OrderPredictor(AtomicDEVS):
    def __init__(self, name, schedule, origin_now):
        super().__init__(name)
        self.out_port = self.addOutPort('out')
        offsets = [record['finish'] - origin_now for record in schedule]
        sigma = offsets[0] if offsets else inf
        self.state = {
            'index': 0,
            'schedule': schedule,
            'offsets': offsets,
            'sigma': sigma,
        }

    def timeAdvance(self):
        return self.state['sigma']

    def outputFnc(self):
        idx = self.state['index']
        if idx >= len(self.state['schedule']):
            return {}
        return {self.out_port: [self.state['schedule'][idx]]}

    def intTransition(self):
        idx = self.state['index'] + 1
        schedule = self.state['schedule']
        offsets = self.state['offsets']
        if idx >= len(schedule):
            sigma = inf
        else:
            previous_time = offsets[idx - 1]
            next_time = offsets[idx]
            sigma = next_time - previous_time
        return {
            'index': idx,
            'schedule': schedule,
            'offsets': offsets,
            'sigma': sigma,
        }


class TraceCollector(AtomicDEVS):
    def __init__(self, name):
        super().__init__(name)
        self.in_port = self.addInPort('in')
        self.state = {'records': []}

    def timeAdvance(self):
        return inf

    def outputFnc(self):
        return {}

    def intTransition(self):
        return self.state

    def extTransition(self, inputs):
        records = list(self.state['records'])
        for message in inputs.get(self.in_port, []):
            records.append(dict(message))
        return {'records': records}


class PredictionRoot(CoupledDEVS):
    def __init__(self, schedule, origin_now):
        super().__init__('root')
        self.expected_count = len(schedule)
        self.predictor = self.addSubModel(OrderPredictor('predictor', schedule, origin_now))
        self.collector = self.addSubModel(TraceCollector('collector'))
        self.connectPorts(self.predictor.out_port, self.collector.in_port)


def simulate(request: dict) -> list[dict]:
    schedule = _build_schedule(request)
    root = PredictionRoot(schedule, float(request['now']))
    sim = Simulator(root)
    sim.setClassicDEVS(False)
    sim.setTerminationCondition(lambda clock, model: len(model.collector.state['records']) >= model.expected_count)
    sim.simulate()
    return list(root.collector.state['records'])
