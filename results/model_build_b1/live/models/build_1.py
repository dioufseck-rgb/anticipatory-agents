import math
from pypdevs.DEVS import AtomicDEVS
from pypdevs.simulator import Simulator


class FixedOrderPredictor(AtomicDEVS):
    def __init__(self, jobs_by_id, order, origin):
        AtomicDEVS.__init__(self, "fixed_order_predictor")
        self.jobs_by_id = jobs_by_id
        self.order = list(order)
        self.origin = float(origin)
        self.state = {
            "idx": 0,
            "clock": 0.0,
            "sigma": math.inf,
            "current": None,
            "records": [],
        }
        self._plan_next()

    def _plan_next(self):
        idx = self.state["idx"]
        if idx >= len(self.order):
            self.state["current"] = None
            self.state["sigma"] = math.inf
            return

        job = self.jobs_by_id[self.order[idx]]
        release_rel = max(0.0, float(job["release"]) - self.origin)
        start_rel = max(self.state["clock"], release_rel)
        finish_rel = start_rel + float(job["duration"])
        self.state["current"] = {
            "id": job["id"],
            "start": self.origin + start_rel,
            "finish": self.origin + finish_rel,
            "finish_rel": finish_rel,
        }
        self.state["sigma"] = finish_rel - self.state["clock"]

    def timeAdvance(self):
        return self.state["sigma"]

    def outputFnc(self):
        return {}

    def intTransition(self):
        cur = self.state["current"]
        if cur is None:
            self.state["sigma"] = math.inf
            return self.state

        self.state["records"].append(
            {
                "id": cur["id"],
                "start": cur["start"],
                "finish": cur["finish"],
            }
        )
        self.state["clock"] = cur["finish_rel"]
        self.state["idx"] += 1
        self._plan_next()
        return self.state

    def extTransition(self, inputs):
        return self.state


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

    model = FixedOrderPredictor(jobs_by_id, order, origin)
    sim = Simulator(model)
    sim.setClassicDEVS(False)
    sim.simulate()
    return list(model.state["records"])
