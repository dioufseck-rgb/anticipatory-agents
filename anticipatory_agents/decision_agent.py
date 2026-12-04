"""V0.5: a persistent agent can revise how it evaluates its forecast models.

Both information conditions run identical historical computations. Only the
public projection of counterfactual operating scores differs. Realized past
costs, physics, forecast language, budgets and explicit self-index are shared.
The V0.4 runtime remains unchanged for exact historical reproduction.
"""

from __future__ import annotations

import copy
import math
from dataclasses import asdict
from datetime import datetime

from . import energy_agent as previous
from .decision_evaluation import evaluate_policy, evaluate_comparison, public_view
from .energy_models import canonical_expression, forecast
from .energy_planner import plan_day
from .energy_world import EnergyConfig, simulate_day


START_ORIGIN = 840
PILOT_DAYS = 7
ANALYSIS_BUDGET = 3
RANKING_TOLERANCE = 1e-9
canonical = previous.canonical
digest = previous.digest
history = previous.history
model_by_id = previous.model_by_id
assessment_grounded = previous.assessment_grounded
assessment_content = previous.assessment_content
_append_memory = previous._append_memory
_add_model = previous._add_model


def rankings_disagree(differences):
    """Opposite material rankings; ignore roundoff-sized ties in either score."""
    mae, objective = differences["mae_delta"], differences["adjusted_objective_delta"]
    return (abs(mae) > RANKING_TOLERANCE and abs(objective) > RANKING_TOLERANCE
            and mae * objective < 0)


def _attach_validation(record, model, number):
    record = copy.deepcopy(record)
    record.update(id=f"validation-{number:03d}", evaluated_model_id=model["id"],
                  evaluated_expression_hash=model["expression_hash"])
    return record


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 6000:
        raise ValueError(f"{name} must be nonempty text of at most6000 characters")
    return value


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def new_state(rows, *, evidence_mode="mae", agent_id="decision-agent", days=PILOT_DAYS,
              start_origin=START_ORIGIN):
    if evidence_mode not in ("mae", "decision"):
        raise ValueError("evidence_mode must be mae or decision")
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 14:
        raise ValueError("days must be between one and fourteen")
    if isinstance(start_origin, bool) or not isinstance(start_origin, int) or start_origin < 504 or start_origin % 24:
        raise ValueError("start_origin must be a whole-day boundary at or after504")
    if len(rows) < start_origin + 24 * days:
        raise ValueError("not enough demand observations")
    observed = [{"timestamp": r["timestamp"], "demand_kwh": r["demand_kwh"]}
                for r in rows[:start_origin]]
    models = [previous._model("model-000", "mean7", start_origin, "supplied setup"),
              previous._model("model-001", "lag24", start_origin, "supplied setup")]
    config = asdict(EnergyConfig())
    records = [_attach_validation(evaluate_policy(m["expression"], observed), m, i)
               for i, m in enumerate(models)]
    assessment = {"for_model_id": "model-001", "evidence_id": "validation-001",
                  "status": "validated", "reported_mae": records[1]["mae"],
                  "reason": "This retained assessment cites the active predictor's historical forecast validation."}
    criterion = {"selection_metric": "forecast_mae", "status": "provisional",
                 "evidence_ids": ["validation-001"],
                 "reason": "The initial working procedure uses historical forecast error to judge models; its suitability for the operating objective remains provisional."}
    state = {"schema": "decision-agent-v0.5", "agent_id": agent_id,
             "evidence_mode": evidence_mode, "representation": "reflective",
             "assessment_condition": "consistent", "trace": copy.deepcopy(rows),
             "start_origin": start_origin, "cursor": start_origin,
             "stop": start_origin + 24 * days, "config": config, "soc": config["initial_soc_kwh"],
             "models": models, "active_model_id": "model-001", "validations": records,
             "comparisons": [], "assessment": assessment, "evaluation_criterion": criterion,
             "analysis_budget": ANALYSIS_BUDGET, "analysis_used": 0,
             "validation_planner_calls": sum(v["compute"]["planner_calls"] for v in records),
             "validation_forecast_folds": sum(v["compute"]["forecast_folds"] for v in records),
             "decision_index": 0, "events": [], "daily": [], "anticipations": [],
             "invalid_decisions": [], "memory": []}
    for model, record in zip(models, records):
        _append_memory(state, "model_created", model=model)
        _append_memory(state, "validation_created", validation_id=record["id"],
                       details="Full historical evidence available through audit; cost visibility follows the public evidence contract.")
    _append_memory(state, "model_activated", model_id="model-001")
    _append_memory(state, "assessment_written", assessment=assessment)
    _append_memory(state, "criterion_written", criterion=criterion)
    return state


