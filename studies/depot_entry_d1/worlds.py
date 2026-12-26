"""Private, offline D1 depot fixtures; never put this module in an agent packet.

These are separate questions about work classes at one fictional depot, not a
validated coupled depot model. The references are supplied engineering controls,
not agents. A recurrence or queueing calculation can equal their predictions.
"""
from copy import deepcopy
from math import ceil, inf, isclose
from random import Random
from statistics import mean
from time import perf_counter

from pypdevs.DEVS import AtomicDEVS
from pypdevs.simulator import Simulator


# Development criteria fixed in source before the first diagnostic run. CPU time
# is reported, never turned into an invented monetary simulation penalty.
GATES = {
    "Q1": {"max_operating_gap": 1e-9, "positive_extra_work": True},
    "Q3": {"minimum_relative_gain": .05, "minimum_better_fraction": .5},
    "Q4": {"max_operating_gap": 1e-9, "positive_extra_work": True},
    "Q5": {"minimum_relative_gain": .05, "minimum_better_fraction": .5},
}


class DepotQueue(AtomicDEVS):
    """Autonomous parallel-DEVS FCFS queue with non-preemptive service.

    State: clock, arrival cursor, waiting FIFO, active work and completions.
    ta: time to next arrival, active completion or shift start. Every change of
    queue/resource ownership happens in intTransition. At ties: completions,
    arrivals (identifier order), then dispatch (worker order). No external input
    ports: staffing is the fixed intervention at initialization; output is empty.
    A job starts only if it can finish inside its worker's declared shift.
    """
    def __init__(self, jobs, calendars):
        super().__init__("depot_service_queue")
        self.jobs = {j["job"]: deepcopy(j) for j in jobs}
        if len(self.jobs) != len(jobs) or any(j["duration"] <= 0 or j["arrival"] < 0 for j in jobs):
            raise ValueError("invalid jobs")
        self.calendars = {w: sorted(tuple(v) for v in intervals) for w, intervals in calendars.items()}
        if not self.calendars or any(a < 0 or b <= a for v in self.calendars.values() for a, b in v):
            raise ValueError("invalid calendars")
        if any(v[i][1] > v[i+1][0] for v in self.calendars.values() for i in range(len(v)-1)):
            raise ValueError("overlapping worker shifts")
        self.arrivals = sorted((j["arrival"], j["job"]) for j in jobs)
        self.state = dict(now=0., cursor=0, queue=[], active={}, done={}, events=[],
                          started=False, finished=False, transitions=0)

    def timeAdvance(self):
        s = self.state
        if s["finished"]:
            return inf
        if not s["started"]:
            return 0.
        times = [v["end"] for v in s["active"].values()]
        if s["cursor"] < len(self.arrivals):
            times.append(self.arrivals[s["cursor"]][0])
        times.extend(a for intervals in self.calendars.values() for a, _ in intervals if a > s["now"])
        return min(times)-s["now"] if times else inf

    def outputFnc(self):
        return {}

    def intTransition(self):
        s = self.state
        s["now"] += self.timeAdvance()
        s["started"] = True
        s["transitions"] += 1
        t = s["now"]
        for worker in sorted(list(s["active"])):
            work = s["active"][worker]
            if isclose(work["end"], t, abs_tol=1e-10):
                s["done"][work["job"]] = t
                s["events"].append(dict(at=t, event="finished", job=work["job"], worker=worker))
                del s["active"][worker]
        while s["cursor"] < len(self.arrivals) and self.arrivals[s["cursor"]][0] <= t:
            at, job = self.arrivals[s["cursor"]]
            s["events"].append(dict(at=at, event="received", job=job))
            s["queue"].append(job)
            s["cursor"] += 1
        for worker in sorted(self.calendars):
            if worker in s["active"] or not s["queue"]:
                continue
            job = s["queue"][0]
            duration = self.jobs[job]["duration"]
            if any(a <= t and t+duration <= b+1e-10 for a, b in self.calendars[worker]):
                s["queue"].pop(0)
                s["active"][worker] = dict(job=job, end=t+duration)
                s["events"].append(dict(at=t, event="started", job=job, worker=worker))
        s["finished"] = len(s["done"]) == len(self.jobs)
        if not s["finished"] and self.timeAdvance() == inf:
            s["finished"] = True  # Finite schedule exhausted; unfinished stays explicit.
        return s


