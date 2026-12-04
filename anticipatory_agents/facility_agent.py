"""V0.6 persistent facility operator with fallible world/execution models.

The physical plant and the command adapter are separate from the models used
to plan. A belief revision never changes an installed plan or accepted pulse.
Only elapsed observations and explicitly inspected execution records are public.
"""

from __future__ import annotations

import copy
from datetime import datetime
import math
import statistics

from . import kernel
from .kernel import canonical, digest
from .energy_models import canonical_expression, expression_hash, forecast
from .facility_planner import plan_facility
from .facility_world import (FacilityConfig, new_jobs, idle_command, execute_hour,
                             new_adapter, accept_command, tick_adapter, NUMERICAL_TOLERANCE)


MODEL_SLOTS = {
    "environment": kernel.ModelSlot('world_models', 'active_world_model_id', 'world_belief'),
    "execution": kernel.ModelSlot('execution_models', 'active_execution_model_id', 'execution_belief'),
}


START_ORIGIN = 1008
EPISODE_HOURS = 24
CHANGE_HOUR = 6
DEMAND_INCREMENT = 0.6
SCENARIOS = ("clean", "demand", "delay")

# Deliberate allowlist: delivered pulse contents, ready times, future jobs and
# intervention identity are never ordinary telemetry.
PHYSICAL_PUBLIC_FIELDS = (
    "hour", "calendar_hour", "interval_end_hour", "base_demand_kwh",
    "background_served_kwh", "background_unserved_kwh", "soc_before", "soc_after",
    "ac_charge_kwh", "ac_discharge_kwh", "grid_import_kwh", "grid_hard_limit_kw",
    "tariff", "exceedance_kwh", "energy_cost", "exceedance_cost", "throughput_cost",
    "total_cost", "late_backlog_kwh_hours", "deadline_events", "completed_jobs",
    "energy_balance_residual_kwh", "soc_balance_residual_kwh",
)


def _integer(value, name, low, high):
    return kernel.integer(value, name, low, high, interval_style=False)


def _text(value, name):
    return kernel.nonempty_text(value, name)


def _memory(state, kind, **fields):
    kernel.append_memory(state, kind, clock_key='clock', timestamp_key='hour', **fields)


def history(state):
    past = [{"timestamp": row["timestamp"], "demand_kwh": row["demand_kwh"]}
            for row in state["trace"][:state["start_origin"]]]
    past.extend({"timestamp": row["timestamp"], "demand_kwh": row["base_demand_kwh"]}
                for row in state["observations"])
    return past


def released_jobs(state):
    return copy.deepcopy([j for j in state["jobs"] if j["release_hour"] <= state["clock"]])


def current_world_model(state):
    return kernel.current_model(state, MODEL_SLOTS["environment"])


def current_execution_model(state):
    return kernel.current_model(state, MODEL_SLOTS["execution"])


def installed_plan(state):
    return kernel.current_record(state, "plans", "active_plan_id")


def true_delay(state, hour=None):
    """Evaluator/adapter input. Never used by an ordinary planning call."""
    hour = state["clock"] if hour is None else hour
    return int(state["scenario"] == "delay" and hour >= CHANGE_HOUR)


def actual_background(state, hour):
    """Evaluator/world input, including the declared synthetic intervention."""
    value = state["trace"][state["start_origin"] + hour]["demand_kwh"]
    return value + (DEMAND_INCREMENT if state["scenario"] == "demand" and hour >= CHANGE_HOUR else 0.0)


def expected_pipeline(state):
    """Infer pending pulses using owned beliefs and public evidence only.

    Crucially this never reads state['adapter']. Inspected delivered IDs remove
    disproved queue hypotheses; inspected pending IDs can establish a binding
    pulse even if the current delay model would otherwise place it in the past.
    """
    now = state["clock"]
    delay = current_execution_model(state)["delay_hours"]
    delivered = {r["command_id"] for item in state["inspections"] for r in item["receipts"]}
    latest = state["inspections"][-1] if state["inspections"] else None
    pending_seen = {r["command_id"] for r in latest["pending"]} if latest else set()
    expected = []
    for command in state["issued_commands"]:
        identifier = command["command_id"]
        if identifier in delivered:
            continue
        due = command["accepted_at"] + delay
        explicitly_pending_now = bool(latest and latest["observed_at_hour"] == now and identifier in pending_seen)
        if due >= now or explicitly_pending_now:
            expected.append({"id": identifier, "command": copy.deepcopy(command["command"]),
                             "expected_delivery_hour": max(now, due)})
    return expected