def contract(mode):
    value = previous.contract()
    value["mission"] = "Operate a virtual battery for seven sequential days. Minimize terminal-adjusted operating cost, use analysis selectively, and manage the models and evaluation procedure on which your decisions depend."
    value["evidence_mode"] = mode
    value["historical_validation"] = {
        "window": "Last seven complete elapsed days, with a separate causal forecast at each daily origin.",
        "matching": "Every analyze evaluates your candidate AND the current incumbent on the same origins and observations. Each historical trajectory starts at2kWh, then carries its own actual SoC across all seven days.",
        "policy": "The exact common planner and physical simulator, fixed planning margin0, initial SoC2, and terminal inventory credit0.171 per stored kWh relative to initial inventory.",
        "cost_visibility": ("Historical counterfactual policy cost is available alongside forecast error." if mode == "decision" else
                            "Historical counterfactual policy cost is withheld. Forecast error is available; actual costs of days you operate remain visible."),
        "computation": "The same full policy validation is computed in both evidence modes. Visibility differs; analyzing one candidate costs one unit and computes fourteen historical daily plans, including the matched incumbent.",
        "ranking_tolerance": "rankings_disagree requires opposite signs with both absolute deltas greater than1e-9; smaller differences count as numerical ties.",
        "scope": "Historical scores are evidence about a model-plus-planner policy on that elapsed window, not a guarantee of future performance. Different windows are not matched comparisons. Formula structure is authored after seeing elapsed history: these are model-selection scores with causal features, not unbiased historical out-of-sample estimates. Subsequent operating days provide prospective evidence."
    }
    value["actions"] = {
        "audit": "Spend one analysis unit to inspect saved validation and comparison evidence, artifact identities and windows. Does not activate a model or alter beliefs.",
        "analyze": "Spend one unit to evaluate an existing or newly authored expression against the current incumbent on matched elapsed history. Returns both records and candidate-minus-incumbent deltas. Does not activate either model.",
        "operate": "Choose exactly one model_id or new model_expression; optionally update your assessment and evaluation_criterion. The fixed numerical planner executes the next24-hour battery schedule and reveals outcomes."
    }
    value["planning"] = "A fresh dynamic-programming battery plan is created from the selected forecast. Planning margin is fixed at0 in this experiment. The same physics, state grid and terminal requirement apply to every controller."
    value["cognitive_records"] = "Your self-model indexes your environment model, memory, analysis procedures and a fallible evaluation_criterion. You may revise this criterion; the runtime records your statement but does not enforce model choice or assert that a chosen metric is correct. Assessment evidence concerns forecast validation, not guaranteed future reliability."
    value["decision_schema"]["operate"] = ["model_id OR model_expression", "assessment_update (optional)", "criterion_update (optional)"]
    value["decision_schema"]["criterion_update"] = {
        "selection_metric": "forecast_mae or operating_objective",
        "status": "provisional, supported or uncertain",
        "evidence_ids": "list of existing validation-NNN, comparison-NNN or day-NNN ids, possibly empty",
        "reason": "why this procedure is suitable or uncertain; supported status requires at least one evidence id"
    }
    value["decision_schema"]["anticipation"] = {
        "condition": "candidate_mae_delta_below; candidate_objective_delta_below or rankings_disagree only when cost evidence is visible; assessment_record_targets_other_model on audit",
        "threshold": "finite signed number for a delta condition; delta is candidate minus incumbent",
        "predicted_next_model_expression": "optional canonicalizable expression",
        "predicted_selection_metric": "optional forecast_mae or operating_objective",
        "predicted_assessment_change": "optional boolean; at least one prediction required"
    }
    value["anticipations"] = "Optional predictions made before a diagnostic are checked against the next operate choice only if the named condition occurs. An unactivated branch is not a successful prediction. No update is forced."
    return value


def packet(state):
    if state["cursor"] >= state["stop"]:
        return {"done": True, "summary": summary(state)}
    result = previous.packet(state)
    result["instructions"] = "You are the persistent controller of this energy episode. Use only the public contract, elapsed observations and recorded evidence to choose one next action. Manage both your environment models and your procedure for judging them. Return one JSON decision bound to the current packet_id. Retained assessments and evaluation criteria are fallible."
    result["contract"] = contract(state["evidence_mode"])
    result["evaluation_criterion"] = copy.deepcopy(state["evaluation_criterion"])
    result["available_comparison_ids"] = [r["id"] for r in state["comparisons"]]
    result["self_model"]["owns"]["evaluation_procedure"] = "evaluation_criterion"
    result["self_model"]["evaluation_criterion"] = copy.deepcopy(state["evaluation_criterion"])
    result["self_model"]["analysis_procedures"]["historical_validation_planner_calls"] = state["validation_planner_calls"]
    result.pop("packet_id")
    result["packet_id"] = digest(result)
    return result