def queue_native(jobs, calendars):
    root = DepotQueue(jobs, calendars)
    sim = Simulator(root)
    sim.setClassicDEVS(False)
    sim.loglevel = None
    sim.setTerminationCondition(lambda clock, model: model.state["finished"])
    sim.simulate()
    return deepcopy(root.state)


def queue_calendar(jobs, calendars):
    """Independent reservation recurrence for the equal-duration fixtures.

    It assigns each FCFS job to the worker with the earliest feasible start;
    no DEVS classes/transitions are called. Equal job durations make the global
    FIFO and reservation views equivalent; heterogeneous service is rejected.
    """
    if len({j["duration"] for j in jobs}) > 1:
        raise ValueError("independent check supports equal-duration jobs only")
    ready = {w: 0. for w in calendars}
    done = {}
    starts = {}
    for job in sorted(jobs, key=lambda j: (j["arrival"], j["job"])):
        options = []
        for w, intervals in calendars.items():
            for a, b in sorted(intervals):
                start = max(job["arrival"], ready[w], a)
                if start + job["duration"] <= b+1e-10:
                    options.append((start, w))
                    break
        if not options:
            break
        start, worker = min(options)
        ready[worker] = start + job["duration"]
        starts[job["job"]] = start
        done[job["job"]] = ready[worker]
    return dict(done=done, starts=starts)


def backlog_trajectory(case, action, *, omit_feedback=False):
    """Monthly stock/flow world. Units are standard maintenance work packages.

    Revisit work = rate * opening backlog. New due work and revisits enter before
    the month's capacity is applied. Deferral buys no capacity in months 1--3.
    Costs: purchased capacity, unfinished workload each month, generated revisit
    work, and terminal backlog. This aggregate world is DTSS, not DEVS.
    """
    if action not in ("retain_plan", "defer_quarter"):
        raise ValueError("unknown maintenance action")
    p = case["private"]
    opening = p["initial_backlog"]
    rows = []
    rate = 0. if omit_feedback else p["revisit_rate"]
    cost = 0.
    for i, incoming in enumerate(p["monthly_due_work"], 1):
        capacity = 0. if action == "defer_quarter" and i <= 3 else p["monthly_capacity"]
        revisit = rate*opening
        completed = min(opening+incoming+revisit, capacity)
        closing = opening+incoming+revisit-completed
        period_cost = (capacity*p["staff_cost"] + closing*p["holding_cost"] +
                       revisit*p["revisit_cost"])
        rows.append(dict(month=i, opening=opening, scheduled_work=incoming,
                         revisit_work=revisit, capacity=capacity, completed=completed,
                         closing=closing, period_cost=period_cost))
        cost += period_cost
        opening = closing
    cost += opening*p["terminal_cost"]
    return dict(rows=rows, final_backlog=opening, cost=cost, transitions=len(rows))


def backlog_independent(case, action):
    """Independent direct recurrence and cost vector; no trajectory calls."""
    p = case["private"]
    b = p["initial_backlog"]
    stock = [b]
    capacities = [0. if action == "defer_quarter" and t < 3 else p["monthly_capacity"] for t in range(12)]
    for d, c in zip(p["monthly_due_work"], capacities):
        stock.append(max(0., (1+p["revisit_rate"])*stock[-1] + d - c))
    cost = (sum(capacities)*p["staff_cost"] + sum(stock[1:])*p["holding_cost"] +
            sum(stock[:-1])*p["revisit_rate"]*p["revisit_cost"] + stock[-1]*p["terminal_cost"])
    return dict(final_backlog=stock[-1], cost=cost)


def filter_order(case):
    p = case["private"]
    shortfall = max(0, p["services"]*p["filters_per_service"] + p["reserve"] - p["usable_stock"])
    return ceil(shortfall/p["pack_size"])*p["pack_size"]


def filter_loss(case, quantity):
    p = case["private"]
    remaining = p["usable_stock"] + quantity - p["services"]*p["filters_per_service"] - p["reserve"]
    return quantity*p["unit_price"] + max(0, -remaining)*p["shortage_price"]


def filter_inventory_rollout(case, quantity):
    p = case["private"]
    stock = p["usable_stock"]+quantity
    for _ in range(p["services"]):
        stock -= p["filters_per_service"]
    return dict(cost=quantity*p["unit_price"]+max(0, p["reserve"]-stock)*p["shortage_price"],
                final_stock=stock, transitions=p["services"])


