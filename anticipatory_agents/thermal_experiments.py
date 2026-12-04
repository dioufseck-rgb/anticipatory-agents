"""Declared ordinary thermal controls and local causal comparisons.

Ordinary decision functions accept only the public packet. The current-truth
reference is explicitly privileged. Frozen branches compare prepared behavior
at a common physical checkpoint; they are not complete alternative adaptive
policies. A separate fixed-command check tests predictive correspondence.
"""

from __future__ import annotations

import copy
import math

from . import kernel
from .thermal_agent import (apply_decision, current_execution_model,
                            current_world_model, done, estimated_heat,
                            installed_plan, new_state, packet)
from .thermal_planner import predict_sequence
from .thermal_world import actual_parameters


ORDINARY_STRATEGIES = ("reactive_thermostat", "fixed_model_predictive", "adaptive_predictive")
STRATEGIES = ORDINARY_STRATEGIES + ("current_truth_reference",)
BRANCHES = ("actual_replan", "prior_environment", "prior_execution", "prior_both", "retain_installed_plan")
RESIDUAL_TRIGGER_C = 0.02
NUMERICAL_TOLERANCE = 1e-8


def _decision(public, action, rationale, **arguments):
    return {"packet_id": public["packet_id"], "action": action,
            "rationale": rationale, **arguments}


def _advance(public):
    return _decision(public, "advance", "Execute one prepared interval and inspect its public receipt.", steps=1)


def _needs_plan(public, policy):
    plan = public["installed_plan"]
    dependencies = plan["dependencies"]
    return (plan["created_at_step"] != public["clock"] or plan["policy"] != policy
            or dependencies["world_model_id"] != public["owned_world_model"]["id"]
            or dependencies["execution_model_id"] != public["owned_execution_model"]["id"])


def decide_predictive(public):
    """Recede the horizon at every boundary, without changing either model."""
    if public.get("done"):
        return None
    if public["plan_installations_remaining"] > 0 and _needs_plan(public, "anticipatory"):
        return _decision(public, "replan", "Replan from current observed temperature and the retained models.",
                         policy="anticipatory")
    return _advance(public)


def decide_thermostat(public):
    """Use the current required band; do not inspect later schedule bands."""
    if public.get("done"):
        return None
    if public["plan_installations_remaining"] > 0 and _needs_plan(public, "thermostat"):
        return _decision(public, "replan", "Install a one-interval thermostat command for the current required band.",
                         policy="thermostat")
    return _advance(public)


def infer_models_from_diagnostic(diagnostic):
    """Identify the supplied loss/gain family from a paid measured interval.

    This relies on the pilot's noiseless measurements, known rho and fixed
    parameters during the measured interval. Zero power cannot identify gain;
    zero outside/inside temperature contrast cannot identify loss.
    """
    names = ("heat_before_c", "heat_after_c", "power", "temperature_before_c",
             "temperature_after_c", "outdoor_c", "rho")
    if not isinstance(diagnostic, dict):
        return None
    if any(isinstance(diagnostic.get(name), bool)
           or not isinstance(diagnostic.get(name), (int, float))
           or not math.isfinite(diagnostic[name]) for name in names):
        return None
    before, after = diagnostic["heat_before_c"], diagnostic["heat_after_c"]
    rho, power = diagnostic["rho"], diagnostic["power"]
    contrast = diagnostic["outdoor_c"] - diagnostic["temperature_before_c"]
    denominator = (1 - rho) * power
    if abs(denominator) < 1e-12 or abs(contrast) < 1e-12:
        return None
    gain = (after - rho * before) / denominator
    loss = (diagnostic["temperature_after_c"] - diagnostic["temperature_before_c"] - after) / contrast
    values = {"loss_rate": loss, "gain_c": gain, "heat_state_c": after}
    # Only roundoff at the domain boundary is normalized. Interior estimates
    # remain direct consequences of the public measurement equations.
    for name, high in (("loss_rate", 0.2), ("gain_c", 3), ("heat_state_c", 5)):
        value = values[name]
        if -1e-12 <= value < 0:
            value = 0.0
        if high < value <= high + 1e-12:
            value = float(high)
        if not 0 <= value <= high:
            return None
        values[name] = value
    return values


def _current_diagnostic(public):
    return next((record for record in reversed(public["diagnostics"])
                 if record["return_step"] == public["clock"]), None)


