"""Predeclared ordinary controls and matched frozen-route comparisons.

Ordinary controllers receive only the public packet. The explicitly named
current-truth reference has extra observation privileges and is kept in a
separate function. Frozen-route branches are local mechanistic comparisons:
they perform no future model correction and are not alternative full policies.
"""

from __future__ import annotations

import copy
import math

from .contact_agent import (
    apply_decision, body_model, done, installed_plan, new_state, packet, summary,
    terrain_model, _memory,
)
from .contact_world import actual_bias, actual_heights
from .energy_agent import digest


STRATEGIES = ("fixed_fast", "cautious_fixed", "residual_adaptive", "current_truth_reference")
BRANCHES = ("actual_replan", "prior_terrain", "prior_body", "prior_both", "retain_installed_route")


def _decision(public, action, rationale, **arguments):
    return {"packet_id": public["packet_id"], "action": action,
            "rationale": rationale, **arguments}


def _advance(public):
    return _decision(public, "advance", "Execute one installed stride and inspect its public receipt.", steps=1)


def _integer_observation(value, low, high):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        return None
    rounded = round(value)
    return rounded if low <= rounded <= high and abs(value - rounded) < 1e-8 else None


def _matching_scan(public, observation):
    """Find a scan made after this receipt, before another stride was attempted."""
    for diagnostic in reversed(public["diagnostics"]):
        if (diagnostic["kind"] == "scan_heights"
                and diagnostic["sampled_at_ms"] >= observation["returned_at_ms"]
                and diagnostic["attempted_moves"] == observation.get("move_index", -2) + 1
                and diagnostic["attempted_moves"] == public["attempted_moves"]
                and diagnostic["position"] == observation["to"]):
            return diagnostic
    return None


def _scan_revision(public, observation, diagnostic):
    """Jointly identify geometry and bias using one independent height scan.

    The public equation gives b = true_delta + residual * 0.2 - commanded_u.
    A completed cardinal stride leaves both endpoint heights inside the local
    scan. No hidden disturbance type, magnitude, or onset is consulted.
    """
    cells = {(c["x"], c["y"]): c for c in diagnostic["evidence"] if not c["blocked"]}
    owned = public["owned_terrain_model"]["heights_mm"]
    changes = []
    for (x, y), cell in sorted(cells.items(), key=lambda pair: (pair[0][1], pair[0][0])):
        height = _integer_observation(cell["height_mm"], -500, 500)
        if height is not None and height != owned[y][x]:
            changes.append({"x": x, "y": y, "height_mm": height})
    arguments = {}
    if changes:
        arguments["height_changes"] = changes
    start, finish = tuple(observation["from"]), tuple(observation["to"])
    error = observation.get("contact_error_ms")
    if (error is not None and observation.get("moved") and start in cells and finish in cells):
        true_delta = cells[finish]["height_mm"] - cells[start]["height_mm"]
        command = observation["issued_command"]
        inferred = true_delta + error * command["descent_speed_mm_per_ms"] - command["target_delta_mm"]
        bias = _integer_observation(inferred, -40, 40)
        if bias is not None and bias != public["owned_body_model"]["vertical_bias_mm"]:
            arguments["vertical_bias_mm"] = bias
    if not arguments:
        return None
    return _decision(public, "revise_models",
                     "Use the local endpoint heights and the recorded contact residual to identify terrain and actuator errors.",
                     confidence="supported", evidence_ids=[observation["id"], diagnostic["id"]], **arguments)


def decide_residual(public):
    """One stateless public-only action for the residual-adaptive rule.

    A nonzero residual triggers one height scan, then joint algebraic inference
    and an explicit fast replan. Matching diagnostic and evidence timestamps
    prevent repeated scanning of an already handled observation. A route
    failure also requests a new route, subject to the same count budgets.
    """
    if public.get("done"):
        return None
    plan = public["installed_plan"]
    dependencies = plan["dependencies"]
    model_changed = (dependencies["terrain_model_id"] != public["owned_terrain_model"]["id"]
                     or dependencies["body_model_id"] != public["owned_body_model"]["id"])
    if model_changed and public["plan_installations_remaining"] > 0:
        return _decision(public, "replan", "Compile a new fast route using the revised owned models.", gait="fast")

    observations = public["recent_observations"]
    if not observations:
        return _advance(public)
    observation = observations[-1]
    error = observation.get("contact_error_ms")
    failed = not observation.get("moved", False)
    unexpected = error is not None and abs(error) > 1e-8
    if unexpected or (failed and observation.get("outcome") != "idle"):
        scan = _matching_scan(public, observation)
        can_correct = (public["model_revisions_remaining"] > 0
                       and public["plan_installations_remaining"] > 0)
        if scan is None and public["diagnostics_remaining"] > 0 and can_correct:
            return _decision(public, "scan_heights",
                             "Measure the last stride's endpoint heights to distinguish terrain error from execution error.")
        if scan is not None and can_correct:
            revision = _scan_revision(public, observation, scan)
            if revision is not None:
                return revision
    if (failed and public["plan_installations_remaining"] > 0
            and plan["created_at_ms"] < observation["returned_at_ms"]):
        return _decision(public, "replan", "Recover an exhausted or failed route from the observed current position.", gait="fast")
    return _advance(public)


