"""Declared numerical comparisons for the trace-driven battery experiment.

Except for the explicitly labeled perfect-forecast reference, each decision uses
only observations before its day-ahead origin. Actual battery charge carries
between days. Every forecast-driven method uses the same numerical planner.
"""

from __future__ import annotations

from datetime import datetime
import math
import statistics

from .energy_models import canonical_expression, evaluate_model, forecast
from .energy_planner import plan_day
from .energy_world import EnergyConfig, simulate_day


ADAPTIVE_CANDIDATES = (
    "lag24", "lag168", "mean3", "mean7", "mean14", "0.5 * lag24 + 0.5 * lag168",
)
TERMINAL_CREDIT_RATE = 0.18 * 0.95
STRATEGIES = (
    ("no_battery", "No battery"),
    ("tariff_rule", "Fixed tariff rule"),
    ("constant_forecast", "Constant forecast + common planner"),
    ("lag24", "Previous-day forecast + common planner"),
    ("lag168", "Previous-week forecast + common planner"),
    ("mean7", "Seven-day same-hour mean + common planner"),
    ("adaptive_validation", "Rolling-validation selection + common planner"),
    ("perfect_forecast_reference", "Perfect-forecast retrospective reference"),
)


def _tariff_rule_actions(start_soc: float, config: EnergyConfig, start_hour: int) -> list[float]:
    """Fixed schedule using known time and charge, never future demand.

    Cheap hours charge toward capacity. Expensive hours discharge toward the
    declared 2-kWh terminal reserve. Low actual demand can reduce discharge at
    execution and leave additional stored energy; no further correction occurs.
    """
    planned_soc = start_soc
    actions = []
    for offset in range(24):
        hour = (start_hour + offset) % 24
        if 0 <= hour <= 5:
            action = min(config.capacity_kwh - planned_soc,
                         config.power_kw * config.charge_efficiency)
        elif 17 <= hour <= 20:
            action = -min(max(0.0, planned_soc - config.terminal_soc_kwh),
                          config.power_kw / config.discharge_efficiency)
        else:
            action = 0.0
        actions.append(action)
        planned_soc += action
    return actions


def _candidate_summary(record: dict) -> dict:
    return {key: record[key] for key in (
        "expression", "expression_hash", "history_cutoff", "history_count",
        "origin_start", "origin_end", "validation_end_index_exclusive",
        "validation_days", "fold_count", "mae", "rmse", "bias", "peak_mae",
    )}


