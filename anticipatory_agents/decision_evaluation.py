"""Causal historical evaluation of a forecast-driven battery policy.

Forecast error is scored on raw predictions. Operational evaluation applies the
declared planning margin, plans against each historical forecast, and executes
against that fold's actual load. Actual battery charge carries between folds.
This is retrospective evaluation on elapsed history, not access to future trace
observations or a prediction of future policy performance.
"""

from __future__ import annotations

import copy
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path

from .energy_models import evaluate_model
from .energy_planner import plan_day
from .energy_world import EnergyConfig, simulate_day


# Fixed inventory valuation inherited from the V0.4 comparison convention.
# It deliberately remains fixed when evaluating a different physical config.
TERMINAL_CREDIT_RATE = 0.18 * 0.95
PLANNER_ID = "anticipatory_agents.energy_planner.plan_day"
SIMULATOR_ID = "anticipatory_agents.energy_world.simulate_day"


def _digest(value: object) -> str:
    serialized = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _source_hash(filename: str) -> str:
    return hashlib.sha256(Path(__file__).with_name(filename).read_bytes()).hexdigest()


def _number(value: object, name: str, *, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(f"{name} must be finite") from error
    if not math.isfinite(result) or not low <= result <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return result


def _arguments(config: EnergyConfig | None, initial_soc: float | None,
               planning_margin: float) -> tuple[EnergyConfig, float, float]:
    if config is None:
        config = EnergyConfig()
    if not isinstance(config, EnergyConfig):
        raise ValueError("config must be an EnergyConfig or None")
    # Revalidate supplied physical values; keep a detached configuration.
    config = EnergyConfig(**config.to_dict())
    start = _number(config.initial_soc_kwh if initial_soc is None else initial_soc,
                    "initial_soc", low=0, high=config.capacity_kwh)
    margin = _number(planning_margin, "planning_margin", low=0, high=0.5)
    return config, start, margin


def evaluate_policy(expression: str, history: list[dict], *,
                    config: EnergyConfig | None = None, validation_days: int = 7,
                    initial_soc: float | None = None, planning_margin: float = 0.0) -> dict:
    """Replay one policy through the model evaluator's historical daily folds.

    The returned forecast record retains its original raw MAE, bias, and fold
    predictions. ``operational`` reports realized historical control outcomes.
    The margin multiplies each raw forecast by ``1 + planning_margin``, matching
    V0.4 operation. It does not change forecast-error scoring.

    Final inventory is credited at a fixed 0.171 units per stored kWh relative
    to this trajectory's starting SoC. This is a defined accounting convention,
    not a simulated sale or a value fitted to the chosen physical parameters.
    """
    config, start, margin = _arguments(config, initial_soc, planning_margin)
    evaluation = evaluate_model(expression, history, validation_days=validation_days)
    identity = {
        "expression_hash": evaluation["expression_hash"],
        "physical_config": {key: float(value) for key, value in config.to_dict().items()},
        "planning_margin": margin,
        "planning_margin_definition": "planning_forecast = raw_forecast * (1 + margin)",
        "initial_soc_kwh": start,
        "terminal_valuation": {
            "credit_per_stored_kwh": TERMINAL_CREDIT_RATE,
            "reference": "this policy trajectory's initial stored energy",
            "definition": "total_cost - credit_rate * (final_soc - initial_soc)",
        },
        "planner_identity": {
            "callable": PLANNER_ID,
            "source_sha256": _source_hash("energy_planner.py"),
            "horizon_hours": 24,
            "state_step_kwh": float(config.state_step_kwh),
            "daily_terminal_target_kwh": float(config.terminal_soc_kwh),
        },
        "simulator_identity": {
            "callable": SIMULATOR_ID,
            "source_sha256": _source_hash("energy_world.py"),
        },
    }

    soc = start
    operational_folds = []
    for fold in evaluation["folds"]:
        planning_forecast = [value * (1.0 + margin) for value in fold["forecast"]]
        start_hour = datetime.fromisoformat(fold["origin_timestamp"]).hour
        plan = plan_day(planning_forecast, soc, config, start_hour=start_hour)
        outcome = simulate_day(fold["actual"], plan["actions_delta_kwh"], soc,
                               config, start_hour=start_hour)
        # Original forecast and actual vectors remain in evaluation['folds'].
        # Actions plus this compact execution summary are enough to recompute
        # every hourly receipt without repeating those receipts in each artifact.
        compact_outcome = {key: value for key, value in outcome.items() if key != "hourly"}
        operational_folds.append({
            "origin_index": fold["origin_index"],
            "origin_timestamp": fold["origin_timestamp"],
            "training_cutoff": fold["training_cutoff"],
            "planning_forecast_kwh": planning_forecast,
            "actions_delta_kwh": list(plan["actions_delta_kwh"]),
            "predicted_cost": plan["predicted_cost"],
            "actual_cost": outcome["total_cost"],
            "outcome": compact_outcome,
        })
        soc = outcome["end_soc_kwh"]

    totals = {
        key: sum(fold["outcome"][key] for fold in operational_folds)
        for key in ("total_cost", "energy_cost", "exceedance_cost", "throughput_cost",
                    "load_kwh", "grid_import_kwh", "exceedance_kwh", "clipped_actions")
    }
    credit = TERMINAL_CREDIT_RATE * (soc - start)
    evaluation["policy_identity"] = identity
    evaluation["policy_hash"] = _digest(identity)
    evaluation["compute"] = {
        "forecast_folds": evaluation["fold_count"],
        "planner_calls": len(operational_folds),
    }
    evaluation["operational"] = {
        **totals,
        "adjusted_objective": totals["total_cost"] - credit,
        "start_soc_kwh": start,
        "end_soc_kwh": soc,
        "terminal_credit_rate": TERMINAL_CREDIT_RATE,
        "terminal_credit": credit,
        "terminal_shortfall_kwh": max(fold["outcome"]["terminal_shortfall_kwh"]
                                       for fold in operational_folds),
        "peak_grid_kw": max(fold["outcome"]["peak_grid_kw"] for fold in operational_folds),
        "fold_count": len(operational_folds),
        "folds": operational_folds,
        "accounting_convention": "Gross historical cost less fixed final-inventory credit relative to starting charge.",
        "scope": "Historical replay with a common daily SoC-grid planner; not a future guarantee or global optimum.",
    }
    return evaluation


def evaluate_comparison(candidate_expression: str, incumbent_expression: str,
                        history: list[dict], **kwargs) -> dict:
    """Evaluate both policies independently on the identical historical prefix.

    Identical formulas still cause two complete policy evaluations. Deltas are
    candidate minus incumbent, so a negative cost/MAE delta favors the candidate
    on this historical window. Each trajectory starts from the same charge and
    carries its own actual charge through all folds.
    """
    fixed_history = copy.deepcopy(history)
    candidate = evaluate_policy(candidate_expression, fixed_history, **kwargs)
    incumbent = evaluate_policy(incumbent_expression, fixed_history, **kwargs)
    return {
        "candidate": candidate,
        "incumbent": incumbent,
        "comparison": {
            "mae_delta": candidate["mae"] - incumbent["mae"],
            "bias_delta": candidate["bias"] - incumbent["bias"],
            "adjusted_objective_delta": (candidate["operational"]["adjusted_objective"]
                                         - incumbent["operational"]["adjusted_objective"]),
            "total_cost_delta": candidate["operational"]["total_cost"] - incumbent["operational"]["total_cost"],
        },
        "delta_definition": "candidate_minus_incumbent",
        "compute": {
            key: candidate["compute"][key] + incumbent["compute"][key]
            for key in ("forecast_folds", "planner_calls")
        },
        "matched_evaluation": {
            "history_cutoff": candidate["history_cutoff"],
            "history_count": candidate["history_count"],
            "origin_start": candidate["origin_start"],
            "origin_end": candidate["origin_end"],
            "validation_end_index_exclusive": candidate["validation_end_index_exclusive"],
            "initial_soc_kwh": candidate["policy_identity"]["initial_soc_kwh"],
        },
    }


def _hidden_in_mae(key: object) -> bool:
    if not isinstance(key, str):
        raise ValueError("Evaluation objects must use string dictionary keys")
    lower = key.lower()
    return ("operational" in lower or "objective" in lower or "cost" in lower
            or "terminal_credit" in lower or lower == "terminal_valuation")


def public_view(evaluation: dict, mode: str) -> dict:
    """Return a detached decision-aware or forecast-only evaluation projection.

    MAE mode recursively removes operational subtrees and all cost/objective
    fields, including nested comparison deltas. Forecast metrics, original
    forecast folds, policy identifiers, and compute counts remain. The complete
    private policy hash still identifies the complete evaluated policy; a
    projected policy-identity object is not itself the hash preimage.
    """
    if mode not in ("mae", "decision"):
        raise ValueError("mode must be 'mae' or 'decision'")
    if not isinstance(evaluation, dict):
        raise ValueError("evaluation must be a dictionary")
    if mode == "decision":
        return copy.deepcopy(evaluation)

    def project(value):
        if isinstance(value, dict):
            return {key: project(item) for key, item in value.items() if not _hidden_in_mae(key)}
        if isinstance(value, list):
            return [project(item) for item in value]
        if isinstance(value, tuple):
            return tuple(project(item) for item in value)
        return copy.deepcopy(value)

    return project(evaluation)