def question_cases(question, count=12, seed=925120):
    """Fixed synthetic development grid, not selected after observed outcomes."""
    if question not in ("Q1", "Q3", "Q4", "Q5") or count < 1:
        raise ValueError("question/count")
    g = Random(seed + int(question[1:])*1000)
    cases = []
    for i in range(count):
        p = {}
        if question == "Q1":
            p = dict(services=g.randint(16, 40), filters_per_service=g.choice([2, 3, 4]),
                     reserve=g.choice([6, 12]), usable_stock=g.randint(0, 35), pack_size=6,
                     unit_price=3, shortage_price=100)
        elif question == "Q3":
            p = dict(initial_backlog=g.choice([0., 1., 2.]),
                     monthly_due_work=[float(g.choice([9, 10, 11])) for _ in range(12)],
                     monthly_capacity=float(g.choice([12, 13])),
                     revisit_rate=[.10, .15, .20][i % 3],
                     staff_cost=2., holding_cost=.05, revisit_cost=1., terminal_cost=.5)
        else:
            jobs = []
            if question == "Q4":
                n = g.choice([4, 5, 6])
                duration = g.choice([.5, 1.])
                for k in range(n):
                    t = float(k)
                    jobs.append(dict(job=f"R{k+1:02d}", arrival=t, duration=duration,
                                     due=t+2, weight=10.))
                calendars = {"day": [[0., 8.], [24., 32.]]}
                added = {"night": [[8., 16.], [32., 40.]]}
                p = dict(jobs=jobs, calendars=calendars, added_calendars=added,
                         shift_price=40., period=24., average_capacity=8.,
                         choices=["day_only", "add_night"], unfinished_price=1000.)
            else:
                n = g.choice([7, 8, 9])
                duration = g.choice([.75, 1.])
                for k in range(n):
                    t = (k % 3)*.125
                    jobs.append(dict(job=f"C{k+1:02d}", arrival=t, duration=duration,
                                     due=t+3.25, weight=10.))
                p = dict(jobs=jobs, calendars={"duty": [[0., 12.]]},
                         added_calendars={"cover": [[0., 12.]]}, shift_price=24.,
                         period=12., average_capacity=12.,
                         choices=["current_cover", "reserve_peak_cover"], unfinished_price=1000.)
        cases.append(dict(question=question, case_id=f"{question}-{i:03d}", private=p,
                          development_only=True))
    return cases


def queue_loss(case, result, action):
    p = case["private"]
    return (p["shift_price"] if action == p["choices"][1] else 0.) + sum(
        j["weight"]*max(0., result["done"].get(j["job"], p["period"])-j["due"]) +
        (p["unfinished_price"] if j["job"] not in result["done"] else 0.) for j in p["jobs"])


def queue_options(case):
    p = case["private"]
    result = {}
    for action in p["choices"]:
        calendars = deepcopy(p["calendars"])
        if action == p["choices"][1]:
            calendars.update(deepcopy(p["added_calendars"]))
        begin = perf_counter()
        native = queue_native(p["jobs"], calendars)
        native_seconds = perf_counter()-begin
        independent = queue_calendar(p["jobs"], calendars)
        same_ids = set(native["done"]) == set(independent["done"])
        error = max([abs(native["done"][j]-independent["done"][j]) for j in native["done"]], default=0.) if same_ids else inf
        result[action] = dict(native=native, independent=independent,
                              cost=queue_loss(case, native, action), independent_error=error,
                              native_cpu_seconds=native_seconds)
    return result


