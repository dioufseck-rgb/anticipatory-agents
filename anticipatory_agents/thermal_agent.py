"""An anticipatory thermal controller using the unchanged shared agent kernel.

Owned loss/gain estimates and an explicitly anchored heat-state estimate are
separate from the simulated plant. Diagnostics provide evidence; adoption and
replanning remain explicit decisions. This is a synthetic control experiment.
"""

from __future__ import annotations

import copy
import math

from . import kernel
from .kernel import digest
from .thermal_cases import get_case, validate_case, public_task
from .thermal_world import execute_step
from .thermal_planner import predict_step, plan_thermal


MODEL_SLOTS = {
    "environment": kernel.ModelSlot("world_models", "active_world_model_id", "world_belief"),
    "execution": kernel.ModelSlot("execution_models", "active_execution_model_id", "execution_belief"),
}
PLANNING_HORIZON = 6
ACTION_FIELDS = {
    "advance": {"steps", "anticipation"},
    "inspect_heater": set(),
    "test_heater": set(),
    "revise_models": {"loss_rate", "gain_c", "heat_state_c", "confidence", "evidence_ids"},
    "replan": {"policy"},
}
DECISION_SCHEMA = kernel.DecisionSchema(
    ACTION_FIELDS,
    common_fields=frozenset({"packet_id", "action", "rationale"}),
)


def number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number in [{low}, {high}]")
    try:
        valid = math.isfinite(value) and low <= value <= high
    except (OverflowError, TypeError):
        valid = False
    if not valid:
        raise ValueError(f"{name} must be a finite number in [{low}, {high}]")
    return float(value)


def done(state):
    return state["clock"] >= state["task"]["steps"]


def current_world_model(state):
    return kernel.current_model(state, MODEL_SLOTS["environment"])


def current_execution_model(state):
    return kernel.current_model(state, MODEL_SLOTS["execution"])


def installed_plan(state):
    return kernel.current_record(state, "plans", "active_plan_id")


def _memory(state, kind, **fields):
    kernel.append_memory(state, kind, clock_key="clock", timestamp_key="step", **fields)


def evidence_ids(state):
    return sorted(kernel.evidence_ids(state, ("observations", "diagnostics", "plans")))


def estimated_heat(state):
    """Propagate an owned anchor through elapsed, publicly recorded commands."""
    model = current_execution_model(state)
    reference = model["reference_step"]
    if not 0 <= reference <= state["clock"]:
        raise ValueError("execution model has an invalid reference step")
    heat = model["heat_state_c"]
    rho = state["task"]["rho"]
    elapsed = [record for record in state["issued_commands"]
               if reference <= record["step"] < state["clock"]]
    if [record["step"] for record in elapsed] != list(range(reference, state["clock"])):
        raise ValueError("public command history is incomplete since the heat-state anchor")
    for record in elapsed:
        heat = rho * heat + (1 - rho) * model["gain_c"] * record["power"]
    return heat


def _install_plan(state, *, policy="anticipatory", author="controller", reason="Plan from current owned models."):
    if done(state):
        raise ValueError("episode has ended")
    kernel.require_budget(state, "plan")
    world = current_world_model(state)
    execution = current_execution_model(state)
    heat = estimated_heat(state)
    plan = plan_thermal(state["task"], state["temperature_c"], heat,
                        start_step=state["clock"], loss_rate=world["loss_rate"],
                        gain_c=execution["gain_c"], policy=policy,
                        horizon=PLANNING_HORIZON)
    plan.update({"id": f"plan-{len(state['plans']):03d}", "created_at_step": state["clock"],
                 "author": author, "reason": reason,
                 "dependencies": {"world_model_id": world["id"], "execution_model_id": execution["id"],
                                  "public_temperature_c": state["temperature_c"],
                                  "estimated_heat_c": heat,
                                  "command_history_count": len(state["issued_commands"])}})
    plan["artifact_hash"] = digest(plan)
    kernel.install_plan_artifact(state, plan)
    _memory(state, "plan_installed", plan_id=plan["id"], policy=policy,
            dependencies=plan["dependencies"])
    return copy.deepcopy(plan)


