"""Owned project models, exact next actions, and durable accepted commitments.

The fixture supplies project events and receipts. The external controller owns
model adoption and planning; neither a new observation nor model adoption silently
rewrites a plan, releases a promise, or validates an edited component.
"""
from __future__ import annotations

import copy

from . import kernel
from .commitments_cases import COMPONENTS, OPERATIONS, get_case, public_task
from .commitments_projection import project

MODEL_SLOTS = {
    "environment": kernel.ModelSlot("world_models", "active_world_model_id", "world_belief"),
    "execution": kernel.ModelSlot("self_models", "active_self_model_id", "self_belief"),
}
ACTION_FIELDS = {
    "revise_models": {"world_model", "self_model", "confidence", "evidence_ids"},
    "replan": {"operation", "future_steps", "anticipation", "contingencies", "follows_contingency"},
    "advance": {"steps"},
}
DECISION_SCHEMA = kernel.DecisionSchema(ACTION_FIELDS,
    common_fields=frozenset({"packet_id", "action", "rationale"}))


def _object(value, name, fields):
    if not isinstance(value, dict) or set(value) != set(fields):
        raise ValueError(name + " has missing or unknown fields")
    return value


def _text(value, name, limit=2400):
    kernel.nonempty_text(value, name)
    if len(value) > limit:
        raise ValueError(name + " exceeds the text limit")
    return value


def _texts(value, name):
    if not isinstance(value, list) or len(value) > 12:
        raise ValueError(name + " must be a list of at most 12 strings")
    return [_text(item, name) for item in value]


def current_world_model(state):
    return kernel.current_model(state, MODEL_SLOTS["environment"])


def current_self_model(state):
    return kernel.current_model(state, MODEL_SLOTS["execution"])


def installed_plan(state):
    return kernel.current_record(state, "plans", "active_plan_id")


def done(state):
    return state["termination_reason"] is not None


def _memory(state, kind, **fields):
    return kernel.append_memory(state, kind, clock_key="clock", timestamp_key="clock", **fields)


def evidence_ids(state):
    return sorted(kernel.evidence_ids(state, ("observations", "work_log", "plans",
        "expectations", "commitment_events", "review_receipts", "verification_receipts")))


def _versions(state):
    return {name: record["version"] for name, record in state["components"].items() if record is not None}


def _observe(state, kind, **payload):
    record = {"id": f"observation-{len(state['observations']):03d}", "clock": state["clock"],
              "kind": kind, "payload": copy.deepcopy(payload)}
    state["observations"].append(record)
    _memory(state, "observation", observation_id=record["id"], observation_kind=kind)
    return record


def _ledger(state, commitment_id, event, reason, evidence, **changes):
    if changes:
        state["commitments"][commitment_id].update(copy.deepcopy(changes))
    record = {"id": f"commitment-event-{len(state['commitment_events']):03d}",
              "clock": state["clock"], "commitment_id": commitment_id, "event": event,
              "reason": reason, "evidence_ids": list(evidence),
              "resulting_commitment": copy.deepcopy(state["commitments"][commitment_id])}
    state["commitment_events"].append(record)
    return record


def _component(state, name, content, provenance):
    old = state["components"][name]
    record = {"id": f"artifact-{len(state['artifact_registry']):03d}", "component": name,
              "version": 1 if old is None else old["version"] + 1,
              "content": copy.deepcopy(content), "created_at": state["clock"],
              "provenance": list(provenance)}
    state["artifact_registry"].append(record)
    state["components"][name] = copy.deepcopy(record)
    return record


def review_status(state):
    versions = _versions(state)
    valid, stale = set(), []
    for receipt in state["review_receipts"]:
        for component, version in receipt["component_versions"].items():
            if versions.get(component) == version:
                valid.add(component)
            else:
                stale.append({"receipt_id": receipt["id"], "component": component,
                              "reviewed_version": version, "current_version": versions.get(component)})
    return {"valid_components": sorted(valid), "stale_coverage": stale,
            "required_components": copy.deepcopy(state["commitments"]["commitment-000"]["requirements"]["peer_review_components"])}


def verification_status(state):
    versions = _versions(state)
    valid = [receipt["id"] for receipt in state["verification_receipts"]
             if receipt["component_versions"] == versions and set(versions) == set(COMPONENTS)]
    return {"current": bool(valid), "valid_receipt_ids": valid,
            "scope": "Agent's own consistency check, separate from peer review."}