def evaluate_case(case):
    """Supplied-reference diagnostic; choices freeze before their true scoring."""
    q = case["question"]
    p = case["private"]
    independent_error = 0.
    if q == "Q1":
        start = perf_counter()
        simple = filter_order(case)
        simple_seconds = perf_counter()-start
        quantities = list(range(0, p["services"]*p["filters_per_service"]+p["reserve"]+p["pack_size"], p["pack_size"]))
        start = perf_counter()
        forecasts = {n: filter_inventory_rollout(case, n) for n in quantities}
        model = min(quantities, key=lambda n: (forecasts[n]["cost"], n))
        model_seconds = perf_counter()-start
        costs = {n: filter_loss(case, n) for n in quantities}
        independent_error = max(abs(costs[n]-forecasts[n]["cost"]) for n in quantities)
        calls = len(quantities)
        transitions = sum(v["transitions"] for v in forecasts.values())
        details = dict(simple_rule="net requirement rounded to supplier pack", parameter_uncertainty=False)
    elif q == "Q3":
        options = ["retain_plan", "defer_quarter"]
        start = perf_counter()
        linear = {a: backlog_trajectory(case, a, omit_feedback=True) for a in options}
        simple = min(options, key=lambda a: (linear[a]["cost"], options.index(a)))
        simple_seconds = perf_counter()-start
        start = perf_counter()
        forecasts = {a: backlog_trajectory(case, a) for a in options}
        model = min(options, key=lambda a: (forecasts[a]["cost"], options.index(a)))
        model_seconds = perf_counter()-start
        costs = {a: backlog_independent(case, a)["cost"] for a in options}
        independent_error = max(abs(costs[a]-forecasts[a]["cost"]) for a in options)
        calls = len(options)
        transitions = sum(v["transitions"] for v in forecasts.values())
        details = dict(simple_rule="monthly stock balance omitting backlog-driven revisit work",
                       defer_forecast_linear=linear["defer_quarter"]["final_backlog"],
                       defer_forecast_full=forecasts["defer_quarter"]["final_backlog"],
                       all_forecasts=forecasts,
                       warning="Tests a missing feedback mechanism; direct recurrence equals this simulation.")
    else:
        start = perf_counter()
        load = sum(j["duration"] for j in p["jobs"])/p["average_capacity"]
        simple = p["choices"][0] if load <= 1 else p["choices"][1]
        simple_seconds = perf_counter()-start
        forecasts = queue_options(case)
        start = perf_counter()
        model = min(p["choices"], key=lambda a: (forecasts[a]["cost"], p["choices"].index(a)))
        model_seconds = perf_counter()-start + sum(v["native_cpu_seconds"] for v in forecasts.values())
        costs = {a: queue_loss(case, forecasts[a]["independent"], a) for a in p["choices"]}
        independent_error = max(v["independent_error"] for v in forecasts.values())
        calls = len(p["choices"])
        transitions = sum(v["native"]["transitions"] for v in forecasts.values())
        details = dict(simple_rule="total standard work divided by available period capacity",
                       average_utilization=load,
                       option_completions={a: v["native"]["done"] for a, v in forecasts.items()},
                       warning="A queueing calculation may match the supplied DEVS reference.")
    return dict(question=q, case_id=case["case_id"], simple_action=simple,
                model_action=model, simple_cost=costs[simple], model_cost=costs[model],
                all_action_costs=costs, gain=costs[simple]-costs[model],
                simple_cpu_seconds=simple_seconds, model_cpu_seconds=model_seconds,
                forecast_calls=calls, model_transitions=transitions,
                independent_error=independent_error, details=details, api_calls=0,
                scope="supplied-reference offline diagnostic, not an agent result")


def summarize(question, rows):
    simple = mean(r["simple_cost"] for r in rows)
    model = mean(r["model_cost"] for r in rows)
    better = sum(r["gain"] > 1e-9 for r in rows)
    ties = sum(abs(r["gain"]) <= 1e-9 for r in rows)
    relative = (simple-model)/simple if simple > 1e-9 else None
    criterion = GATES[question]
    if question in ("Q1", "Q4"):
        passed = (max(abs(r["gain"]) for r in rows) <= criterion["max_operating_gap"] and
                  all(r["model_transitions"] > 0 for r in rows))
    else:
        passed = relative is not None and relative >= criterion["minimum_relative_gain"] and better/len(rows) >= criterion["minimum_better_fraction"]
    return dict(question=question, cases=len(rows), simple_mean_cost=simple,
                model_mean_cost=model, relative_gain=relative, better=better,
                ties=ties, worse=len(rows)-better-ties, criterion=criterion,
                gate_pass=passed, independent_checks_pass=all(r["independent_error"] < 1e-8 for r in rows),
                simple_cpu_seconds=sum(r["simple_cpu_seconds"] for r in rows),
                model_cpu_seconds=sum(r["model_cpu_seconds"] for r in rows),
                model_transitions=sum(r["model_transitions"] for r in rows),
                interpretation="Development contrast against the named comparator only; no formalism-necessity claim.")


def negative_control(case):
    """Declared controls outside the primary gate; no observed-result selection."""
    control = deepcopy(case)
    control["case_id"] += "-control"
    if case["question"] == "Q3":
        control["private"]["revisit_rate"] = 0.
        control["control"] = "no_backlog_revisit_feedback"
    elif case["question"] == "Q5":
        p = control["private"]
        for k, j in enumerate(p["jobs"]):
            j["arrival"] = k*p["period"]/len(p["jobs"])
            j["due"] = j["arrival"]+3.25
        control["control"] = "same_total_work_evenly_spaced"
    else:
        raise ValueError("negative control only defined for Q3/Q5")
    return control