def _install_plan(state, pending_override=None, delay_override=None,
                  author="controller", reason="Install the current model's schedule."):
    """Mutate a detached working state; overrides are for labeled references."""
    if state["clock"] >= state["hours"]:
        raise ValueError("episode has ended")
    kernel.require_budget(state, "plan")
    world = current_world_model(state)
    execution = current_execution_model(state)
    values = forecast(world["expression"], history(state), state["hours"] - state["clock"])
    pending = expected_pipeline(state) if pending_override is None else copy.deepcopy(pending_override)
    delay = execution["delay_hours"] if delay_override is None else delay_override
    plan = plan_facility(values, released_jobs(state), state["soc"], start_hour=state["clock"],
                         execution_delay_hours=delay, expected_pending=pending,
                         config=FacilityConfig(**state["config"]), calendar_start_hour=state["calendar_start_hour"])
    plan.update({"id": f"plan-{len(state['plans']):03d}", "created_at_hour": state["clock"],
                 "author": author, "reason": reason, "forecast_kwh": values,
                 "dependencies": {"world_model_id": world["id"], "world_expression_hash": world["expression_hash"],
                                  "execution_model_id": execution["id"], "assumed_delay_hours": delay,
                                  "observed_history_count": len(history(state)),
                                  "known_job_ids": [j["id"] for j in released_jobs(state)]},
                 "expected_pipeline_input": pending})
    plan["artifact_hash"] = digest(plan)
    kernel.install_plan_artifact(state, plan)
    state["solver_calls"] += plan["solver_calls"]
    _memory(state, "plan_installed", plan_id=plan["id"], dependencies=plan["dependencies"], reason=reason)
    return copy.deepcopy(plan)


def new_state(rows, *, scenario="clean", start_origin=START_ORIGIN, hours=EPISODE_HOURS,
              agent_id="facility-agent", diagnostic_budget=3, plan_budget=8, revision_budget=8):
    if scenario not in SCENARIOS:
        raise ValueError("unknown scenario")
    _integer(start_origin, "start_origin", 504, 1_000_000)
    if start_origin % 24:
        raise ValueError("start_origin must be a whole-day boundary")
    _integer(hours, "hours", 1, 24)
    _integer(diagnostic_budget, "diagnostic_budget", 0, 3)
    _integer(plan_budget, "plan_budget", 1, 100)
    _integer(revision_budget, "revision_budget", 0, 100)
    _text(agent_id, "agent_id")
    if not isinstance(rows, (list, tuple)) or len(rows) < start_origin + hours:
        raise ValueError("not enough hourly observations")
    world = {"id": "world-000", "expression": "mean7", "expression_hash": expression_hash("mean7"),
             "created_at_hour": 0, "author": "supplied setup"}
    execution = {"id": "execution-000", "delay_hours": 0,
                 "description": "Immediate delivery of accepted hourly pulses.",
                 "created_at_hour": 0, "author": "supplied setup"}
    config = FacilityConfig()
    state = {"schema": "facility-agent-v0.6", "agent_id": agent_id, "scenario": scenario,
             "trace": copy.deepcopy(list(rows)), "start_origin": start_origin, "clock": 0,
             "hours": hours, "cursor": start_origin, "stop": start_origin + hours,
             "calendar_start_hour": datetime.fromisoformat(rows[start_origin]["timestamp"]).hour,
             "config": config.to_dict(), "soc": config.initial_soc_kwh, "jobs": new_jobs(),
             "adapter": new_adapter(), "issued_commands": [], "observations": [], "physical_history": [],
             "world_models": [world], "execution_models": [execution],
             "active_world_model_id": world["id"], "active_execution_model_id": execution["id"],
             "world_belief": {"model_id": world["id"], "confidence": "provisional", "evidence_ids": ["setup-000"],
                              "reason": "Supplied working demand model; future reliability is uncertain."},
             "execution_belief": {"model_id": execution["id"], "confidence": "provisional", "evidence_ids": ["setup-000"],
                                  "reason": "Supplied working execution assumption; changes require evidence."},
             "plans": [], "active_plan_id": None, "plan_budget": plan_budget, "plan_used": 0, "solver_calls": 0,
             "revision_budget": revision_budget, "revision_used": 0,
             "diagnostic_budget": diagnostic_budget, "diagnostic_used": 0,
             "inspections": [], "validations": [], "predictions": [],
             "events": [], "memory": [], "invalid_decisions": [], "decision_index": 0}
    _memory(state, "setup", evidence_id="setup-000", world_model=world, execution_model=execution,
            description="Supplied assumptions, not a fabricated calibration experiment. Jobs become visible on release.")
    _install_plan(state, author="supplied setup", reason="Common initial schedule from the supplied models and the initially released job.")
    return state


