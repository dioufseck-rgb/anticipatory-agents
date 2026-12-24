import math
from pypdevs.DEVS import AtomicDEVS, CoupledDEVS
from pypdevs.simulator import Simulator


class Scheduler(AtomicDEVS):
    def __init__(self, jobs_by_id, order, origin):
        AtomicDEVS.__init__(self, "scheduler")
        self.out = self.addOutPort("out")
        self.jobs_by_id = jobs_by_id
        self.order = list(order)
        self.origin = float(origin)
        self.state = {"idx": 0, "clock": 0.0, "current": None, "sigma": math.inf}
        self._plan_next()

    def _plan_next(self):
        st = self.state
        if st["idx"] >= len(self.order):
            st["current"] = None
            st["sigma"] = math.inf
            return

        job_id = self.order[st["idx"]]
        job = self.jobs_by_id[job_id]
        release_rel = max(0.0, float(job["release"]) - self.origin)
        start_rel = max(st["clock"], release_rel)
        finish_rel = start_rel + float(job["duration"])
        st["current"] = {
            "id": job["id"],
            "start": self.origin + start_rel,
            "finish": self.origin + finish_rel,
            "_finish_rel": finish_rel,
        }
        st["sigma"] = finish_rel - st["clock"]

    def timeAdvance(self):
        return self.state["sigma"]

    def outputFnc(self):
        cur = self.state["current"]
        if cur is None:
            return {}
        return {
            self.out: {
                "id": cur["id"],
                "start": cur["start"],
                "finish": cur["finish"],
            }
        }

    def intTransition(self):
        cur = self.state["current"]
        if cur is None:
            self.state["sigma"] = math.inf
            return self.state
        self.state["clock"] = cur["_finish_rel"]
        self.state["idx"] += 1
        self._plan_next()
        return self.state

    def extTransition(self, inputs):
        return self.state


class Collector(AtomicDEVS):
    def __init__(self):
        AtomicDEVS.__init__(self, "collector")
        self.inp = self.addInPort("inp")
        self.state = {"records": []}

    def timeAdvance(self):
        return math.inf

    def outputFnc(self):
        return {}

    def intTransition(self):
        return self.state

    def extTransition(self, inputs):
        for _port, msgs in inputs.items():
            if isinstance(msgs, list):
                iterable = msgs
            else:
                iterable = [msgs]
            for msg in iterable:
                self.state["records"].append(
                    {
                        "id": msg["id"],
                        "start": msg["start"],
                        "finish": msg["finish"],
                    }
                )
        return self.state


class ScheduleModel(CoupledDEVS):
    def __init__(self, jobs_by_id, order, origin):
        CoupledDEVS.__init__(self, "root")
        self.expected_count = len(order)
        self.scheduler = self.addSubModel(Scheduler(jobs_by_id, order, origin))
        self.collector = self.addSubModel(Collector())
        self.connectPorts(self.scheduler.out, self.collector.inp)


def simulate(request: dict) -> list[dict]:
    jobs = request.get("jobs", [])
    order = list(request.get("order", []))
    origin = float(request.get("now", 0.0))

    if not order:
        return []

    jobs_by_id = {job["id"]: job for job in jobs}
    for job_id in order:
        if job_id not in jobs_by_id:
            raise ValueError(f"Unknown job id in order: {job_id}")

    root = ScheduleModel(jobs_by_id, order, origin)
    sim = Simulator(root)
    sim.setClassicDEVS(False)
    sim.setTerminationCondition(
        lambda clock, model: len(model.collector.state["records"]) >= model.expected_count
    )
    sim.simulate()
    return list(root.collector.state["records"])