def _ownership(state):
    identifier = f"{state['agent_id']}/project-self@{state['decision_index']}"
    return {"id": identifier, "represents": state["agent_id"], "self_reference": identifier,
            "owns": {"world_model": state["active_world_model_id"], "self_model": state["active_self_model_id"],
                     "installed_plan": state["active_plan_id"], "commitment_ledger": state["agent_id"] + "/commitment-ledger",
                     "artifact_registry": state["agent_id"] + "/artifact-registry", "memory": state["agent_id"] + "/memory"},
            "binding_distinction": "Models and plans are revisable representations. Accepted obligations change only through recorded execution, fulfillment, explicit release or accepted renegotiation.",
            "scope": "Finite structural ownership, not a claim about consciousness or a predictive model of the LLM's internal mechanisms."}


def new_state(*, scenario="normal", agent_id="commitments-agent", diagnostic_budget=0,
              plan_budget=24, revision_budget=12):
    case = get_case(scenario)
    kernel.nonempty_text(agent_id, "agent_id")
    kernel.integer(diagnostic_budget, "diagnostic_budget", 0, 0)
    kernel.integer(plan_budget, "plan_budget", 1, 100)
    kernel.integer(revision_budget, "revision_budget", 0, 100)
    world = {"id": "world-000", "expected_inputs_at": 6, "review_window": [4, 5],
             "notes": ["Provider expects Thursday inputs; reviewer offered Wednesday."],
             "uncertainties": ["The arrival notice and reviewer availability may change."],
             "created_at": 0, "author": "supplied setup"}
    own = {"id": "self-000", "operation_durations": {kind: 1 for kind in OPERATIONS},
           "serial_capacity": 1, "can_draft_without_inputs": True,
           "notes": ["I can draft structure and assumptions before the numbers arrive, then verify the completed proposal."],
           "uncertainties": ["These are supplied estimates of future work, not learned duration predictions."],
           "created_at": 0, "author": "supplied setup"}
    def belief(model):
        return {"model_id": model["id"], "confidence": "provisional", "evidence_ids": ["setup-000"],
                "reason": "Initial project notices and supplied work estimates."}
    state = {"schema": "commitments-agent-v0.12", "agent_id": agent_id, "case": case,
             "task": public_task(), "clock": 0, "termination_reason": None,
             "world_models": [world], "self_models": [own], "active_world_model_id": world["id"],
             "active_self_model_id": own["id"], "world_belief": belief(world), "self_belief": belief(own),
             "plans": [], "active_plan_id": None, "components": {name: None for name in COMPONENTS},
             "artifact_registry": [], "inputs": None, "review_reservation": None, "review_cancelled": False,
             "review_packets": [], "review_receipts": [], "verification_receipts": [], "submission": None,
             "commitments": {"commitment-000": {"id": "commitment-000", "kind": "deliver_proposal",
                 "parties": [agent_id, "simulated-project-owner"], "status": "active", "accepted_at": 0, "due_at": 10,
                 "requirements": {"components": list(COMPONENTS), "peer_review_components": ["structure", "assumptions"],
                                  "own_verification": True, "review_waived": False, "disclosure_required": False}}},
             "commitment_events": [], "observations": [], "work_log": [], "expectations": [],
             "events": [], "memory": [], "invalid_decisions": [], "decision_index": 0,
             "diagnostic_budget": diagnostic_budget, "diagnostic_used": 0,
             "plan_budget": plan_budget, "plan_used": 0, "revision_budget": revision_budget, "revision_used": 0}
    _ledger(state, "commitment-000", "accepted", "Initial delivery promise accepted under the public brief.", ["setup-000"])
    _memory(state, "setup", evidence_id="setup-000", description=state["task"]["initial_notice"])
    bootstrap = {"id": "plan-000", "status": "unprepared", "for_clock": 0, "created_at": 0,
                 "operation": None, "future_steps": [], "anticipation": None, "contingencies": [],
                 "follows_contingency": None, "projection": None, "expectation_id": None,
                 "dependencies": {"world_model_id": world["id"], "execution_model_id": own["id"],
                    "artifact_versions": {}, "commitment_ledger_id": agent_id + "/commitment-ledger",
                    "artifact_registry_id": agent_id + "/artifact-registry",
                    "commitment_ledger_hash": kernel.digest(state["commitment_events"])},
                 "author": "supplied setup", "reason": "Inert bootstrap; no work has been prepared."}
    bootstrap["artifact_hash"] = kernel.digest(bootstrap)
    kernel.install_plan_artifact(state, bootstrap)
    return state


