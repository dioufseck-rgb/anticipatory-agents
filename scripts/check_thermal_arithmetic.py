#!/usr/bin/env python3
"""Independent arithmetic audit: no imports from the simulator or planner.

Recompute recorded transitions, measurement values, command-conditioned model
forecasts, scores and commitment hashes from explicit JSON data. This is a
cross-implementation check of the declared toy equations, not empirical physics
validation. A shared mistaken equation specification would not be detected.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path


TOLERANCE = 1e-9


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check_state(state, reported_summary=None):
    issues = []
    comparisons = 0
    maximum_error = 0.0

    def check(label, actual, expected):
        nonlocal comparisons, maximum_error
        comparisons += 1
        numeric = (isinstance(expected, (float, int)) and not isinstance(expected, bool)
                   and isinstance(actual, (float, int)) and not isinstance(actual, bool))
        if numeric:
            error = abs(actual - expected)
            if math.isfinite(error):
                maximum_error = max(maximum_error, error)
            matched = math.isfinite(error) and error <= TOLERANCE
        else:
            matched = actual == expected
        if not matched:
            issues.append({"field": label, "actual": actual, "expected": expected})

    case, task = state["case"], state["task"]
    physical = case["physical"]
    temperature = task["initial_temperature_c"]
    heat = physical["initial_heat_c"]
    totals = {key: 0.0 for key in (
        "comfort_violation_degree_minutes", "occupied_violation_degree_minutes",
        "unoccupied_violation_degree_minutes", "energy_kwh", "electricity_cost")}
    worlds = {row["id"]: row for row in state["world_models"]}
    executions = {row["id"]: row for row in state["execution_models"]}
    plans = {row["id"]: row for row in state["plans"]}
    observations = state["observations"]
    commands = state["issued_commands"]
    expectations = state["expectations"]
    histories = state["physical_history"]
    check("commands.count", len(commands), len(observations))
    check("expectations.count", len(expectations), len(observations))
    check("physical_history.count", len(histories), len(observations))
    check("clock", state["clock"], len(observations))
    measured = {}
    current_errors, prepared_errors, controller_errors = [], [], []
    occupied_count = occupied_in_band = 0

    for step, obs in enumerate(observations):
        command, expectation, history = commands[step], expectations[step], histories[step]
        check(f"observation[{step}].step", obs["step"], step)
        check(f"command[{step}].step", command["step"], step)
        check(f"expectation[{step}].step", expectation["step"], step)
        check(f"command[{step}].power", command["power"], obs["power"])
        check(f"command[{step}].allowed", command["power"] in (0, .5, 1), True)
        changed = step >= physical["change_step"]
        loss = (physical["changed_loss_rate"] if changed and case["scenario"] in ("loss", "both")
                else physical["loss_rate"])
        gain = (physical["changed_gain_c"] if changed and case["scenario"] in ("heater", "both")
                else physical["gain_c"])
        outside, power, rho = physical["outdoor_actual_c"][step], command["power"], task["rho"]
        new_heat = rho * heat + (1 - rho) * gain * power
        new_temperature = temperature + loss * (outside - temperature) + new_heat
        occupied = task["occupied"][step]
        band = task["occupied_band_c"] if occupied else task["unoccupied_band_c"]
        deviation = max(band[0] - new_temperature, new_temperature - band[1], 0)
        if deviation <= 1e-9:
            deviation = 0.0
        violation = deviation * task["minutes_per_step"]
        energy = task["heater_power_kw"] * power * task["minutes_per_step"] / 60
        values = {"temperature_before_c": temperature, "temperature_after_c": new_temperature,
                  "outdoor_c": outside, "occupied": occupied, "active_band_c": band,
                  "within_band": deviation == 0, "return_step": step + 1,
                  "comfort_violation_degree_minutes": violation,
                  "occupied_violation_degree_minutes": violation if occupied else 0.0,
                  "unoccupied_violation_degree_minutes": violation if not occupied else 0.0,
                  "energy_kwh": energy, "electricity_cost": energy * task["tariff_per_kwh"][step]}
        for key, value in values.items():
            check(f"observation[{step}].{key}", obs.get(key), value)
        for key in totals:
            totals[key] += values[key]
        for key, value in {"loss_rate": loss, "gain_c": gain, "heat_before_c": heat,
                           "heat_after_c": new_heat, "step": step}.items():
            check(f"physical_history[{step}].{key}", history.get(key), value)
        measured[step] = {"heat_before_c": heat, "heat_after_c": new_heat, **values,
                          "power": power, "rho": rho}
        world = worlds[expectation["world_model_id"]]
        execution = executions[expectation["execution_model_id"]]
        check(f"expectation[{step}].world_existed", world["created_at_step"] <= step, True)
        check(f"expectation[{step}].execution_existed", execution["created_at_step"] <= step, True)
        check(f"expectation[{step}].anchor_clock", 0 <= execution["reference_step"] <= step, True)
        owned_heat = execution["heat_state_c"]
        for prior in commands[execution["reference_step"]:step]:
            owned_heat = rho * owned_heat + (1 - rho) * execution["gain_c"] * prior["power"]
        predicted_heat = rho * owned_heat + (1 - rho) * execution["gain_c"] * power
        predicted_temperature = (temperature + world["loss_rate"] *
                                 (task["outdoor_forecast_c"][step] - temperature) + predicted_heat)
        for key, value in {"power": power, "temperature_before_c": temperature,
                           "estimated_heat_before_c": owned_heat,
                           "current_model_expected_heat_c": predicted_heat,
                           "current_model_expected_temperature_c": predicted_temperature}.items():
            check(f"expectation[{step}].{key}", expectation.get(key), value)
        commitment = {k: v for k, v in expectation.items() if k != "commitment_hash"}
        check(f"expectation[{step}].commitment_hash", expectation["commitment_hash"],
              hashlib.sha256(canonical(commitment).encode()).hexdigest())
        error = new_temperature - predicted_temperature
        current_errors.append(abs(error))
        check(f"observation[{step}].current_model_residual_c", obs["current_model_residual_c"], error)
        installed = plans[command["plan_id"]]
        prepared = next((row for row in installed["commands"] if row["step"] == step), None)
        if prepared is not None and prepared["power"] == power:
            check(f"expectation[{step}].prepared_expectation", expectation["prepared_expectation"], prepared)
            residual = new_temperature - prepared["expected_temperature_c"]
            prepared_errors.append(abs(residual))
            check(f"observation[{step}].prepared_plan_residual_c", obs["prepared_plan_residual_c"], residual)
        else:
            check(f"expectation[{step}].prepared_expectation", expectation["prepared_expectation"], None)
        prediction = expectation["controller_prediction"]
        if prediction is not None:
            residual = new_temperature - prediction["next_temperature_c"]
            controller_errors.append(abs(residual))
            check(f"observation[{step}].controller_residual_c", obs["controller_residual_c"], residual)
        else:
            check(f"observation[{step}].controller_residual_c", obs["controller_residual_c"], None)
        occupied_count += int(occupied)
        occupied_in_band += int(occupied and deviation == 0)
        temperature, heat = new_temperature, new_heat

    for diagnostic in state["diagnostics"]:
        for key in ("heat_before_c", "heat_after_c", "temperature_before_c", "temperature_after_c",
                    "outdoor_c", "power", "rho", "return_step"):
            check(diagnostic["id"] + "." + key, diagnostic[key], measured[diagnostic["step"]][key])
    check("final_temperature_c", state["temperature_c"], temperature)
    check("final_physical_heat_c", state["physical_heat_c"], heat)
    check("diagnostic_used", state["diagnostic_used"], len(state["diagnostics"]))
    check("plan_used", state["plan_used"], len(state["plans"]))
    check("revision_used", state["revision_used"],
          sum(event["decision"]["action"] == "revise_models" for event in state["events"]))
    for resource in ("diagnostic", "plan", "revision"):
        check(resource + "_budget_respected", state[resource + "_used"] <= state[resource + "_budget"], True)
    expected_summary = {**totals, "steps": len(observations),
                        "completed": len(observations) >= task["steps"],
                        "elapsed_minutes": len(observations) * task["minutes_per_step"],
                        "final_temperature_c": temperature, "occupied_intervals": occupied_count,
                        "occupied_intervals_within_band": occupied_in_band,
                        "current_model_prediction_mae_c": sum(current_errors) / len(current_errors) if current_errors else None,
                        "prepared_plan_prediction_mae_c": sum(prepared_errors) / len(prepared_errors) if prepared_errors else None,
                        "controller_prediction_mae_c": sum(controller_errors) / len(controller_errors) if controller_errors else None,
                        "controller_predictions_submitted": len(controller_errors)}
    if reported_summary is not None:
        for key, value in expected_summary.items():
            check("summary." + key, reported_summary.get(key), value)
    return {"matched": not issues, "comparisons": comparisons, "tolerance": TOLERANCE,
            "maximum_absolute_numeric_difference": maximum_error, "mismatches": issues,
            "intervals": len(observations), "recomputed_summary": expected_summary,
            "scope": "Independent recorded-input arithmetic, not empirical validation or a security audit."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args()
    result = check_state(json.loads(args.state.read_text()),
                         json.loads(args.summary.read_text()) if args.summary else None)
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(0 if result["matched"] else 1)