def new_state(case=None, *, scenario="clean", agent_id="thermal-agent",
              diagnostic_budget=4, plan_budget=32, revision_budget=8):
    case = validate_case(get_case(scenario) if case is None else case)
    task = public_task(case)
    kernel.nonempty_text(agent_id, "agent_id")
    kernel.integer(diagnostic_budget, "diagnostic_budget", 0, 100)
    kernel.integer(plan_budget, "plan_budget", 1, 100)
    kernel.integer(revision_budget, "revision_budget", 0, 100)
    world = {"id": "world-000", "loss_rate": task["initial_loss_rate"],
             "created_at_step": 0, "author": "supplied setup"}
    execution = {"id": "execution-000", "gain_c": task["initial_gain_c"],
                 "heat_state_c": task["initial_heat_estimate_c"], "reference_step": 0,
                 "created_at_step": 0, "author": "supplied setup"}
    def belief(model, reason):
        return {"model_id": model["id"], "confidence": "provisional",
                "evidence_ids": ["setup-000"], "reason": reason}
    state = {"schema": "thermal-agent-v0.10", "agent_id": agent_id, "case": case,
             "task": task, "clock": 0, "temperature_c": task["initial_temperature_c"],
             "physical_heat_c": case["physical"]["initial_heat_c"],
             "world_models": [world], "active_world_model_id": world["id"],
             "execution_models": [execution], "active_execution_model_id": execution["id"],
             "world_belief": belief(world, "Supplied loss model; continued validity is uncertain."),
             "execution_belief": belief(execution, "Supplied heater gain and initial heat estimate; continued validity is uncertain."),
             "plans": [], "active_plan_id": None,
             "diagnostic_budget": diagnostic_budget, "diagnostic_used": 0,
             "plan_budget": plan_budget, "plan_used": 0,
             "revision_budget": revision_budget, "revision_used": 0,
             "observations": [], "diagnostics": [], "expectations": [], "issued_commands": [],
             "physical_history": [], "memory": [], "events": [], "invalid_decisions": [],
             "decision_index": 0}
    _memory(state, "setup", evidence_id="setup-000",
            description="Supplied provisional loss, gain, and heat-state estimates; the comfort and weather forecast schedules are public.")
    _install_plan(state, author="supplied setup", reason="Common initial anticipatory plan from supplied owned models.")
    return state


