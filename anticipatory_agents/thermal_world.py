"""Private synthetic thermal process with public temperature receipts.

q is a retained heating contribution in degrees C per simulation interval. Its
first-order response introduces memory: zero electrical input does not instantly
erase heat already delivered. This is a toy dynamical model, not a heat-balance
calibration for a real building.
"""

from __future__ import annotations

from .thermal_cases import integer, number, power_level, temperature_metrics, validate_case


def _parameters(case, step):
    physical = case["physical"]
    changed = step >= physical["change_step"]
    return {
        "loss_rate": (physical["changed_loss_rate"] if changed and case["scenario"] in ("loss", "both")
                      else physical["loss_rate"]),
        "gain_c": (physical["changed_gain_c"] if changed and case["scenario"] in ("heater", "both")
                   else physical["gain_c"]),
    }


def actual_parameters(case, step):
    """Evaluator-only lookup; ordinary planning must never call this function."""
    case = validate_case(case)
    integer(step, "step", 0, case["public"]["steps"] - 1)
    return _parameters(case, step)


def execute_step(case, *, step, temperature_c, heat_c, power):
    case = validate_case(case)
    task = case["public"]
    integer(step, "step", 0, task["steps"] - 1)
    temperature = number(temperature_c, "temperature_c")
    heat = number(heat_c, "heat_c", 0, 5)
    power = power_level(power)
    parameters = _parameters(case, step)
    outside = case["physical"]["outdoor_actual_c"][step]
    next_heat = task["rho"] * heat + (1.0 - task["rho"]) * parameters["gain_c"] * power
    next_temperature = temperature + parameters["loss_rate"] * (outside - temperature) + next_heat
    energy = task["heater_power_kw"] * power * task["minutes_per_step"] / 60.0
    observation = {
        "step": step, "return_step": step + 1,
        "temperature_before_c": temperature, "temperature_after_c": next_temperature,
        "outdoor_c": outside, "power": power,
        "energy_kwh": energy, "electricity_cost": energy * task["tariff_per_kwh"][step],
        **temperature_metrics(task, step, next_temperature),
    }
    private = {"step": step, **parameters, "heat_before_c": heat, "heat_after_c": next_heat}
    return {"temperature_c": next_temperature, "heat_c": next_heat,
            "observation": observation, "private": private}
