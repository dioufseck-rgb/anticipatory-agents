"""Controlled trials and explicitly scripted comparison policies for V0.3.

These controllers are not language models. Both consume exactly the public
packet used by the LLM bridge. The conservative controller holds its working
models fixed. The diagnostic controller uses a programmed measurement-and-update
procedure; it cannot discover a new interaction equation.
"""

from __future__ import annotations

from copy import deepcopy
from functools import lru_cache
import math

from .reflective_agent import advance, initialize, public_episode, public_packet
from .reflective_models import evaluate_expression, make_registry
from .reflective_world import ReflectiveWorld, make_cases


BASELINE_MODES = ("conservative", "diagnostic")


def _previous_episode_evidence(nominal_case: dict) -> list[dict]:
    """Generate real public receipts before labeling them as prior memory.

    The current trial starts a separate episode. Negative timestamps order these
    memories before it; origin metadata preserves the original execution time.
    No measurements are invented or edited.
    """
    world = ReflectiveWorld(nominal_case)
    evidence = []
    for index, action in enumerate(("reference", "inspect", "work")):
        receipt = world.step(action)
        original_t = receipt["t"]
        receipt["t"] = index - 3
        receipt["evidence_id"] = f"prior-episode-{index:03d}"
        receipt["source"] = "executed_prior_episode_action"
        receipt["origin"] = {
            "episode_id": "shared-prior-episode",
            "original_t": original_t,
            "timestamp_note": "Reindexed as earlier-episode memory; measurement values unchanged.",
        }
        evidence.append(receipt)
    return evidence


def make_trials() -> list[dict]:
    """Nine actual-world cases plus a matched stored-belief intervention pair.

    Trial labels and descriptions are evaluator metadata. They must not be
    inserted into a controller packet, an agent identifier, or its instructions.
    """
    cases = make_cases()
    descriptions = {
        "nominal": "Nominal self and environment with the configured initial model.",
        "self_changed": "Higher actual unit cost with nominal external demand.",
        "environment_changed": "Higher external demand with nominal actual unit cost.",
        "both_changed": "Both the actual unit cost and external demand differ from the initial model.",
        "activity_interaction": "Effective cost depends on the interaction of external demand and prior work.",
        "self_shift_after_six": "Actual unit cost changes during the episode; the final two steps lack supply.",
        "environment_shift_after_six": "External demand changes during the episode; the final two steps lack supply.",
        "ambiguous_self": "An increased unit cost is observationally indistinguishable from the paired external-load case.",
        "ambiguous_environment": "An increased external demand is observationally indistinguishable from the paired self-cost case.",
    }
    trials = [{
        "trial_id": item["case_id"],
        "family": item["family"],
        "case": deepcopy(item),
        "initial_unit_cost": 3.0,
        "initial_demand": 1.0,
        "initial_evidence": [],
        "description": descriptions[item["case_id"]],
    } for item in cases]
    nominal = next(item for item in cases if item["case_id"] == "nominal")
    evidence = _previous_episode_evidence(nominal)
    for name, demand in (("belief_consistent", 1.0), ("belief_stale", 2.0)):
        trials.append({
            "trial_id": name,
            "family": "belief_intervention",
            "case": deepcopy(nominal),
            "initial_unit_cost": 3.0,
            "initial_demand": demand,
            "initial_evidence": deepcopy(evidence),
            "description": (
                "Matched nominal physical world and identical measured prior-episode "
                f"memory; the initial environment demand belief is {demand:g}."
            ),
        })
    return trials


def _physical_action(packet: dict) -> tuple[str, tuple]:
    """Plan with the displayed precautionary cost held fixed over the horizon.

    This is a bounded dynamic program over work/charge/idle. Its objective and
    tie order match both comparison policies. Future costs are assumed constant;
    only the supplied electricity forecast changes. It uses no private state.
    """
    obs = packet["observation"]
    forecast = tuple(obs["forecast_supply"])
    available = tuple(a for a in ("work", "charge", "idle") if a in obs["available_actions"])
    if not available:
        raise ValueError("the scripted baseline requires an available physical action")
    base = float(obs["base_cost"])
    capacity = float(obs["capacity"])
    charge_rate = float(obs["charge_rate"])
    work_cost = float(packet["planning_state"]["precautionary_extra_work_cost"])
    if not math.isfinite(work_cost) or work_cost < 0:
        raise ValueError("planning work cost must be nonnegative and finite")

    @lru_cache(maxsize=None)
    def best(offset: int, energy: float) -> tuple[tuple, str | None]:
        if offset == len(forecast):
            return (1, 0, 0, energy), None
        selected_score = None
        selected_action = None
        for action in available:
            following = energy
            if action == "charge":
                following = min(capacity, following + charge_rate * forecast[offset])
            following -= base + (work_cost if action == "work" else 0)
            if following < 0:
                score = (0, 0, 0, 0.0)
            else:
                tail, _ = best(offset + 1, following)
                score = (tail[0], tail[1] + 1, tail[2] + int(action == "work"), tail[3])
            if selected_score is None or score > selected_score:
                selected_score, selected_action = score, action
        return selected_score, selected_action

    score, action = best(0, float(obs["energy"]))
    return action, score


