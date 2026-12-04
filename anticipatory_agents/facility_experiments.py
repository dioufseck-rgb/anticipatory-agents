"""Declared controls for the V0.6 facility experiment.

Three ordinary controls see the same elapsed observations, released jobs, and
charged diagnostics as the live controller. A fourth reference additionally
sees the current execution delay and binding queue. The fifth deliberately
reveals the future and removes execution delay; it is an optimistic physical
relaxation, never a causal controller. No policy selects its rule from outcomes.
"""

from __future__ import annotations

import copy
from datetime import datetime, timedelta
import math
import statistics

from . import facility_agent as agent
from .energy_models import canonical_expression, forecast
from .facility_planner import plan_facility
from .facility_world import FacilityConfig, NUMERICAL_TOLERANCE, execute_hour, new_jobs


PLAN_BUDGET = 32
REVISION_BUDGET = 64
DIAGNOSTIC_BUDGET = 3
INSPECTION_HOURS = (0, 8, 16)
RESIDUAL_WINDOW = 4
OFFSET_DECIMAL_PLACES = 12
SCORE_FIELDS = (
    "background_unserved_kwh", "deadline_shortfall_kwh",
    "late_backlog_kwh_hours", "end_backlog_kwh", "adjusted_objective",
)
STRATEGIES = (
    ("fixed_model_4h", "Fixed mean7 / immediate execution; replan every four hours"),
    ("fixed_model_hourly", "Fixed mean7 / immediate execution; replan hourly"),
    ("receipt_residual_rule", "Hourly residual rule with three charged receipt inspections"),
    ("current_execution_state_reference", "Current-execution-state-aware causal reference"),
    ("hindsight_physical_relaxation", "Hindsight optimistic physical relaxation"),
)


def _validate_request(rows, scenario, start_origin, hours):
    if not isinstance(rows, (list, tuple)):
        raise ValueError("rows must be an ordered list of hourly observations")
    if scenario not in agent.SCENARIOS:
        raise ValueError("unknown scenario")
    if (isinstance(start_origin, bool) or not isinstance(start_origin, int)
            or not 504 <= start_origin <= 1_000_000 or start_origin % 24):
        raise ValueError("start_origin must be a whole-day boundary after 21 warmup days")
    if isinstance(hours, bool) or not isinstance(hours, int) or not 1 <= hours <= 24:
        raise ValueError("hours must be an integer from 1 through 24")
    if len(rows) < start_origin + hours:
        raise ValueError("not enough hourly observations")


def residual_rule(observed):
    """Return a fixed four-residual offset using only the supplied past.

    Each residual is actual minus a one-hour mean7 forecast made from the
    strict prefix before that actual. The caller passes elapsed history only.
    The final four observations may include pre-episode history. Twelve-decimal
    rounding only stabilizes formula identity; it is not a fitted parameter.
    """
    if not isinstance(observed, (list, tuple)) or len(observed) < 336 + RESIDUAL_WINDOW:
        raise ValueError("the residual rule requires at least 340 elapsed hourly observations")
    folds = []
    for origin in range(len(observed) - RESIDUAL_WINDOW, len(observed)):
        predicted = forecast("mean7", observed[:origin], 1)[0]
        actual = observed[origin]["demand_kwh"]
        if (isinstance(actual, bool) or not isinstance(actual, (int, float))
                or not math.isfinite(actual) or actual < 0):
            raise ValueError("residual actuals must be finite nonnegative numbers")
        try:
            stamp = datetime.fromisoformat(observed[origin]["timestamp"])
            cutoff = datetime.fromisoformat(observed[origin - 1]["timestamp"])
        except (TypeError, ValueError) as error:
            raise ValueError("residual timestamps must be ISO datetime strings") from error
        if stamp.tzinfo is not None or stamp - cutoff != timedelta(hours=1):
            raise ValueError("residual history must be contiguous naive hourly observations")
        folds.append({
            "origin_index": origin,
            "timestamp": observed[origin]["timestamp"],
            "training_cutoff": observed[origin - 1]["timestamp"],
            "training_count": origin,
            "forecast_kwh": predicted,
            "actual_kwh": actual,
            "residual_kwh": actual - predicted,
        })
    offset = round(statistics.fmean(row["residual_kwh"] for row in folds), OFFSET_DECIMAL_PLACES)
    if offset == 0:
        offset = 0.0
        expression = "mean7"
    else:
        expression = canonical_expression(f"min(20, max(0, mean7 + ({offset!r})))")
    return {
        "expression": expression, "offset_kwh": offset,
        "window_hours": RESIDUAL_WINDOW,
        "offset_decimal_places": OFFSET_DECIMAL_PLACES,
        "history_count": len(observed), "history_cutoff": observed[-1]["timestamp"],
        "forecast_calls": len(folds), "folds": folds,
    }


