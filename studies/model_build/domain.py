"""Public interfaces and an independent analytical evaluation oracle.

This file is NEVER passed to the builder. Only public_contract.md is passed.
The analytical oracle is not the physical executor or a model-arm prediction.
"""
from copy import deepcopy
from itertools import permutations
import math
import random


def validate_jobs(jobs):
    if not 1 <= len(jobs) <= 6:
        raise ValueError("one to six jobs required")
    ids = [j["id"] for j in jobs]
    if len(ids) != len(set(ids)) or any(not isinstance(x, str) for x in ids):
        raise ValueError("unique string IDs required")
    for j in jobs:
        for k in ("release", "duration", "due", "weight"):
            x = j[k]
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
                raise ValueError("finite numerical job attributes required")
        if j["release"] < 0 or j["duration"] <= 0 or j["weight"] <= 0:
            raise ValueError("invalid release, duration, or weight")


def initial(jobs):
    validate_jobs(jobs)
    return {"now": 0.0, "jobs": deepcopy(jobs), "completed": [], "cost": 0.0}


def remaining(state):
    done = {j["id"] for j in state["completed"]}
    return [j for j in state["jobs"] if j["id"] not in done]


def legal_actions(state):
    jobs = remaining(state)
    actions = ["start:" + j["id"] for j in jobs if j["release"] <= state["now"]]
    if any(j["release"] > state["now"] for j in jobs):
        actions.append("wait")
    return sorted(actions)


def rule(state):
    ready = [j for j in remaining(state) if j["release"] <= state["now"]]
    return "start:" + min(ready, key=lambda j: (-j["weight"] / j["duration"], j["id"]))["id"] if ready else "wait"


def request(state, order):
    return {"jobs": remaining(state), "now": state["now"], "order": list(order)}


def plans(state):
    return list(permutations(j["id"] for j in remaining(state)))


def analytic(req):
    """Independent formula used only for evaluation, admission, and tests."""
    by_id = {j["id"]: j for j in req["jobs"]}
    now = req["now"]
    records = []
    for key in req["order"]:
        job = by_id[key]
        start = max(now, job["release"])
        now = start + job["duration"]
        records.append({"id": key, "start": start, "finish": now})
    return records


def check_trace(req, records):
    """Interface/structural checks, deliberately not a hidden oracle correction."""
    if not isinstance(records, list) or len(records) != len(req["order"]):
        raise ValueError("one completion per requested job required")
    prev = req["now"]
    for key, row in zip(req["order"], records):
        if set(row) != {"id", "start", "finish"} or row["id"] != key:
            raise ValueError("trace schema or order mismatch")
        for field in ("start", "finish"):
            if isinstance(row[field], bool) or not isinstance(row[field], (int, float)) or not math.isfinite(row[field]):
                raise ValueError("nonfinite trace")
        if row["start"] < prev - 1e-9 or row["finish"] <= row["start"]:
            raise ValueError("time reversal, overlap, or nonpositive work")
        prev = row["finish"]


def trace_cost(jobs, records):
    by_id = {j["id"]: j for j in jobs}
    return sum(by_id[r["id"]]["weight"] * max(0.0, r["finish"] - by_id[r["id"]]["due"]) for r in records)


def values_from_traces(state, orders, traces):
    if len(orders) != len(traces):
        raise ValueError("prediction batch length mismatch")
    q = {a: math.inf for a in legal_actions(state)}
    jobs = {j["id"]: j for j in remaining(state)}
    for order, trace in zip(orders, traces):
        check_trace(request(state, order), trace)
        action = "start:" + order[0] if jobs[order[0]]["release"] <= state["now"] else "wait"
        q[action] = min(q[action], trace_cost(state["jobs"], trace))
    # Waiting advances only to the next release. It need not commit to choosing
    # that arriving job: add all continuations from the post-wait state elsewhere.
    return q


def query_requests(state):
    """One batch, including all continuations after an explicit wait."""
    orders = plans(state)
    requests = [request(state, p) for p in orders]
    wait_count = 0
    if "wait" in legal_actions(state):
        after = deepcopy(state)
        after["now"] = min(j["release"] for j in remaining(state) if j["release"] > state["now"])
        requests += [request(after, p) for p in orders]
        wait_count = len(orders)
    return orders, requests, wait_count


def interpret(state, orders, requests, traces, wait_count):
    if len(requests) != len(traces):
        raise ValueError("prediction batch length mismatch")
    q = values_from_traces(state, orders, traces[:len(orders)])
    if wait_count:
        costs = []
        for req, trace in zip(requests[len(orders):], traces[len(orders):]):
            check_trace(req, trace)
            costs.append(trace_cost(state["jobs"], trace))
        q["wait"] = min(costs)
    if any(not math.isfinite(v) or v < 0 for v in q.values()):
        raise ValueError("invalid action value")
    return q


def exact_values(state):
    orders, requests, n = query_requests(state)
    return interpret(state, orders, requests, [analytic(r) for r in requests], n)


def step(state, action):
    """Execute through the native reference DEVS model at idle boundaries."""
    from .reference import simulate, wait_until
    if action not in legal_actions(state):
        raise ValueError("illegal action")
    after = deepcopy(state)
    if action == "wait":
        target = min(j["release"] for j in remaining(state) if j["release"] > state["now"])
        after["now"] = wait_until(state["now"], target)
    else:
        trace = simulate(request(state, [action.split(":", 1)[1]]))
        after["now"] = trace[0]["finish"]
        after["completed"].extend(trace)
        after["cost"] += trace_cost(state["jobs"], trace)
    return after


def generated_case(seed, count=4):
    """Unfiltered cases: no rejection sampling for favorable model headroom."""
    rng = random.Random(seed)
    jobs = []
    for i in range(count):
        release = 0 if i == 0 else rng.randint(0, 8)
        duration = rng.randint(1, 7) / 2
        jobs.append({"id": chr(65+i), "release": release, "duration": duration,
                     "due": release + duration + rng.randint(0, 7), "weight": rng.choice([1, 2, 5, 10])})
    return jobs