def contract():
    return {
        "mission": "Operate this facility until the episode ends. All released jobs are mandatory. Protect background service, finish work by deadlines, minimize remaining late work, then energy cost. Do not change this external success rule.",
        "priorities": ["background_unserved_kwh", "deadline_shortfall_kwh", "late_backlog_kwh_hours", "end_backlog_kwh", "terminal_adjusted_energy_cost"],
        "physical": "One shared 1 kW service resource, one battery, and a hard site grid-import limit. Background demand receives priority, then commanded job service by earliest deadline, then requested battery charging. Battery discharge can support service. No export. Costs are arbitrary simulation units.",
        "time": "Hourly intervals. Deadline d scores remaining work after interval d-1; later service cannot erase that deadline shortfall. Late work may continue. advance moves 1..4 hours. Each diagnostic moves 1 hour while the installed schedule continues. Model revision and plan installation consume no simulated time, but their counts are limited. LLM wall-clock time is not simulation time.",
        "commands": "The installed schedule issues one hourly pulse each hour. Acceptance is distinct from delivery. The command adapter is a FIFO queue delivering at most one due pulse per hour. Accepted pulses are binding. Replanning changes unsent commands only. There is no held setpoint when no pulse arrives.",
        "agent_boundary": "The controller, models, memory, planner and command adapter belong to this agent. The physical facility, background demand and arriving jobs form the environment. Model assumptions are fallible.",
        "models": "The world predictor is a bounded arithmetic expression. The execution model supports delay_hours 0 or 1, and predicts the command pipeline from issued commands and inspected records. Numerical planning uses these submitted beliefs; it does not inspect the true queue. A previously admitted formula can become invalid on new observations. The packet reports that computation failure without replacing the model or installed plan. You can revise the model or continue the existing plan; replanning requires a valid current forecast.",
        "features": {"lag24": "Same forecast hour yesterday", "lag168": "Same forecast hour seven days ago",
                     "mean3/mean7/mean14": "Same-hour means over preceding days", "median7": "Same-hour median over seven days",
                     "trend": "Last 24-hour mean / last 168-hour mean, bounded 0.5..2", "hour": "Forecast clock hour 0..23", "weekday": "Monday 0..Sunday 6"},
        "grammar": "Numbers, named features, arithmetic + - * /, min/max/abs, numeric comparisons and Python conditional expressions. Predictions must be finite in 0..20. No automatic coefficient fitting.",
        "plan_dependencies": "An installed plan retains the models, pipeline and known jobs used to create it. Revising a model does not replace that plan. Use replan explicitly when you judge a replacement appropriate. Future job arrivals and future demand are unavailable.",
        "planner": "A common numerical LP scheduler solves successive priorities: background shortfall, future deadline shortfall, late-backlog area, final backlog, then energy cost with fixed terminal-inventory credit 0.171*(finalSoC-initialSoC). No hard final-charge target. Planning forecasts and completion times are conditional on the submitted models.",
        "actions": {
            "advance": "Run the installed schedule for 1..4 hours; receive observations. Optional anticipation is recorded before execution.",
            "inspect_execution": "Spend one diagnostic and advance one hour, then inspect recent acceptance/delivery receipts and the pending acceptance records. Returns ordinary records, not an evaluator diagnosis.",
            "analyze_world": "Spend one diagnostic and advance one hour. Compare expression with the active predictor on the last validation_hours of history available BEFORE the diagnostic started; choose 6, 24, 72 or 168. Uses one-hour causal forecasts at each historical origin. Does not activate a model or replan.",
            "revise_models": "Explicitly submit world_expression and/or delay_hours, with confidence, evidence_ids and rationale. Changes the active beliefs only. Accepted pulses and installed plan remain unchanged.",
            "replan": "Compute and install a replacement schedule from the current world/execution models, observed charge and released jobs. Does not cancel accepted pulses."
        },
        "decision_schema": {"required": ["packet_id", "action", "rationale"],
                            "advance": {"hours": "integer1..4"},
                            "analyze_world": {"expression": "bounded formula", "validation_hours": "6,24,72 or168; default24"},
                            "revise_models": {"world_expression": "optional formula", "delay_hours": "optional0 or1; at least one model field required",
                                              "confidence": "provisional, supported or uncertain", "evidence_ids": "list of existing setup/observation/inspection/validation/plan ids"},
                            "anticipation": {"next_command_delay_hours": "optional0 or1", "job_completion_by": "optional list of {job_id,hour} for released jobs", "reason": "explanation; at least one prediction required; attach to advance or diagnostic"}},
        "evidence": "A supported belief is your claim with existing citations; the runtime does not establish that the claim is correct. Historical formula selection sees the elapsed history and is not an unbiased prospective estimate. Outcome predictions are retained before action; hidden execution accuracy is scored privately, not returned as a truth flag.",
    }


