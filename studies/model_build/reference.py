"""Native Parallel DEVS reference, separate from the analytical evaluator.

Pure dynamics: no cost calculation or optimization in these models.
Time units are minutes. B1 uses integer/half-minute inputs, exactly representable.
"""
from copy import deepcopy
from math import inf
from pypdevs.DEVS import AtomicDEVS, CoupledDEVS
from pypdevs.simulator import Simulator


class Schedule(AtomicDEVS):
    def __init__(self, req):
        super().__init__("schedule")
        self.out = self.addOutPort("completions")
        self.jobs = {j["id"]: j for j in req["jobs"]}
        self.order = list(req["order"])
        self.state = {"index": 0, "now": req["now"], "phase": "waiting", "start": None}

    def timeAdvance(self):
        s = self.state
        if s["index"] == len(self.order):
            return inf
        job = self.jobs[self.order[s["index"]]]
        return max(0.0, job["release"]-s["now"]) if s["phase"] == "waiting" else job["duration"]

    def outputFnc(self):
        s = self.state
        if s["phase"] != "busy" or s["index"] == len(self.order):
            return {}
        key = self.order[s["index"]]
        return {self.out: [{"id": key, "start": s["start"], "finish": s["now"] + self.jobs[key]["duration"]}]}

    def intTransition(self):
        s = deepcopy(self.state)
        job = self.jobs[self.order[s["index"]]]
        if s["phase"] == "waiting":
            s["now"] = max(s["now"], job["release"])
            s.update(phase="busy", start=s["now"])
        else:
            s["now"] += job["duration"]
            s["index"] += 1
            s["phase"] = "waiting"
        return s


class Sink(AtomicDEVS):
    def __init__(self):
        super().__init__("sink")
        self.inp = self.addInPort("completions")
        self.state = []

    def timeAdvance(self):
        return inf

    def extTransition(self, inputs):
        return self.state + deepcopy(inputs.get(self.inp, []))


class Plant(CoupledDEVS):
    def __init__(self, req):
        super().__init__("plant")
        self.schedule = self.addSubModel(Schedule(req))
        self.sink = self.addSubModel(Sink())
        self.connectPorts(self.schedule.out, self.sink.inp)


def simulate(request):
    root = Plant(request)
    sim = Simulator(root)
    sim.setClassicDEVS(False)
    sim.setTerminationCondition(lambda clock, model: len(model.sink.state) == len(request["order"]))
    sim.simulate()
    return deepcopy(root.sink.state)


class Wait(AtomicDEVS):
    def __init__(self, origin, target):
        super().__init__("wait")
        self.state = {"now": origin, "done": False}
        self.target = target

    def timeAdvance(self):
        return inf if self.state["done"] else self.target - self.state["now"]

    def outputFnc(self):
        return {}

    def intTransition(self):
        return {"now": self.target, "done": True}


def wait_until(origin, target):
    if target <= origin:
        raise ValueError("wait must advance time")
    model = Wait(origin, target)
    sim = Simulator(model)
    sim.setClassicDEVS(False)
    sim.setTerminationCondition(lambda clock, root: root.state["done"])
    sim.simulate()
    return model.state["now"]
