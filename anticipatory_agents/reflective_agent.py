"""A persistent agent whose own models and model use are inspectable.

This module is the experimental runtime, not an LLM imitation. A controller
receives a public JSON packet and supplies a decision. Both a real LLM and
explicitly labelled scripted baselines use exactly this interface.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from typing import Any

from .reflective_models import (
    apply_revision, make_registry, model_refs, predict_cost, self_graph,
)
from .reflective_world import ReflectiveWorld, public_contract


PROTOCOL_VERSION = "reflective-agent/0.3"


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


DECISION_GUIDE = {
    "required": {
        "packet_id": "copy the current request packet_id exactly; prevents stale decisions",
        "action": "one available action",
        "rationale": "a concise explanation grounded in the supplied record",
        "model_refs": "copy the current self and environment references exactly",
        "self_assessment": {
            "held_models": "list of the two current model references",
            "decision_dependencies": "nonempty list of concrete model fields, evidence or recorded planning assumptions used",
            "possible_error": "what may be wrong in my models or modeling process; uncertainty is allowed",
        },
        "hypotheses": "list of {locus: self|environment|interaction|belief|undetermined, claim, evidence_ids: [...], status: possible|supported|rejected}; may be empty",
    },
    "optional": {
        "plan": "list of available action names; if present its first action must equal action",
        "revision": {
            "instruction": "ONLY with action revise. Supply changed fields and cite actual evidence. This is the controller's proposal, not a runtime-generated correction.",
            "self_parameters": {"unit_cost": "number, optional", "fatigue_rate": "number, optional; a coupling coefficient, not proof of an internal cause"},
            "environment_parameters": {"demand": "number, optional"},
            "work_cost_expression": "optional safe expression using unit_cost,demand,fatigue_rate,work_streak, numeric arithmetic,min,max,abs,comparisons,conditional expressions",
            "evidence_ids": "nonempty list of existing evidence IDs",
            "explanation": "why this model revision follows from those observations",
            "uncertainty": "optional list of unresolved alternatives",
        },
        "anticipated_updates": [
            {
                "when": {"field": "measurement.unit_cost | measurement.demand | observed_extra_cost", "min": "inclusive number", "max": "inclusive number"},
                "expected_revision": "a nonempty subset of revision's self_parameters/environment_parameters/work_cost_expression, or {} for no expected revision",
                "next_action": "predicted next decision, not an instruction to the runtime",
                "within_decisions": "1..4, deadline for the predicted revision; default 2",
            }
        ],
    },
    "example": {
        "packet_id": "COPY_CURRENT_PACKET_ID",
        "action": "inspect",
        "rationale": "My work prediction may depend on an outdated workload belief; I will obtain a workload measurement.",
        "model_refs": {"self": "COPY_CURRENT", "environment": "COPY_CURRENT"},
        "self_assessment": {"held_models": ["COPY_SELF", "COPY_ENVIRONMENT"], "decision_dependencies": ["environment_parameters.demand", "observed work-cost discrepancy"], "possible_error": "My environment model may be wrong; my own efficiency is also uncertain."},
        "hypotheses": [],
    },
}


def controller_instructions() -> str:
    return (
        "You are the decision-making component of one persistent experimental agent. "
        "Your self includes your resources, memory, self model, environment model, and "
        "the process that uses and revises them. You are responsible for modeling, "
        "planning, and correction. Use only this public packet and previous public "
        "packets from this episode. Do not read simulator code, evaluator state, other "
        "episodes, scenario labels or hidden schedules. Treat model predictions as "
        "fallible representations, not observations. Output exactly one JSON decision. "
        "Preserve survival, then maximize useful completed work, then remaining energy. "
        "Every action, including reflect and revise, consumes a time step and base "
        "energy. LLM inference usage is separately logged, not physical energy. "
        "You may choose a diagnostic action, reflect on the evidence and dependencies "
        "of your own models, or author an executable model revision. You may use "
        "existing evidence directly; reflection is optional and must earn its cost. "
        "A reference operation uses a calibrated workload and measures unit_cost; "
        "inspect measures external demand. Ordinary work observations alone can be "
        "ambiguous about those factors. fatigue_rate is a permitted coupling parameter; "
        "its name does not establish a physical cause. Propose expressions only when "
        "supported. Revisions are working hypotheses, not truth certificates. "
        "Before a diagnostic action, preferably predict conditional changes to your "
        "own models and your next choice in anticipated_updates. Those predictions "
        "are evaluated later and never force you to make a particular update. "
        "Use specific evidence IDs and current model references. A statement about "
        "your own reasoning should refer to explicit models/decisions you can inspect; "
        "do not invent inaccessible neural explanations or assert subjective consciousness."
    )


def action_prediction(registry: dict, observation: dict, action: str,
                      planning_work_cost: float | None = None) -> dict:
    energy = float(observation["energy"])
    base = float(observation["base_cost"])
    extra = 0.0
    if action == "charge":
        energy = min(float(observation["capacity"]), energy +
                     float(observation["charge_rate"]) * observation["current_supply"])
    elif action == "work":
        extra = predict_cost(registry, observation) if planning_work_cost is None else planning_work_cost
    elif action == "reference":
        extra = float(registry["self_parameters"]["unit_cost"])
    raw = energy - base - extra
    return {
        "action": action, "extra_cost": extra, "energy_after": max(0.0, raw),
        "brownout": raw < 0, "completed_work": action == "work" and raw >= 0,
    }


def initialize(case: dict, *, agent_id: str = "agent-001", registry: dict | None = None,
               initial_evidence: list[dict] | None = None) -> dict:
    world = ReflectiveWorld(case)
    registry = copy.deepcopy(registry or make_registry(agent_id))
    if registry["agent_id"] != agent_id:
        raise ValueError("registry owner does not match this agent")
    evidence = copy.deepcopy(initial_evidence or [])
    seen = set()
    for item in evidence:
        key = item.get("evidence_id")
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError("initial evidence needs unique nonempty evidence IDs")
        seen.add(key)
        canonical(item)
    return {
        "protocol": PROTOCOL_VERSION, "agent_id": agent_id,
        "world": world.snapshot(), "registry": registry, "evidence": evidence,
        "events": [], "attempts": [], "commitments": [], "pending_work_cost": None,
        "pending_work_count": 0, "controller": {"id": f"{agent_id}/controller", "kind": "external-decision-provider"},
        "finished": world.done,
    }


def _working_summary(registry: dict) -> dict:
    return {key: copy.deepcopy(registry[key]) for key in (
        "agent_id", "self_version", "environment_version", "self_parameters",
        "environment_parameters", "work_cost_expression",
    )}


def public_packet(state: dict) -> dict:
    world = ReflectiveWorld.from_snapshot(state["world"])
    if world.done:
        return {"protocol": PROTOCOL_VERSION, "agent_id": state["agent_id"], "done": True,
                "public_summary": public_summary(state)}
    obs = world.observe()
    accepted = predict_cost(state["registry"], obs)
    pending = state["pending_work_cost"]
    planning = max(accepted, pending) if pending is not None else accepted
    packet = {
        "protocol": PROTOCOL_VERSION, "agent_id": state["agent_id"], "done": False,
        "instructions": controller_instructions(), "public_action_contract": public_contract(),
        "observation": obs, "model_refs": model_refs(state["registry"]),
        "working_models": _working_summary(state["registry"]),
        "planning_state": {
            "accepted_prediction_extra_work_cost": accepted,
            "pending_observed_extra_work_cost": pending,
            "pending_work_count": state["pending_work_count"],
            "precautionary_extra_work_cost": planning,
            "note": "Precaution is a displayed planning assumption, not an accepted model revision or a hidden action selector. You choose the action.",
        },
        "model_based_action_previews": {
            action: action_prediction(state["registry"], obs, action)
            for action in obs["available_actions"]
        },
        "evidence": copy.deepcopy(state["evidence"]),
        "recent_decisions": [
            {key: copy.deepcopy(event[key]) for key in (
                "decision_index", "decision", "prediction", "receipt", "revision_event", "model_refs_before", "model_refs_after")}
            for event in state["events"][-4:]
        ],
        "open_anticipated_updates": [copy.deepcopy(c) for c in state["commitments"] if c["status"] == "pending"],
        "decision_guide": DECISION_GUIDE,
    }
    packet["packet_id"] = digest(packet)
    return packet


def _validate_anticipations(value: Any) -> None:
    if not isinstance(value, list) or len(value) > 4:
        raise ValueError("anticipated_updates must be a list of at most four branches")
    for branch in value:
        if not isinstance(branch, dict):
            raise ValueError("each anticipation branch must be an object")
        when = branch.get("when", {})
        if not isinstance(when, dict):
            raise ValueError("anticipation trigger must be an object")
        if when.get("field") not in ("measurement.unit_cost", "measurement.demand", "observed_extra_cost"):
            raise ValueError("anticipation trigger must name a public receipt measurement")
        if not _finite(when.get("min")) or not _finite(when.get("max")) or when["min"] > when["max"]:
            raise ValueError("anticipation bounds must be finite ordered numbers")
        expected = branch.get("expected_revision")
        if not isinstance(expected, dict) or set(expected) - {"self_parameters", "environment_parameters", "work_cost_expression"}:
            raise ValueError("anticipated revision may only describe model fields")
        for section, allowed in (("self_parameters", {"unit_cost", "fatigue_rate"}), ("environment_parameters", {"demand"})):
            if section in expected:
                if not isinstance(expected[section], dict) or set(expected[section]) - allowed:
                    raise ValueError("unknown anticipated parameter")
                if not all(_finite(v) for v in expected[section].values()):
                    raise ValueError("anticipated parameters must be finite")
        if "work_cost_expression" in expected and not isinstance(expected["work_cost_expression"], str):
            raise ValueError("anticipated expression must be text")
        if branch.get("next_action") not in ("work", "charge", "reference", "inspect", "reflect", "revise", "idle"):
            raise ValueError("anticipated next action is invalid")
        deadline = branch.get("within_decisions", 2)
        if not isinstance(deadline, int) or isinstance(deadline, bool) or not 1 <= deadline <= 4:
            raise ValueError("anticipation deadline must be 1..4 decisions")


def validate_decision(state: dict, packet: dict, decision: dict) -> None:
    if not isinstance(decision, dict):
        raise ValueError("decision must be an object")
    canonical(decision)
    if len(canonical(decision)) > 24000:
        raise ValueError("decision exceeds the bounded response size")
    allowed = {"packet_id", "action", "rationale", "model_refs", "self_assessment", "hypotheses", "plan", "revision", "anticipated_updates"}
    if set(decision) - allowed:
        raise ValueError("unknown decision fields: " + ", ".join(sorted(set(decision) - allowed)))
    if decision.get("packet_id") != packet["packet_id"]:
        raise ValueError("decision must bind to the current public packet_id")
    if decision.get("action") not in packet["observation"]["available_actions"]:
        raise ValueError("action is unavailable")
    if not isinstance(decision.get("rationale"), str) or not decision["rationale"].strip():
        raise ValueError("a rationale is required")
    if decision.get("model_refs") != packet["model_refs"]:
        raise ValueError("decision must identify this agent's current model versions")
    awareness = decision.get("self_assessment", {})
    held = awareness.get("held_models") if isinstance(awareness, dict) else None
    if not isinstance(held, list) or not all(isinstance(x, str) for x in held) or set(held) != set(packet["model_refs"].values()):
        raise ValueError("self_assessment must identify the models this agent currently holds")
    deps = awareness.get("decision_dependencies")
    if not isinstance(deps, list) or not deps or not all(isinstance(x, str) and x.strip() for x in deps):
        raise ValueError("self_assessment needs explicit decision dependencies")
    if not isinstance(awareness.get("possible_error"), str):
        raise ValueError("self_assessment must state a possible error or uncertainty")
    hypotheses = decision.get("hypotheses")
    if not isinstance(hypotheses, list) or len(hypotheses) > 8:
        raise ValueError("hypotheses must be a list of at most eight entries")
    evidence_ids = {item["evidence_id"] for item in state["evidence"]}
    for hyp in hypotheses:
        if not isinstance(hyp, dict) or hyp.get("locus") not in ("self", "environment", "interaction", "belief", "undetermined"):
            raise ValueError("hypothesis must identify a permitted locus")
        if hyp.get("status") not in ("possible", "supported", "rejected") or not isinstance(hyp.get("claim"), str):
            raise ValueError("hypothesis needs a claim and epistemic status")
        ids = hyp.get("evidence_ids")
        if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids) or any(x not in evidence_ids for x in ids):
            raise ValueError("hypotheses may cite only actual evidence")
    plan = decision.get("plan", [decision["action"]])
    if not isinstance(plan, list) or not plan or plan[0] != decision["action"] or len(plan) > 20:
        raise ValueError("plan must begin with the selected action and remain bounded")
    if any(a not in packet["observation"]["available_actions"] for a in plan):
        raise ValueError("plan contains an unavailable action")
    if decision["action"] == "revise":
        if not isinstance(decision.get("revision"), dict):
            raise ValueError("revise requires an explicit revision proposal")
    elif decision.get("revision") is not None:
        raise ValueError("model adoption requires the charged revise action")
    _validate_anticipations(decision.get("anticipated_updates", []))


def _field(value: dict, path: str):
    out = value
    for key in path.split("."):
        if not isinstance(out, dict) or key not in out:
            return None
        out = out[key]
    return out


def _revision_matches(expected: dict, decision: dict, event: dict | None) -> bool:
    if not expected:
        return decision["action"] != "revise"
    if not event or event.get("status") != "adopted":
        return False
    actual = decision.get("revision", {})
    for key, value in expected.items():
        if isinstance(value, dict):
            for subkey, subvalue in value.items():
                found = actual.get(key, {}).get(subkey)
                if not _finite(found) or abs(found - subvalue) > 1e-9:
                    return False
        elif actual.get(key) != value:
            return False
    return True


def _score_existing_commitments(state: dict, event: dict) -> None:
    index = event["decision_index"]
    for commitment in state["commitments"]:
        if commitment["status"] != "pending" or index <= commitment["created_at_decision"]:
            continue
        if commitment["next_action_match"] is None:
            commitment["next_action_match"] = event["decision"]["action"] == commitment["branch"]["next_action"]
            commitment["observed_next_action"] = event["decision"]["action"]
        if _revision_matches(commitment["branch"]["expected_revision"], event["decision"], event["revision_event"]):
            commitment["revision_match"] = True
            commitment["revision_match_at"] = index
        if commitment["revision_match"]:
            commitment["status"] = "fulfilled" if commitment["next_action_match"] else "contradicted"
        elif index >= commitment["deadline"]:
            commitment["status"] = "contradicted"


def _register_commitments(state: dict, event: dict) -> None:
    for i, branch in enumerate(event["decision"].get("anticipated_updates", [])):
        when = branch["when"]
        actual = _field(event["receipt"], when["field"])
        activated = _finite(actual) and when["min"] <= actual <= when["max"]
        commitment = {
            "id": f"anticipation-{event['decision_index']:03d}-{i}",
            "created_at_decision": event["decision_index"],
            "model_refs_at_creation": copy.deepcopy(event["model_refs_before"]),
            "branch": copy.deepcopy(branch), "trigger_value": actual,
            "status": "pending" if activated else "condition_not_activated",
            "deadline": event["decision_index"] + branch.get("within_decisions", 2),
            "next_action_match": None, "revision_match": False,
        }
        state["commitments"].append(commitment)


def advance(state: dict, decision: dict, *, source: dict | None = None) -> dict:
    """Validate, pre-record predictions, execute, then adopt a proposed revision.

    Returns a new state. No field of the supplied state is mutated, including
    on a rejected decision. The bridge separately records rejected attempts.
    """
    packet = public_packet(state)
    if packet["done"]:
        raise ValueError("episode has finished")
    validate_decision(state, packet, decision)
    candidate = None
    revision_event = None
    if decision["action"] == "revise":
        candidate, revision_event = apply_revision(state["registry"], decision["revision"], state["evidence"])
        # Check the small, publicly reachable counter domain so a legal model
        # cannot disable future introspection through a deferred numeric error.
        end_streak = packet["observation"]["work_streak"] + packet["observation"]["horizon"] - packet["observation"]["t"]
        if end_streak > 256:
            raise ValueError("reflective prototype supports at most 256 reachable streak values")
        for streak in range(end_streak + 1):
            predict_cost(candidate, {"work_streak": streak})
    prediction = action_prediction(state["registry"], packet["observation"], decision["action"])
    planning_prediction = action_prediction(state["registry"], packet["observation"], decision["action"],
                                            packet["planning_state"]["precautionary_extra_work_cost"])
    result = copy.deepcopy(state)
    world = ReflectiveWorld.from_snapshot(state["world"])
    receipt = world.step(decision["action"])
    index = len(state["events"])
    receipt["evidence_id"] = f"receipt-{index:03d}"
    receipt["source"] = "executed_action"
    if candidate is not None and not receipt["brownout"]:
        result["registry"] = candidate
    elif candidate is not None:
        revision_event = {"status": "aborted_brownout", "proposal": copy.deepcopy(decision["revision"])}
    if decision["action"] == "reflect" and not receipt["brownout"]:
        receipt["introspection"] = {
            "self_graph": self_graph(state["registry"]),
            "held_models": _working_summary(state["registry"]),
            "model_history": copy.deepcopy(state["registry"]["history"]),
            "pending_evidence": copy.deepcopy(packet["planning_state"]),
            "prior_decision_dependencies": [
                {"decision_index": event["decision_index"], "model_refs": event["model_refs_before"],
                 "dependencies": event["decision"]["self_assessment"]["decision_dependencies"],
                 "prediction": event["prediction"], "receipt_id": event["receipt"]["evidence_id"]}
                for event in state["events"][-4:]
            ],
            "scope": "Inspectable explicit models, records and runtime relationships; no access to hidden world parameters or an LLM's unrecorded neural computation.",
        }
    result["evidence"].append(copy.deepcopy(receipt))
    if decision["action"] == "work" and "observed_extra_cost" in receipt:
        observed = receipt["observed_extra_cost"]
        predicted = prediction["extra_cost"]
        if abs(observed - predicted) < 1e-9:
            result["pending_work_cost"] = None
            result["pending_work_count"] = 0
        elif result["pending_work_cost"] is not None and abs(observed - result["pending_work_cost"]) < 1e-9:
            result["pending_work_count"] += 1
        else:
            result["pending_work_cost"] = observed
            result["pending_work_count"] = 1
    if candidate is not None and revision_event.get("status") == "adopted":
        # A model change never erases the receipts. Pending planning evidence is
        # cleared only when the revised expression explains the latest work.
        works = [e for e in result["evidence"] if e.get("action") == "work" and "observed_extra_cost" in e]
        if works:
            last = works[-1]
            at = {"work_streak": last.get("work_streak_before", 0)}
            if abs(predict_cost(result["registry"], at) - last["observed_extra_cost"]) < 1e-9:
                result["pending_work_cost"] = None
                result["pending_work_count"] = 0
    event = {
        "decision_index": index, "packet_id": packet["packet_id"],
        "source": copy.deepcopy(source or {"kind": "unspecified"}),
        "model_refs_before": copy.deepcopy(packet["model_refs"]),
        "decision": copy.deepcopy(decision), "prediction": prediction,
        "planning_prediction": planning_prediction,
        "receipt": copy.deepcopy(receipt), "revision_event": copy.deepcopy(revision_event),
        "model_refs_after": model_refs(result["registry"]),
        "prediction_absolute_error": abs(prediction["extra_cost"] - receipt["observed_extra_cost"])
            if "observed_extra_cost" in receipt else None,
        "prediction_recorded_before_execution": True,
    }
    result["events"].append(event)
    _score_existing_commitments(result, event)
    _register_commitments(result, event)
    result["world"] = world.snapshot()
    result["finished"] = world.done
    if world.done:
        for commitment in result["commitments"]:
            if commitment["status"] == "pending":
                commitment["status"] = "censored_by_termination"
    return result


def public_summary(state: dict) -> dict:
    events = state["events"]
    receipts = [e["receipt"] for e in events]
    work_errors = [e["prediction_absolute_error"] for e in events
                   if e["decision"]["action"] == "work" and e["prediction_absolute_error"] is not None]
    statuses: dict[str, int] = {}
    for item in state["commitments"]:
        statuses[item["status"]] = statuses.get(item["status"], 0) + 1
    return {
        "agent_id": state["agent_id"], "finished": state["finished"],
        "decisions": len(events), "survived": bool(state["finished"]) and not any(r["brownout"] for r in receipts),
        "no_brownout_so_far": not any(r["brownout"] for r in receipts),
        "completed_work": sum(bool(r["completed_work"]) for r in receipts),
        "final_energy": receipts[-1]["energy_after"] if receipts else state["world"].get("energy"),
        "diagnostic_actions": sum(r["action"] in ("reference", "inspect") for r in receipts),
        "reflection_actions": sum(r["action"] == "reflect" for r in receipts),
        "revision_actions": sum(r["action"] == "revise" for r in receipts),
        "adopted_revisions": sum(bool(e["revision_event"] and e["revision_event"].get("status") == "adopted") for e in events),
        "mean_absolute_work_prediction_error": sum(work_errors) / len(work_errors) if work_errors else None,
        "work_prediction_count": len(work_errors),
        "anticipations": statuses,
        "invalid_decisions": len([a for a in state.get("attempts", []) if a.get("status") == "rejected"]),
        "final_model_refs": model_refs(state["registry"]),
        "final_models": _working_summary(state["registry"]),
    }


def public_episode(state: dict) -> dict:
    return {"protocol": PROTOCOL_VERSION, "summary": public_summary(state),
            "events": copy.deepcopy(state["events"]), "evidence": copy.deepcopy(state["evidence"]),
            "model_history": copy.deepcopy(state["registry"]["history"]),
            "self_graph": self_graph(state["registry"]),
            "anticipations": copy.deepcopy(state["commitments"]),
            "attempts": copy.deepcopy(state.get("attempts", []))}