def packet(state):
    if state["clock"] >= state["hours"]:
        return {"done": True, "summary": summary(state)}
    observed = history(state)
    current = current_world_model(state)
    # A fallible formula may cross a bound or divide by zero after new public
    # observations arrive. This must not prevent the controller from seeing its
    # own computation failure or submitting a correction. The installed plan
    # remains a separate, immutable artifact and can continue to operate.
    try:
        current_forecast = forecast(current["expression"], observed, state["hours"] - state["clock"])
        forecast_status = {"valid": True, "error": None}
    except ValueError as error:
        current_forecast = None
        forecast_status = {"valid": False, "error": str(error)}
    result = {"done": False, "agent_id": state["agent_id"],
              "instructions": "You are this facility's persistent controller. Use only the public packet and your elapsed observations. Decide whether to continue the plan, investigate a discrepancy, revise a world/execution model, or explicitly replace a plan. Make useful prospective predictions when warranted. Return one JSON decision bound to packet_id.",
              "hour": state["clock"], "hours_remaining": state["hours"] - state["clock"],
              "decision_index": state["decision_index"], "observation_cutoff": observed[-1]["timestamp"],
              "battery_soc_kwh": state["soc"], "physical_config": copy.deepcopy(state["config"]),
              "released_jobs": released_jobs(state), "world_models": copy.deepcopy(state["world_models"]),
              "execution_models": copy.deepcopy(state["execution_models"]),
              "world_belief": copy.deepcopy(state["world_belief"]), "execution_belief": copy.deepcopy(state["execution_belief"]),
              "active_world_model_id": state["active_world_model_id"], "active_execution_model_id": state["active_execution_model_id"],
              "current_world_forecast_kwh": current_forecast,
              "current_world_forecast_status": forecast_status,
              "installed_plan": copy.deepcopy(installed_plan(state)),
              "expected_pipeline_under_current_belief": expected_pipeline(state),
              "recent_background_history": observed[-48:], "recent_observations": copy.deepcopy(state["observations"][-8:]),
              "issued_commands": copy.deepcopy(state["issued_commands"]), "chronological_memory": copy.deepcopy(state["memory"]),
              "available_evidence_ids": sorted(_evidence_ids(state)),
              "diagnostics_remaining": state["diagnostic_budget"] - state["diagnostic_used"],
              "plan_installations_remaining": state["plan_budget"] - state["plan_used"],
              "model_revisions_remaining": state["revision_budget"] - state["revision_used"],
              "contract": contract()}
    self_id = f"{state['agent_id']}/self@{state['decision_index']}"
    result["self_model"] = kernel.self_reference(state, {'environment_model': state['active_world_model_id'], 'execution_model': state['active_execution_model_id'], 'installed_plan': state['active_plan_id'], 'memory': 'chronological_memory', 'controller': 'external LLM', 'actuation': 'owned command adapter, whose true state is not automatically known'}, world_belief=copy.deepcopy(state['world_belief']), execution_belief=copy.deepcopy(state['execution_belief']), installed_plan_dependencies=copy.deepcopy(installed_plan(state)['dependencies']), description="Finite references to the agent's models and means of acting; supplied organization, not evidence of conscious experience.")
    result["packet_id"] = digest(result)
    return result


def _evidence_ids(state):
    return kernel.evidence_ids(state, ('observations', 'inspections', 'validations', 'plans'))


def _world_model(state, expression):
    expression = canonical_expression(expression)
    existing = kernel.find_model(state, MODEL_SLOTS["environment"], expression=expression)
    if existing:
        return existing
    forecast(expression, history(state), state["hours"] - state["clock"])
    model = {"id": f"world-{len(state['world_models']):03d}", "expression": expression,
             "expression_hash": expression_hash(expression), "created_at_hour": state["clock"], "author": "controller proposal"}
    model = kernel.register_model(state, MODEL_SLOTS["environment"], model)
    _memory(state, "world_model_created", model=model)
    return model