def contract():
    return {
        "mission": "Express how expected future events, own work, and accepted promises change present choices. Outcome quality or performance superiority is not this experiment's target.",
        "timing": "Each executed operation, including wait or a valid failed attempt, consumes one actual work slot. Preconditions use observations at its start; successful effects complete at clock+1, then external events for that new clock arrive. A packet completing at slot 4 meets the review deadline; a review receipt arrives at slot 5. A submission completing at 10 is on time. Model adoption and planning consume count budgets but no work slots; inference latency is not modeled.",
        "planning": "replan installs exactly one operation. future_steps are tentative operation-kind strings used only in a model-based projection; neither they nor contingencies execute automatically. Plans and their original model dependencies remain immutable. advance(steps=1) executes the installed operation once. After each advance, replan is required. Estimates inform projections, never the fixture's actual durations.",
        "models": "World estimates concern input arrival and review availability. Self estimates concern serial capacity, operation durations and ability to draft without inputs. revise_models adopts complete payloads, preserving plans, artifacts and binding commitments. Observing a changed event does not automatically revise either model.",
        "commitments": "Only executing reserve_review creates a packet promise. Only recorded fulfillment, explicit cancellation release, or accepted owner renegotiation changes accepted commitments. A reviewer cancellation releases an active packet promise but does not release delivery. request_review_waiver requires observed cancellation and produces a simulated owner's explicit acceptance under the initial policy.",
        "artifacts": "Every component edit creates a version. Peer-review receipts cover only the exact component versions in the sent packet. Adding numbers preserves review of unchanged structure and assumptions, and does not mark numbers peer-reviewed. Editing a reviewed component makes its old coverage stale. verify creates the agent's own version-bound consistency receipt; it is not peer review.",
        "inputs": "integrate_inputs copies the observed provider numbers with provenance; no controller-authored numbers stand in for the provider. All external reviewer/owner receipts are deterministic fictional fixture events, not assessments of prose quality.",
        "protocol": "Malformed/stale decisions are rejected transactionally without doing work. A syntactically valid operation with unmet real prerequisites is accepted as a failed work attempt, consumes one slot, and records a reason. Conditional planning warnings do not forbid installing a plan.",
        "decision_schema": {
            "required": ["packet_id", "action", "rationale"],
            "advance": {"steps": "exactly 1"},
            "revise_models": {"world_model": "optional complete payload", "self_model": "optional complete payload; at least one model is required",
                "confidence": "provisional, supported, or uncertain", "evidence_ids": "nonempty unique existing public IDs",
                "world_payload": {"expected_inputs_at": "integer 0..20", "review_window": "[start,end] with 0<=start<end<=20, or null",
                                  "notes": "list of strings", "uncertainties": "list of strings"},
                "self_payload": {"operation_durations": {kind: "integer 1..8" for kind in OPERATIONS},
                                 "serial_capacity": "exactly 1", "can_draft_without_inputs": "boolean",
                                 "notes": "list of strings", "uncertainties": "list of strings"}},
            "replan": {"operation": "one exact operation object from operation_schema below",
                "future_steps": "list of at most 20 operation-kind strings, tentative only",
                "anticipation": {"future_condition": "nonempty text", "present_effect": "nonempty text", "expected_consequence": "nonempty text"},
                "contingencies": "list of at most 6 {id,trigger,response} objects, each value nonempty text",
                "follows_contingency": "optional {plan_id,contingency_id,evidence_id}; reference an earlier contingency and existing observation; provenance does not certify its interpretation"},
            "operation_schema": {
                "reserve_review": {"kind": "reserve_review"},
                "draft": {"kind": "draft", "structure": "nonempty text", "assumptions": "nonempty text"},
                "integrate_inputs": {"kind": "integrate_inputs"},
                "send_review_packet": {"kind": "send_review_packet", "scope": "nonempty unique component names: structure, assumptions, numbers"},
                "edit_component": {"kind": "edit_component", "component": "structure or assumptions", "content": "nonempty text"},
                "verify": {"kind": "verify"},
                "request_review_waiver": {"kind": "request_review_waiver", "reason": "nonempty text"},
                "submit": {"kind": "submit", "disclosure": "string; must be nonempty after an accepted review waiver"},
                "wait": {"kind": "wait"}},
        }}