def _decide_current_truth(state):
    """Privileged reference: sample current physical truth at each boundary.

    Truth samples have zero time/diagnostic-count charge but are explicit in
    the trace. Model edits and replans retain their ordinary count budgets.
    This reference is not an information-matched competitor.
    """
    public = packet(state)
    if public.get("done"):
        return None
    truth = actual_heights(state["case"])
    current_bias = actual_bias(state["case"], state["attempted_moves"])
    owned = terrain_model(state)["heights_mm"]
    changes = [{"x": x, "y": y, "height_mm": truth[y][x]}
               for y, row in enumerate(state["grid"]) for x, cell in enumerate(row)
               if cell == "." and truth[y][x] != owned[y][x]]
    bias_changed = current_bias != body_model(state)["vertical_bias_mm"]
    if ((changes or bias_changed) and public["model_revisions_remaining"] > 0
            and public["plan_installations_remaining"] > 0):
        evidence = {"id": f"diagnostic-{len(state['diagnostics']):03d}",
                    "kind": "privileged_current_truth", "sampled_at_ms": state["clock_ms"],
                    "attempted_moves": state["attempted_moves"], "position": copy.deepcopy(state["position"]),
                    "evidence": {"heights_mm": truth, "vertical_bias_mm": current_bias},
                    "duration_ms": 0, "diagnostic_budget_charge": 0,
                    "privilege": "Full current geometry and actuator bias, unavailable to ordinary policies."}
        state["diagnostics"].append(evidence)
        _memory(state, "privileged_truth_observed", diagnostic_id=evidence["id"])
        arguments = {}
        if changes:
            arguments["height_changes"] = changes
        if bias_changed:
            arguments["vertical_bias_mm"] = current_bias
        return _decision(packet(state), "revise_models", "Privileged reference installs current physical truth.",
                         confidence="supported", evidence_ids=[evidence["id"]], **arguments)
    dependencies = installed_plan(state)["dependencies"]
    if (public["plan_installations_remaining"] > 0 and
            (dependencies["terrain_model_id"] != state["active_terrain_id"]
             or dependencies["body_model_id"] != state["active_body_id"])):
        return _decision(public, "replan", "Privileged reference compiles from its updated current-truth models.", gait="fast")
    return _advance(public)


def run_control(case, strategy, *, diagnostic_budget=4, plan_budget=6, revision_budget=8):
    """Run a named control and return its complete final episode state."""
    if strategy not in STRATEGIES:
        raise ValueError(f"strategy must be one of {STRATEGIES}")
    state = new_state(case, agent_id=f"control-{strategy}", diagnostic_budget=diagnostic_budget,
                      plan_budget=plan_budget, revision_budget=revision_budget)
    if strategy == "cautious_fixed":
        if plan_budget < 2:
            raise ValueError("cautious_fixed requires one replacement plan after the common initial plan")
        public = packet(state)
        decision = _decision(public, "replan", "Install a fixed cautious route with the supplied models.", gait="cautious")
        state, _ = apply_decision(state, decision)
    while not done(state):
        if state["decision_index"] > 1000:
            raise RuntimeError("control exceeded the implementation decision guard")
        if strategy == "residual_adaptive":
            decision = decide_residual(packet(state))
        elif strategy == "current_truth_reference":
            decision = _decide_current_truth(state)
        else:
            decision = _advance(packet(state))
        state, _ = apply_decision(state, decision)
    return state