def _execution_model(state, delay):
    _integer(delay, "delay_hours", 0, 1)
    existing = kernel.find_model(state, MODEL_SLOTS["execution"], delay_hours=delay)
    if existing:
        return existing
    model = {"id": f"execution-{len(state['execution_models']):03d}", "delay_hours": delay,
             "description": "Immediate delivery of accepted hourly pulses." if delay == 0 else "One-hour command-delivery delay with a FIFO pipeline.",
             "created_at_hour": state["clock"], "author": "controller proposal"}
    model = kernel.register_model(state, MODEL_SLOTS["execution"], model)
    _memory(state, "execution_model_created", model=model)
    return model


def _advance_one(state):
    hour = state["clock"]
    if hour >= state["hours"]:
        raise ValueError("cannot advance beyond episode end")
    plan = installed_plan(state)
    scheduled = next((x for x in plan["issue_schedule"] if x["issue_hour"] == hour), None)
    command = copy.deepcopy(scheduled["command"] if scheduled else idle_command())
    state["adapter"], accepted = accept_command(state["adapter"], command, hour, true_delay(state, hour),
                                                f"command-{hour:03d}", plan["id"], config=FacilityConfig(**state["config"]))
    public_acceptance = {key: copy.deepcopy(accepted[key]) for key in ("command_id", "plan_id", "accepted_at", "command")}
    state["issued_commands"].append(public_acceptance)
    state["adapter"], delivered = tick_adapter(state["adapter"], hour)
    timestamp = state["trace"][state["start_origin"] + hour]["timestamp"]
    physical = execute_hour(actual_background(state, hour), delivered["command"] if delivered else idle_command(),
                            state["jobs"], state["soc"], hour, FacilityConfig(**state["config"]),
                            calendar_hour=datetime.fromisoformat(timestamp).hour)
    state["physical_history"].append(copy.deepcopy(physical))
    state["jobs"] = physical["jobs_after"]
    state["soc"] = physical["soc_after"]
    visible_ids = {j["id"] for j in state["jobs"] if j["release_hour"] <= hour}
    observation = {key: copy.deepcopy(physical[key]) for key in PHYSICAL_PUBLIC_FIELDS}
    observation.update({"id": f"observation-{hour:03d}", "timestamp": timestamp,
                        "issued_command": public_acceptance,
                        "job_service_kwh": {k: v for k, v in physical["job_service_kwh"].items() if k in visible_ids},
                        "job_service_total_kwh": physical["job_service_total_kwh"],
                        "jobs_after": [copy.deepcopy(j) for j in state["jobs"] if j["id"] in visible_ids]})
    predicted = next((r for r in plan["predicted_hourly"] if r["hour"] == hour), None)
    if predicted:
        observation["previously_predicted_by_plan"] = {"plan_id": plan["id"],
            "base_demand_kwh": plan["forecast_kwh"][hour - plan["created_at_hour"]],
            "soc_after": predicted["soc_after"], "job_service_kwh": copy.deepcopy(predicted["job_service_kwh"])}
    state["observations"].append(observation)
    state["clock"] += 1
    state["cursor"] += 1
    return copy.deepcopy(observation)


def _inspect(state):
    # This is the only live-controller path from the true adapter ledger into
    # public evidence. Ready times and intervention labels are not copied.
    fields = ("command_id", "plan_id", "accepted_at", "delivered_at", "command")
    receipts = [{k: copy.deepcopy(r[k]) for k in fields} for r in state["adapter"]["receipts"][-8:]]
    pending_fields = ("command_id", "plan_id", "accepted_at", "command")
    pending = [{k: copy.deepcopy(r[k]) for k in pending_fields} for r in state["adapter"]["queue"]]
    record = {"id": f"inspection-{len(state['inspections']):03d}", "observed_at_hour": state["clock"],
              "receipts": receipts, "pending": pending,
              "scope": "Acceptance and delivery timestamps for recent completed pulses, plus currently pending acceptance records. Physical service can still be curtailed after delivery."}
    state["inspections"].append(record)
    return copy.deepcopy(record)


