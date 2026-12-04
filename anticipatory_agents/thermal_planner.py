"""Action-conditioned prediction and finite-horizon planning from owned inputs.

No physical case, actual parameter function, sensor diagnostic, or private
process state enters this module. The forward equations are implemented here
independently of the physical transition. Public forecast weather is a declared
input, and q is the caller's owned estimate of retained heating contribution.
"""

from __future__ import annotations

from .thermal_cases import (CONTROL_LEVELS, integer, number, power_level,
                            temperature_metrics, validate_public_task)


def _parameters(temperature_c, heat_c, loss_rate, gain_c, rho):
    return (number(temperature_c, "temperature_c"), number(heat_c, "heat_c", 0, 5),
            number(loss_rate, "loss_rate", 0, .2), number(gain_c, "gain_c", 0, 3),
            number(rho, "rho", 0, .999))


def _forward(temperature, heat, power, outside, loss, gain, rho):
    next_heat = rho * heat + (1.0 - rho) * gain * power
    next_temperature = temperature + loss * (outside - temperature) + next_heat
    return next_temperature, next_heat


def predict_step(temperature_c, heat_c, power, *, loss_rate, gain_c, rho, outdoor_c):
    temperature, heat, loss, gain, retention = _parameters(temperature_c, heat_c, loss_rate, gain_c, rho)
    power = power_level(power)
    outside = number(outdoor_c, "outdoor_c")
    temperature, heat = _forward(temperature, heat, power, outside, loss, gain, retention)
    return {"temperature_c": temperature, "heat_c": heat}


def _forecast_row(task, step, temperature, heat, power):
    energy = task["heater_power_kw"] * power * task["minutes_per_step"] / 60.0
    return {"step": step, "return_step": step + 1, "power": power,
            "expected_temperature_c": temperature, "expected_heat_c": heat,
            "outdoor_c": task["outdoor_forecast_c"][step],
            "energy_kwh": energy, "electricity_cost": energy * task["tariff_per_kwh"][step],
            **temperature_metrics(task, step, temperature)}


def predict_sequence(task, temperature_c, heat_c, powers, *, start_step, loss_rate, gain_c):
    """Predict a FIXED command sequence, independent of action selection."""
    task = validate_public_task(task)
    integer(start_step, "start_step", 0, task["steps"])
    if not isinstance(powers, (list, tuple)) or len(powers) > task["steps"] - start_step:
        raise ValueError("powers must be a sequence within the remaining task")
    controls = [power_level(value) for value in powers]
    temperature, heat, loss, gain, rho = _parameters(temperature_c, heat_c, loss_rate, gain_c, task["rho"])
    rows = []
    for offset, power in enumerate(controls):
        step = start_step + offset
        temperature, heat = _forward(temperature, heat, power, task["outdoor_forecast_c"][step], loss, gain, rho)
        rows.append(_forecast_row(task, step, temperature, heat, power))
    return rows


def plan_thermal(task, temperature_c, heat_c, *, start_step, loss_rate, gain_c,
                 policy="anticipatory", horizon=6):
    """Choose controls under owned dynamics and explicit future schedule inputs.

    Anticipatory planning exhaustively evaluates every control sequence over up
    to six intervals by default. The score is lexicographic: total required-band
    violation degree-minutes, then electricity cost. The band metric suppresses
    deviations <= 1e-9 C. Exact score ties keep the first control sequence in
    lexicographic 0,0.5,1 order. There is no terminal-state value or optimality
    claim outside this finite horizon and supplied model.

    Thermostat planning prepares one command using the current interval's band,
    ignoring future bands, weather, and tariffs when selecting power. It still
    records the owned-model expectation for the selected command.
    """
    task = validate_public_task(task)
    integer(start_step, "start_step", 0, task["steps"])
    integer(horizon, "horizon", 1, 8)
    temperature, heat, loss, gain, rho = _parameters(temperature_c, heat_c, loss_rate, gain_c, task["rho"])
    if policy not in ("anticipatory", "thermostat"):
        raise ValueError("policy must be anticipatory or thermostat")
    length = min(horizon, task["steps"] - start_step)
    if policy == "thermostat":
        length = min(1, length)
    result = {"status": "complete" if not length else "planned", "policy": policy,
              "start_step": start_step, "horizon": length, "commands": [], "forecast": [],
              "initial_temperature_c": temperature, "initial_heat_estimate_c": heat,
              "model_parameters": {"loss_rate": loss, "gain_c": gain, "rho": rho},
              "control_levels": list(CONTROL_LEVELS),
              "predicted_comfort_violation_degree_minutes": 0.0,
              "predicted_occupied_violation_degree_minutes": 0.0,
              "predicted_electricity_cost": 0.0, "predicted_energy_kwh": 0.0,
              "score": [0.0, 0.0], "solver_calls": int(bool(length)),
              "solver_evaluations": 0, "predicted_transitions": 0,
              "objective": "Total required-band degree-minutes, then electricity cost; no terminal value."}
    if not length:
        return result
    if policy == "thermostat":
        occupied = task["occupied"][start_step]
        band = task["occupied_band_c"] if occupied else task["unoccupied_band_c"]
        threshold = sum(band) / 2.0 if occupied else band[0]
        power = 1.0 if temperature < threshold else 0.0
        chosen = predict_sequence(task, temperature, heat, [power], start_step=start_step,
                                  loss_rate=loss, gain_c=gain)
        result["solver_evaluations"] = result["predicted_transitions"] = 1
    else:
        best_score = None
        chosen = None
        path = []

        def visit(offset, current_t, current_q, violation, cost):
            nonlocal best_score, chosen
            if offset == length:
                result["solver_evaluations"] += 1
                score = (violation, cost)
                if best_score is None or score < best_score:
                    best_score = score
                    chosen = list(path)
                return
            step = start_step + offset
            for power in CONTROL_LEVELS:
                next_t, next_q = _forward(current_t, current_q, power,
                    task["outdoor_forecast_c"][step], loss, gain, rho)
                row = _forecast_row(task, step, next_t, next_q, power)
                result["predicted_transitions"] += 1
                path.append(row)
                visit(offset + 1, next_t, next_q,
                      violation + row["comfort_violation_degree_minutes"], cost + row["electricity_cost"])
                path.pop()

        visit(0, temperature, heat, 0.0, 0.0)
    result["forecast"] = chosen
    result["commands"] = [{key: row[key] for key in (
        "step", "power", "expected_temperature_c", "expected_heat_c")} for row in chosen]
    for field, row_field in (
        ("predicted_comfort_violation_degree_minutes", "comfort_violation_degree_minutes"),
        ("predicted_occupied_violation_degree_minutes", "occupied_violation_degree_minutes"),
        ("predicted_electricity_cost", "electricity_cost"),
        ("predicted_energy_kwh", "energy_kwh"),
    ):
        result[field] = sum(row[row_field] for row in chosen)
    result["score"] = [result["predicted_comfort_violation_degree_minutes"], result["predicted_electricity_cost"]]
    return result