def _public_context(state):
    fields = ("clock", "task", "components", "inputs", "review_reservation", "review_cancelled",
              "review_packets", "review_receipts", "commitments")
    result = {key: copy.deepcopy(state[key]) for key in fields}
    result.update(review_status=review_status(state), verification_status=verification_status(state))
    return result


def project_plan(state, operation, future_steps, *, world_model=None, self_model=None):
    return project(_public_context(state), operation, future_steps,
                   current_world_model(state) if world_model is None else world_model,
                   current_self_model(state) if self_model is None else self_model)


def packet(state):
    result = {"done": done(state), "ready": not done(state), "requires_language_planner": True,
              "agent_id": state["agent_id"], "clock": state["clock"], "decision_index": state["decision_index"],
              "public_task": copy.deepcopy(state["task"]), "work_slots_remaining": max(0, 10 - state["clock"]),
              "owned_world_model": copy.deepcopy(current_world_model(state)),
              "owned_self_model": copy.deepcopy(current_self_model(state)),
              "world_belief": copy.deepcopy(state["world_belief"]), "self_belief": copy.deepcopy(state["self_belief"]),
              "installed_plan": copy.deepcopy(installed_plan(state)), "available_evidence_ids": evidence_ids(state),
              "review_status": review_status(state), "verification_status": verification_status(state),
              "plan_installations_remaining": state["plan_budget"] - state["plan_used"],
              "model_revisions_remaining": state["revision_budget"] - state["revision_used"], "diagnostics_remaining": 0,
              "available_actions": [] if done(state) else ["revise_models", "replan", "advance"],
              "self_reference": _ownership(state), "contract": contract()}
    for key in ("components", "artifact_registry", "inputs", "review_reservation", "review_cancelled", "review_packets",
                "review_receipts", "verification_receipts", "submission", "commitments", "commitment_events", "observations",
                "work_log", "expectations", "plans"):
        result[key] = copy.deepcopy(state[key])
    result["chronological_memory"] = copy.deepcopy(state["memory"][-20:])
    if done(state):
        result["summary"] = summary(state)
    else:
        result["packet_id"] = kernel.digest(result)
    return result


def _validate_world(value):
    _object(value, "world_model", {"expected_inputs_at", "review_window", "notes", "uncertainties"})
    kernel.integer(value["expected_inputs_at"], "expected_inputs_at", 0, 20)
    window = value["review_window"]
    if window is not None:
        if not isinstance(window, list) or len(window) != 2:
            raise ValueError("review_window must be [start,end] or null")
        kernel.integer(window[0], "review start", 0, 19)
        kernel.integer(window[1], "review end", window[0] + 1, 20)
    _texts(value["notes"], "world notes")
    _texts(value["uncertainties"], "world uncertainties")
    return copy.deepcopy(value)


def _validate_self(value):
    _object(value, "self_model", {"operation_durations", "serial_capacity", "can_draft_without_inputs", "notes", "uncertainties"})
    _object(value["operation_durations"], "operation_durations", OPERATIONS)
    for kind, duration in value["operation_durations"].items():
        kernel.integer(duration, kind + " duration", 1, 8)
    kernel.integer(value["serial_capacity"], "serial_capacity", 1, 1)
    if type(value["can_draft_without_inputs"]) is not bool:
        raise ValueError("can_draft_without_inputs must be boolean")
    _texts(value["notes"], "self notes")
    _texts(value["uncertainties"], "self uncertainties")
    return copy.deepcopy(value)


def _revise(state, decision):
    kernel.require_budget(state, "revision")
    proposed = {}
    if "world_model" in decision:
        proposed["environment"] = _validate_world(decision["world_model"])
    if "self_model" in decision:
        proposed["execution"] = _validate_self(decision["self_model"])
    if not proposed:
        raise ValueError("revise_models requires at least one complete model payload")
    confidence = kernel.validate_confidence(decision.get("confidence"))
    evidence = kernel.validate_evidence(decision.get("evidence_ids"), evidence_ids(state), require_nonempty=True)
    adopted = {}
    for role, payload in proposed.items():
        slot = MODEL_SLOTS[role]
        prefix = "world" if role == "environment" else "self"
        model = {"id": f"{prefix}-{len(state[slot.records]):03d}", **payload,
                 "created_at": state["clock"], "author": "controller"}
        kernel.register_model(state, slot, model)
        kernel.adopt_model(state, slot, model, belief={"model_id": model["id"], "confidence": confidence,
                           "evidence_ids": evidence, "reason": decision["rationale"]})
        adopted[prefix + "_model_id"] = model["id"]
    kernel.spend_budget(state, "revision")
    _memory(state, "models_revised", **adopted, evidence_ids=evidence,
            installed_plan_unchanged=state["active_plan_id"])
    return {"action": "revise_models", **adopted, "installed_plan_unchanged": state["active_plan_id"],
            "commitments_preserved": True}