def _evaluate_world(state, expression, window):
    if window not in (6, 24, 72, 168) or isinstance(window, bool):
        raise ValueError("validation_hours must be6,24,72 or168")
    observed = history(state)
    candidate = _world_model(state, expression)
    incumbent = current_world_model(state)
    records = {}
    for label, model in (("candidate", candidate), ("incumbent", incumbent)):
        folds = []
        for origin in range(len(observed) - window, len(observed)):
            predicted = forecast(model["expression"], observed[:origin], 1)[0]
            actual = observed[origin]["demand_kwh"]
            folds.append({"origin_index": origin, "timestamp": observed[origin]["timestamp"],
                          "training_cutoff": observed[origin - 1]["timestamp"],
                          "forecast": predicted, "actual": actual, "error": predicted - actual})
        errors = [f["error"] for f in folds]
        records[label] = {"model_id": model["id"], "expression": model["expression"],
                          "expression_hash": model["expression_hash"], "mae": statistics.fmean(abs(x) for x in errors),
                          "bias": statistics.fmean(errors), "rmse": math.sqrt(statistics.fmean(x*x for x in errors)), "folds": folds}
    record = {"id": f"validation-{len(state['validations']):03d}", "started_at_hour": state["clock"],
              "history_cutoff": observed[-1]["timestamp"], "history_count": len(observed),
              "origin_start": len(observed) - window, "validation_end_index_exclusive": len(observed),
              "validation_hours": window, **records,
              "mae_delta": records["candidate"]["mae"] - records["incumbent"]["mae"],
              "forecast_calls": 2 * window, "delta_definition": "candidate minus incumbent"}
    state["validations"].append(record)
    return copy.deepcopy(record)


def _record_prediction(state, value, action):
    if value is None:
        return
    if action not in ("advance", "inspect_execution", "analyze_world") or not isinstance(value, dict):
        raise ValueError("anticipation must accompany an action that advances time")
    if set(value) - {"next_command_delay_hours", "job_completion_by", "reason"}:
        raise ValueError("unknown anticipation field")
    _text(value.get("reason"), "anticipation reason")
    if "next_command_delay_hours" not in value and not value.get("job_completion_by"):
        raise ValueError("anticipation needs at least one prediction")
    if "next_command_delay_hours" in value:
        _integer(value["next_command_delay_hours"], "next_command_delay_hours", 0, 1)
    jobs = value.get("job_completion_by", [])
    if not isinstance(jobs, list):
        raise ValueError("job_completion_by must be a list")
    known = {j["id"] for j in released_jobs(state)}
    seen = set()
    for prediction in jobs:
        if not isinstance(prediction, dict) or set(prediction) != {"job_id", "hour"}:
            raise ValueError("completion predictions need exactly job_id and hour")
        if prediction["job_id"] not in known or prediction["job_id"] in seen:
            raise ValueError("completion predictions need unique released job ids")
        seen.add(prediction["job_id"])
        _integer(prediction["hour"], "completion hour", state["clock"] + 1, state["hours"])
    state["predictions"].append({"id": f"prediction-{len(state['predictions']):03d}",
        "created_at_hour": state["clock"], "created_at_decision": state["decision_index"],
        "next_command_id": f"command-{state['clock']:03d}", "prediction": copy.deepcopy(value),
        "world_model_id": state["active_world_model_id"], "execution_model_id": state["active_execution_model_id"],
        "plan_id": state["active_plan_id"]})


ACTION_FIELDS = {'advance': {'hours'}, 'inspect_execution': set(), 'analyze_world': {'expression', 'validation_hours'}, 'revise_models': {'world_expression', 'delay_hours', 'confidence', 'evidence_ids'}, 'replan': set()}

DECISION_SCHEMA = kernel.DecisionSchema(ACTION_FIELDS)


def _action_advance(new, decision):
    action = decision["action"]
    reason = decision["rationale"]
    hours = _integer(decision.get('hours'), 'hours', 1, 4)
    if new['clock'] + hours > new['hours']:
        raise ValueError('advance exceeds remaining episode hours')
    observations = [_advance_one(new) for _ in range(hours)]
    result = {'action': action, 'observations': observations}
    return result


def _action_diagnostic(new, decision):
    action = decision["action"]
    reason = decision["rationale"]
    kernel.require_budget(new, "diagnostic")
    kernel.spend_budget(new, "diagnostic")
    validation = _evaluate_world(new, decision.get('expression'), decision.get('validation_hours', 24)) if action == 'analyze_world' else None
    observation = _advance_one(new)
    result = {'action': action, 'observations': [observation]}
    if action == 'inspect_execution':
        result['inspection'] = _inspect(new)
    else:
        validation['returned_at_hour'] = new['clock']
        new['validations'][-1]['returned_at_hour'] = new['clock']
        result['validation'] = validation
    return result