def contract():
    return {
        "mission": "Complete the public thermal episode. First minimize TOTAL required-band violation in degree-minutes, then electricity cost. Public occupied[i] selects the band for temperature AFTER interval i. Occupied and unoccupied deviations are also reported separately. All coefficients and temperature bands are synthetic experiment choices, not calibrated building or health recommendations.",
        "dynamics": "For one interval: q_next = rho*q_before + (1-rho)*gain_c*power; T_next = T_before + loss_rate*(outdoor_c-T_before) + q_next. q is the residual heater contribution, in degrees C per interval, and persists after power changes. rho and power levels are known; loss, gain and q estimates can be wrong. Power is 0, 0.5 or 1. Weather forecasts and comfort schedule are supplied for the whole pilot; the actual interval's outdoor value is observed on return.",
        "time": "One step is public_task.minutes_per_step minutes. advance executes 1..4 intervals, stopping at the episode end. Each diagnostic consumes one interval, one diagnostic count, and the electricity/comfort effects of that interval. Revisions and replanning consume count budgets but zero simulated time. LLM wall-clock time is not charged.",
        "models": "The world model contains loss_rate in [0,0.2]. The execution model contains gain_c in [0,3], heat_state_c in [0,5], and reference_step. Its heat anchor is propagated to the current step using owned gain and elapsed issued commands. Ordinary receipts do not reveal actual q or true parameters. A submitted heat_state_c is anchored at the CURRENT step. If gain changes without a new heat anchor, the previous model's current heat estimate is carried forward before the new gain is used.",
        "planning": "The anticipatory planner exhaustively evaluates controls 0/0.5/1 over up to six intervals using only owned models, observed room temperature, estimated heat, and the public forecast/schedule. It orders candidates by total required-band violation then electricity cost with deterministic ties. It is a finite-horizon plan, not a global optimum claim. A thermostat policy installs one reactive interval using the CURRENT interval's required band; it ignores later bands. A plan may end before the episode; exhausted intervals use power zero until explicitly replanned.",
        "persistence": "Plans are immutable prepared artifacts indexed by absolute interval. Model revisions and diagnostics do not rewrite them. Explicit replan replaces future prepared commands. inspect_heater executes the currently scheduled command. test_heater overrides power to 1 for just its paid interval; the plan remains unchanged and time still advances.",
        "diagnostics": "inspect_heater or test_heater returns heat_before_c and heat_after_c measured during its own interval, together with that interval's temperature, outdoor value and actual power. Measurements are noiseless in this pilot. Diagnostics never report true loss or gain and do not adopt a model. With power nonzero, gain=(heat_after-rho*heat_before)/((1-rho)*power). With outdoor != T_before, loss=(T_after-T_before-heat_after)/(outdoor-T_before). A zero-power interval cannot identify gain. Heat measurements also provide an independent current-state anchor.",
        "prediction_records": "Before every physical interval, the runtime records the current model's prediction for the actual command, using observed T and estimated q, separately from the installed plan's prepared expectation. These may disagree. An optional controller anticipation on advance predicts the FIRST next returned temperature; it is recorded before execution and scored separately.",
        "evidence": "Confidence and cited support are the controller's claims, not evaluator truth certificates. Evidence IDs must exist. Parameter changes may be hidden; their condition names, values and schedules are not controller inputs. Revisions require explicit evidence references, and replanning uses accepted models rather than raw diagnostic values.",
        "actions": {"advance": "Execute up to four prepared intervals.",
                    "inspect_heater": "Pay for one scheduled interval with heater-state measurements.",
                    "test_heater": "Pay for one full-power interval with heater-state measurements.",
                    "revise_models": "Explicitly adopt world/execution parameter changes and/or a heat-state anchor; keep the installed plan.",
                    "replan": "Install a new anticipatory or thermostat plan from current accepted models and public state."},
        "decision_schema": {"required": ["packet_id", "action", "rationale"],
                            "advance": {"steps": "integer 1..4"},
                            "inspect_heater": {}, "test_heater": {},
                            "revise_models": {"loss_rate": "optional finite [0,0.2]", "gain_c": "optional finite [0,3]",
                                              "heat_state_c": "optional finite [0,5], anchored now; at least one model field",
                                              "confidence": "provisional, supported or uncertain",
                                              "evidence_ids": "nonempty unique existing setup/observation/diagnostic/plan IDs"},
                            "replan": {"policy": "anticipatory or thermostat, default anticipatory"},
                            "anticipation": {"next_temperature_c": "finite [-100,100]", "reason": "nonempty explanation; advance only"}},
    }


def packet(state):
    if done(state):
        return {"done": True, "summary": summary(state)}
    self_id = f"{state['agent_id']}/self@{state['decision_index']}"
    plan = copy.deepcopy(installed_plan(state))
    plan["remaining_commands"] = [command for command in plan["commands"] if command["step"] >= state["clock"]]
    plan["exhausted"] = not plan["remaining_commands"]
    result = {"done": False, "agent_id": state["agent_id"], "clock": state["clock"],
              "steps_remaining": state["task"]["steps"] - state["clock"],
              "decision_index": state["decision_index"], "temperature_c": state["temperature_c"],
              "estimated_heat_c": estimated_heat(state), "public_task": copy.deepcopy(state["task"]),
              "owned_world_model": copy.deepcopy(current_world_model(state)),
              "owned_execution_model": copy.deepcopy(current_execution_model(state)),
              "world_belief": copy.deepcopy(state["world_belief"]),
              "execution_belief": copy.deepcopy(state["execution_belief"]),
              "installed_plan": plan, "recent_observations": copy.deepcopy(state["observations"][-8:]),
              "diagnostics": copy.deepcopy(state["diagnostics"]),
              "issued_commands": copy.deepcopy(state["issued_commands"]),
              "chronological_memory": copy.deepcopy(state["memory"][-12:]),
              "available_evidence_ids": evidence_ids(state),
              "diagnostics_remaining": state["diagnostic_budget"] - state["diagnostic_used"],
              "model_revisions_remaining": state["revision_budget"] - state["revision_used"],
              "plan_installations_remaining": state["plan_budget"] - state["plan_used"],
              "self_model": kernel.self_reference(state,
                  {"self_model": self_id, "environment_model": state["active_world_model_id"],
                   "execution_model": state["active_execution_model_id"],
                   "installed_plan": state["active_plan_id"], "memory": "chronological_memory",
                   "expectations": "expectations",
                   "controller": "external LLM", "actuation": "heater with persistent residual output"},
                  installed_plan_dependencies=copy.deepcopy(installed_plan(state)["dependencies"])),
              "contract": contract()}
    result["packet_id"] = digest(result)
    return result