def _future_record(start, finish, first_observation, first_expectation, stopped_reason=None):
    future = copy.deepcopy(finish["observations"][first_observation:])
    errors = [o["contact_error_ms"] for o in future if o.get("actual_contact_ms") is not None]
    plan = installed_plan(start)
    return {
        "summary": summary(finish),
        "future_summary": {
            "success": finish["success"], "arrival_ms": finish["arrival_ms"],
            "elapsed_from_checkpoint_ms": finish["clock_ms"] - start["clock_ms"],
            "attempted_moves": finish["attempted_moves"] - start["attempted_moves"],
            "contact_count": len(errors),
            "recovery_events": sum(bool(o.get("recovery_required")) for o in future),
            "mean_absolute_contact_error_ms": sum(map(abs, errors)) / len(errors) if errors else None,
            "max_absolute_contact_error_ms": max(map(abs, errors)) if errors else None,
            "first_two_contact_errors_ms": errors[:2], "all_contact_errors_ms": errors,
            "stopped_reason": stopped_reason,
        },
        "installed_plan": copy.deepcopy(plan), "route_cursor_at_checkpoint": start["route_cursor"],
        "remaining_commands_at_checkpoint": copy.deepcopy(plan["commands"][start["route_cursor"]:]),
        "terrain_model": copy.deepcopy(terrain_model(start)), "body_model": copy.deepcopy(body_model(start)),
        "observations": future,
        "expectations": copy.deepcopy(finish["expectations"][first_expectation:]),
    }


def _finish_frozen(start):
    state = copy.deepcopy(start)
    first_observation, first_expectation = len(state["observations"]), len(state["expectations"])
    stopped_reason = None
    while not done(state):
        try:
            state, _ = apply_decision(state, _advance(packet(state)))
        except ValueError as exc:
            # A fixed absolute-target route can become malformed after a failed
            # contact. This is an explicit stopped branch, not a hidden replan.
            stopped_reason = f"Frozen command rejected: {exc}"
            break
    return _future_record(start, state, first_observation, first_expectation, stopped_reason)


def frozen_route_checks(initial, events):
    """Replay factual events and compare five branches at model-based replans.

    Returns a dict with ``checkpoints``, ``verified_event_count`` and the final
    factual replay summary. Each checkpoint contains a ``branches`` mapping.
    The factual replan and all recompiled counterfactuals use the factual gait.
    Retaining the installed route preserves its original commands and cursor.

    No branch performs further diagnosis, model revision, or replanning. These
    tests identify local effects of the compiled models and explicit replan;
    they do not compare complete adaptive policies or establish an LLM effect.
    """
    state = copy.deepcopy(initial)
    checkpoints = []
    for event_index, event in enumerate(events):
        decision = event["decision"] if "decision" in event else event
        before = copy.deepcopy(state)
        old_plan = installed_plan(before)
        dependencies = old_plan["dependencies"]
        changed = (dependencies["terrain_model_id"] != before["active_terrain_id"]
                   or dependencies["body_model_id"] != before["active_body_id"])
        state, result = apply_decision(state, decision)
        if "result" in event and digest(result) != digest(event["result"]):
            raise ValueError(f"factual event result mismatch at index {event_index}")
        if decision["action"] != "replan" or not changed:
            continue
        gait = installed_plan(state)["gait"]
        checkpoint = {
            "id": f"checkpoint-{len(checkpoints):03d}", "event_index": event_index,
            "at_ms": before["clock_ms"], "position": copy.deepcopy(before["position"]),
            "attempted_moves": before["attempted_moves"], "factual_gait": gait,
            "prior_plan_id": old_plan["id"], "prior_dependencies": copy.deepcopy(dependencies),
            "current_model_ids": {"terrain_model_id": before["active_terrain_id"],
                                  "body_model_id": before["active_body_id"]},
            "scope": "Matched local frozen-command continuation, without subsequent correction.",
            "branches": {},
        }
        for branch_name in BRANCHES:
            if branch_name == "actual_replan":
                branch = copy.deepcopy(state)
            elif branch_name == "retain_installed_route":
                branch = copy.deepcopy(before)
            else:
                branch = copy.deepcopy(before)
                if branch_name in ("prior_terrain", "prior_both"):
                    branch["active_terrain_id"] = dependencies["terrain_model_id"]
                if branch_name in ("prior_body", "prior_both"):
                    branch["active_body_id"] = dependencies["body_model_id"]
                replacement = _decision(packet(branch), "replan",
                                        f"Matched frozen-route comparison: {branch_name}.", gait=gait)
                branch, _ = apply_decision(branch, replacement)
            checkpoint["branches"][branch_name] = _finish_frozen(branch)
        checkpoints.append(checkpoint)
    return {"checkpoints": checkpoints, "verified_event_count": len(events),
            "factual_replay_summary": summary(state)}