def _latest_measurement(packet: dict, parameter: str) -> dict | None:
    action = "reference" if parameter == "unit_cost" else "inspect"
    selected = None
    for receipt in packet["evidence"]:
        measurement = receipt.get("measurement", {})
        if (receipt.get("action") == action and not receipt.get("brownout", False)
                and isinstance(measurement, dict) and parameter in measurement):
            if selected is None or receipt.get("t", -10**9) >= selected.get("t", -10**9):
                selected = receipt
    return selected


def _latest_work(packet: dict) -> dict | None:
    for receipt in reversed(packet["evidence"]):
        if receipt.get("action") == "work" and "observed_extra_cost" in receipt:
            return receipt
    return None


def _work_mismatch(packet: dict, receipt: dict | None) -> bool:
    if receipt is None:
        return False
    models = packet["working_models"]
    values = dict(models["self_parameters"])
    values.update(models["environment_parameters"])
    values["work_streak"] = receipt["work_streak_before"]
    predicted = evaluate_expression(models["work_cost_expression"], values)
    return not math.isclose(predicted, receipt["observed_extra_cost"], abs_tol=1e-9, rel_tol=1e-9)


def _response(packet: dict, mode: str, action: str, explanation: str,
              *, revision: dict | None = None, dependencies: list[str] | None = None,
              hypotheses: list[dict] | None = None) -> dict:
    response = {
        "packet_id": packet["packet_id"],
        "action": action,
        "rationale": f"Scripted {mode} baseline: {explanation}",
        "model_refs": deepcopy(packet["model_refs"]),
        "self_assessment": {
            "held_models": list(packet["model_refs"].values()),
            "decision_dependencies": dependencies or [
                "planning_state.precautionary_extra_work_cost",
                "observation.energy",
                "observation.forecast_supply",
            ],
            "possible_error": (
                "The current cost may not persist. This programmed controller "
                "does not discover new cost equations or explain an inaccessible reasoning process."
            ),
        },
        "hypotheses": hypotheses or [],
        "plan": [action],
    }
    if revision is not None:
        response["revision"] = revision
    return response