def _scheduled_command(state):
    return next((command for command in installed_plan(state)["commands"]
                 if command["step"] == state["clock"]), None)


def _advance_one(state, *, source="installed_plan", forced_power=None, anticipation=None):
    if done(state):
        raise ValueError("episode has ended")
    step = state["clock"]
    prepared = _scheduled_command(state)
    power = (prepared["power"] if prepared is not None else 0.0) if forced_power is None else forced_power
    world, execution = current_world_model(state), current_execution_model(state)
    heat_estimate = estimated_heat(state)
    prediction = predict_step(state["temperature_c"], heat_estimate, power,
                              loss_rate=world["loss_rate"], gain_c=execution["gain_c"],
                              rho=state["task"]["rho"], outdoor_c=state["task"]["outdoor_forecast_c"][step])
    applicable_plan = prepared if prepared is not None and power == prepared["power"] else None
    expectation = {"id": f"expectation-{len(state['expectations']):03d}", "step": step,
                   "power": power, "source": source, "plan_id": state["active_plan_id"],
                   "world_model_id": world["id"], "execution_model_id": execution["id"],
                   "temperature_before_c": state["temperature_c"], "estimated_heat_before_c": heat_estimate,
                   "forecast_outdoor_c": state["task"]["outdoor_forecast_c"][step],
                   "current_model_expected_temperature_c": prediction["temperature_c"],
                   "current_model_expected_heat_c": prediction["heat_c"],
                   "prepared_expectation": copy.deepcopy(applicable_plan),
                   "controller_prediction": copy.deepcopy(anticipation)}
    expectation["commitment_hash"] = digest(expectation)
    state["expectations"].append(expectation)
    command = {"id": f"command-{len(state['issued_commands']):03d}", "step": step,
               "power": power, "source": source, "plan_id": state["active_plan_id"],
               "expectation_id": expectation["id"]}
    state["issued_commands"].append(command)
    actual = execute_step(state["case"], step=step, temperature_c=state["temperature_c"],
                          heat_c=state["physical_heat_c"], power=power)
    observation = copy.deepcopy(actual["observation"])
    observation.update({"id": f"observation-{len(state['observations']):03d}",
                        "command_id": command["id"], "plan_id": state["active_plan_id"],
                        "expectation_id": expectation["id"], "source": source,
                        "current_model_expected_temperature_c": prediction["temperature_c"],
                        "current_model_residual_c": actual["temperature_c"] - prediction["temperature_c"],
                        "prepared_expected_temperature_c": None if applicable_plan is None else applicable_plan["expected_temperature_c"],
                        "prepared_plan_residual_c": None if applicable_plan is None else actual["temperature_c"] - applicable_plan["expected_temperature_c"],
                        "controller_expected_temperature_c": None if anticipation is None else anticipation["next_temperature_c"],
                        "controller_residual_c": None if anticipation is None else actual["temperature_c"] - anticipation["next_temperature_c"]})
    state["observations"].append(observation)
    state["physical_history"].append(copy.deepcopy(actual["private"]))
    state["temperature_c"] = actual["temperature_c"]
    state["physical_heat_c"] = actual["heat_c"]
    state["clock"] += 1
    _memory(state, "thermal_observed", observation_id=observation["id"], expectation_id=expectation["id"])
    return copy.deepcopy(observation)


