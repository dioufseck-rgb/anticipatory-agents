from math import inf
from pypdevs.DEVS import AtomicDEVS, CoupledDEVS
from pypdevs.simulator import Simulator


def _build_plan(request):
    jobs = request["jobs"]
    now = float(request["now"])
    order = list(request["order"])

    if len(order) != len(set(order)):
        raise ValueError("order must contain distinct job IDs")

    job_by_id = {job["id"]: job for job in jobs}

    records = []
    gaps = []
    current = now
    previous_finish = now

    for job_id in order:
        if job_id not in job_by_id:
            raise KeyError(f"unknown job id in order: {job_id}")
        job = job_by_id[job_id]
        start = max(current, float(job["release"]))
        finish = start + float(job["duration"])
        records.append({"id": job_id, "start": start, "finish": finish})
        gaps.append(finish - previous_finish)
        current = finish
        previous_finish = finish

    return records, gaps


class FixedOrderWorker(AtomicDEVS):
    def __init__(self, records, gaps):
        super().__init__("worker")
        self.out_port = self.addOutPort("out")
        self.state = {
            "index": 0,
            "records": records,
            "gaps": gaps,
        }

    def timeAdvance(self):
        index = self.state["index"]
        if index < len(self.state["gaps"]):
            return self.state["gaps"][index]
        return inf

    def outputFnc(self):
        index = self.state["index"]
        if index < len(self.state["records"]):
            return {self.out_port: [self.state["records"][index]]}
        return {}

    def intTransition(self):
        return {
            "index": self.state["index"] + 1,
            "records": self.state["records"],
            "gaps": self.state["gaps"],
        }

    def extTransition(self, inputs):
        return self.state


class Collector(AtomicDEVS):
    def __init__(self):
        super().__init__("collector")
        self.in_port = self.addInPort("in")
        self.state = {"records": []}

    def timeAdvance(self):
        return inf

    def outputFnc(self):
        return {}

    def intTransition(self):
        return self.state

    def extTransition(self, inputs):
        new_records = list(self.state["records"])
        for message in inputs.get(self.in_port, []):
            new_records.append(message)
        return {"records": new_records}


class PredictionModel(CoupledDEVS):
    def __init__(self, records, gaps):
        super().__init__("prediction")
        self.target_count = len(records)
        self.worker = self.addSubModel(FixedOrderWorker(records, gaps))
        self.collector = self.addSubModel(Collector())
        self.connectPorts(self.worker.out_port, self.collector.in_port)


def simulate(request: dict) -> list[dict]:
    records, gaps = _build_plan(request)
    root = PredictionModel(records, gaps)
    sim = Simulator(root)
    sim.setClassicDEVS(False)
    sim.setTerminationCondition(
        lambda clock, model: len(model.collector.state["records"]) >= model.target_count
    )
    sim.simulate()
    return list(root.collector.state["records"])