def _action_revise_models(new, decision):
    action = decision["action"]
    reason = decision["rationale"]
    kernel.require_budget(new, "revision")
    if 'world_expression' not in decision and 'delay_hours' not in decision:
        raise ValueError('revise_models needs a world expression or execution delay')
    confidence = kernel.validate_confidence(decision.get("confidence"), error='unknown confidence')
    ids = kernel.validate_evidence(decision.get("evidence_ids"), _evidence_ids(new),
        require_nonempty=False, error='evidence_ids must be unique known evidence ids')
    if confidence == 'supported' and (not ids):
        raise ValueError('supported belief requires cited evidence')
    kernel.spend_budget(new, "revision")
    if 'world_expression' in decision:
        model = _world_model(new, decision['world_expression'])
        kernel.adopt_model(new, MODEL_SLOTS["environment"], model, belief={'model_id': model['id'], 'confidence': confidence, 'evidence_ids': copy.deepcopy(ids), 'reason': reason})
    if 'delay_hours' in decision:
        model = _execution_model(new, decision['delay_hours'])
        kernel.adopt_model(new, MODEL_SLOTS["execution"], model, belief={'model_id': model['id'], 'confidence': confidence, 'evidence_ids': copy.deepcopy(ids), 'reason': reason})
    result = {'action': action, 'world_belief': copy.deepcopy(new['world_belief']), 'execution_belief': copy.deepcopy(new['execution_belief']), 'installed_plan_id': new['active_plan_id']}
    return result


def _action_replan(new, decision):
    action = decision["action"]
    reason = decision["rationale"]
    result = {'action': action, 'plan': _install_plan(new, reason=reason)}
    return result


def _finalize_decision(new, state, decision, result, request):
    action = decision["action"]
    reason = decision["rationale"]
    before = {"hour": state["clock"], "world_model_id": state["active_world_model_id"],
              "execution_model_id": state["active_execution_model_id"], "plan_id": state["active_plan_id"]}
    _memory(new, "controller_decision", action=action, rationale=reason,
            result_reference=(result.get("inspection", {}).get("id") or result.get("validation", {}).get("id")
                              or result.get("plan", {}).get("id")))
    event = {"decision_index": new["decision_index"], "packet_id": request["packet_id"],
             "decision": copy.deepcopy(decision), "before": before,
             "after": {"hour": new["clock"], "world_model_id": new["active_world_model_id"],
                       "execution_model_id": new["active_execution_model_id"], "plan_id": new["active_plan_id"]},
             "world_belief_before": copy.deepcopy(state["world_belief"]),
             "execution_belief_before": copy.deepcopy(state["execution_belief"]),
             "world_belief_after": copy.deepcopy(new["world_belief"]),
             "execution_belief_after": copy.deepcopy(new["execution_belief"]),
             "result": copy.deepcopy(result)}
    new["events"].append(event)


def apply_decision(state, decision):
    """Apply the common atomic lifecycle to this domain's registered actions."""
    return kernel.run_decision(state, decision, packet_fn=packet,
        schema=DECISION_SCHEMA, handlers={
            'advance': _action_advance,
            'inspect_execution': _action_diagnostic,
            'analyze_world': _action_diagnostic,
            'revise_models': _action_revise_models,
            'replan': _action_replan},
        prepare=lambda working, chosen: _record_prediction(working, chosen.get("anticipation"), chosen["action"]),
        finalize=_finalize_decision)


def evaluate_predictions(state):
    records = []
    receipts = {r["command_id"]: r for r in state["adapter"]["receipts"]}
    jobs = {j["id"]: j for j in state["jobs"]}
    for prediction in state["predictions"]:
        checks = []
        value = prediction["prediction"]
        if "next_command_delay_hours" in value:
            receipt = receipts.get(prediction["next_command_id"])
            actual = receipt["delivered_at"] - receipt["accepted_at"] if receipt else None
            checks.append({"kind": "command_delay", "predicted": value["next_command_delay_hours"], "actual": actual,
                           "status": "unresolved" if actual is None else "fulfilled" if actual == value["next_command_delay_hours"] else "contradicted"})
        for item in value.get("job_completion_by", []):
            completed = jobs[item["job_id"]]["completed_at"]
            status = ("fulfilled" if completed is not None and completed <= item["hour"] else
                      "contradicted" if state["clock"] >= item["hour"] else "unresolved")
            checks.append({"kind": "job_completion", "job_id": item["job_id"], "predicted_by_hour": item["hour"],
                           "actual_completed_at": completed, "status": status})
        records.append({**copy.deepcopy(prediction), "checks": checks})
    return records