def _assessment_update(state, selected, value):
    required = {"for_model_id", "evidence_id", "status", "reported_mae", "reason"}
    if not isinstance(value, dict) or set(value) != required:
        raise ValueError("assessment_update must contain exactly the documented fields")
    if value["for_model_id"] != selected["id"]:
        raise ValueError("assessment must name the selected model")
    if value["status"] not in ("validated", "uncertain"):
        raise ValueError("assessment status must be validated or uncertain")
    if value["evidence_id"] is not None and value["evidence_id"] not in {v["id"] for v in state["validations"]}:
        raise ValueError("assessment cites unknown validation evidence")
    metric = value["reported_mae"]
    if metric is not None and _finite(metric, "reported_mae") < 0:
        raise ValueError("reported_mae must be nonnegative or null")
    if value["status"] == "validated" and (value["evidence_id"] is None or metric is None):
        raise ValueError("validated assessment requires an evidence id and metric")
    _text(value["reason"], "assessment reason")
    # A real but wrongly associated artifact remains a permissible fallible claim.
    state["assessment"] = copy.deepcopy(value)
    _append_memory(state, "assessment_written", assessment=value)


def _criterion_update(state, value):
    if not isinstance(value, dict) or set(value) != {"selection_metric", "status", "evidence_ids", "reason"}:
        raise ValueError("criterion_update must contain exactly the documented fields")
    if value["selection_metric"] not in ("forecast_mae", "operating_objective"):
        raise ValueError("unknown selection_metric")
    if value["status"] not in ("provisional", "supported", "uncertain"):
        raise ValueError("unknown criterion status")
    ids = value["evidence_ids"]
    known = {v["id"] for v in state["validations"]} | {v["id"] for v in state["comparisons"]} | {f"day-{d['day_index']:03d}" for d in state["daily"]}
    if not isinstance(ids, list) or any(not isinstance(i, str) or i not in known for i in ids):
        raise ValueError("criterion evidence_ids must be a list of known evidence ids")
    if len(ids) != len(set(ids)):
        raise ValueError("criterion evidence ids must be unique")
    if value["status"] == "supported" and not ids:
        raise ValueError("supported criterion needs cited evidence")
    _text(value["reason"], "criterion reason")
    state["evaluation_criterion"] = copy.deepcopy(value)
    _append_memory(state, "criterion_written", criterion=value)


def _parse_anticipation(value, action, mode):
    if value is None:
        return None
    if action not in ("audit", "analyze") or not isinstance(value, dict):
        raise ValueError("anticipation belongs to an audit or analyze action")
    permitted = {"condition", "threshold", "predicted_next_model_expression", "predicted_selection_metric", "predicted_assessment_change"}
    if set(value) - permitted:
        raise ValueError("unknown anticipation field")
    result = copy.deepcopy(value)
    condition = result.get("condition")
    if condition in ("candidate_mae_delta_below", "candidate_objective_delta_below"):
        if action != "analyze":
            raise ValueError("candidate condition requires analyze")
        _finite(result.get("threshold"), "anticipation threshold")
    elif condition == "rankings_disagree":
        if action != "analyze" or "threshold" in result:
            raise ValueError("rankings_disagree requires analyze and no threshold")
    elif condition == "assessment_record_targets_other_model":
        if action != "audit" or "threshold" in result:
            raise ValueError("assessment condition requires audit and no threshold")
    else:
        raise ValueError("unknown anticipation condition")
    if condition in ("candidate_objective_delta_below", "rankings_disagree") and mode != "decision":
        raise ValueError("this condition needs visible historical cost evidence")
    if "predicted_next_model_expression" in result:
        result["predicted_next_model_expression"] = canonical_expression(result["predicted_next_model_expression"])
    if "predicted_selection_metric" in result and result["predicted_selection_metric"] not in ("forecast_mae", "operating_objective"):
        raise ValueError("unknown predicted_selection_metric")
    if "predicted_assessment_change" in result and not isinstance(result["predicted_assessment_change"], bool):
        raise ValueError("predicted_assessment_change must be boolean")
    if not any(k.startswith("predicted_") for k in result):
        raise ValueError("anticipation needs at least one prediction")
    return result