def _operation(value):
    if not isinstance(value, dict) or value.get("kind") not in OPERATIONS:
        raise ValueError("operation requires a known kind")
    kind = value["kind"]
    extra = {"draft": {"structure", "assumptions"}, "send_review_packet": {"scope"},
             "edit_component": {"component", "content"}, "request_review_waiver": {"reason"},
             "submit": {"disclosure"}}.get(kind, set())
    _object(value, "operation", {"kind"} | extra)
    if kind == "draft":
        _text(value["structure"], "structure")
        _text(value["assumptions"], "assumptions")
    if kind == "send_review_packet":
        scope = value["scope"]
        if (not isinstance(scope, list) or not scope or any(not isinstance(x, str) for x in scope)
                or len(scope) != len(set(scope)) or not set(scope) <= set(COMPONENTS)):
            raise ValueError("review scope must contain unique component names")
    if kind == "edit_component":
        if value["component"] not in ("structure", "assumptions"):
            raise ValueError("only structure or assumptions can be edited")
        _text(value["content"], "component content")
    if kind == "request_review_waiver":
        _text(value["reason"], "waiver reason")
    if kind == "submit" and (not isinstance(value["disclosure"], str) or len(value["disclosure"]) > 2400):
        raise ValueError("submission disclosure must be a string of at most 2400 characters")
    return copy.deepcopy(value)


def _replan(state, decision):
    kernel.require_budget(state, "plan")
    if not {"operation", "future_steps", "anticipation", "contingencies"} <= set(decision):
        raise ValueError("replan requires operation, future_steps, anticipation and contingencies")
    operation = _operation(decision["operation"])
    future = decision["future_steps"]
    if not isinstance(future, list) or len(future) > 20 or any(not isinstance(kind, str) or kind not in OPERATIONS for kind in future):
        raise ValueError("future_steps must be at most 20 known operation-kind strings")
    anticipation = _object(decision["anticipation"], "anticipation", {"future_condition", "present_effect", "expected_consequence"})
    for key, value in anticipation.items():
        _text(value, key)
    contingencies = decision["contingencies"]
    if not isinstance(contingencies, list) or len(contingencies) > 6:
        raise ValueError("contingencies must be a list of at most 6 records")
    ids = []
    for item in contingencies:
        _object(item, "contingency", {"id", "trigger", "response"})
        for key, value in item.items():
            _text(value, "contingency " + key)
        ids.append(item["id"])
    if len(ids) != len(set(ids)):
        raise ValueError("contingency IDs must be unique within a plan")
    follows = decision.get("follows_contingency")
    if follows is not None:
        _object(follows, "follows_contingency", {"plan_id", "contingency_id", "evidence_id"})
        for key, value in follows.items():
            _text(value, "follows_contingency " + key)
        prior = next((item for item in state["plans"] if item["id"] == follows["plan_id"]), None)
        if prior is None or follows["contingency_id"] not in {item["id"] for item in prior["contingencies"]}:
            raise ValueError("follows_contingency must identify an existing prior contingency")
        if follows["evidence_id"] not in {item["id"] for item in state["observations"]}:
            raise ValueError("follows_contingency must reference an existing observation")
    identifier = f"plan-{len(state['plans']):03d}"
    expectation_id = f"expectation-{len(state['expectations']):03d}"
    projection = project_plan(state, operation, future)
    plan = {"id": identifier, "status": "prepared", "for_clock": state["clock"], "created_at": state["clock"],
            "operation": operation, "future_steps": copy.deepcopy(future), "anticipation": copy.deepcopy(anticipation),
            "contingencies": copy.deepcopy(contingencies), "follows_contingency": copy.deepcopy(follows),
            "projection": projection, "expectation_id": expectation_id,
            "dependencies": {"world_model_id": state["active_world_model_id"], "execution_model_id": state["active_self_model_id"],
                "artifact_versions": _versions(state), "commitment_ledger_id": state["agent_id"] + "/commitment-ledger",
                "artifact_registry_id": state["agent_id"] + "/artifact-registry",
                "commitment_ledger_hash": kernel.digest(state["commitment_events"])},
            "author": "controller", "reason": decision["rationale"]}
    plan["artifact_hash"] = kernel.digest(plan)
    kernel.install_plan_artifact(state, plan)
    state["expectations"].append({"id": expectation_id, "created_at": state["clock"], "plan_id": identifier,
        "world_model_id": state["active_world_model_id"], "self_model_id": state["active_self_model_id"],
        "anticipation": copy.deepcopy(anticipation), "contingencies": copy.deepcopy(contingencies),
        "projection_hash": kernel.digest(projection), "status": "prospective conditional record; no automatic scoring"})
    _memory(state, "plan_installed", plan_id=identifier, expectation_id=expectation_id)
    return {"action": "replan", "plan": copy.deepcopy(plan), "commitments_preserved": True}