def _latest_receipt_inference(inspections):
    """Infer only from delivered records; pending acceptance is not delivery."""
    candidates = [(item, row) for item in inspections for row in item["receipts"]]
    if not candidates:
        return None
    inspection, receipt = max(candidates, key=lambda pair: (
        pair[1]["delivered_at"], pair[1]["accepted_at"],
        pair[0]["observed_at_hour"], pair[1]["command_id"],
    ))
    inferred = receipt["delivered_at"] - receipt["accepted_at"]
    if inferred not in (0, 1):
        raise ValueError("the declared receipt rule supports observed delays of zero or one hour")
    return {
        "delay_hours": inferred, "inspection_id": inspection["id"],
        "command_id": receipt["command_id"], "accepted_at": receipt["accepted_at"],
        "delivered_at": receipt["delivered_at"],
    }


def _act(state, action, rationale, **fields):
    decision = {"packet_id": agent.packet(state)["packet_id"],
                "action": action, "rationale": rationale, **fields}
    return agent.apply_decision(state, decision)


def _budget_comparison():
    return {
        "baseline": {"plan_installations": PLAN_BUDGET,
                     "model_revision_operations": REVISION_BUDGET,
                     "diagnostics": DIAGNOSTIC_BUDGET},
        "live_llm": {"plan_installations": 8, "model_revision_operations": 8,
                     "diagnostics": 3},
        "interpretation": "The rules have larger planning and revision budgets than the LLM; this is not a compute-matched comparison.",
    }


def _rule_revision(state, rule, execution_inference, *, privileged=False):
    changes = {}
    evidence = []
    if agent.current_world_model(state)["expression"] != rule["expression"]:
        changes["world_expression"] = rule["expression"]
        evidence.extend(row["id"] for row in state["observations"][-RESIDUAL_WINDOW:])
    if (execution_inference is not None
            and agent.current_execution_model(state)["delay_hours"] != execution_inference["delay_hours"]):
        changes["delay_hours"] = execution_inference["delay_hours"]
        if not privileged:
            evidence.append(execution_inference["inspection_id"])
    if not changes:
        return state, False
    confidence = ("supported" if set(changes) == {"delay_hours"} and not privileged
                  else "provisional")
    reason = (
        "Use the declared mean of the last four causal mean7 residuals. "
        + ("The reference additionally receives current execution state."
           if privileged else "Infer execution delay only from the latest inspected delivery receipt.")
    )
    state, _ = _act(state, "revise_models", reason, **changes,
                    confidence=confidence, evidence_ids=list(dict.fromkeys(evidence)))
    return state, True


def _workcounts(state, rule_log, reference_log):
    residual_calls = sum(row["forecast_calls"] for row in rule_log)
    # _act requests a packet, and apply_decision independently checks that same
    # packet. Each call computes one public forecast. New formula admission and
    # every installed plan also compute one forecast, separately from LP solves.
    packet_calls = 2 * len(state["events"])
    planning_calls = state["plan_used"]
    model_admission_calls = len(state["world_models"]) - 1
    diagnostics = state["diagnostic_used"]
    return {
        "accepted_decisions": len(state["events"]),
        "plan_installations": state["plan_used"],
        "numerical_solver_calls": state["solver_calls"],
        "model_revision_operations": state["revision_used"],
        "diagnostics": diagnostics,
        "diagnostic_simulated_hours": diagnostics,
        "ordinary_advance_simulated_hours": state["clock"] - diagnostics,
        "total_simulated_hours": state["clock"],
        "residual_one_hour_forecast_calls": residual_calls,
        "decision_packet_forecast_calls": packet_calls,
        "planning_forecast_calls": planning_calls,
        "model_admissibility_forecast_calls": model_admission_calls,
        "total_forecast_calls": residual_calls + packet_calls + planning_calls + model_admission_calls,
        "current_delay_reads": len(reference_log),
        "current_queue_reads": len(reference_log),
        "privileged_plan_installations": sum(row["plan_installed"] for row in reference_log),
        "future_background_values_read": 0,
        "future_job_sets_read": 0,
    }