def run_baselines(rows: list[dict], days: int = 14, start_origin: int = 504) -> list[dict]:
    """Run eight fixed comparisons on a common, consecutive evaluation period.

    The returned daily records contain forecasts, actions and actual execution.
    Adaptive selection minimizes seven-day rolling-validation MAE, with the
    canonical expression as a deterministic tie-breaker. Validation artifacts
    state the actual observation cutoff and fold boundaries.

    Terminal inventory is credited at a fixed 0.171 cost units per stored kWh
    relative to initial charge. This is an explicit accounting convention, not
    an observed resale price. The perfect-forecast reference uses the same
    daily SoC-grid planner; it is not a global or continuous-control optimum.
    """
    if not isinstance(rows, (list, tuple)):
        raise ValueError("rows must be a list of hourly observations")
    if isinstance(days, bool) or not isinstance(days, int) or days < 1:
        raise ValueError("days must be a positive integer")
    if (isinstance(start_origin, bool) or not isinstance(start_origin, int)
            or start_origin < 21 * 24 or start_origin % 24):
        raise ValueError("start_origin must be a complete-day boundary after 21 warmup days")
    if start_origin + days * 24 > len(rows):
        raise ValueError("The trace does not contain the full requested evaluation period")

    config = EnergyConfig()
    comparisons = []
    for strategy, label in STRATEGIES:
        soc = config.initial_soc_kwh
        daily = []
        absolute_errors = []
        validation_operations = 0
        for day in range(days):
            origin = start_origin + day * 24
            history = rows[:origin]
            observation_cutoff = history[-1]["timestamp"]
            stamp = datetime.fromisoformat(rows[origin]["timestamp"])
            actual = [float(row["demand_kwh"]) for row in rows[origin:origin + 24]]
            if any(not math.isfinite(value) or value < 0 for value in actual):
                raise ValueError("Actual demand must be finite and nonnegative")
            predicted = None
            expression = None
            selection = None
            plan = None

            if strategy == "no_battery":
                actions = [0.0] * 24
            elif strategy == "tariff_rule":
                actions = _tariff_rule_actions(soc, config, stamp.hour)
            else:
                if strategy == "perfect_forecast_reference":
                    predicted = list(actual)
                else:
                    if strategy == "adaptive_validation":
                        evaluations = [evaluate_model(candidate, history, validation_days=7)
                                       for candidate in ADAPTIVE_CANDIDATES]
                        validation_operations += len(evaluations)
                        winner = min(evaluations, key=lambda record: (record["mae"], record["expression"]))
                        expression = winner["expression"]
                        selection = {
                            "criterion": "minimum rolling-validation MAE; canonical expression tie-break",
                            "selected_expression": expression,
                            "selected_mae": winner["mae"],
                            "history_cutoff": observation_cutoff,
                            "candidates": [_candidate_summary(record) for record in evaluations],
                        }
                    else:
                        expression = canonical_expression("1.0" if strategy == "constant_forecast" else strategy)
                    predicted = forecast(expression, history, horizon=24)
                plan = plan_day(predicted, soc, config, start_hour=stamp.hour)
                actions = plan["actions_delta_kwh"]
                absolute_errors.extend(abs(p - observed) for p, observed in zip(predicted, actual))

            executed = simulate_day(actual, actions, soc, config, start_hour=stamp.hour)
            daily.append({
                "day": day,
                "origin_index": origin,
                "origin_timestamp": stamp.isoformat(),
                "observation_cutoff": observation_cutoff,
                "model_expression": expression,
                "selection": selection,
                "load_kwh": actual,
                "forecast_kwh": predicted,
                "forecast_mae": (statistics.fmean(abs(p - observed) for p, observed in zip(predicted, actual))
                                 if predicted is not None else None),
                "actions_delta_kwh": list(actions),
                "plan": plan,
                "outcome": executed,
            })
            soc = executed["end_soc_kwh"]

        totals = {name: sum(day["outcome"][name] for day in daily) for name in (
            "total_cost", "energy_cost", "exceedance_cost", "throughput_cost",
            "grid_import_kwh", "exceedance_kwh", "load_kwh",
        )}
        terminal_credit = TERMINAL_CREDIT_RATE * (soc - config.initial_soc_kwh)
        summary = {
            **totals,
            "forecast_mae": statistics.fmean(absolute_errors) if absolute_errors else None,
            "start_soc_kwh": config.initial_soc_kwh,
            "end_soc_kwh": soc,
            "peak_grid_kw": max(day["outcome"]["peak_grid_kw"] for day in daily),
            "terminal_shortfall_kwh": max(day["outcome"]["terminal_shortfall_kwh"] for day in daily),
            "terminal_credit_rate": TERMINAL_CREDIT_RATE,
            "terminal_credit": terminal_credit,
            "adjusted_objective": totals["total_cost"] - terminal_credit,
            "clipped_actions": sum(day["outcome"]["clipped_actions"] for day in daily),
            "validation_operations": validation_operations,
            "evaluation_days": days,
        }
        comparisons.append({
            "strategy": strategy,
            "label": label,
            "summary": summary,
            "daily_records": daily,
            "config": config.to_dict(),
            "start_origin": start_origin,
            "evaluation_days": days,
            "information_scope": (
                "Future demand is intentionally exposed to this retrospective reference."
                if strategy == "perfect_forecast_reference"
                else "Only observations before each day-ahead origin, known tariff, and actual starting charge."
            ),
            "terminal_accounting": {
                "initial_soc_kwh": config.initial_soc_kwh,
                "daily_planner_target_kwh": config.terminal_soc_kwh,
                "credit_per_stored_kwh": TERMINAL_CREDIT_RATE,
                "definition": "total_cost - 0.171 * (final_soc_kwh - initial_soc_kwh)",
                "status": "Declared terminal-inventory accounting convention, not real resale value.",
            },
            "planner_scope": "Same finite daily horizon and SoC grid; no claim of global optimality.",
        })
    return comparisons