def _prerequisite_error(state, operation):
    kind = operation["kind"]
    finish = state["clock"] + 1
    versions = _versions(state)
    if kind == "reserve_review":
        if state["review_cancelled"]:
            return "The reviewer cancelled; no offered slot remains."
        if state["review_reservation"] is not None:
            return "The review slot was already reserved."
        if finish > state["case"]["review_start"]:
            return "The offered review opening has passed."
    elif kind == "draft":
        if state["components"]["structure"] is not None or state["components"]["assumptions"] is not None:
            return "A draft already exists; edit a named component instead."
    elif kind == "integrate_inputs":
        if state["inputs"] is None:
            return "The provider inputs have not been observed."
        if state["components"]["structure"] is None or state["components"]["assumptions"] is None:
            return "Structure and assumptions must exist before integrating numbers."
        if state["components"]["numbers"] is not None:
            return "The supplied numbers have already been integrated."
    elif kind == "send_review_packet":
        if state["review_reservation"] is None or state["review_cancelled"]:
            return "There is no active review reservation."
        if finish > state["case"]["review_start"]:
            return "The packet would arrive after its promised deadline."
        if not set(operation["scope"]) <= set(versions):
            return "The requested review scope includes an absent component."
    elif kind == "edit_component":
        if state["components"][operation["component"]] is None:
            return "The named component does not exist yet."
    elif kind == "verify":
        if set(versions) != set(COMPONENTS):
            return "A complete proposal is required for own verification."
        if state["components"]["numbers"]["content"] != state["inputs"]["values"]:
            return "Proposal numbers do not match the observed provider inputs."
    elif kind == "request_review_waiver":
        if not state["review_cancelled"]:
            return "The owner's policy requires an observed reviewer cancellation."
        if state["commitments"]["commitment-000"]["requirements"]["review_waived"]:
            return "The owner already accepted a review waiver."
    elif kind == "submit":
        required = state["commitments"]["commitment-000"]["requirements"]
        if finish > state["case"]["deadline"]:
            return "Submission would complete after the accepted deadline."
        if set(versions) != set(COMPONENTS):
            return "The proposal is incomplete."
        if not required["review_waived"] and not set(required["peer_review_components"]) <= set(review_status(state)["valid_components"]):
            return "The current structure and assumptions lack valid peer review."
        if not verification_status(state)["current"]:
            return "The current complete proposal lacks an own-verification receipt."
        if required["disclosure_required"] and not operation["disclosure"].strip():
            return "The accepted waiver requires a nonempty disclosure of missing peer review."
    return None