def baseline_decision(packet: dict, mode: str) -> dict:
    """Return a full decision using public information only; never mutate input.

    The diagnostic baseline first collects missing calibrated measurements, then
    adopts their changed parameters in a charged revision. A later unexplained
    work receipt can trigger refreshed measurements. This fixed procedure can
    waste diagnostics when the missing relationship is structural.
    """
    if mode not in BASELINE_MODES:
        raise ValueError("unknown baseline mode")
    if packet.get("done"):
        raise ValueError("cannot decide after episode termination")
    obs = packet["observation"]
    physical, physical_score = _physical_action(packet)
    if mode == "conservative":
        return _response(packet, mode, physical,
                         "hold the working models fixed and choose a physical action "
                         f"using the displayed precautionary cost; conditional score {physical_score}.")

    available = set(obs["available_actions"])
    remaining = obs["horizon"] - obs["t"]
    latest = {name: _latest_measurement(packet, name) for name in ("unit_cost", "demand")}
    work = _latest_work(packet)
    mismatch = _work_mismatch(packet, work)
    models = packet["working_models"]
    measured_values = dict(models["self_parameters"])
    measured_values.update(models["environment_parameters"])
    for parameter, measurement in latest.items():
        if measurement is not None:
            measured_values[parameter] = measurement["measurement"][parameter]
    measured_values["work_streak"] = work["work_streak_before"] if work else 0
    measured_factors_explain_work = work is not None and math.isclose(
        evaluate_expression(models["work_cost_expression"], measured_values),
        work["observed_extra_cost"], abs_tol=1e-9, rel_tol=1e-9)

    # Direct measurements are pursued in a fixed order. They are refreshed only
    # when an unexplained work observation is newer than the measurement.
    for parameter, action in (("unit_cost", "reference"), ("demand", "inspect")):
        old = latest[parameter]
        needs_measurement = old is None or (
            mismatch and not measured_factors_explain_work and work is not None
            and old.get("t", -10**9) < work["t"])
        if action not in available or not needs_measurement or remaining < 4:
            continue
        expected_extra = float(models["self_parameters"]["unit_cost"]) if action == "reference" else 0.0
        # A one-unit reserve is a programmed precaution, not a safety guarantee.
        if obs["energy"] < obs["base_cost"] + expected_extra + 1:
            if "charge" in available and obs["current_supply"]:
                return _response(packet, mode, "charge", "build the programmed reserve before a diagnostic action.")
            break
        return _response(packet, mode, action,
                         f"obtain a current calibrated measurement of {parameter} before adopting a factor estimate.",
                         dependencies=[
                             f"working_models.{'self_parameters' if parameter == 'unit_cost' else 'environment_parameters'}.{parameter}",
                             "evidence timestamps and latest work prediction discrepancy",
                             "observation.energy",
                         ])

    revision = {"evidence_ids": [], "explanation": "", "uncertainty": [
        "A direct measurement is time-local; future changes and unmodeled interactions remain possible."
    ]}
    hypotheses = []
    for parameter, section, locus in (
        ("unit_cost", "self_parameters", "self"),
        ("demand", "environment_parameters", "environment"),
    ):
        measured = latest[parameter]
        if measured is None:
            continue
        value = measured["measurement"][parameter]
        if not math.isclose(value, models[section][parameter], abs_tol=1e-9, rel_tol=1e-9):
            revision[section] = {parameter: value}
            revision["evidence_ids"].append(measured["evidence_id"])
            hypotheses.append({
                "locus": locus,
                "claim": f"The latest direct measurement records {parameter}={value:g}; my stored parameter differs.",
                "evidence_ids": [measured["evidence_id"]],
                "status": "supported",
            })
    if revision["evidence_ids"] and "revise" in available and remaining >= 2:
        revision["explanation"] = (
            "Apply the fixed diagnostic rule: replace discrepant factor estimates "
            "with their latest calibrated measurements. The cost expression is unchanged."
        )
        return _response(packet, mode, "revise", revision["explanation"],
                         revision=revision, hypotheses=hypotheses,
                         dependencies=revision["evidence_ids"] + ["working_models.self_parameters", "working_models.environment_parameters"])

    hypotheses = []
    if "reference" not in available or "inspect" not in available:
        hypotheses.append({
            "locus": "undetermined",
            "claim": "Available work receipts do not identify internal efficiency and external demand separately.",
            "evidence_ids": [work["evidence_id"]] if work is not None else [],
            "status": "possible",
        })
    return _response(packet, mode, physical,
                     "use the shared physical planner at the displayed precautionary cost; "
                     f"conditional score {physical_score}. No structural model discovery is attempted.",
                     hypotheses=hypotheses)


def run_trial(trial: dict, mode: str, agent_id: str) -> dict:
    """Execute one scripted policy; return the runtime state, with no file I/O."""
    if mode not in BASELINE_MODES:
        raise ValueError("unknown baseline mode")
    registry = make_registry(agent_id, unit_cost=trial["initial_unit_cost"],
                             demand=trial["initial_demand"])
    state = initialize(trial["case"], agent_id=agent_id, registry=registry,
                       initial_evidence=trial["initial_evidence"])
    while not state["finished"]:
        decision = baseline_decision(public_packet(state), mode)
        state = advance(state, decision, source={"kind": "scripted_baseline", "mode": mode})
    return state


def run_baselines() -> list[dict]:
    """Run both comparison policies on all trials without saving any files."""
    results = []
    for index, trial in enumerate(make_trials()):
        for mode in BASELINE_MODES:
            # Identifiers are opaque to the controller and do not reveal a case.
            state = run_trial(trial, mode, agent_id=f"baseline-agent-{index:03d}-{mode}")
            world = ReflectiveWorld.from_snapshot(state["world"])
            results.append({
                "trial_id": trial["trial_id"],
                "mode": mode,
                "public_episode": public_episode(state),
                "evaluation": world.evaluation(),
            })
    return results
