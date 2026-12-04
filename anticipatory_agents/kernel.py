"""Shared mechanics for model-owning anticipatory agents.

The kernel knows about records, evidence, budgets and atomic decisions.  Domain
modules supply model validation, action handlers, clocks, physics and wire views.
No function in this module inspects a simulator case or diagnoses a disturbance.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Callable, Mapping

from .serialization import canonical, digest


def integer(value, name, low, high, *, interval_style=False):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        interval = f"in [{low}, {high}]" if interval_style else f"from {low} through {high}"
        raise ValueError(f"{name} must be an integer {interval}")
    return value


def nonempty_text(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 6000:
        raise ValueError(f"{name} must be nonempty text of at most 6000 characters")
    return value


@dataclass(frozen=True)
class ModelSlot:
    """Storage locations for one model role, independent of its payload type."""

    records: str
    active: str
    belief: str | None = None


def current_record(state, collection, active):
    return next(record for record in state[collection] if record["id"] == state[active])


def current_model(state, slot):
    return current_record(state, slot.records, slot.active)


def find_model(state, slot, **fields):
    """Content lookup does not adopt the found candidate."""
    return next((model for model in state[slot.records]
                 if all(model.get(key) == value for key, value in fields.items())), None)


def register_model(state, slot, model):
    """Append an immutable-by-convention candidate without changing active belief."""
    if any(existing["id"] == model["id"] for existing in state[slot.records]):
        raise ValueError("model id already exists")
    stored = copy.deepcopy(model)
    state[slot.records].append(stored)
    return stored


def adopt_model(state, slot, model, *, belief=None):
    """Select a registered model; installed plans and commitments are untouched."""
    registered = next((existing for existing in state[slot.records]
                       if existing["id"] == model["id"]), None)
    if registered is None:
        raise ValueError("cannot adopt an unregistered model")
    if registered != model:
        raise ValueError("model content differs from its registered artifact")
    if belief is not None and slot.belief is None:
        raise ValueError("this model slot stores support in the model artifact")
    if belief is not None and belief.get("model_id") != model["id"]:
        raise ValueError("belief must refer to the adopted model")
    state[slot.active] = model["id"]
    if belief is not None:
        state[slot.belief] = copy.deepcopy(belief)
    return registered


_BUDGET_ERRORS = {
    "diagnostic": "diagnostic budget exhausted",
    "revision": "model revision budget exhausted",
    "plan": "plan installation budget exhausted",
}


def require_budget(state, kind, amount=1):
    integer(amount, "budget amount", 1, 1_000_000)
    if state[f"{kind}_used"] + amount > state[f"{kind}_budget"]:
        raise ValueError(_BUDGET_ERRORS.get(kind, f"{kind} budget exhausted"))


def spend_budget(state, kind, amount=1):
    require_budget(state, kind, amount)
    state[f"{kind}_used"] += amount


def install_plan_artifact(state, plan, *, reset_cursor=False):
    """Install prepared behavior; accepted/executing commands remain domain-owned."""
    require_budget(state, "plan")
    if any(existing["id"] == plan["id"] for existing in state["plans"]):
        raise ValueError("plan id already exists")
    stored = copy.deepcopy(plan)
    state["plans"].append(stored)
    state["active_plan_id"] = stored["id"]
    if reset_cursor:
        state["route_cursor"] = 0
    spend_budget(state, "plan")
    return stored


def append_memory(state, kind, *, clock_key, timestamp_key, **fields):
    record = {"id": f"memory-{len(state['memory']):03d}",
              timestamp_key: state[clock_key], "kind": kind, **copy.deepcopy(fields)}
    state["memory"].append(record)
    return record


def evidence_ids(state, collections, *, initial=("setup-000",)):
    ids = set(initial)
    for collection in collections:
        ids.update(record["id"] for record in state[collection])
    return ids


def validate_evidence(ids, known, *, require_nonempty=False,
                      error="evidence_ids must uniquely reference existing evidence"):
    if (not isinstance(ids, list) or (require_nonempty and not ids)
            or any(not isinstance(identifier, str) for identifier in ids)
            or len(set(ids)) != len(ids) or not set(ids) <= set(known)):
        raise ValueError(error)
    return list(ids)


def validate_confidence(value, *, error="unknown confidence"):
    if value not in ("provisional", "supported", "uncertain"):
        raise ValueError(error)
    return value


def self_reference(state, owns, **details):
    """Finite ownership description, with explicit domain-supplied component roles."""
    identifier = f"{state['agent_id']}/self@{state['decision_index']}"
    return {"id": identifier, "represents": state["agent_id"],
            "self_reference": identifier, "owns": copy.deepcopy(owns),
            **copy.deepcopy(details)}


@dataclass(frozen=True)
class DecisionSchema:
    """Action fields and legacy presentation policy; effects remain in handlers."""

    actions: Mapping[str, set | frozenset]
    common_fields: frozenset = field(default_factory=lambda: frozenset({
        "packet_id", "action", "rationale", "anticipation"}))
    object_error: str = "decision must bind to current packet_id"
    binding_error: str = "decision must bind to current packet_id"
    action_error: str = "unknown action"
    fields_error: str = "unknown or misplaced decision field"
    reason_first: bool = False


def run_decision(state, decision, *, packet_fn: Callable,
                 schema: DecisionSchema, handlers: Mapping[str, Callable],
                 prepare: Callable | None = None, finalize: Callable | None = None):
    """Execute one detached transaction through the common agent lifecycle.

    The original state is never passed to action handlers.  Prospective records
    are committed on the working state before dispatch, and the decision counter
    advances only after the action and finalization have both succeeded.  Domain
    handlers are local simulator operations, not arbitrary external side effects.
    """
    request = packet_fn(state)
    if request["done"]:
        raise ValueError("episode has ended")
    if not isinstance(decision, dict):
        raise ValueError(schema.object_error)
    if decision.get("packet_id") != request["packet_id"]:
        raise ValueError(schema.binding_error)
    if schema.reason_first:
        nonempty_text(decision.get("rationale"), "rationale")
    action = decision.get("action")
    if not isinstance(action, str) or action not in schema.actions:
        raise ValueError(schema.action_error)
    if set(decision) - (set(schema.actions[action]) | set(schema.common_fields)):
        raise ValueError(schema.fields_error)
    if not schema.reason_first:
        nonempty_text(decision.get("rationale"), "rationale")
    working = copy.deepcopy(state)
    if prepare is not None:
        prepare(working, decision)
    result = handlers[action](working, decision)
    if finalize is not None:
        # A domain's event formatter receives a snapshot, so even a failed or
        # accidentally mutating formatter cannot alter the caller's state.
        finalize(working, copy.deepcopy(state), decision, result, request)
    working["decision_index"] += 1
    return working, result