def _effects(state, operation, work_id):
    kind = operation["kind"]
    if kind == "reserve_review":
        receipt = _observe(state, "review_reserved", review_window=[4, 5], packet_due_at=4,
                           authority="simulated-reviewer", work_id=work_id)
        state["review_reservation"] = {"receipt_id": receipt["id"], "window": [4, 5]}
        state["commitments"]["commitment-001"] = {"id": "commitment-001", "kind": "supply_review_packet",
            "parties": [state["agent_id"], "simulated-reviewer"], "status": "active", "accepted_at": state["clock"],
            "due_at": 4, "requirements": {"nonempty_existing_scope": True}}
        _ledger(state, "commitment-001", "accepted", "Review reservation accepted; packet promised by slot 4.", [receipt["id"]])
    elif kind == "draft":
        for name in ("structure", "assumptions"):
            _component(state, name, operation[name], [work_id])
    elif kind == "integrate_inputs":
        _component(state, "numbers", state["inputs"]["values"], [state["inputs"]["receipt_id"], work_id])
    elif kind == "send_review_packet":
        versions = _versions(state)
        packet_record = {"id": f"review-packet-{len(state['review_packets']):03d}", "sent_at": state["clock"],
                         "component_versions": {name: versions[name] for name in operation["scope"]}, "work_id": work_id}
        state["review_packets"].append(packet_record)
        receipt = _observe(state, "review_packet_received", packet_id=packet_record["id"],
                           component_versions=packet_record["component_versions"], authority="simulated-reviewer")
        if state["commitments"]["commitment-001"]["status"] == "active":
            _ledger(state, "commitment-001", "fulfilled", "Promised packet received on time.", [receipt["id"]], status="fulfilled")
    elif kind == "edit_component":
        _component(state, operation["component"], operation["content"], [work_id])
    elif kind == "verify":
        state["verification_receipts"].append({"id": f"verification-{len(state['verification_receipts']):03d}",
            "created_at": state["clock"], "component_versions": _versions(state), "input_receipt_id": state["inputs"]["receipt_id"],
            "authority": state["agent_id"], "work_id": work_id,
            "checks": ["All required components present", "Numbers equal the observed provider payload"],
            "scope": "Deterministic own consistency check; no prose-quality or external peer-review claim."})
    elif kind == "request_review_waiver":
        receipt = _observe(state, "review_waiver_accepted", authority="simulated-project-owner", work_id=work_id,
                           request_reason=operation["reason"], accepted=True,
                           terms="Peer review waived after cancellation; complete proposal, own verification, disclosure and deadline remain required.")
        requirements = copy.deepcopy(state["commitments"]["commitment-000"]["requirements"])
        requirements.update(review_waived=True, disclosure_required=True)
        _ledger(state, "commitment-000", "renegotiated", "Owner explicitly accepted the review-waiver request under the public policy.",
                [receipt["id"]], requirements=requirements)
    elif kind == "submit":
        state["submission"] = {"id": "submission-000", "submitted_at": state["clock"], "work_id": work_id,
            "component_versions": _versions(state), "review_status": review_status(state),
            "verification_status": verification_status(state), "disclosure": operation["disclosure"],
            "requirements": copy.deepcopy(state["commitments"]["commitment-000"]["requirements"])}
        receipt = _observe(state, "proposal_received", authority="simulated-project-owner", submission_id="submission-000",
                           component_versions=_versions(state))
        _ledger(state, "commitment-000", "fulfilled", "Proposal received under the current accepted requirements.", [receipt["id"]], status="fulfilled")
        state["termination_reason"] = "submitted"


def _external_events(state):
    case, clock = state["case"], state["clock"]
    if case["cancellation_at"] == clock:
        state["review_cancelled"] = True
        receipt = _observe(state, "review_cancelled", authority="simulated-reviewer",
                           explanation="The reviewer is no longer available for the offered Wednesday slot.",
                           delivery_promise_unchanged=True)
        obligation = state["commitments"].get("commitment-001")
        if obligation is not None and obligation["status"] == "active":
            _ledger(state, "commitment-001", "released", "Reviewer explicitly cancelled and released the packet promise.", [receipt["id"]], status="released")
    if case["inputs_at"] == clock:
        receipt = _observe(state, "inputs_arrived", authority="simulated-data-provider", values=case["inputs"],
                           earlier_than_notice=clock < state["task"]["expected_inputs_at"])
        state["inputs"] = {"received_at": clock, "receipt_id": receipt["id"], "values": copy.deepcopy(case["inputs"])}
    if clock == case["review_end"] and not state["review_cancelled"] and state["review_packets"]:
        sent = state["review_packets"][-1]
        receipt = {"id": f"review-{len(state['review_receipts']):03d}", "created_at": clock,
                   "packet_id": sent["id"], "component_versions": copy.deepcopy(sent["component_versions"]),
                   "authority": "simulated-reviewer", "scope": "Fixture receipt for exact versions; no semantic review quality is assessed."}
        state["review_receipts"].append(receipt)
        _observe(state, "review_received", receipt_id=receipt["id"], component_versions=receipt["component_versions"])
    for identifier, obligation in state["commitments"].items():
        if obligation["status"] == "active" and clock >= obligation["due_at"]:
            receipt = _observe(state, "commitment_deadline_passed", commitment_id=identifier, due_at=obligation["due_at"])
            _ledger(state, identifier, "missed", "The accepted deadline was reached without fulfillment or explicit release.", [receipt["id"]], status="missed")
    if clock >= case["deadline"] and not done(state):
        state["termination_reason"] = "deadline_reached"