def _advance(state, decision):
    steps = kernel.integer(decision.get("steps"), "steps", 1, 4)
    anticipation = decision.get("anticipation")
    if anticipation is not None:
        if not isinstance(anticipation, dict) or set(anticipation) != {"next_temperature_c", "reason"}:
            raise ValueError("anticipation requires next_temperature_c and reason")
        number(anticipation["next_temperature_c"], "next_temperature_c", -100, 100)
        kernel.nonempty_text(anticipation["reason"], "anticipation reason")
    observations = []
    for index in range(steps):
        if done(state):
            break
        observations.append(_advance_one(state, anticipation=anticipation if index == 0 else None))
    return {"action": "advance", "observations": observations}


def _diagnose(state, decision):
    kernel.require_budget(state, "diagnostic")
    heat_before = state["physical_heat_c"]
    action = decision["action"]
    observation = _advance_one(state, source=action, forced_power=1.0 if action == "test_heater" else None)
    diagnostic = {"id": f"diagnostic-{len(state['diagnostics']):03d}", "kind": action,
                  "step": observation["step"], "return_step": state["clock"],
                  "observation_id": observation["id"], "heat_before_c": heat_before,
                  "heat_after_c": state["physical_heat_c"], "power": observation["power"],
                  "temperature_before_c": observation["temperature_before_c"],
                  "temperature_after_c": observation["temperature_after_c"],
                  "outdoor_c": observation["outdoor_c"], "rho": state["task"]["rho"],
                  "duration_minutes": state["task"]["minutes_per_step"]}
    state["diagnostics"].append(diagnostic)
    kernel.spend_budget(state, "diagnostic")
    _memory(state, "diagnostic_observed", diagnostic_id=diagnostic["id"], observation_id=observation["id"])
    return {"action": action, "observation": observation, "diagnostic": copy.deepcopy(diagnostic)}


def _revise(state, decision):
    kernel.require_budget(state, "revision")
    if not {"loss_rate", "gain_c", "heat_state_c"} & set(decision):
        raise ValueError("revise_models requires loss_rate, gain_c or heat_state_c")
    confidence = kernel.validate_confidence(decision.get("confidence"))
    ids = kernel.validate_evidence(decision.get("evidence_ids"), evidence_ids(state), require_nonempty=True)
    reason = decision["rationale"]
    # Validate every proposed field before registering any candidate. The shared
    # transaction also protects the caller if a later stage fails.
    values = {key: number(decision[key], key, *bounds)
              for key, bounds in (("loss_rate", (0, 0.2)), ("gain_c", (0, 3)), ("heat_state_c", (0, 5)))
              if key in decision}
    heat_before_revision = estimated_heat(state)
    if "loss_rate" in values:
        model = {"id": f"world-{len(state['world_models']):03d}", "loss_rate": values["loss_rate"],
                 "created_at_step": state["clock"], "author": "controller"}
        model = kernel.register_model(state, MODEL_SLOTS["environment"], model)
        kernel.adopt_model(state, MODEL_SLOTS["environment"], model,
                           belief={"model_id": model["id"], "confidence": confidence,
                                   "evidence_ids": ids, "reason": reason})
    if "gain_c" in values or "heat_state_c" in values:
        previous = current_execution_model(state)
        model = {"id": f"execution-{len(state['execution_models']):03d}",
                 "gain_c": values.get("gain_c", previous["gain_c"]),
                 "heat_state_c": values.get("heat_state_c", heat_before_revision),
                 "reference_step": state["clock"], "created_at_step": state["clock"], "author": "controller"}
        model = kernel.register_model(state, MODEL_SLOTS["execution"], model)
        kernel.adopt_model(state, MODEL_SLOTS["execution"], model,
                           belief={"model_id": model["id"], "confidence": confidence,
                                   "evidence_ids": ids, "reason": reason})
    kernel.spend_budget(state, "revision")
    _memory(state, "models_revised", world_model_id=state["active_world_model_id"],
            execution_model_id=state["active_execution_model_id"], installed_plan_unchanged=state["active_plan_id"])
    return {"action": "revise_models", "world_belief": copy.deepcopy(state["world_belief"]),
            "execution_belief": copy.deepcopy(state["execution_belief"]),
            "installed_plan_unchanged": state["active_plan_id"]}