def _run_controller(rows, scenario, strategy, *, start_origin, hours):
    if strategy not in dict(STRATEGIES[:-1]):
        raise ValueError("unknown causal strategy")
    state = agent.new_state(rows, scenario=scenario, start_origin=start_origin, hours=hours,
                            agent_id=f"baseline/{strategy}", diagnostic_budget=DIAGNOSTIC_BUDGET,
                            plan_budget=PLAN_BUDGET, revision_budget=REVISION_BUDGET)
    rule_log, reference_log = [], []
    is_rule = strategy in ("receipt_residual_rule", "current_execution_state_reference")
    privileged = strategy == "current_execution_state_reference"

    while state["clock"] < hours:
        now = state["clock"]
        changed = False
        pending = None
        delay = None
        if is_rule:
            rule = residual_rule(agent.history(state))
            rule["hour"] = now
            if privileged:
                # Current state only. No future delay call or private job access.
                delay = agent.true_delay(state)
                pending = [{"id": row["command_id"], "command": copy.deepcopy(row["command"]),
                            "expected_delivery_hour": max(now, row["ready_at"])}
                           for row in state["adapter"]["queue"]]
                inference = {"delay_hours": delay}
            else:
                inference = _latest_receipt_inference(state["inspections"])
            rule["execution_inference"] = copy.deepcopy(inference)
            rule_log.append(rule)
            state, changed = _rule_revision(state, rule, inference, privileged=privileged)

        should_replan = now > 0 or changed
        if privileged:
            record = {"hour": now, "current_delay_hours": delay,
                      "current_pending": copy.deepcopy(pending), "plan_installed": should_replan,
                      "scope": "Current delay and current binding queue only; no future change schedule."}
            if should_replan:
                plan = agent._install_plan(state, pending_override=pending, delay_override=delay,
                                           author="current-execution-state reference",
                                           reason="Hourly reference repair with privileged current execution state and causal demand history.")
                record["plan_id"] = plan["id"]
            reference_log.append(record)
        elif should_replan:
            state, _ = _act(state, "replan", "Install the schedule at the declared replanning cadence.")

        if strategy == "receipt_residual_rule" and now in INSPECTION_HOURS:
            state, _ = _act(state, "inspect_execution",
                            "Perform the predeclared receipt inspection; the existing plan runs for its charged hour.")
        else:
            step = min(4 if strategy == "fixed_model_4h" else 1, hours - now)
            state, _ = _act(state, "advance", "Run the installed schedule until the next declared decision boundary.",
                            hours=step)

    summary = agent.summary(state, evaluator=True)
    summary.update({"start_soc_kwh": state["config"]["initial_soc_kwh"],
                    "terminal_credit_rate": state["config"]["terminal_credit_rate"]})
    episode = agent.public_episode(state)
    episode.update({"baseline_rule_log": rule_log, "reference_state_log": reference_log,
                    "decision_origin": "Declared deterministic rule; these are not LLM decisions.",
                    "privileged_installation_log": bool(privileged)})
    scope = (
        "Causal demand history, current charge, released jobs and ordinary observations. "
        "Additionally receives the current true command delay and binding queue without inspection cost. "
        "Future demand, future job releases, intervention identity and future execution changes are not policy inputs."
        if privileged else
        "Elapsed demand history, current charge, released jobs and ordinary observations only. "
        + ("Delivery delay is inferred from receipts obtained by charged inspections at hours 0, 8 and 16."
           if strategy == "receipt_residual_rule" else
           "The world formula stays mean7 and the assumed execution delay stays zero; no diagnostics are used.")
    )
    return {
        "strategy": strategy, "label": dict(STRATEGIES)[strategy],
        "scenario": scenario, "start_origin": start_origin, "evaluation_hours": hours,
        "summary": summary, "episode": episode,
        "workcounts": _workcounts(state, rule_log, reference_log),
        "information_scope": scope, "causal": True,
        "current_execution_privilege": privileged,
        "budget_comparison": _budget_comparison(),
        "policy_spec": {
            "replan_interval_hours": 4 if strategy == "fixed_model_4h" else 1,
            "initial_plan_counts_toward_budget": True,
            "receipt_inspection_hours": [h for h in INSPECTION_HOURS if h < hours]
                if strategy == "receipt_residual_rule" else [],
            "residual_window_hours": RESIDUAL_WINDOW if is_rule else None,
            "offset_decimal_places": OFFSET_DECIMAL_PLACES if is_rule else None,
            "replan_after_model_revision": True,
            "revision_does_not_cancel_accepted_commands": True,
        },
    }


