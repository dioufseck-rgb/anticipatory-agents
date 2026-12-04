"""Independent hourly facility physics and an immutable command-delivery queue.

Commands are one-hour AC-power/service pulses, not held setpoints. The world
does not import a forecaster or planner. Background load has dispatch priority,
followed by requested job service in deadline order, then battery charging.
The adapter belongs to the declared agent boundary; facility physics does not.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass
import math

from .energy_world import tariff


NUMERICAL_TOLERANCE = 1e-7
JOB_SPEC_FIELDS = {"id", "release_hour", "deadline_hour", "energy_kwh", "max_power_kw"}
JOB_STATE_FIELDS = JOB_SPEC_FIELDS | {"remaining_kwh", "completed_at", "deadline_shortfall_kwh"}


def _number(value, name, *, minimum=None, maximum=None, tolerance=0.0):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        value = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(f"{name} must be finite") from error
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if minimum is not None and value < minimum - tolerance:
        raise ValueError(f"{name} must be at least {minimum}")
    if maximum is not None and value > maximum + tolerance:
        raise ValueError(f"{name} must be at most {maximum}")
    if minimum is not None:
        value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value


def _integer(value, name, *, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer at least {minimum}")
    return value


def _identifier(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise ValueError(f"{name} must be nonempty text of at most100 characters")
    return value


@dataclass(frozen=True)
class FacilityConfig:
    capacity_kwh: float = 4.0
    initial_soc_kwh: float = 2.0
    battery_power_kw: float = 1.0
    charge_efficiency: float = 0.95
    discharge_efficiency: float = 0.95
    grid_hard_limit_kw: float = 1.8
    grid_soft_limit_kw: float = 1.2
    exceedance_price: float = 0.75
    throughput_price: float = 0.01
    service_power_kw: float = 1.0
    terminal_credit_rate: float = 0.171

    def __post_init__(self):
        capacity = _number(self.capacity_kwh, "capacity_kwh", minimum=1e-9)
        _number(self.initial_soc_kwh, "initial_soc_kwh", minimum=0, maximum=capacity)
        _number(self.battery_power_kw, "battery_power_kw", minimum=1e-9)
        _number(self.charge_efficiency, "charge_efficiency", minimum=1e-9, maximum=1)
        _number(self.discharge_efficiency, "discharge_efficiency", minimum=1e-9, maximum=1)
        hard = _number(self.grid_hard_limit_kw, "grid_hard_limit_kw", minimum=0)
        _number(self.grid_soft_limit_kw, "grid_soft_limit_kw", minimum=0, maximum=hard)
        _number(self.exceedance_price, "exceedance_price", minimum=0)
        _number(self.throughput_price, "throughput_price", minimum=0)
        _number(self.service_power_kw, "service_power_kw", minimum=1e-9)
        _number(self.terminal_credit_rate, "terminal_credit_rate", minimum=0)

    def to_dict(self):
        return asdict(self)


def _config(config):
    if config is None:
        return FacilityConfig()
    if not isinstance(config, FacilityConfig):
        raise ValueError("config must be a FacilityConfig or None")
    return config


def default_job_specs():
    """Predeclared mandatory work:18kWh on a1kW shared service resource."""
    return [
        {"id": "job-A", "release_hour": 0, "deadline_hour": 8, "energy_kwh": 5.0, "max_power_kw": 1.0},
        {"id": "job-B", "release_hour": 4, "deadline_hour": 14, "energy_kwh": 6.0, "max_power_kw": 1.0},
        {"id": "job-C", "release_hour": 10, "deadline_hour": 22, "energy_kwh": 7.0, "max_power_kw": 1.0},
    ]


def _validate_specs(specs):
    if not isinstance(specs, (list, tuple)):
        raise ValueError("job specs must be a list or tuple")
    result, ids = [], set()
    for spec in specs:
        if not isinstance(spec, dict) or set(spec) != JOB_SPEC_FIELDS:
            raise ValueError("job specs must contain exactly the documented fields")
        identifier = _identifier(spec["id"], "job id")
        if identifier in ids:
            raise ValueError("job ids must be unique")
        ids.add(identifier)
        release = _integer(spec["release_hour"], "release_hour")
        deadline = _integer(spec["deadline_hour"], "deadline_hour", minimum=release + 1)
        result.append({"id": identifier, "release_hour": release, "deadline_hour": deadline,
                       "energy_kwh": _number(spec["energy_kwh"], "energy_kwh", minimum=1e-9),
                       "max_power_kw": _number(spec["max_power_kw"], "max_power_kw", minimum=1e-9)})
    return result


def new_jobs(specs=None):
    return [{**spec, "remaining_kwh": spec["energy_kwh"], "completed_at": None,
             "deadline_shortfall_kwh": None}
            for spec in _validate_specs(default_job_specs() if specs is None else specs)]


def _jobs(jobs):
    if not isinstance(jobs, (list, tuple)):
        raise ValueError("jobs must be a list or tuple")
    if any(not isinstance(job, dict) or set(job) != JOB_STATE_FIELDS for job in jobs):
        raise ValueError("job states must contain exactly the documented fields")
    specifications = _validate_specs([{key: job[key] for key in JOB_SPEC_FIELDS} for job in jobs])
    result = []
    for job, specification in zip(jobs, specifications):
        remaining = _number(job["remaining_kwh"], "remaining_kwh", minimum=0,
                            maximum=specification["energy_kwh"], tolerance=NUMERICAL_TOLERANCE)
        completed = job["completed_at"]
        if completed is not None:
            _integer(completed, "completed_at", minimum=specification["release_hour"])
            if remaining > NUMERICAL_TOLERANCE:
                raise ValueError("a completed job cannot have remaining work")
        shortfall = job["deadline_shortfall_kwh"]
        if shortfall is not None:
            shortfall = _number(shortfall, "deadline_shortfall_kwh", minimum=0,
                                maximum=specification["energy_kwh"], tolerance=NUMERICAL_TOLERANCE)
        result.append({**specification, "remaining_kwh": remaining, "completed_at": completed,
                       "deadline_shortfall_kwh": shortfall})
    return result


def normalize_command(command, *, config=None, job_ids=None):
    """Validate an hourly pulse and absorb only roundoff-sized bound excesses."""
    config = _config(config)
    if not isinstance(command, dict) or set(command) != {"battery_kw", "jobs"}:
        raise ValueError("command must contain exactly battery_kw and jobs")
    battery = _number(command["battery_kw"], "battery_kw", minimum=-config.battery_power_kw,
                      maximum=config.battery_power_kw, tolerance=NUMERICAL_TOLERANCE)
    if not isinstance(command["jobs"], dict):
        raise ValueError("command jobs must be a dictionary")
    services = {}
    for identifier, amount in command["jobs"].items():
        _identifier(identifier, "command job id")
        if job_ids is not None and identifier not in job_ids:
            raise ValueError("command references an unknown job id")
        services[identifier] = _number(amount, "requested job service", minimum=0,
                                      maximum=config.service_power_kw, tolerance=NUMERICAL_TOLERANCE)
    total = sum(services.values())
    if total > config.service_power_kw + NUMERICAL_TOLERANCE:
        raise ValueError("requested job service exceeds shared service power")
    if total > config.service_power_kw:
        ratio = config.service_power_kw / total
        services = {identifier: value * ratio for identifier, value in services.items()}
    return {"battery_kw": battery, "jobs": services}


def idle_command():
    return {"battery_kw": 0.0, "jobs": {}}


def execute_hour(base_demand_kwh, command, jobs, soc, hour, config=None, calendar_hour=None):
    """Execute one physical interval without forecasting or modifying inputs.

    Deadline d is scored at boundary d, after interval[d-1,d). Later service
    does not change that snapshot. Late backlog integrates the average of the
    before/after remaining work during intervals starting at or after deadline.
    A supplied calendar_hour is the local source hour0..23 for this interval;
    otherwise the relative hour modulo24 sets the unchanged tariff.
    """
    config = _config(config)
    hour = _integer(hour, "hour")
    calendar = hour % 24 if calendar_hour is None else calendar_hour
    price = tariff(calendar)
    base = _number(base_demand_kwh, "base_demand_kwh", minimum=0)
    before_soc = _number(soc, "soc", minimum=0, maximum=config.capacity_kwh,
                         tolerance=NUMERICAL_TOLERANCE)
    work = _jobs(jobs)
    command = normalize_command(command, config=config, job_ids={job["id"] for job in work})
    before_remaining = {job["id"]: job["remaining_kwh"] for job in work}
    eligible = {
        job["id"]: min(command["jobs"].get(job["id"], 0.0), job["max_power_kw"], job["remaining_kwh"])
        if job["release_hour"] <= hour else 0.0
        for job in work
    }
    requested_discharge = max(0.0, -command["battery_kw"])
    discharge = min(requested_discharge, config.battery_power_kw,
                    before_soc * config.discharge_efficiency, base + sum(eligible.values()))
    available = config.grid_hard_limit_kw + discharge
    background_served = min(base, available)
    background_unserved = max(0.0, base - background_served)
    headroom = max(0.0, available - background_served)
    service_remaining = config.service_power_kw
    delivered = {job["id"]: 0.0 for job in work}
    for job in sorted(work, key=lambda j: (j["deadline_hour"], j["release_hour"], j["id"])):
        amount = min(eligible[job["id"]], headroom, service_remaining)
        delivered[job["id"]] = amount
        job["remaining_kwh"] = max(0.0, job["remaining_kwh"] - amount)
        headroom = max(0.0, headroom - amount)
        service_remaining = max(0.0, service_remaining - amount)
    service = sum(delivered.values())
    # No export, including when unreleased or already-complete jobs reject work.
    discharge = min(discharge, background_served + service)
    charge = min(max(0.0, command["battery_kw"]), config.battery_power_kw,
                 (config.capacity_kwh - before_soc) / config.charge_efficiency,
                 max(0.0, config.grid_hard_limit_kw - background_served - service))
    after_soc = before_soc + charge * config.charge_efficiency - discharge / config.discharge_efficiency
    after_soc = min(config.capacity_kwh, max(0.0, after_soc))
    grid = max(0.0, background_served + service + charge - discharge)
    deadline_events, completed = [], []
    for job in work:
        if job["release_hour"] <= hour and job["remaining_kwh"] <= NUMERICAL_TOLERANCE and job["completed_at"] is None:
            job["completed_at"] = hour + 1
            completed.append(job["id"])
        if hour + 1 == job["deadline_hour"] and job["deadline_shortfall_kwh"] is None:
            job["deadline_shortfall_kwh"] = job["remaining_kwh"]
            deadline_events.append({"job_id": job["id"], "deadline_hour": job["deadline_hour"],
                                    "shortfall_kwh": job["remaining_kwh"],
                                    "missed": job["remaining_kwh"] > NUMERICAL_TOLERANCE})
    late_backlog = sum(0.5 * (before_remaining[job["id"]] + job["remaining_kwh"])
                       for job in work if hour >= job["deadline_hour"])
    energy_cost = price * grid
    exceedance = max(0.0, grid - config.grid_soft_limit_kw)
    exceedance_cost = config.exceedance_price * exceedance
    throughput_cost = config.throughput_price * (charge + discharge)
    return {
        "hour": hour, "calendar_hour": calendar, "interval_end_hour": hour + 1,
        "base_demand_kwh": base, "background_served_kwh": background_served,
        "background_unserved_kwh": background_unserved,
        "requested_command": copy.deepcopy(command), "eligible_job_requests_kwh": eligible,
        "job_service_kwh": delivered, "job_service_total_kwh": service,
        "job_service_curtailed_kwh": max(0.0, sum(eligible.values()) - service),
        "soc_before": before_soc, "soc_after": after_soc,
        "ac_charge_kwh": charge, "ac_discharge_kwh": discharge,
        "grid_import_kwh": grid, "grid_hard_limit_kw": config.grid_hard_limit_kw,
        "tariff": price, "exceedance_kwh": exceedance,
        "energy_cost": energy_cost, "exceedance_cost": exceedance_cost,
        "throughput_cost": throughput_cost,
        "total_cost": energy_cost + exceedance_cost + throughput_cost,
        "late_backlog_kwh_hours": late_backlog, "deadline_events": deadline_events,
        "completed_jobs": completed, "jobs_after": work,
        "energy_balance_residual_kwh": grid + discharge - background_served - service - charge,
        "soc_balance_residual_kwh": after_soc - before_soc - charge * config.charge_efficiency + discharge / config.discharge_efficiency,
    }


def new_adapter():
    return {"schema": "facility-adapter-v0.6", "queue": [], "accepted": [],
            "receipts": [], "last_tick": None}


def _adapter(adapter):
    required = {"schema", "queue", "accepted", "receipts", "last_tick"}
    if not isinstance(adapter, dict) or set(adapter) != required or adapter["schema"] != "facility-adapter-v0.6":
        raise ValueError("invalid adapter state")
    if any(not isinstance(adapter[key], list) for key in ("queue", "accepted", "receipts")):
        raise ValueError("adapter ledgers must be lists")
    if adapter["last_tick"] is not None:
        _integer(adapter["last_tick"], "last_tick")
    return copy.deepcopy(adapter)


def accept_command(adapter, command, issued_at, delay_hours, command_id, plan_id, *, config=None):
    """Accept one immutable pulse; its ready time is fixed at acceptance.

    Acceptance does not imply delivery. Later changes of adapter delay or plan
    identity cannot change an accepted pulse. Multiple acceptances in an hour
    are allowed, but delivery is FIFO and limited to one pulse per interval.
    """
    updated = _adapter(adapter)
    issued_at = _integer(issued_at, "issued_at")
    if isinstance(delay_hours, bool) or not isinstance(delay_hours, int) or delay_hours not in (0, 1):
        raise ValueError("delay_hours must be0 or1")
    command_id = _identifier(command_id, "command_id")
    if plan_id is not None:
        _identifier(plan_id, "plan_id")
    if updated["last_tick"] is not None and issued_at <= updated["last_tick"]:
        raise ValueError("accept commands before ticking their issue interval")
    if updated["accepted"] and issued_at < updated["accepted"][-1]["accepted_at"]:
        raise ValueError("command acceptance times must be nondecreasing")
    if any(row["command_id"] == command_id for row in updated["accepted"]):
        raise ValueError("command_id must be unique")
    record = {"command_id": command_id, "plan_id": plan_id,
              "accepted_at": issued_at, "ready_at": issued_at + delay_hours,
              "command": normalize_command(command, config=config)}
    updated["queue"].append(copy.deepcopy(record))
    updated["accepted"].append(copy.deepcopy(record))
    return updated, copy.deepcopy(record)


def tick_adapter(adapter, hour):
    """Deliver at most the oldest due pulse, once per increasing hour."""
    updated = _adapter(adapter)
    hour = _integer(hour, "hour")
    if updated["last_tick"] is not None and hour <= updated["last_tick"]:
        raise ValueError("adapter ticks must use strictly increasing hours")
    updated["last_tick"] = hour
    if not updated["queue"] or updated["queue"][0]["ready_at"] > hour:
        return updated, None
    accepted = updated["queue"].pop(0)
    delivered = {**accepted, "delivered_at": hour}
    updated["receipts"].append(copy.deepcopy(delivered))
    return updated, copy.deepcopy(delivered)