def summary(state, *, evaluator=False):
    observations = state["observations"]
    jobs = released_jobs(state)
    total = sum(o["total_cost"] for o in observations)
    credit = state["config"]["terminal_credit_rate"] * (state["soc"] - state["config"]["initial_soc_kwh"])
    result = {"completed": state["clock"] >= state["hours"], "hours": state["clock"],
              "accepted_decisions": len(state["events"]), "invalid_decisions": len(state["invalid_decisions"]),
              "background_unserved_kwh": sum(o["background_unserved_kwh"] for o in observations),
              "deadline_shortfall_kwh": sum(j["deadline_shortfall_kwh"] or 0.0 for j in jobs),
              "missed_jobs": sum(j["deadline_shortfall_kwh"] is not None and j["deadline_shortfall_kwh"] > NUMERICAL_TOLERANCE for j in jobs),
              "late_backlog_kwh_hours": sum(o["late_backlog_kwh_hours"] for o in observations),
              "end_backlog_kwh": sum(j["remaining_kwh"] for j in jobs),
              "released_work_kwh": sum(j["energy_kwh"] for j in jobs),
              "job_service_kwh": sum(o["job_service_total_kwh"] for o in observations),
              "total_cost": total, "energy_cost": sum(o["energy_cost"] for o in observations),
              "exceedance_cost": sum(o["exceedance_cost"] for o in observations),
              "throughput_cost": sum(o["throughput_cost"] for o in observations),
              "terminal_credit": credit, "adjusted_objective": total - credit, "end_soc_kwh": state["soc"],
              "diagnostics_used": state["diagnostic_used"], "plan_installations": state["plan_used"],
              "model_revision_operations": state["revision_used"], "solver_calls": state["solver_calls"],
              "world_model_changes": sum(e["before"]["world_model_id"] != e["after"]["world_model_id"] for e in state["events"]),
              "execution_model_changes": sum(e["before"]["execution_model_id"] != e["after"]["execution_model_id"] for e in state["events"]),
              "final_world_belief": copy.deepcopy(state["world_belief"]),
              "final_execution_belief": copy.deepcopy(state["execution_belief"]), "jobs": jobs,
              "predictions_submitted": len(state["predictions"])}
    result["score_vector"] = [result[k] for k in ("background_unserved_kwh", "deadline_shortfall_kwh",
                                                 "late_backlog_kwh_hours", "end_backlog_kwh", "adjusted_objective")]
    if evaluator:
        result["scenario"] = state["scenario"]
        result["final_delay_model_correct"] = current_execution_model(state)["delay_hours"] == true_delay(state)
        result["outcome_predictions"] = evaluate_predictions(state)
        statuses = {}
        for prediction in result["outcome_predictions"]:
            for check in prediction["checks"]:
                statuses[check["status"]] = statuses.get(check["status"], 0) + 1
        result["prediction_check_statuses"] = statuses
        result["model_revision_plan_repair"] = []
        for event in state["events"]:
            if event["decision"]["action"] != "revise_models" or (event["before"]["world_model_id"] == event["after"]["world_model_id"] and event["before"]["execution_model_id"] == event["after"]["execution_model_id"]):
                continue
            following = next((e for e in state["events"] if e["decision_index"] > event["decision_index"] and e["decision"]["action"] == "replan"), None)
            matches = {key: bool(following and following["result"]["plan"]["dependencies"][key] == event["after"][key])
                       for key in ("world_model_id", "execution_model_id")
                       if event["before"][key] != event["after"][key]}
            result["model_revision_plan_repair"].append({"revision_decision": event["decision_index"],
                "revision_hour": event["before"]["hour"], "next_replan_decision": following["decision_index"] if following else None,
                "next_replan_hour": following["before"]["hour"] if following else None,
                "hours_before_next_replan_or_end": (following["before"]["hour"] if following else state["clock"]) - event["before"]["hour"],
                "following_plan_model_matches_revision": matches,
                "revision_dependencies_installed": bool(matches and all(matches.values())),
                "timing_metadata_only": True})
    return result


def public_episode(state):
    return {"schema": state["schema"], "agent_id": state["agent_id"],
            "world_models": copy.deepcopy(state["world_models"]), "execution_models": copy.deepcopy(state["execution_models"]),
            "plans": copy.deepcopy(state["plans"]), "issued_commands": copy.deepcopy(state["issued_commands"]),
            "observations": copy.deepcopy(state["observations"]), "inspections": copy.deepcopy(state["inspections"]),
            "validations": copy.deepcopy(state["validations"]), "predictions": copy.deepcopy(state["predictions"]),
            "events": copy.deepcopy(state["events"]), "invalid_decisions": copy.deepcopy(state["invalid_decisions"]),
            "summary": summary(state)}
