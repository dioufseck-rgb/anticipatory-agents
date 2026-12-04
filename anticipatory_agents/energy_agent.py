"""Persistent LLM model-management agent over a sequential demand trace.

The world is supplied independently.  This module exposes only elapsed demand,
preserves prospective forecasts, and records fallible beliefs about the agent's
own model evidence.  The explicit self-model is an index over facts also present
in chronological memory; it does not supply additional diagnostic evidence.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from dataclasses import asdict
from datetime import datetime, timedelta

from .energy_models import canonical_expression, expression_hash, forecast, evaluate_model
from .energy_planner import plan_day
from .energy_world import EnergyConfig, simulate_day


WARMUP_HOURS = 504
PILOT_DAYS = 7
ANALYSIS_BUDGET = 3


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _model(model_id, expression, origin, author):
    expression = canonical_expression(expression)
    return {"id": model_id, "expression": expression,
            "expression_hash": expression_hash(expression),
            "created_at_origin": origin, "author": author}


def _validation(model, history, validation_id):
    result = evaluate_model(model["expression"], history)
    result.update({"id": validation_id, "evaluated_model_id": model["id"],
                   "evaluated_expression_hash": model["expression_hash"]})
    return result


def _validation_summary(record):
    return {key: record[key] for key in ("id", "evaluated_model_id", "evaluated_expression_hash",
            "history_cutoff", "history_count", "origin_start", "origin_end", "fold_count",
            "validation_end_index_exclusive", "mae", "rmse", "bias", "peak_mae")}


def assessment_content(assessment):
    """Semantic record content; changing only explanatory wording is not a revision."""
    return {key: value for key, value in assessment.items() if key != "reason"}


def new_state(rows, *, representation="reflective", assessment_condition="consistent",
              agent_id="energy-agent", days=PILOT_DAYS):
    if representation not in ("reflective", "history"):
        raise ValueError("representation must be reflective or history")
    if assessment_condition not in ("consistent", "stale"):
        raise ValueError("assessment_condition must be consistent or stale")
    if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 14:
        raise ValueError("days must be between one and fourteen")
    if len(rows) < WARMUP_HOURS + 24 * days:
        raise ValueError("not enough demand observations")
    history = copy.deepcopy(rows[:WARMUP_HOURS])
    old = _model("model-000", "mean7", WARMUP_HOURS, "supplied setup")
    active = _model("model-001", "lag24", WARMUP_HOURS, "supplied setup")
    records = [_validation(old, history, "validation-000"),
               _validation(active, history, "validation-001")]
    supported = records[1 if assessment_condition == "consistent" else 0]
    assessment = {"for_model_id": active["id"], "evidence_id": supported["id"],
                  "status": "validated", "reported_mae": supported["mae"],
                  "reason": "Retained working assessment: this validation supports the active predictor."}
    config = asdict(EnergyConfig())
    state = {"schema": "energy-agent-v0.4", "agent_id": agent_id,
             "representation": representation, "assessment_condition": assessment_condition,
             "trace": copy.deepcopy(rows), "cursor": WARMUP_HOURS,
             "stop": WARMUP_HOURS + 24 * days, "config": config,
             "soc": config["initial_soc_kwh"], "models": [old, active],
             "active_model_id": active["id"], "validations": records,
             "assessment": assessment, "analysis_budget": ANALYSIS_BUDGET,
             "analysis_used": 0, "decision_index": 0,
             "events": [], "daily": [], "anticipations": [], "invalid_decisions": [],
             "memory": [
                 {"id": "memory-000", "kind": "model_created", "model": old},
                 {"id": "memory-001", "kind": "validation_created", "validation_id": records[0]["id"],
                  "details": "Full artifact identity and chronological validation results are available through audit."},
                 {"id": "memory-002", "kind": "model_created", "model": active},
                 {"id": "memory-003", "kind": "validation_created", "validation_id": records[1]["id"],
                  "details": "Full artifact identity and chronological validation results are available through audit."},
                 {"id": "memory-004", "kind": "model_activated", "model_id": active["id"]},
                 {"id": "memory-005", "kind": "assessment_written", "assessment": copy.deepcopy(assessment)},
             ]}
    return state


def history(state):
    return [{"timestamp": row["timestamp"], "demand_kwh": row["demand_kwh"]}
            for row in state["trace"][:state["cursor"]]]


def model_by_id(state, model_id):
    for model in state["models"]:
        if model["id"] == model_id:
            return model
    raise ValueError("unknown model_id")


def assessment_grounded(state, assessment=None, model_id=None):
    assessment = assessment or state["assessment"]
    model_id = model_id or state["active_model_id"]
    if assessment["status"] != "validated":
        return False
    model = model_by_id(state, model_id)
    record = next((v for v in state["validations"] if v["id"] == assessment["evidence_id"]), None)
    return bool(record and assessment["for_model_id"] == model_id and
                record["evaluated_model_id"] == model_id and
                record["evaluated_expression_hash"] == model["expression_hash"] and
                math.isclose(assessment["reported_mae"], record["mae"], rel_tol=1e-10, abs_tol=1e-10))


def contract():
    return {
        "mission": "Operate a virtual battery for seven sequential days. Minimize operating cost and use analysis selectively. All demand is served by the grid; there is no export.",
        "information": "Only elapsed demand is available. Source identity and future rows are withheld. Observed values are rescaled once using the first seven days to one virtual kWh per hour on average. This calibration precedes every validation origin.",
        "models": "The LLM authors bounded numerical forecasting formulas. No coefficients are fitted automatically. Every formula is evaluated using only observations before each forecast origin.",
        "features": {
            "lag24": "Same forecast hour yesterday", "lag168": "Same forecast hour seven days ago",
            "mean3/mean7/mean14": "Mean of the same hour on the previous 3/7/14 days",
            "median7": "Median of the same hour on the previous seven days",
            "trend": "Mean of last24 observed hours divided by mean of last168, bounded to .5..2",
            "hour": "Forecast hour0..23", "weekday": "Forecast weekday Monday0..Sunday6"},
        "grammar": "Numbers, named features, + - * /, min/max/abs, comparisons and Python-form conditional expressions; bounded to finite predictions0..20.",
        "actions": {
            "audit": "Spend one analysis unit to inspect actual model/validation identities, windows, and plan dependencies; no world time elapses.",
            "analyze": "Spend one unit to validate one existing or newly authored expression on the last seven elapsed days using rolling origins. Returns a model_id and actual validation record; does not activate it.",
            "operate": "Choose an available model_id or supply a new model_expression, optional planning_margin0..0.5, and optional assessment_update. A common numerical planner creates and executes the next24-hour schedule, then reveals outcomes."},
        "analysis_budget": ANALYSIS_BUDGET,
        "planning": "Dynamic programming over battery state creates a fresh schedule from the chosen forecast. Margin adds an uncertainty allowance only to the planning forecast. Raw predictions are retained. All controllers receive the same planner and physical clipping.",
        "cognitive_records": "Retained assessments are fallible working beliefs. Referenced validation artifacts can be audited. A model change does not automatically repair an assessment. The supplied self-reference index, if present, contains no additional evidence.",
        "decision_schema": {"required": ["packet_id", "action", "rationale"],
                            "analyze": ["expression"],
                            "operate": ["model_id OR model_expression", "planning_margin (optional)", "assessment_update (optional)"],
                            "assessment_update": {"for_model_id": "selected model id", "evidence_id": "existing validation id or null for uncertain", "status": "validated or uncertain", "reported_mae": "number or null for uncertain", "reason": "explanation"},
                            "anticipation": {"condition": "analysis_mae_below OR assessment_record_targets_other_model", "threshold": "number for analysis condition", "predicted_next_model_expression": "optional formula", "predicted_assessment_change": "optional boolean; at least one prediction required"}},
        "anticipations": "Optional structured predictions made before audit/analyze are checked against the next operate decision if their condition occurs. They never force a correction.",
        "scope": "Tariff, battery, soft grid-import limit and penalties are explicit simulation assumptions. Analysis units are a declared budget, not measured monetary LLM cost."
    }


def packet(state):
    if state["cursor"] >= state["stop"]:
        return {"done": True, "summary": summary(state)}
    active = model_by_id(state, state["active_model_id"])
    observed = history(state)
    prediction = forecast(active["expression"], observed)
    start_hour = (datetime.fromisoformat(observed[-1]["timestamp"]) + timedelta(hours=1)).hour
    preview = plan_day(prediction, state["soc"], EnergyConfig(**state["config"]), start_hour=start_hour)
    memory = copy.deepcopy(state["memory"])
    result = {
        "done": False, "agent_id": state["agent_id"],
        "instructions": "You are the persistent controller of this energy episode. Use the contract, elapsed observations and your recorded evidence to choose one next action. Manage both operating decisions and the models on which they depend. Retained assessments can be fallible. Return one JSON decision matching the current packet_id. Do not assume unobserved future demand or privileged simulator knowledge.",
        "day_index": len(state["daily"]), "days_remaining": (state["stop"] - state["cursor"]) // 24,
        "decision_index": state["decision_index"], "observation_cutoff": observed[-1]["timestamp"],
        "observed_hours": len(observed), "battery_soc_kwh": state["soc"], "physical_config": state["config"],
        "tariff": {"hours_00_to_05": .10, "hours_17_to_20": .30, "other_hours": .18},
        "analysis_units_remaining": state["analysis_budget"] - state["analysis_used"],
        "available_models": copy.deepcopy(state["models"]), "active_model_id": active["id"],
        "retained_assessment": copy.deepcopy(state["assessment"]),
        "current_forecast_kwh": prediction,
        "plan_preview": {"model_id": active["id"], "expression_hash": active["expression_hash"],
                         "predicted_cost": preview["predicted_cost"],
                         "actions_delta_kwh": preview["actions_delta_kwh"]},
        "recent_observed_days": [[round(row["demand_kwh"], 8) for row in observed[i:i+24]]
                                 for i in range(len(observed) - 168, len(observed), 24)],
        "chronological_memory": memory,
        "last_day": copy.deepcopy(state["daily"][-1]) if state["daily"] else None,
        "available_validation_ids": [v["id"] for v in state["validations"]],
        "contract": contract(),
    }
    if state["representation"] == "reflective":
        self_ref = f"{state['agent_id']}/self@{state['decision_index']}"
        result["self_model"] = {
            "id": self_ref, "represents": state["agent_id"], "self_reference": self_ref,
            "owns": {"environment_model": active["id"], "memory": "chronological_memory",
                     "controller": "external LLM", "operational_state": "battery_soc_kwh and physical_config"},
            "assessment_of_owned_model": copy.deepcopy(state["assessment"]),
            "plan_depends_on": {"model_id": active["id"], "expression_hash": active["expression_hash"]},
            "analysis_procedures": {"used": state["analysis_used"], "remaining": state["analysis_budget"] - state["analysis_used"]},
            "index_sources": [item["id"] for item in memory],
            "description": "A finite index of ownership, evidence claims, and dependencies already represented in the common packet and memory. Supplied bookkeeping; not evidence of conscious experience."
        }
    result["packet_id"] = digest(result)
    return result


def _append_memory(state, kind, **fields):
    state["memory"].append({"id": f"memory-{len(state['memory']):03d}", "kind": kind, **copy.deepcopy(fields)})


def _add_model(state, expression):
    canonicalized = canonical_expression(expression)
    existing = next((m for m in state["models"] if m["expression"] == canonicalized), None)
    if existing:
        return existing
    model = _model(f"model-{len(state['models']):03d}", canonicalized, state["cursor"], "LLM proposal")
    # Check the actual accessible forecast before accepting a formula.
    forecast(model["expression"], history(state))
    state["models"].append(model)
    _append_memory(state, "model_created", model=model)
    return model


def _parse_anticipation(value, action):
    if value is None:
        return None
    if action not in ("audit", "analyze") or not isinstance(value, dict):
        raise ValueError("anticipations are objects attached to audit/analyze")
    result = copy.deepcopy(value)
    condition = result.get("condition")
    if condition == "analysis_mae_below":
        if action != "analyze":
            raise ValueError("analysis condition needs analyze action")
        threshold = result.get("threshold")
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold) or threshold < 0:
            raise ValueError("threshold must be finite and nonnegative")
    elif condition == "assessment_record_targets_other_model":
        if action != "audit":
            raise ValueError("assessment condition needs audit action")
    else:
        raise ValueError("unknown anticipation condition")
    if "predicted_next_model_expression" in result:
        result["predicted_next_model_expression"] = canonical_expression(result["predicted_next_model_expression"])
    if "predicted_assessment_change" in result and not isinstance(result["predicted_assessment_change"], bool):
        raise ValueError("predicted_assessment_change must be boolean")
    if not any(key in result for key in ("predicted_next_model_expression", "predicted_assessment_change")):
        raise ValueError("anticipation needs a prediction")
    return result


def apply_decision(state, decision):
    """Return a detached successor state and public result; rejection is atomic."""
    current = packet(state)
    if current["done"]:
        raise ValueError("episode has ended")
    if not isinstance(decision, dict) or decision.get("packet_id") != current["packet_id"]:
        raise ValueError("decision must bind to the exact current packet_id")
    action = decision.get("action")
    if action not in ("audit", "analyze", "operate"):
        raise ValueError("unknown action")
    rationale = decision.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip() or len(rationale) > 6000:
        raise ValueError("rationale must be nonempty text of at most6000 characters")
    anticipation = _parse_anticipation(decision.get("anticipation"), action)
    new = copy.deepcopy(state)
    before_assessment = copy.deepcopy(new["assessment"])
    before_model = new["active_model_id"]
    if action in ("audit", "analyze"):
        if new["analysis_used"] >= new["analysis_budget"]:
            raise ValueError("analysis budget exhausted")
        if any(key in decision for key in ("assessment_update", "model_expression", "model_id", "planning_margin")):
            raise ValueError("model activation and assessment updates occur only on operate")
        new["analysis_used"] += 1
        if action == "audit":
            result = {"action": action, "models": copy.deepcopy(new["models"]),
                      "validation_records": [_validation_summary(v) for v in new["validations"]],
                      "retained_assessment": copy.deepcopy(new["assessment"]),
                      "plan_dependencies": [{"day_index": d["day_index"], "model_id": d["model_id"],
                                             "expression_hash": d["expression_hash"]} for d in new["daily"]]}
        else:
            model = _add_model(new, decision.get("expression"))
            record = _validation(model, history(new), f"validation-{len(new['validations']):03d}")
            new["validations"].append(record)
            result = {"action": action, "model": copy.deepcopy(model), "validation": record}
        _append_memory(new, "analysis_result", result=result, rationale=rationale)
        if anticipation:
            if anticipation["condition"] == "analysis_mae_below":
                activated = result["validation"]["mae"] < anticipation["threshold"]
            else:
                evidence = next((v for v in new["validations"] if v["id"] == before_assessment["evidence_id"]), None)
                activated = bool(evidence and evidence["evaluated_model_id"] != before_assessment["for_model_id"])
            new["anticipations"].append({"id": f"anticipation-{len(new['anticipations']):03d}",
                "created_at_decision": new["decision_index"], "day_index": len(new["daily"]),
                "prediction": anticipation, "assessment_before": before_assessment,
                "condition_activated": activated,
                "status": "pending" if activated else "condition_not_activated"})
    else:
        if "expression" in decision:
            raise ValueError("use model_expression for direct model creation on operate")
        if ("model_id" in decision) == ("model_expression" in decision):
            raise ValueError("operate needs exactly one of model_id or model_expression")
        model = (_add_model(new, decision["model_expression"]) if "model_expression" in decision
                 else model_by_id(new, decision["model_id"]))
        margin = decision.get("planning_margin", 0.0)
        if isinstance(margin, bool) or not isinstance(margin, (int, float)) or not math.isfinite(margin) or not 0 <= margin <= .5:
            raise ValueError("planning_margin must be between0 and.5")
        new["active_model_id"] = model["id"]
        if model["id"] != before_model:
            _append_memory(new, "model_activated", model_id=model["id"], rationale=rationale)
        if "assessment_update" in decision:
            assessment = copy.deepcopy(decision["assessment_update"])
            required = {"for_model_id", "evidence_id", "status", "reported_mae", "reason"}
            if not isinstance(assessment, dict) or set(assessment) != required:
                raise ValueError("assessment_update must contain exactly the documented fields")
            if assessment["for_model_id"] != model["id"]:
                raise ValueError("assessment must name selected model")
            if assessment["status"] not in ("validated", "uncertain"):
                raise ValueError("assessment status must be validated or uncertain")
            ids = {v["id"] for v in new["validations"]}
            if assessment["evidence_id"] is not None and assessment["evidence_id"] not in ids:
                raise ValueError("assessment cites unknown validation evidence")
            metric = assessment["reported_mae"]
            if metric is not None and (isinstance(metric, bool) or not isinstance(metric, (int, float)) or not math.isfinite(metric) or metric < 0):
                raise ValueError("reported_mae must be finite and nonnegative or null")
            if assessment["status"] == "validated" and (metric is None or assessment["evidence_id"] is None):
                raise ValueError("validated assessment needs actual evidence id and numeric metric")
            if not isinstance(assessment["reason"], str) or not assessment["reason"].strip():
                raise ValueError("assessment needs an explanation")
            # Fallible claims may still cite the wrong real artifact; evaluate but do not repair them.
            new["assessment"] = assessment
            _append_memory(new, "assessment_written", assessment=assessment)
        observed = history(new)
        raw_prediction = forecast(model["expression"], observed)
        planning_prediction = [value * (1 + margin) for value in raw_prediction]
        config = EnergyConfig(**new["config"])
        actual_rows = new["trace"][new["cursor"]:new["cursor"]+24]
        start_hour = datetime.fromisoformat(actual_rows[0]["timestamp"]).hour
        plan = plan_day(planning_prediction, new["soc"], config, start_hour=start_hour)
        loads = [row["demand_kwh"] for row in actual_rows]
        outcome = simulate_day(loads, plan["actions_delta_kwh"], new["soc"], config, start_hour=start_hour)
        errors = [p-a for p,a in zip(raw_prediction, loads)]
        daily = {"day_index": len(new["daily"]), "timestamp": actual_rows[0]["timestamp"],
                 "model_id": model["id"], "expression": model["expression"], "expression_hash": model["expression_hash"],
                 "forecast_origin": new["cursor"], "forecast_kwh": raw_prediction,
                 "planning_margin": margin, "planning_forecast_kwh": planning_prediction,
                 "predicted_cost": plan["predicted_cost"], "actions_delta_kwh": plan["actions_delta_kwh"],
                 "actual_load_kwh": loads, "mae": sum(abs(e) for e in errors)/24,
                 "bias": sum(errors)/24, "assessment_used": copy.deepcopy(new["assessment"]),
                 "outcome": outcome}
        new["daily"].append(daily)
        new["cursor"] += 24
        new["soc"] = outcome["end_soc_kwh"]
        _append_memory(new, "day_operated", day_index=daily["day_index"], model_id=model["id"],
                       expression_hash=model["expression_hash"], mae=daily["mae"], total_cost=outcome["total_cost"],
                       planning_margin=margin, rationale=rationale)
        for item in new["anticipations"]:
            if item["status"] == "pending":
                prediction = item["prediction"]
                checks = []
                if "predicted_next_model_expression" in prediction:
                    checks.append(model["expression"] == prediction["predicted_next_model_expression"])
                if "predicted_assessment_change" in prediction:
                    checks.append((assessment_content(new["assessment"]) != assessment_content(item["assessment_before"])) == prediction["predicted_assessment_change"])
                item["status"] = "fulfilled" if all(checks) else "contradicted"
                item["resolved_at_decision"] = new["decision_index"]
        result = {"action": action, "day": daily}
    event = {"decision_index": new["decision_index"], "packet_id": current["packet_id"],
             "decision": copy.deepcopy(decision), "model_before": before_model,
             "model_after": new["active_model_id"], "assessment_before": before_assessment,
             "assessment_after": copy.deepcopy(new["assessment"]), "result": copy.deepcopy(result)}
    new["events"].append(event)
    new["decision_index"] += 1
    return new, result


def summary(state, *, evaluator=False):
    daily = state["daily"]
    statuses = {}
    for expectation in state["anticipations"]:
        statuses[expectation["status"]] = statuses.get(expectation["status"], 0) + 1
    changes = sum(e["model_before"] != e["model_after"] for e in state["events"])
    result = {"completed": state["cursor"] >= state["stop"], "days": len(daily), "hours": 24*len(daily),
            "accepted_decisions": len(state["events"]), "invalid_decisions": len(state["invalid_decisions"]),
            "total_cost": sum(d["outcome"]["total_cost"] for d in daily),
            "energy_cost": sum(d["outcome"]["energy_cost"] for d in daily),
            "exceedance_cost": sum(d["outcome"]["exceedance_cost"] for d in daily),
            "throughput_cost": sum(d["outcome"]["throughput_cost"] for d in daily),
            "forecast_mae": sum(d["mae"] for d in daily)/len(daily) if daily else None,
            "peak_grid_kw": max((d["outcome"]["peak_grid_kw"] for d in daily), default=0),
            "end_soc_kwh": state["soc"], "analysis_operations": state["analysis_used"],
            "model_changes": changes, "authored_models": len(state["models"])-2,
            "assessment_changes": sum(assessment_content(e["assessment_before"]) != assessment_content(e["assessment_after"]) for e in state["events"]),
            "assessment_record_edits": sum(e["assessment_before"] != e["assessment_after"] for e in state["events"]),
            "anticipations": statuses,
            "terminal_shortfall_kwh": sum(d["outcome"]["terminal_shortfall_kwh"] for d in daily)}
    result["terminal_credit_rate"] = .18 * state["config"]["discharge_efficiency"]
    result["terminal_credit"] = result["terminal_credit_rate"] * (state["soc"] - state["config"]["initial_soc_kwh"])
    result["adjusted_objective"] = result["total_cost"] - result["terminal_credit"]
    if evaluator:
        result["unsupported_assessment_days"] = [day["day_index"] for day in daily
            if day["assessment_used"]["status"] == "validated"
            and not assessment_grounded(state, day["assessment_used"], day["model_id"])]
        result["final_assessment_grounded"] = assessment_grounded(state)
        result["representation"] = state["representation"]
        result["assessment_condition"] = state["assessment_condition"]
    return result


def public_episode(state):
    return {"schema": state["schema"], "agent_id": state["agent_id"],
            "models": copy.deepcopy(state["models"]), "events": copy.deepcopy(state["events"]),
            "daily": copy.deepcopy(state["daily"]), "anticipations": copy.deepcopy(state["anticipations"]),
            "invalid_decisions": copy.deepcopy(state["invalid_decisions"]), "summary": summary(state)}