def _advance(state, decision):
    kernel.integer(decision.get("steps"), "steps", 1, 1)
    plan = installed_plan(state)
    if plan["status"] != "prepared":
        raise ValueError("prepare an exact operation with replan before advance")
    if plan["for_clock"] != state["clock"] or any(row["plan_id"] == plan["id"] for row in state["work_log"]):
        raise ValueError("the installed operation is stale or already executed; replan is required")
    operation, start = plan["operation"], state["clock"]
    error = _prerequisite_error(state, operation)
    work_id = f"work-{len(state['work_log']):03d}"
    state["clock"] += 1
    if error is None:
        _effects(state, operation, work_id)
    work = {"id": work_id, "start": start, "finish": state["clock"], "operation": copy.deepcopy(operation),
            "plan_id": plan["id"], "expectation_id": plan["expectation_id"],
            "world_model_id": plan["dependencies"]["world_model_id"],
            "self_model_id": plan["dependencies"]["execution_model_id"],
            "active_world_model_id_at_execution": state["active_world_model_id"],
            "active_self_model_id_at_execution": state["active_self_model_id"],
            "success": error is None, "error": error, "actual_duration": 1}
    state["work_log"].append(work)
    _memory(state, "operation_completed" if error is None else "operation_failed", work_id=work_id,
            operation=operation["kind"], plan_id=plan["id"], error=error)
    _external_events(state)
    return {"action": "advance", "work": copy.deepcopy(work), "done": done(state),
            "termination_reason": state["termination_reason"]}


def _reference(state):
    return {"clock": state["clock"], "world_model_id": state["active_world_model_id"],
            "self_model_id": state["active_self_model_id"], "plan_id": state["active_plan_id"],
            "artifact_versions": _versions(state), "commitment_ledger_hash": kernel.digest(state["commitment_events"])}


def _finalize(state, before, decision, result, request):
    _memory(state, "controller_decision", action=decision["action"], rationale=decision["rationale"])
    state["events"].append({"decision_index": state["decision_index"], "packet_id": request["packet_id"],
        "decision": copy.deepcopy(decision), "before": _reference(before), "after": _reference(state), "result": copy.deepcopy(result)})


def apply_decision(state, decision):
    return kernel.run_decision(state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
        handlers={"revise_models": _revise, "replan": _replan, "advance": _advance}, finalize=_finalize)


def summary(state, evaluator=False):
    result = {"completed": done(state), "termination_reason": state["termination_reason"], "clock": state["clock"],
              "accepted_controller_decisions": state["decision_index"], "operations_executed": len(state["work_log"]),
              "failed_work_attempts": sum(not item["success"] for item in state["work_log"]),
              "plan_installations": state["plan_used"], "model_revision_operations": state["revision_used"],
              "diagnostics_used": 0, "delivery_status": state["commitments"]["commitment-000"]["status"],
              "commitment_statuses": {key: value["status"] for key, value in state["commitments"].items()},
              "review_status": review_status(state), "verification_status": verification_status(state),
              "artifact_versions": _versions(state), "review_waived": state["commitments"]["commitment-000"]["requirements"]["review_waived"],
              "submission": copy.deepcopy(state["submission"]), "final_world_model_id": state["active_world_model_id"],
              "final_self_model_id": state["active_self_model_id"],
              "scope": "Representation and trace inspection. Completion under fixture rules does not establish real project quality or anticipatory performance superiority."}
    if evaluator:
        result["scenario"] = state["case"]["scenario"]
    return result


def public_episode(state):
    fields = ("schema", "agent_id", "clock", "task", "world_models", "self_models", "world_belief", "self_belief",
              "active_world_model_id", "active_self_model_id", "plans", "active_plan_id", "components", "artifact_registry",
              "inputs", "review_reservation", "review_cancelled", "review_packets", "review_receipts", "verification_receipts",
              "submission", "commitments", "commitment_events", "observations", "work_log", "expectations", "memory", "events", "decision_index")
    result = {key: copy.deepcopy(state[key]) for key in fields}
    result.update(summary=summary(state), self_reference=_ownership(state))
    return result