def decide_adaptive(public):
    """Public-only discrepancy -> paid test -> explicit adoption -> replan.

    The fixed threshold is declared before prospective operation. The rule gets
    no disturbance label, private coefficient, actual latent heat state, or
    change time. Each measurement interval has its physical/time/energy cost.
    """
    if public.get("done"):
        return None
    diagnostic = _current_diagnostic(public)
    cited = set(public["world_belief"]["evidence_ids"]) | set(public["execution_belief"]["evidence_ids"])
    handled = diagnostic is not None and diagnostic["id"] in cited
    can_repair = public["model_revisions_remaining"] > 0 and public["plan_installations_remaining"] > 0
    if diagnostic is not None and not handled and can_repair:
        inferred = infer_models_from_diagnostic(diagnostic)
        if inferred is not None:
            return _decision(public, "revise_models",
                             "Identify loss and heater gain from the measured interval, then anchor the residual heat estimate at its returned value.",
                             confidence="supported",
                             evidence_ids=[diagnostic["id"], diagnostic["observation_id"]], **inferred)

    observations = public["recent_observations"]
    unexpected = bool(observations and abs(observations[-1]["current_model_residual_c"]) > RESIDUAL_TRIGGER_C)
    if (unexpected and not handled and can_repair and public["diagnostics_remaining"] > 0
            and public["steps_remaining"] >= 2):
        return _decision(public, "test_heater",
                         "A one-step prediction is discrepant. Spend one full-power measured interval to distinguish heater gain from heat loss.")
    return decide_predictive(public)


def _decide_current_truth(state):
    """Privileged, finite-horizon reference; not an information-matched policy.

    It samples current physical parameters before the next interval. When they
    change, it obtains an uncharged true heat-state anchor and explicitly adopts
    those values through the ordinary revision API. It has no future parameter
    changes, and retains the normal revision/plan count limits.
    """
    public = packet(state)
    if public.get("done"):
        return None
    truth = actual_parameters(state["case"], state["clock"])
    world, execution = current_world_model(state), current_execution_model(state)
    changed = (world["loss_rate"] != truth["loss_rate"] or execution["gain_c"] != truth["gain_c"])
    if changed and public["model_revisions_remaining"] > 0 and public["plan_installations_remaining"] > 0:
        return _decision(public, "revise_models",
                         "PRIVILEGED REFERENCE: evaluator current loss, gain and actual heat state are supplied without a paid diagnostic. The setup citation is not a measurement certificate.",
                         loss_rate=truth["loss_rate"], gain_c=truth["gain_c"],
                         heat_state_c=state["physical_heat_c"], confidence="provisional",
                         evidence_ids=["setup-000"])
    return decide_predictive(public)


def run_control(case, strategy, *, diagnostic_budget=4, plan_budget=32, revision_budget=8):
    """Run a budget-limited policy through the public decision interface.

    A custom exhausted installation budget leaves the existing plan in force.
    In particular, plan_budget=1 cannot replace the common initial anticipatory
    plan with a thermostat. The declared 32-plan comparison has no such limit.
    """
    if strategy not in STRATEGIES:
        raise ValueError("unknown thermal control strategy")
    state = new_state(case, agent_id="control-" + strategy,
                      diagnostic_budget=diagnostic_budget, plan_budget=plan_budget,
                      revision_budget=revision_budget)
    policies = {"reactive_thermostat": decide_thermostat,
                "fixed_model_predictive": decide_predictive,
                "adaptive_predictive": decide_adaptive}
    while not done(state):
        if state["decision_index"] >= 250:
            raise RuntimeError("thermal control exceeded its implementation decision guard")
        decision = (_decide_current_truth(state) if strategy == "current_truth_reference"
                    else policies[strategy](packet(state)))
        state, _ = apply_decision(state, decision)
    return state


def run_baselines(case, **budgets):
    return {name: run_control(case, name, **budgets) for name in STRATEGIES}


def compare_scores(left, right, tolerance=NUMERICAL_TOLERANCE):
    """Lexicographic domain objective, allowing only numerical roundoff."""
    for key in ("comfort_violation_degree_minutes", "electricity_cost"):
        delta = left[key] - right[key]
        if abs(delta) > tolerance:
            return -1 if delta < 0 else 1
    return 0


def _local_metrics(observations):
    names = ("comfort_violation_degree_minutes", "occupied_violation_degree_minutes",
             "unoccupied_violation_degree_minutes", "energy_kwh", "electricity_cost")
    return {name: sum(row.get(name, 0) for row in observations) for name in names}


def _branch_models(state, world_id, execution_id):
    """Evaluator-only selection of already recorded hypotheses, without repair."""
    for role, identifier, collection, active, belief in (
        ("environment", world_id, "world_models", "active_world_model_id", "world_belief"),
        ("execution", execution_id, "execution_models", "active_execution_model_id", "execution_belief"),
    ):
        model = next((record for record in state[collection] if record["id"] == identifier), None)
        if model is None:
            raise ValueError("frozen branch references a missing " + role + " model")
        state[active] = identifier
        state[belief] = {"model_id": identifier, "confidence": "uncertain",
                         "evidence_ids": ["setup-000"],
                         "reason": "Evaluator-only frozen model selection; no claim of factual adoption."}