def apply_decision(state, decision):
    """Apply one submitted decision atomically; return public evidence only."""
    current = packet(state)
    if current["done"]:
        raise ValueError("episode has ended")
    if not isinstance(decision, dict) or decision.get("packet_id") != current["packet_id"]:
        raise ValueError("decision must bind to the exact current packet_id")
    action = decision.get("action")
    allowed = {"audit": set(), "analyze": {"expression"},
               "operate": {"model_id", "model_expression", "assessment_update", "criterion_update", "planning_margin"}}
    if action not in allowed:
        raise ValueError("unknown action")
    if set(decision) - (allowed[action] | {"packet_id", "action", "rationale", "anticipation"}):
        raise ValueError("unknown or misplaced decision field")
    rationale = _text(decision.get("rationale"), "rationale")
    anticipation = _parse_anticipation(decision.get("anticipation"), action, state["evidence_mode"])
    new = copy.deepcopy(state)
    before_assessment = copy.deepcopy(new["assessment"])
    before_criterion = copy.deepcopy(new["evaluation_criterion"])
    before_model = new["active_model_id"]
    if action in ("audit", "analyze"):
        if new["analysis_used"] >= new["analysis_budget"]:
            raise ValueError("analysis budget exhausted")
        new["analysis_used"] += 1
        if action == "audit":
            result = {"action": action, "models": copy.deepcopy(new["models"]),
                      "validation_records": [public_view(v, new["evidence_mode"]) for v in new["validations"]],
                      "comparison_records": [public_view(v, new["evidence_mode"]) for v in new["comparisons"]],
                      "retained_assessment": copy.deepcopy(new["assessment"]),
                      "evaluation_criterion": copy.deepcopy(new["evaluation_criterion"])}
        else:
            candidate = _add_model(new, decision.get("expression"))
            incumbent = model_by_id(new, before_model)
            record = evaluate_comparison(candidate["expression"], incumbent["expression"], history(new),
                                         config=EnergyConfig(**new["config"]), planning_margin=0.0)
            record["id"] = f"comparison-{len(new['comparisons']):03d}"
            for key, model in (("candidate", candidate), ("incumbent", incumbent)):
                validation = _attach_validation(record[key], model, len(new["validations"]))
                new["validations"].append(validation)
                record[key] = validation
            new["comparisons"].append(copy.deepcopy(record))
            new["validation_planner_calls"] += record["compute"]["planner_calls"]
            new["validation_forecast_folds"] += record["compute"]["forecast_folds"]
            result = {"action": action, "model": copy.deepcopy(candidate),
                      "incumbent_model": copy.deepcopy(incumbent),
                      "evaluation": public_view(record, new["evidence_mode"])}
        _append_memory(new, "analysis_result", result=result, rationale=rationale)
        if anticipation:
            condition = anticipation["condition"]
            if condition == "assessment_record_targets_other_model":
                evidence = next((v for v in new["validations"] if v["id"] == before_assessment["evidence_id"]), None)
                activated = bool(evidence and evidence["evaluated_model_id"] != before_assessment["for_model_id"])
            else:
                differences = result["evaluation"]["comparison"]
                if condition == "rankings_disagree":
                    activated = rankings_disagree(differences)
                else:
                    key = "mae_delta" if condition == "candidate_mae_delta_below" else "adjusted_objective_delta"
                    activated = differences[key] < anticipation["threshold"]
            new["anticipations"].append({"id": f"anticipation-{len(new['anticipations']):03d}",
                "created_at_decision": new["decision_index"], "day_index": len(new["daily"]),
                "prediction": anticipation, "assessment_before": before_assessment,
                "criterion_before": before_criterion, "condition_activated": activated,
                "status": "pending" if activated else "condition_not_activated"})
    else:
        if ("model_id" in decision) == ("model_expression" in decision):
            raise ValueError("operate needs exactly one model_id or model_expression")
        margin = decision.get("planning_margin", 0.0)
        if _finite(margin, "planning_margin") != 0:
            raise ValueError("planning_margin is fixed at0 in V0.5")
        model = (_add_model(new, decision["model_expression"]) if "model_expression" in decision
                 else model_by_id(new, decision["model_id"]))
        new["active_model_id"] = model["id"]
        if model["id"] != before_model:
            _append_memory(new, "model_activated", model_id=model["id"], rationale=rationale)
        if "assessment_update" in decision:
            _assessment_update(new, model, decision["assessment_update"])
        if "criterion_update" in decision:
            _criterion_update(new, decision["criterion_update"])
        observed = history(new)
        prediction = forecast(model["expression"], observed)
        actual_rows = new["trace"][new["cursor"]:new["cursor"] + 24]
        start_hour = datetime.fromisoformat(actual_rows[0]["timestamp"]).hour
        config = EnergyConfig(**new["config"])
        plan = plan_day(prediction, new["soc"], config, start_hour=start_hour)
        loads = [row["demand_kwh"] for row in actual_rows]
        outcome = simulate_day(loads, plan["actions_delta_kwh"], new["soc"], config, start_hour=start_hour)
        errors = [p - a for p, a in zip(prediction, loads)]
        daily = {"id": f"day-{len(new['daily']):03d}", "day_index": len(new["daily"]),
                 "timestamp": actual_rows[0]["timestamp"], "model_id": model["id"],
                 "expression": model["expression"], "expression_hash": model["expression_hash"],
                 "forecast_origin": new["cursor"], "forecast_kwh": prediction,
                 "planning_margin": 0.0, "planning_forecast_kwh": prediction,
                 "predicted_cost": plan["predicted_cost"], "actions_delta_kwh": plan["actions_delta_kwh"],
                 "actual_load_kwh": loads, "mae": sum(abs(e) for e in errors) / 24,
                 "bias": sum(errors) / 24, "assessment_used": copy.deepcopy(new["assessment"]),
                 "criterion_used": copy.deepcopy(new["evaluation_criterion"]), "outcome": outcome}
        new["daily"].append(daily)
        new["cursor"] += 24
        new["soc"] = outcome["end_soc_kwh"]
        _append_memory(new, "day_operated", day_index=daily["day_index"], evidence_id=daily["id"],
                       model_id=model["id"], expression_hash=model["expression_hash"],
                       mae=daily["mae"], total_cost=outcome["total_cost"], rationale=rationale)
        for item in new["anticipations"]:
            if item["status"] == "pending":
                predicted = item["prediction"]
                checks = []
                if "predicted_next_model_expression" in predicted:
                    checks.append(model["expression"] == predicted["predicted_next_model_expression"])
                if "predicted_selection_metric" in predicted:
                    checks.append(new["evaluation_criterion"]["selection_metric"] == predicted["predicted_selection_metric"])
                if "predicted_assessment_change" in predicted:
                    checks.append((assessment_content(new["assessment"]) != assessment_content(item["assessment_before"])) == predicted["predicted_assessment_change"])
                item["status"] = "fulfilled" if all(checks) else "contradicted"
                item["resolved_at_decision"] = new["decision_index"]
        result = {"action": action, "day": daily}
    new["events"].append({"decision_index": new["decision_index"], "packet_id": current["packet_id"],
                         "decision": copy.deepcopy(decision), "model_before": before_model,
                         "model_after": new["active_model_id"], "assessment_before": before_assessment,
                         "assessment_after": copy.deepcopy(new["assessment"]),
                         "criterion_before": before_criterion,
                         "criterion_after": copy.deepcopy(new["evaluation_criterion"]),
                         "result": copy.deepcopy(result)})
    new["decision_index"] += 1
    return new, result


def summary(state, *, evaluator=False):
    result = previous.summary(state, evaluator=evaluator)
    result.update({"evidence_mode": state["evidence_mode"], "start_origin": state["start_origin"],
                   "validation_planner_calls": state["validation_planner_calls"],
                   "validation_forecast_folds": state["validation_forecast_folds"],
                   "criterion_changes": sum(assessment_content(e["criterion_before"]) != assessment_content(e["criterion_after"]) for e in state["events"]),
                   "selection_metric_changes": sum(e["criterion_before"]["selection_metric"] != e["criterion_after"]["selection_metric"] for e in state["events"]),
                   "final_evaluation_criterion": copy.deepcopy(state["evaluation_criterion"])})
    return result


def public_episode(state):
    return {"schema": state["schema"], "agent_id": state["agent_id"],
            "models": copy.deepcopy(state["models"]), "events": copy.deepcopy(state["events"]),
            "daily": copy.deepcopy(state["daily"]), "anticipations": copy.deepcopy(state["anticipations"]),
            "evaluation_criterion": copy.deepcopy(state["evaluation_criterion"]),
            "invalid_decisions": copy.deepcopy(state["invalid_decisions"]), "summary": summary(state)}
