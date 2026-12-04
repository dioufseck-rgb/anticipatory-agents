"""Matched forecast-error and operating-cost selectors for the V0.5 experiment.

Except for the explicitly labeled perfect-forecast reference, each decision uses
only observations before its day-ahead origin. Actual battery charge carries
between days. Every forecast-driven method uses the same numerical planner.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import math
import statistics

from .decision_evaluation import evaluate_policy
from .energy_experiments import ADAPTIVE_CANDIDATES, TERMINAL_CREDIT_RATE, _tariff_rule_actions
from .energy_models import canonical_expression, forecast
from .energy_planner import plan_day
from .energy_world import EnergyConfig, simulate_day


STRATEGIES = (
    ("no_battery", "No battery"),
    ("tariff_rule", "Fixed tariff rule"),
    ("constant_forecast", "Constant forecast + common planner"),
    ("lag24", "Previous-day forecast + common planner"),
    ("lag168", "Previous-week forecast + common planner"),
    ("mean7", "Seven-day same-hour mean + common planner"),
    ("adaptive_mae", "Six-candidate selection by historical forecast MAE"),
    ("adaptive_cost", "Six-candidate selection by historical operating objective"),
    ("perfect_forecast_reference", "Perfect-forecast retrospective reference"),
)


def select_candidate(history: list[dict], criterion: str,
                     config: EnergyConfig | None = None) -> dict:
    """Evaluate all six policies identically, varying only the ranking metric.

    Every policy's seven-day retrospective trajectory starts at the same
    initial charge and carries its own actual charge between historical days.
    Both selectors compute both kinds of evidence. Formula identity breaks
    exact score ties deterministically; candidate order does not break ties.
    Full artifacts are retained to permit checks of windows, physics and costs.
    """
    if criterion not in ("mae", "adjusted_objective"):
        raise ValueError("criterion must be mae or adjusted_objective")
    config = EnergyConfig() if config is None else config
    if not isinstance(config, EnergyConfig):
        raise ValueError("config must be an EnergyConfig")
    evaluations = [evaluate_policy(expression, history, config=config,
                                   validation_days=7,
                                   initial_soc=config.initial_soc_kwh,
                                   planning_margin=0.0)
                   for expression in ADAPTIVE_CANDIDATES]

    def score(record):
        return (record["mae"] if criterion == "mae"
                else record["operational"]["adjusted_objective"])

    winner = min(evaluations, key=lambda record: (score(record), record["expression"]))
    return {
        "criterion": criterion,
        "tie_break": "canonical expression, ascending",
        "selected_expression": winner["expression"],
        "selected_score": score(winner),
        "selected_mae": winner["mae"],
        "selected_adjusted_objective": winner["operational"]["adjusted_objective"],
        "history_cutoff": history[-1]["timestamp"],
        "retrospective_initial_soc_kwh": config.initial_soc_kwh,
        "planning_margin": 0.0,
        "candidates": evaluations,
        "compute": {
            "candidate_evaluations": len(evaluations),
            "historical_forecast_folds": sum(record["compute"]["forecast_folds"] for record in evaluations),
            "historical_planner_calls": sum(record["compute"]["planner_calls"] for record in evaluations),
        },
    }


def run_baselines(rows: list[dict], days: int = 7, start_origin: int = 840) -> list[dict]:
    """Run nine fixed comparisons on a common, consecutive evaluation period.

    The returned daily records contain forecasts, actions and actual execution.
    The adaptive selectors share the same six candidates and compute full
    seven-day historical policy evaluations. They differ only in which score
    ranks candidates: forecast MAE or terminal-adjusted operating objective.
    Their larger analysis workload is reported separately from live-agent
    analysis units; there is no claim of equal analysis budgets.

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
        compute = {"candidate_evaluations": 0, "historical_forecast_folds": 0,
                   "historical_planner_calls": 0, "execution_planner_calls": 0}
        for day in range(days):
            origin = start_origin + day * 24
            history = rows[:origin]
            observation_cutoff = history[-1]["timestamp"]
            # The next day's calendar is known from the elapsed prefix.
            stamp = datetime.fromisoformat(history[-1]["timestamp"]) + timedelta(hours=1)
            actual = [row["demand_kwh"] for row in rows[origin:origin + 24]]
            if any(isinstance(value, bool) or not isinstance(value, (int, float))
                   or not math.isfinite(value) or value < 0 for value in actual):
                raise ValueError("Actual demand must be finite and nonnegative")
            actual = [float(value) for value in actual]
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
                    if strategy in ("adaptive_mae", "adaptive_cost"):
                        criterion = "mae" if strategy == "adaptive_mae" else "adjusted_objective"
                        selection = select_candidate(history, criterion, config)
                        for name, count in selection["compute"].items():
                            compute[name] += count
                        expression = selection["selected_expression"]
                    else:
                        expression = canonical_expression("1.0" if strategy == "constant_forecast" else strategy)
                    predicted = forecast(expression, history, horizon=24)
                plan = plan_day(predicted, soc, config, start_hour=stamp.hour)
                compute["execution_planner_calls"] += 1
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
            "validation_operations": compute["candidate_evaluations"],
            "historical_planner_calls": compute["historical_planner_calls"],
            "compute": compute,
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
            "selection_scope": (
                "Six predeclared formulas, each evaluated on the same seven elapsed days. "
                "All retrospective trajectories start at 2 kWh and carry their own actual charge. "
                "Both selectors compute 42 historical planner calls per operating day. "
                "This is a larger analysis workload than the live LLM budget."
                if strategy in ("adaptive_mae", "adaptive_cost") else None
            ),
        })
    return comparisons