def frozen_plan_branches(before_replan, factual_decision, *, horizon=6):
    """Compare up to six prepared intervals and predictions under fixed commands.

    All branches start with the same actual T, residual heat and clock. They
    perform one installation (or retain the existing plan), then advance only.
    The execution-model intervention includes gain AND its heat-state anchor.
    """
    if isinstance(horizon, bool) or not isinstance(horizon, int) or not 1 <= horizon <= 6:
        raise ValueError("local branch horizon must be an integer from 1 through 6")
    if factual_decision.get("action") != "replan":
        raise ValueError("local branches require a factual replanning decision")
    current = {"environment": before_replan["active_world_model_id"],
               "execution": before_replan["active_execution_model_id"]}
    previous = installed_plan(before_replan)["dependencies"]
    prior = {"environment": previous["world_model_id"], "execution": previous["execution_model_id"]}
    candidates = {
        "actual_replan": current,
        "prior_environment": {"environment": prior["environment"], "execution": current["execution"]},
        "prior_execution": {"environment": current["environment"], "execution": prior["execution"]},
        "prior_both": prior,
        "retain_installed_plan": current,
    }
    factual, _ = apply_decision(copy.deepcopy(before_replan), factual_decision)
    count = min(horizon, before_replan["task"]["steps"] - before_replan["clock"],
                len(installed_plan(factual)["commands"]))
    initial_count = len(before_replan["observations"])
    branch_results = {}
    for name, models in candidates.items():
        branch = copy.deepcopy(before_replan)
        if name == "actual_replan":
            branch = copy.deepcopy(factual)
        elif name != "retain_installed_plan":
            _branch_models(branch, models["environment"], models["execution"])
            public = packet(branch)
            branch, _ = apply_decision(branch, _decision(
                public, "replan", "Evaluator-only matched frozen continuation.",
                policy=factual_decision.get("policy", "anticipatory")))
        initial_plan = copy.deepcopy(installed_plan(branch))
        for _ in range(count):
            branch, _ = apply_decision(branch, _advance(packet(branch)))
        observations = copy.deepcopy(branch["observations"][initial_count:])
        branch_results[name] = {"model_ids": copy.deepcopy(models), "installed_plan": initial_plan,
                                "observations": observations, "metrics": _local_metrics(observations),
                                "fallback_zero_intervals": sum(row["step"] not in {c["step"] for c in initial_plan["commands"]}
                                                               for row in observations)}

    # Use the factual branch's exact commands on BOTH sides of this comparison.
    # This isolates correspondence from the command changes in the branches above.
    actual_observations = branch_results["actual_replan"]["observations"]
    powers = [row["power"] for row in actual_observations]
    fixed_action = {}
    for name in BRANCHES[:-1]:
        model_state = copy.deepcopy(before_replan)
        ids = candidates[name]
        _branch_models(model_state, ids["environment"], ids["execution"])
        world, execution = current_world_model(model_state), current_execution_model(model_state)
        forecast = predict_sequence(model_state["task"], model_state["temperature_c"], estimated_heat(model_state),
                                    powers, start_step=model_state["clock"],
                                    loss_rate=world["loss_rate"], gain_c=execution["gain_c"])
        errors = [predicted["expected_temperature_c"] - observed["temperature_after_c"]
                  for predicted, observed in zip(forecast, actual_observations)]
        fixed_action[name] = {"model_ids": copy.deepcopy(ids), "powers": powers,
                              "forecasts": forecast, "errors_c": errors,
                              "mean_absolute_error_c": sum(map(abs, errors)) / len(errors) if errors else None,
                              "max_absolute_error_c": max(map(abs, errors), default=None)}
    checkpoint = {"step": before_replan["clock"], "temperature_c": before_replan["temperature_c"],
                  "heat_c": before_replan["physical_heat_c"], "case": before_replan["case"]}
    return {"start_step": before_replan["clock"], "intervals": count,
            "physical_checkpoint_sha256": kernel.digest(checkpoint),
            "changed_model_versions": {role: current[role] != prior[role] for role in current},
            "scope": "One frozen plan for at most six intervals, with no future adaptation. Retained plans may expire into the documented zero-power fallback. Execution-model selection changes gain and heat-state anchor together.",
            "branches": branch_results,
            "fixed_action_prediction_check": {"scope": "All model variants predict the factual branch's same command sequence from the same observed temperature; only owned models and heat estimates differ.",
                                               "actual_observations": actual_observations, "models": fixed_action}}


def frozen_plan_checks(initial_state, events, *, horizon=6):
    """Replay factual events and inspect every replan following a model change."""
    state = copy.deepcopy(initial_state)
    checks = []
    for event in events:
        decision = event["decision"]
        if decision["action"] == "replan":
            dependencies = installed_plan(state)["dependencies"]
            changed = (dependencies["world_model_id"] != state["active_world_model_id"]
                       or dependencies["execution_model_id"] != state["active_execution_model_id"])
            if changed:
                checks.append(frozen_plan_branches(state, decision, horizon=horizon))
        state, _ = apply_decision(state, decision)
        if kernel.digest(state["events"][-1]) != kernel.digest(event):
            raise ValueError("factual event reconstruction differs")
    return checks
