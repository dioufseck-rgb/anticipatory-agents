"""Small timed thermal world with pure forecast and actual event interpreters.

Time is simulated time. ``decision_latency`` is a declared model parameter,
not the measured wall-clock duration of an LLM call. The forecast builds an
event list; the actual interpreter schedules cooling only when a command is
issued. Neither function has access to files or controller state.
"""
from __future__ import annotations

import heapq
import math
from numbers import Real


ACTIONS = ("WAIT", "COOL_NORMAL", "COOL_FAST")
DEFAULT_WORLD = {
    "initial_temperature": 70,
    "heat_time": 10,
    "heat_delta": 15,
    "threshold": 80,
    "horizon": 15,
}
DEFAULT_SELF = {
    "decision_latency": 2,
    "normal_delay": 3,
    "fast_delay": 1,
    "cooling_amount": 10,
}
ACTION_COSTS = {"WAIT": 0, "COOL_NORMAL": 1, "COOL_FAST": 4}
UNSAFE_COST = 20


def _parameters(world, actor, action):
    if action not in ACTIONS:
        raise ValueError("unknown thermal action")
    for source, required in ((world, DEFAULT_WORLD), (actor, DEFAULT_SELF)):
        for key in required:
            value = source[key]
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                raise ValueError(f"{key} must be a finite number")
    for key in ("heat_time", "heat_delta", "horizon"):
        if world[key] < 0:
            raise ValueError(f"{key} must be nonnegative")
    for key in DEFAULT_SELF:
        if actor[key] < 0:
            raise ValueError(f"{key} must be nonnegative")
    if actor["decision_latency"] > world["horizon"]:
        raise ValueError("decision must finish within the observation horizon")
    if action == "WAIT":
        return None
    delay = actor["normal_delay"] if action == "COOL_NORMAL" else actor["fast_delay"]
    return actor["decision_latency"] + delay


def project(world_model, self_model, action):
    """Forecast a complete trajectory from supplied models only.

    Heat precedes cooling at a shared timestamp; an intermediate threshold
    crossing counts even when later cooling leaves a safe terminal state.
    A cooling completion beyond the horizon is scheduled but not observed.
    """
    completion = _parameters(world_model, self_model, action)
    schedule = [
        (0, 0, "planning_start", 0),
        (world_model["heat_time"], 1, "heat_pulse", world_model["heat_delta"]),
        (self_model["decision_latency"], 2, "command_issued", 0),
        (world_model["horizon"], 4, "horizon", 0),
    ]
    if completion is not None:
        schedule.append((completion, 3, "cooling_complete", -self_model["cooling_amount"]))
    temperature = world_model["initial_temperature"]
    peak = temperature
    events = []
    for time, _, event, delta in sorted(schedule):
        if time > world_model["horizon"]:
            continue
        temperature += delta
        peak = max(peak, temperature)
        events.append({"time": time, "event": event, "temperature": temperature})
    unsafe = peak > world_model["threshold"]
    return {
        "action": action,
        "events": events,
        "final_temperature": temperature,
        "peak_temperature": peak,
        "unsafe": unsafe,
        "action_cost": ACTION_COSTS[action],
        "total_loss": ACTION_COSTS[action] + UNSAFE_COST * unsafe,
        "completion_time": completion,
    }


def simulate(world_params, self_params, action):
    """Execute an independent event heap using the supplied actual parameters.

    The caller owns actual state and persists this returned receipt. The heat
    event is autonomous: it can execute before the command is issued. Cooling
    is inserted in the event queue only upon command issuance.
    """
    _parameters(world_params, self_params, action)
    temperature = world_params["initial_temperature"]
    peak = temperature
    events = [{"time": 0, "event": "planning_start", "temperature": temperature}]
    calendar = [
        (world_params["heat_time"], 1, "heat_pulse"),
        (self_params["decision_latency"], 2, "command_issued"),
        (world_params["horizon"], 4, "horizon"),
    ]
    heapq.heapify(calendar)
    completion = None
    while calendar:
        time, _, event = heapq.heappop(calendar)
        if time > world_params["horizon"]:
            break
        if event == "heat_pulse":
            temperature = temperature + world_params["heat_delta"]
        elif event == "command_issued" and action != "WAIT":
            delay_key = "normal_delay" if action == "COOL_NORMAL" else "fast_delay"
            completion = time + self_params[delay_key]
            heapq.heappush(calendar, (completion, 3, "cooling_complete"))
        elif event == "cooling_complete":
            temperature = temperature - self_params["cooling_amount"]
        peak = max(peak, temperature)
        events.append({"time": time, "event": event, "temperature": temperature})
    unsafe = peak > world_params["threshold"]
    action_cost = ACTION_COSTS[action]
    return {
        "action": action,
        "events": events,
        "final_temperature": temperature,
        "peak_temperature": peak,
        "unsafe": unsafe,
        "action_cost": action_cost,
        "total_loss": action_cost + (UNSAFE_COST if unsafe else 0),
        "completion_time": completion,
    }