def _replan(state, decision):
    return {"action": "replan", "plan": _install_plan(state, policy=decision.get("policy", "anticipatory"),
                                                       reason=decision["rationale"])}


def _state_reference(state):
    return {"step": state["clock"], "temperature_c": state["temperature_c"],
            "world_model_id": state["active_world_model_id"],
            "execution_model_id": state["active_execution_model_id"], "plan_id": state["active_plan_id"]}


def _finalize(state, original, decision, result, request):
    _memory(state, "controller_decision", action=decision["action"], rationale=decision["rationale"])
    state["events"].append({"decision_index": state["decision_index"], "packet_id": request["packet_id"],
                            "decision": copy.deepcopy(decision), "before": _state_reference(original),
                            "after": _state_reference(state), "result": copy.deepcopy(result)})


def apply_decision(state, decision):
    return kernel.run_decision(state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
                               handlers={"advance": _advance, "inspect_heater": _diagnose,
                                         "test_heater": _diagnose, "revise_models": _revise, "replan": _replan},
                               finalize=_finalize)


def summary(state, evaluator=False):
    observations = state["observations"]
    occupied = [row for row in observations if row["occupied"]]
    def mae(key):
        values = [abs(row[key]) for row in observations if row.get(key) is not None]
        return sum(values) / len(values) if values else None
    violation = sum(row["comfort_violation_degree_minutes"] for row in observations)
    cost = sum(row["electricity_cost"] for row in observations)
    result = {"completed": done(state), "steps": state["clock"],
              "elapsed_minutes": state["clock"] * state["task"]["minutes_per_step"],
              "final_temperature_c": state["temperature_c"],
              "comfort_violation_degree_minutes": violation,
              "occupied_violation_degree_minutes": sum(row.get("occupied_violation_degree_minutes", 0) for row in observations),
              "unoccupied_violation_degree_minutes": sum(row.get("unoccupied_violation_degree_minutes", 0) for row in observations),
              "occupied_intervals": len(occupied),
              "occupied_intervals_within_band": sum(bool(row["within_band"]) for row in occupied),
              "energy_kwh": sum(row["energy_kwh"] for row in observations), "electricity_cost": cost,
              "current_model_prediction_mae_c": mae("current_model_residual_c"),
              "prepared_plan_prediction_mae_c": mae("prepared_plan_residual_c"),
              "controller_prediction_mae_c": mae("controller_residual_c"),
              "controller_predictions_submitted": sum(row.get("controller_residual_c") is not None for row in observations),
              "diagnostics_used": state["diagnostic_used"], "plan_installations": state["plan_used"],
              "model_revision_operations": state["revision_used"], "accepted_decisions": state["decision_index"],
              "invalid_decisions": len(state["invalid_decisions"]),
              "final_world_model_id": state["active_world_model_id"],
              "final_execution_model_id": state["active_execution_model_id"],
              "score_vector": [violation, cost]}
    if evaluator:
        result.update({"case_id": state["case"]["id"], "scenario": state["case"]["scenario"],
                       "final_actual_heat_c": state["physical_heat_c"],
                       "final_heat_estimation_error_c": estimated_heat(state) - state["physical_heat_c"]})
        if state["physical_history"]:
            final = state["physical_history"][-1]
            if "loss_rate" in final:
                result["final_loss_rate_error"] = current_world_model(state)["loss_rate"] - final["loss_rate"]
            if "gain_c" in final:
                result["final_gain_error_c"] = current_execution_model(state)["gain_c"] - final["gain_c"]
    return result


def public_episode(state):
    names = ("schema", "agent_id", "task", "world_models", "execution_models", "world_belief",
             "execution_belief", "plans", "observations", "diagnostics", "expectations", "issued_commands",
             "memory", "events", "invalid_decisions")
    return {**{name: copy.deepcopy(state[name]) for name in names}, "summary": summary(state)}