def _run_hindsight(rows, scenario, *, start_origin, hours):
    config = FacilityConfig()
    # This minimal evaluator view avoids creating an unused causal plan. It is
    # never passed to an ordinary controller or serialized as its observations.
    evaluator = {"trace": rows, "start_origin": start_origin, "scenario": scenario}
    loads = [agent.actual_background(evaluator, hour) for hour in range(hours)]
    calendar_origin = datetime.fromisoformat(rows[start_origin]["timestamp"]).hour
    jobs = new_jobs()
    plan = plan_facility(loads, jobs, config.initial_soc_kwh, start_hour=0,
                         execution_delay_hours=0, expected_pending=[], config=config,
                         calendar_start_hour=calendar_origin)
    plan.update({"id": "hindsight-plan-000", "created_at_hour": 0,
                 "information_scope": "Actual future background demand and all job specifications; execution delay removed."})
    soc, physical = config.initial_soc_kwh, []
    for pulse in plan["issue_schedule"]:
        hour = pulse["issue_hour"]
        outcome = execute_hour(loads[hour], pulse["command"], jobs, soc, hour, config,
                               calendar_hour=(calendar_origin + hour) % 24)
        outcome["timestamp"] = rows[start_origin + hour]["timestamp"]
        physical.append(outcome)
        jobs, soc = outcome["jobs_after"], outcome["soc_after"]
    elapsed_jobs = [copy.deepcopy(job) for job in jobs if job["release_hour"] <= hours]
    totals = {key: sum(row[key] for row in physical) for key in (
        "background_unserved_kwh", "late_backlog_kwh_hours", "total_cost",
        "energy_cost", "exceedance_cost", "throughput_cost",
    )}
    credit = config.terminal_credit_rate * (soc - config.initial_soc_kwh)
    summary = {
        **totals, "completed": True, "hours": hours,
        "accepted_decisions": 0, "invalid_decisions": 0,
        "deadline_shortfall_kwh": sum(job["deadline_shortfall_kwh"] or 0.0 for job in elapsed_jobs),
        "missed_jobs": sum(job["deadline_shortfall_kwh"] is not None
                           and job["deadline_shortfall_kwh"] > NUMERICAL_TOLERANCE for job in elapsed_jobs),
        "end_backlog_kwh": sum(job["remaining_kwh"] for job in elapsed_jobs),
        "released_work_kwh": sum(job["energy_kwh"] for job in elapsed_jobs),
        "job_service_kwh": sum(row["job_service_total_kwh"] for row in physical),
        "start_soc_kwh": config.initial_soc_kwh, "end_soc_kwh": soc,
        "terminal_credit_rate": config.terminal_credit_rate,
        "terminal_credit": credit, "adjusted_objective": totals["total_cost"] - credit,
        "diagnostics_used": 0, "plan_installations": 1,
        "model_revision_operations": 0, "solver_calls": plan["solver_calls"],
        "world_model_changes": 0, "execution_model_changes": 0,
        "jobs": elapsed_jobs, "predictions_submitted": 0, "scenario": scenario,
        "reference_execution_delay_hours": 0,
    }
    summary["score_vector"] = [summary[field] for field in SCORE_FIELDS]
    strategy = "hindsight_physical_relaxation"
    return {
        "strategy": strategy, "label": dict(STRATEGIES)[strategy],
        "scenario": scenario, "start_origin": start_origin, "evaluation_hours": hours,
        "summary": summary,
        "episode": {"schema": "facility-hindsight-reference-v0.6", "plans": [plan],
                    "observations": physical, "jobs": jobs, "summary": copy.deepcopy(summary),
                    "decision_origin": "Noncausal physical relaxation, independently replayed in the world simulator."},
        "workcounts": {
            "accepted_decisions": 0, "plan_installations": 1,
            "numerical_solver_calls": plan["solver_calls"], "model_revision_operations": 0,
            "diagnostics": 0, "diagnostic_simulated_hours": 0,
            "ordinary_advance_simulated_hours": 0, "direct_world_simulated_hours": hours,
            "total_simulated_hours": hours, "residual_one_hour_forecast_calls": 0,
            "decision_packet_forecast_calls": 0, "planning_forecast_calls": 0,
            "model_admissibility_forecast_calls": 0, "total_forecast_calls": 0,
            "current_delay_reads": 0, "current_queue_reads": 0,
            "privileged_plan_installations": 1,
            "future_background_values_read": hours, "future_job_sets_read": 1,
        },
        "information_scope": "Noncausal: actual future background demand and all job release/deadline specifications are exposed at hour 0, and execution delay is removed. This is an optimistic physical relaxation under the stated lexicographic LP priorities and numerical tolerances. It is not an achievable causal control policy, and cost alone is not a componentwise bound when earlier service priorities differ.",
        "causal": False, "current_execution_privilege": False,
        "budget_comparison": _budget_comparison(),
        "policy_spec": {"all_jobs_known_at_start": True, "actual_future_background_known": True,
                        "execution_delay_hours": 0, "same_physical_constraints": True,
                        "same_external_score_vector": list(SCORE_FIELDS),
                        "verification": "Independent facility_world.execute_hour replay of every planned command."},
    }


def run_baselines(rows, scenario, *, start_origin=1008, hours=24):
    """Run the five frozen comparisons, with explicit work and information scope.

    This function performs an evaluation immediately. Callers are responsible
    for honoring any predeclared experiment freeze before using held-out rows.
    Inputs are not mutated. All ordinary controls use released jobs only.
    """
    _validate_request(rows, scenario, start_origin, hours)
    results = [_run_controller(rows, scenario, strategy, start_origin=start_origin, hours=hours)
               for strategy, _ in STRATEGIES[:-1]]
    results.append(_run_hindsight(rows, scenario, start_origin=start_origin, hours=hours))
    return results
