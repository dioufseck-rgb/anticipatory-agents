"""Forecast-conditioned facility planning with an explicit execution model.

Only supplied demand forecasts, job states and the caller's *expected*
command pipeline enter this module. The true adapter queue and future demand
are unavailable here. Binding pending pulses are predicted independently of
the simulator, then a continuous LP plans the controllable suffix. Five actual
optimization stages express service priorities before energy cost.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import linprog

from .facility_world import FacilityConfig
from .energy_world import tariff


LOCK_TOLERANCE = 1e-8
FEASIBILITY_TOLERANCE = 1e-9
REPLAY_TOLERANCE = 2e-6
COMPLETION_TOLERANCE = 1e-7
IDLE_COMMAND = {"battery_kw": 0.0, "jobs": {}}


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def _number(value, name, minimum=0.0, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except (ValueError, OverflowError) as error:
        raise ValueError(f"{name} must be finite") from error
    if not math.isfinite(result) or result < minimum or (maximum is not None and result > maximum):
        raise ValueError(f"{name} is outside its finite permitted range")
    return result


def _integer(value, name, minimum=0, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{name} must be an integer in its permitted range")
    return value


def _job_states(jobs, start_hour):
    if not isinstance(jobs, (list, tuple)) or len(jobs) > 12:
        raise ValueError("jobs must be a sequence containing at most twelve job states")
    required = {"id", "release_hour", "deadline_hour", "energy_kwh", "max_power_kw",
                "remaining_kwh", "completed_at", "deadline_shortfall_kwh"}
    result, ids = [], set()
    for original in jobs:
        if not isinstance(original, dict) or set(original) != required:
            raise ValueError("Each job must contain exactly the documented state fields")
        job = copy.deepcopy(original)
        name = job["id"]
        if not isinstance(name, str) or not name or name in ids:
            raise ValueError("Job identifiers must be nonempty and unique")
        ids.add(name)
        release = _integer(job["release_hour"], "release_hour")
        deadline = _integer(job["deadline_hour"], "deadline_hour", minimum=release + 1)
        energy = _number(job["energy_kwh"], "energy_kwh", minimum=1e-12)
        job["max_power_kw"] = _number(job["max_power_kw"], "max_power_kw", minimum=1e-12)
        job["remaining_kwh"] = _number(job["remaining_kwh"], "remaining_kwh", maximum=energy)
        if job["completed_at"] is not None:
            _integer(job["completed_at"], "completed_at", minimum=release, maximum=start_hour)
            if job["remaining_kwh"] > COMPLETION_TOLERANCE:
                raise ValueError("A completed job cannot retain material work")
        if job["deadline_shortfall_kwh"] is not None:
            _number(job["deadline_shortfall_kwh"], "deadline_shortfall_kwh", maximum=energy)
            if deadline > start_hour:
                raise ValueError("An unelapsed deadline cannot already have a shortfall record")
        elif deadline <= start_hour:
            raise ValueError("An elapsed deadline requires its immutable shortfall record")
        result.append(job)
    return result


def _command(command, known_ids, config):
    if not isinstance(command, dict) or set(command) != {"battery_kw", "jobs"}:
        raise ValueError("A command needs exactly battery_kw and jobs")
    battery = _number(command["battery_kw"], "battery_kw", -config.battery_power_kw,
                      config.battery_power_kw)
    service = command["jobs"]
    if not isinstance(service, dict) or any(key not in known_ids for key in service):
        raise ValueError("Command service must name supplied jobs")
    requests = {key: _number(value, "job service", maximum=config.service_power_kw)
                for key, value in service.items()}
    if sum(requests.values()) > config.service_power_kw + COMPLETION_TOLERANCE:
        raise ValueError("The command exceeds shared service power")
    return {"battery_kw": battery, "jobs": requests}


def _pipeline(start_hour, horizon, delay, expected_pending, known_ids, config):
    if expected_pending is None:
        expected_pending = []
    if not isinstance(expected_pending, (list, tuple)) or len(expected_pending) > 48:
        raise ValueError("expected_pending must contain at most 48 command records")
    pending, delivery_slots, seen = [], {}, set()
    previous_delivery = start_hour - 1
    for original in expected_pending:
        if not isinstance(original, dict) or set(original) != {"id", "command", "expected_delivery_hour"}:
            raise ValueError("Pending records need id, command and expected_delivery_hour")
        name = original["id"]
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError("Pending command identifiers must be nonempty and unique")
        seen.add(name)
        earliest = _integer(original["expected_delivery_hour"], "expected_delivery_hour")
        delivery = max(start_hour, earliest, previous_delivery + 1)
        item = {"id": name, "command": _command(original["command"], known_ids, config),
                "expected_delivery_hour": delivery}
        pending.append(item)
        delivery_slots[delivery] = {"kind": "pending", "pending_id": name,
                                    "command": item["command"]}
        previous_delivery = delivery
    schedule = []
    for issue in range(start_hour, start_hour + horizon):
        delivery = max(issue + delay, previous_delivery + 1)
        item = {"issue_hour": issue, "expected_delivery_hour": delivery,
                "command": copy.deepcopy(IDLE_COMMAND)}
        schedule.append(item)
        delivery_slots[delivery] = {"kind": "new", "issue_hour": issue,
                                    "schedule_index": len(schedule) - 1}
        previous_delivery = delivery
    return pending, schedule, delivery_slots


def _predict_hour(load, command, jobs, soc, hour, config, calendar_origin):
    """Independent accounting for a commanded hourly pulse; no world call."""
    after_jobs = copy.deepcopy(jobs)
    before_remaining = {job["id"]: job["remaining_kwh"] for job in jobs}
    eligible = {}
    for job in after_jobs:
        request = command["jobs"].get(job["id"], 0.0)
        eligible[job["id"]] = (min(request, job["remaining_kwh"], job["max_power_kw"])
                               if job["release_hour"] <= hour else 0.0)
    discharge = min(max(0.0, -command["battery_kw"]), config.battery_power_kw,
                    soc * config.discharge_efficiency, load + sum(eligible.values()))
    background = min(load, config.grid_hard_limit_kw + discharge)
    headroom = max(0.0, config.grid_hard_limit_kw + discharge - background)
    service_left = config.service_power_kw
    service = {job["id"]: 0.0 for job in after_jobs}
    for job in sorted(after_jobs, key=lambda j: (j["deadline_hour"], j["release_hour"], j["id"])):
        amount = min(eligible[job["id"]], headroom, service_left)
        service[job["id"]] = amount
        headroom -= amount
        service_left -= amount
        job["remaining_kwh"] = max(0.0, job["remaining_kwh"] - amount)
    served = sum(service.values())
    discharge = min(discharge, background + served)
    charge = min(max(0.0, command["battery_kw"]), config.battery_power_kw,
                 max(0.0, config.capacity_kwh - soc) / config.charge_efficiency,
                 max(0.0, config.grid_hard_limit_kw - background - served))
    end_soc = min(config.capacity_kwh, max(0.0, soc + config.charge_efficiency * charge
                                         - discharge / config.discharge_efficiency))
    grid = max(0.0, background + served + charge - discharge)
    price = tariff((calendar_origin + hour) % 24)
    energy_cost = price * grid
    exceedance = max(0.0, grid - config.grid_soft_limit_kw)
    exceedance_cost = config.exceedance_price * exceedance
    throughput_cost = config.throughput_price * (charge + discharge)
    deadline_events = []
    late_area = 0.0
    for job in after_jobs:
        if job["release_hour"] <= hour and job["remaining_kwh"] <= COMPLETION_TOLERANCE and job["completed_at"] is None:
            job["completed_at"] = hour + 1
        if job["deadline_hour"] == hour + 1 and job["deadline_shortfall_kwh"] is None:
            job["deadline_shortfall_kwh"] = job["remaining_kwh"]
            deadline_events.append({"job_id": job["id"], "deadline_hour": hour + 1,
                                    "shortfall_kwh": job["remaining_kwh"]})
        if hour >= job["deadline_hour"]:
            late_area += 0.5 * (before_remaining[job["id"]] + job["remaining_kwh"])
    return {"hour": hour, "calendar_hour": (calendar_origin + hour) % 24,
            "base_demand_kwh": load, "background_served_kwh": background,
            "background_unserved_kwh": max(0.0, load - background),
            "job_service_kwh": service, "job_service_total_kwh": served,
            "soc_before": soc, "soc_after": end_soc, "ac_charge_kwh": charge,
            "ac_discharge_kwh": discharge, "grid_import_kwh": grid, "tariff": price,
            "exceedance_kwh": exceedance, "energy_cost": energy_cost,
            "exceedance_cost": exceedance_cost, "throughput_cost": throughput_cost,
            "total_cost": energy_cost + exceedance_cost + throughput_cost,
            "late_backlog_kwh_hours": late_area, "deadline_events": deadline_events,
            "jobs_after": after_jobs,
            "energy_balance_residual_kwh": grid + discharge - background - served - charge}


def _optimize_suffix(loads, jobs, soc, start_hour, config, calendar_origin):
    horizon = len(loads)
    bounds, indices = [], {}
    def add(key, low, high):
        indices[key] = len(bounds)
        bounds.append((low, high))
    for t, load in enumerate(loads):
        add(("charge", t), 0, config.battery_power_kw)
        add(("discharge", t), 0, config.battery_power_kw)
        add(("grid", t), 0, config.grid_hard_limit_kw)
        add(("unserved", t), 0, load)
        add(("excess", t), 0, None)
        add(("soc", t), 0, config.capacity_kwh)
        for j, job in enumerate(jobs):
            maximum = min(config.service_power_kw, job["max_power_kw"])
            if start_hour + t < job["release_hour"]:
                maximum = 0
            add(("service", j, t), 0, maximum)
            add(("remaining", j, t), 0, job["remaining_kwh"])
    count = len(bounds)
    equations, rhs, inequalities, upper = [], [], [], []
    def vector(items):
        row = np.zeros(count, dtype=float)
        for key, value in items:
            row[indices[key]] += value
        return row
    for t, load in enumerate(loads):
        balance = [(("grid", t), 1), (("discharge", t), 1), (("unserved", t), 1),
                   (("charge", t), -1)]
        balance += [(("service", j, t), -1) for j in range(len(jobs))]
        equations.append(vector(balance)); rhs.append(load)
        energy = [(("soc", t), 1), (("charge", t), -config.charge_efficiency),
                  (("discharge", t), 1 / config.discharge_efficiency)]
        if t:
            energy.append((("soc", t-1), -1))
        equations.append(vector(energy)); rhs.append(0 if t else soc)
        for j, job in enumerate(jobs):
            work = [(("remaining", j, t), 1), (("service", j, t), 1)]
            if t:
                work.append((("remaining", j, t-1), -1))
            equations.append(vector(work)); rhs.append(0 if t else job["remaining_kwh"])
        inequalities.append(vector([(("charge", t), 1), (("discharge", t), 1)]))
        upper.append(config.battery_power_kw)
        inequalities.append(vector([(("grid", t), 1), (("excess", t), -1)]))
        upper.append(config.grid_soft_limit_kw)
        if jobs:
            inequalities.append(vector([(("service", j, t), 1) for j in range(len(jobs))]))
            upper.append(config.service_power_kw)
    objectives = []
    objectives.append(("background_unserved_kwh", vector([(("unserved", t), 1) for t in range(horizon)]), 0.0))
    deadline = []
    for j, job in enumerate(jobs):
        t = job["deadline_hour"] - start_hour - 1
        if 0 <= t < horizon:
            deadline.append((("remaining", j, t), 1))
    objectives.append(("new_deadline_shortfall_kwh", vector(deadline), 0.0))
    late, constant = [], 0.0
    for j, job in enumerate(jobs):
        for t in range(horizon):
            if start_hour + t >= job["deadline_hour"]:
                late.append((("remaining", j, t), .5))
                if t:
                    late.append((("remaining", j, t-1), .5))
                else:
                    constant += .5 * job["remaining_kwh"]
    objectives.append(("late_backlog_kwh_hours", vector(late), constant))
    objectives.append(("end_backlog_kwh", vector([(("remaining", j, horizon-1), 1) for j in range(len(jobs))]), 0.0))
    monetary = []
    for t in range(horizon):
        monetary += [(("grid", t), tariff((calendar_origin + start_hour + t) % 24)),
                     (("excess", t), config.exceedance_price),
                     (("charge", t), config.throughput_price), (("discharge", t), config.throughput_price)]
    monetary.append((("soc", horizon-1), -config.terminal_credit_rate))
    objectives.append(("energy_cost_less_final_inventory", vector(monetary), 0.0))
    solution, stages, calls = None, [], 0
    for name, objective, offset in objectives:
        if not np.any(objective):
            stages.append({"name": name, "skipped_constant_objective": True,
                           "optimum": offset, "constant_offset": offset})
            continue
        result = linprog(objective, A_ub=np.asarray(inequalities), b_ub=np.asarray(upper),
                         A_eq=np.asarray(equations), b_eq=np.asarray(rhs), bounds=bounds,
                         method="highs-ds", options={"presolve": True,
                             "primal_feasibility_tolerance": FEASIBILITY_TOLERANCE,
                             "dual_feasibility_tolerance": FEASIBILITY_TOLERANCE})
        calls += 1
        if not result.success or result.x is None or not np.isfinite(result.x).all():
            raise ValueError(f"Facility planner stage {name} failed: {result.message}")
        solution = result.x
        optimum = float(objective @ solution)
        stages.append({"name": name, "skipped_constant_objective": False,
                       "optimum": optimum + offset, "constant_offset": offset,
                       "solver_status": int(result.status)})
        inequalities.append(objective.copy())
        upper.append(optimum + LOCK_TOLERANCE)
    commands, target_rows = [], []
    for t in range(horizon):
        charge = max(0.0, float(solution[indices[("charge", t)]]))
        discharge = max(0.0, float(solution[indices[("discharge", t)]]))
        if min(charge, discharge) > REPLAY_TOLERANCE:
            raise RuntimeError("LP requested simultaneous material charging and discharging")
        command = {"battery_kw": min(config.battery_power_kw,
                    max(-config.battery_power_kw, charge-discharge)), "jobs": {}}
        for j, job in enumerate(jobs):
            amount = max(0.0, float(solution[indices[("service", j, t)]]))
            if amount > 1e-12:
                command["jobs"][job["id"]] = amount
        total_service = sum(command["jobs"].values())
        if total_service > config.service_power_kw:
            if total_service > config.service_power_kw + COMPLETION_TOLERANCE:
                raise RuntimeError("LP materially exceeded the shared service limit")
            command["jobs"] = {name: value * config.service_power_kw / total_service
                               for name, value in command["jobs"].items()}
        commands.append(command)
        target_rows.append({"soc_after": float(solution[indices[("soc", t)]]),
                            "grid_import_kwh": float(solution[indices[("grid", t)]]),
                            "background_unserved_kwh": float(solution[indices[("unserved", t)]]),
                            "remaining": {job["id"]: float(solution[indices[("remaining", j, t)]])
                                          for j, job in enumerate(jobs)}})
    return commands, target_rows, stages, calls


def plan_facility(forecast, jobs, start_soc, *, start_hour,
                  execution_delay_hours=0, expected_pending=None, config=None,
                  calendar_start_hour=0):
    """Plan hourly pulses using the supplied world and execution assumptions.

    ``calendar_start_hour`` is the hour of day at simulation hour zero. Causal
    callers must supply only released jobs. An explicitly privileged physical
    relaxation may supply known future-release jobs; their service is bounded
    to zero before release and their presence is declared in the identity.
    ``expected_pending`` is an ordered FIFO
    list of caller-estimated commitments, never the simulator's private queue.
    Its estimated delivery hours are serialized before new commands. A belief
    that delivery takes one hour creates an initial idle interval when the
    expected pipeline is empty. Accepted pending commands cannot be optimized
    away. Every issue slot is retained, even when its predicted delivery is
    beyond the finite horizon; such unused commands are explicitly idle.
    """
    config = FacilityConfig() if config is None else config
    if not isinstance(config, FacilityConfig):
        raise ValueError("config must be a FacilityConfig")
    config = FacilityConfig(**config.to_dict())
    if not isinstance(forecast, (list, tuple)) or not 1 <= len(forecast) <= 24:
        raise ValueError("forecast must contain one through twenty-four hourly loads")
    loads = [_number(value, "forecast load") for value in forecast]
    initial_soc = _number(start_soc, "start_soc", maximum=config.capacity_kwh)
    start = _integer(start_hour, "start_hour")
    delay = _integer(execution_delay_hours, "execution_delay_hours", maximum=1)
    calendar_origin = _integer(calendar_start_hour, "calendar_start_hour", maximum=23)
    initial_jobs = _job_states(jobs, start)
    pending, schedule, delivery = _pipeline(start, len(loads), delay, expected_pending,
                                            {job["id"] for job in initial_jobs}, config)
    first_new = schedule[0]["expected_delivery_hour"]
    prefix = min(len(loads), max(0, first_new - start))
    current_jobs, soc, hourly = copy.deepcopy(initial_jobs), initial_soc, []
    for t in range(prefix):
        hour = start + t
        slot = delivery.get(hour, {"kind": "idle", "command": IDLE_COMMAND})
        row = _predict_hour(loads[t], slot["command"], current_jobs, soc, hour, config, calendar_origin)
        row["delivery_source"] = {key: value for key, value in slot.items() if key != "command"}
        row["command"] = copy.deepcopy(slot["command"])
        hourly.append(row); current_jobs, soc = row["jobs_after"], row["soc_after"]
    stages, calls = [], 0
    if prefix < len(loads):
        commands, target, stages, calls = _optimize_suffix(loads[prefix:], current_jobs, soc,
                                                         start + prefix, config, calendar_origin)
        for relative, command in enumerate(commands):
            hour = start + prefix + relative
            slot = delivery[hour]
            if slot["kind"] != "new":
                raise RuntimeError("The expected pipeline is not a fixed prefix")
            schedule[slot["schedule_index"]]["command"] = copy.deepcopy(command)
            row = _predict_hour(loads[prefix + relative], command, current_jobs, soc,
                                hour, config, calendar_origin)
            expected = target[relative]
            mismatches = [key for key in ("soc_after", "grid_import_kwh", "background_unserved_kwh")
                          if abs(row[key] - expected[key]) > REPLAY_TOLERANCE]
            mismatches += ["job:" + job["id"] for job in row["jobs_after"]
                           if abs(job["remaining_kwh"] - expected["remaining"][job["id"]]) > REPLAY_TOLERANCE]
            if mismatches:
                raise RuntimeError("Optimized plan does not match independent dispatch: " + ", ".join(mismatches))
            row["delivery_source"] = {key: value for key, value in slot.items() if key != "command"}
            row["command"] = copy.deepcopy(command)
            hourly.append(row); current_jobs, soc = row["jobs_after"], row["soc_after"]
    totals = {key: sum(row[key] for row in hourly) for key in (
        "background_unserved_kwh", "job_service_total_kwh", "energy_cost", "exceedance_cost",
        "throughput_cost", "total_cost", "late_backlog_kwh_hours", "grid_import_kwh")}
    credit = config.terminal_credit_rate * (soc-initial_soc)
    summary = {**totals, "start_soc_kwh": initial_soc, "end_soc_kwh": soc,
               "terminal_credit_rate": config.terminal_credit_rate, "terminal_credit": credit,
               "adjusted_objective": totals["total_cost"] - credit,
               "end_backlog_kwh": sum(job["remaining_kwh"] for job in current_jobs),
               "deadline_shortfall_kwh": sum(job["deadline_shortfall_kwh"] or 0 for job in current_jobs),
               "new_deadline_shortfall_kwh": sum(item["shortfall_kwh"] for row in hourly for item in row["deadline_events"])}
    identity = {"planner": "facility_planner.lexicographic_lp.v0.6", "physical_config": config.to_dict(),
                "start_hour": start, "horizon_hours": len(loads), "start_soc_kwh": initial_soc,
                "execution_delay_hours": delay, "expected_pending": pending,
                "forecast_sha256": _digest(loads), "job_states_sha256": _digest(initial_jobs),
                "future_release_jobs_provided": [job["id"] for job in initial_jobs if job["release_hour"] > start],
                "calendar_origin_hour": calendar_origin, "terminal_reference_soc_kwh": initial_soc,
                "solver": "scipy.optimize.linprog/highs-ds", "scipy_version": scipy.__version__,
                "lexicographic_lock_tolerance": LOCK_TOLERANCE,
                "solver_feasibility_tolerance": FEASIBILITY_TOLERANCE,
                "planner_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    return {"issue_schedule": schedule, "predicted_hourly": hourly,
            "predicted_jobs": current_jobs,
            "predicted_completion_hours": {job["id"]: job["completed_at"] for job in current_jobs},
            "predicted_deadline_shortfalls": {job["id"]: job["deadline_shortfall_kwh"] for job in current_jobs},
            "summary": summary, "policy_identity": identity, "policy_hash": _digest(identity),
            "solver_calls": calls, "solver_stages": stages,
            "fixed_prefix_hours": prefix, "forecast": loads,
            "optimality_scope": "Continuous finite-horizon LP with five lexicographic priorities, conditioned on supplied forecasts, job states and expected command delivery; any supplied future releases are declared in policy_identity, and there is no claim of optimality under unknown future observations.",
            "priority_order": ["background_unserved_kwh", "new_deadline_shortfall_kwh",
                               "late_backlog_kwh_hours", "end_backlog_kwh", "energy_cost_less_final_inventory"]}
