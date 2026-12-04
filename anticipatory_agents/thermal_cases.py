"""Declared synthetic room-control cases, with an explicit public/private split.

Numbers are toy simulation parameters, not calibrated building or human comfort
data. Schedule index i specifies the required temperature band AFTER interval i,
at clock i+1. Forecast weather is exact in the default pilot, but its private
realization remains a separate field to preserve the information boundary.
"""

from __future__ import annotations

import copy
import math


SCENARIOS = ("clean", "loss", "heater", "both")
CONTROL_LEVELS = (0.0, 0.5, 1.0)
NUMERICAL_TOLERANCE = 1e-9
PUBLIC_FIELDS = {
    "steps", "minutes_per_step", "initial_temperature_c", "initial_heat_estimate_c",
    "initial_loss_rate", "initial_gain_c", "rho", "heater_power_kw",
    "outdoor_forecast_c", "occupied", "occupied_band_c", "unoccupied_band_c",
    "tariff_per_kwh",
}
PHYSICAL_FIELDS = {
    "initial_heat_c", "outdoor_actual_c", "loss_rate", "gain_c", "change_step",
    "changed_loss_rate", "changed_gain_c",
}


def number(value, name, low=None, high=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be finite numeric data")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(name + " must be finite numeric data") from None
    if not math.isfinite(result) or (low is not None and result < low) or (high is not None and result > high):
        raise ValueError(name + " is outside its finite allowed range")
    return result


def integer(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{name} must be an integer from {low} through {high}")
    return value


def power_level(value):
    value = number(value, "power", 0, 1)
    if value not in CONTROL_LEVELS:
        raise ValueError("power must be 0, 0.5, or 1")
    return value


def _series(values, name, count, low=None, high=None):
    if not isinstance(values, (list, tuple)) or len(values) != count:
        raise ValueError(name + " must have one entry per interval")
    return [number(value, name, low, high) for value in values]


def validate_public_task(task):
    if not isinstance(task, dict) or set(task) != PUBLIC_FIELDS:
        raise ValueError("public thermal task has missing or unknown fields")
    result = copy.deepcopy(task)
    count = integer(task["steps"], "steps", 1, 96)
    result["steps"] = count
    result["minutes_per_step"] = integer(task["minutes_per_step"], "minutes_per_step", 1, 120)
    for key, low, high in (("initial_temperature_c", None, None),
                           ("initial_heat_estimate_c", 0, 5),
                           ("initial_loss_rate", 0, .2), ("initial_gain_c", 0, 3),
                           ("rho", 0, .999), ("heater_power_kw", .001, 20)):
        result[key] = number(task[key], key, low, high)
    result["outdoor_forecast_c"] = _series(task["outdoor_forecast_c"], "outdoor_forecast_c", count)
    result["tariff_per_kwh"] = _series(task["tariff_per_kwh"], "tariff_per_kwh", count, 0, 10)
    if (not isinstance(task["occupied"], (list, tuple)) or len(task["occupied"]) != count
            or any(type(value) is not bool for value in task["occupied"])):
        raise ValueError("occupied must contain one boolean per interval")
    result["occupied"] = list(task["occupied"])
    for key in ("occupied_band_c", "unoccupied_band_c"):
        values = task[key]
        if not isinstance(values, (list, tuple)) or len(values) != 2:
            raise ValueError(key + " must contain a lower and upper temperature")
        result[key] = [number(value, key) for value in values]
        if result[key][0] >= result[key][1]:
            raise ValueError(key + " must be an increasing band")
    return result


def validate_case(case):
    if not isinstance(case, dict) or not {"id", "scenario", "public", "physical"} <= set(case):
        raise ValueError("thermal case is missing required fields")
    if not isinstance(case["id"], str) or not case["id"].strip():
        raise ValueError("case id must be nonempty text")
    if case["scenario"] not in SCENARIOS:
        raise ValueError("unknown thermal scenario")
    result = copy.deepcopy(case)
    result["public"] = validate_public_task(case["public"])
    physical = case["physical"]
    if not isinstance(physical, dict) or not PHYSICAL_FIELDS <= set(physical):
        raise ValueError("physical thermal case is missing required fields")
    p = copy.deepcopy(physical)
    for key, high in (("initial_heat_c", 5), ("loss_rate", .2), ("gain_c", 3),
                       ("changed_loss_rate", .2), ("changed_gain_c", 3)):
        p[key] = number(physical[key], key, 0, high)
    p["change_step"] = integer(physical["change_step"], "change_step", 0, result["public"]["steps"])
    p["outdoor_actual_c"] = _series(physical["outdoor_actual_c"], "outdoor_actual_c", result["public"]["steps"])
    result["physical"] = p
    return result


def get_case(scenario="clean"):
    if scenario not in SCENARIOS:
        raise ValueError("unknown thermal scenario")
    weather = [8.0] * 6 + [7.0] * 6 + [6.0] * 6 + [7.0] * 6
    occupied = [3 <= step <= 9 or 13 <= step <= 23 for step in range(24)]
    case = {
        "id": "thermal-" + scenario, "scenario": scenario,
        "public": {
            "steps": 24, "minutes_per_step": 10, "initial_temperature_c": 17.0,
            "initial_heat_estimate_c": 0.0, "initial_loss_rate": .05,
            "initial_gain_c": 1.4, "rho": .5, "heater_power_kw": 2.0,
            "outdoor_forecast_c": weather, "occupied": occupied,
            "occupied_band_c": [19.0, 21.0], "unoccupied_band_c": [16.0, 23.0],
            "tariff_per_kwh": [.12] * 6 + [.30] * 6 + [.18] * 6 + [.25] * 6,
        },
        "physical": {
            "initial_heat_c": 0.0, "outdoor_actual_c": list(weather),
            "loss_rate": .05, "gain_c": 1.4, "change_step": 8,
            "changed_loss_rate": .075, "changed_gain_c": 1.05,
        },
    }
    return validate_case(case)


def public_task(case):
    """Detached public schedule and supplied initial estimates, never case identity."""
    return validate_case(case)["public"]


def temperature_metrics(task, step, temperature_c):
    """Score the declared POST-step band; all required bands share priority one."""
    occupied = task["occupied"][step]
    band = task["occupied_band_c"] if occupied else task["unoccupied_band_c"]
    deviation = max(band[0] - temperature_c, temperature_c - band[1], 0.0)
    if deviation <= NUMERICAL_TOLERANCE:
        deviation = 0.0
    violation = deviation * task["minutes_per_step"]
    return {"occupied": occupied, "active_band_c": list(band), "within_band": deviation == 0.0,
            "comfort_violation_degree_minutes": violation,
            "occupied_violation_degree_minutes": violation if occupied else 0.0,
            "unoccupied_violation_degree_minutes": violation if not occupied else 0.0}