def control_cases(count=12, seed=925120):
    return [negative_control(case) for q in ("Q3", "Q5")
            for case in question_cases(q, count=count, seed=seed)]


def operating_evidence(case):
    """Plausible observed records and principal's explicit norm, no evaluator keys.

    Known norms are supplied to remove preference inference as a confound. No
    correct action, predicted answer, latent rate or method name is exported.
    """
    q = case["question"]
    p = case["private"]
    if q == "Q1":
        return dict(work_area="scheduled servicing stores",
                    procedure="Every scheduled service consumes the filters on its job sheet. Supplier orders must be whole packs.",
                    job_sheet=dict(scheduled_services=p["services"], filters_per_service=p["filters_per_service"]),
                    stock_record=dict(usable_filters=p["usable_stock"], required_closing_reserve=p["reserve"]),
                    supplier=dict(pack_size=p["pack_size"], price_per_filter=p["unit_price"]),
                    norm=dict(objective="Purchase expense plus shortfall charge at the end of the service programme.",
                              shortfall_charge_per_filter=p["shortage_price"]))
    if q == "Q3":
        # Historical months contain different backlogs/capacities, enough to make
        # a revisit pattern observable within this synthetic family. These are
        # records, not disclosure of a coefficient or of next-year forecasts.
        history = []
        b = 5.
        for t in range(18):
            scheduled = float([9, 11, 10][t % 3])
            capacity = float([12, 6, 8, 14, 16, 12][t % 6])
            revisit = b*p["revisit_rate"]
            completed = min(capacity, b+scheduled+revisit)
            closing = b+scheduled+revisit-completed
            history.append(dict(month=t-17, opening_work=b, newly_scheduled_work=scheduled,
                                reopened_work=revisit, available_capacity=capacity,
                                finished_work=completed, closing_work=closing))
            b = closing
        return dict(work_area="annual maintenance programme", records=history,
                    records_scope="Archived programme before the most recent annual reconciliation. The current register is authoritative for the new planning year.",
                    reconciliation_record=dict(prior_open_work=b,
                                               newly_logged_work=max(0., p["initial_backlog"]-b),
                                               closed_work=max(0., b-p["initial_backlog"]),
                                               current_open_work=p["initial_backlog"]),
                    procedure="Unfinished maintenance stays open. Additional work orders may be raised after follow-up visits. The annual plan can be retained, or its first three months postponed without buying catch-up capacity.",
                    current_register=dict(open_work=p["initial_backlog"], due_by_month=p["monthly_due_work"],
                                          contracted_capacity_per_month=p["monthly_capacity"]),
                    norm=dict(objective="Minimize purchased capacity cost, monthly open-work cost, reopened-work cost, and year-end open-work cost.",
                              capacity_unit_price=p["staff_cost"], monthly_open_unit_price=p["holding_cost"],
                              reopened_unit_price=p["revisit_cost"], year_end_open_unit_price=p["terminal_cost"]))
    # A distinct completed shift: fewer jobs, different identifiers and arrival
    # offsets. Never copy target outcomes into the operating-evidence packet.
    prior_jobs = []
    for k, job in enumerate(p["jobs"][:-1]):
        row = deepcopy(job)
        row["job"] = f"H{k+1:02d}"
        row["arrival"] = job["arrival"] + .25
        row["due"] = row["arrival"]+2.75
        prior_jobs.append(row)
    history = queue_calendar(prior_jobs, p["calendars"])
    records = [dict(job=j["job"], received=j["arrival"], work_started=history["starts"].get(j["job"]),
                    work_finished=history["done"].get(j["job"]), promised_by=j["due"])
               for j in prior_jobs]
    return dict(work_area="routine fleet service" if q == "Q4" else "unscheduled corrective service",
                procedure="One worker serves one train at a time, in order received. Started work finishes before the worker leaves. No work starts if it cannot finish within the shift.",
                previous_shift_records=records,
                planned_or_expected_jobs=deepcopy(p["jobs"]),
                roster=deepcopy(p["calendars"]), optional_cover=deepcopy(p["added_calendars"]),
                norm=dict(objective="Cost of additional cover plus weighted hours after each promised completion; unfinished jobs have a separate charge.",
                          cover_charge=p["shift_price"], unfinished_charge=p["unfinished_price"]))
