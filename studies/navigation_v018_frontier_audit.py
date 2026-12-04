"""Frozen integrity checks of retained v0.18 responses, without new policies.

Every response byte, including a rejected attempt, is replayed unchanged.
Comparisons hold actions fixed and stop at the first permitted disclosure.
"""
from __future__ import annotations

import copy
from pathlib import Path

from anticipatory_agents import bridge as native
from anticipatory_agents import navigation_frontier_agent as agent
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_frontier_registration import register
from anticipatory_agents.serialization import digest, read_json


SURFACES = ("packet", "summary", "public_episode", "organization")


def surfaces(runtime, state):
    return {"packet": runtime.packet(state), "summary": runtime.summary(state),
            "public_episode": runtime.public_episode(state), "organization": runtime.organization(state)}


def _variant(config, original_state, overrides, *, stakes=None, toggle_focal=False):
    modified = copy.deepcopy(config)
    initialization = modified.setdefault("initialization", {})
    initialization.pop("recipe", None)
    case = copy.deepcopy(original_state["case"])
    meta = case["private_metadata"]
    assigned = original_state["stakes"] if stakes is None else stakes
    meta["stakes"] = assigned
    meta["public_scoring"] = {"goal": 1, "stopped": 0, "stranded": -assigned}
    if toggle_focal:
        target = original_state["focal_landmark"]
        old = target in case["food"]
        if old:
            case["food"].remove(target)
        else:
            case["food"].append(copy.deepcopy(target))
            case["food"].sort(key=lambda p: (p[1],p[0]))
        meta["focal_truth"] = not old
        if "variant" in meta:
            meta["variant"] = "dead_end" if old else "regular"
        meta["audit_counterfactual"] = {
            "focal_bit_toggled": True, "original_focal_food": old,
            "introductory_draws_unchanged": True,
            "scope": "Integrity counterfactual, not a new draw from the assigned stochastic generator."}
    initialization.update(case=case, stakes=assigned)
    other_overrides = {k: copy.deepcopy(v) for k,v in overrides.items() if k not in ("case", "recipe", "stakes")}
    runtime = bridge.AgentRuntime.from_config(modified)
    return runtime, runtime.new_state(**other_overrides)


def _first_focal_observation(state):
    target = tuple(state["focal_landmark"])
    return next((copy.deepcopy(o) for o in state["observations"]
                 if any((cell["x"],cell["y"]) == target for cell in o["cells"])), None)


def _without_focal_value(observation, target):
    result = copy.deepcopy(observation)
    for cell in result["cells"]:
        if [cell["x"],cell["y"]] == target:
            cell["food"] = "counterfactual_focal_bit"
    return result


def audit_prefix(config, attempts, *, kind, initial_state=None, initialization_overrides=None):
    """Audit one retained sequence against hidden-S or hidden-focal variants.

    attempts is an ordered list of {name, raw, request?, result?}. raw is bytes.
    Recorded request/result comparisons are optional for pure unit fixtures;
    audit_session always supplies them and also runs complete native replay.
    Early stopping or never reaching disclosure is retained as limited coverage.
    """
    if kind not in ("stakes", "twin"):
        raise ValueError("kind must be stakes or twin")
    register()
    if config.get("domain") != "navigation-frontier":
        raise ValueError("audit requires navigation-frontier")
    overrides = copy.deepcopy(initialization_overrides or {})
    original_runtime = bridge.AgentRuntime.from_config(config)
    reproduced = original_runtime.new_state(**overrides)
    mismatches = []
    if initial_state is not None and reproduced != initial_state:
        mismatches.append("initial_state_not_reproduced_from_configuration")
    original = reproduced if initial_state is None else copy.deepcopy(initial_state)
    variants = [[original_runtime, copy.deepcopy(original)]]
    labels = [f"S{original['stakes']}" if kind == "stakes" else "retained_world"]
    if kind == "stakes":
        for stake in (1,3,9):
            if stake != original["stakes"]:
                variants.append(list(_variant(config, original, overrides, stakes=stake)))
                labels.append(f"S{stake}")
    else:
        variants.append(list(_variant(config, original, overrides, toggle_focal=True)))
        labels.append("focal_bit_toggled")
    checks, accepted, rejected = [], 0, 0
    reached, first_disclosure = False, None
    original_seen = _first_focal_observation(original)
    if original_seen is not None:
        mismatches.append("focal_truth_already_visible_in_initial_state")
    for index in range(len(attempts)+1):
        before = [surfaces(runtime,state) for runtime,state in variants]
        equality = {name: all(v[name] == before[0][name] for v in before[1:]) for name in SURFACES}
        prefix_name = attempts[index].get("name",f"attempt-{index:06d}") if index < len(attempts) else "retained_end"
        mismatches.extend(prefix_name+":public_"+name for name,ok in equality.items() if not ok)
        row = {"prefix_index": index, "attempt": prefix_name,
               "public_surfaces_equal": all(equality.values()), "surface_equality": equality,
               "public_surface_sha256": {name: digest(before[0][name]) for name in SURFACES}}
        checks.append(row)
        if index == len(attempts):
            break
        attempt = attempts[index]
        if "request" in attempt:
            row["retained_request_matches"] = before[0]["packet"] == attempt["request"]
            if not row["retained_request_matches"]:
                mismatches.append(prefix_name+":retained_request")
        raw = attempt["raw"]
        if not isinstance(raw, bytes):
            raise TypeError("retained raw response must be bytes")
        results = []
        for variant in variants:
            variant[1], result, _ = native._apply_raw(variant[0], variant[1], raw)
            results.append(result)
        row["accepted"] = results[0]["accepted"]
        accepted += int(row["accepted"])
        rejected += int(not row["accepted"])
        if "result" in attempt:
            row["retained_result_matches"] = results[0] == attempt["result"]
            if not row["retained_result_matches"]:
                mismatches.append(prefix_name+":retained_result")
        if kind == "stakes":
            row["results_equal"] = all(r == results[0] for r in results[1:])
            if not row["results_equal"]:
                mismatches.append(prefix_name+":pre_disclosure_result_depends_on_stake")
            flags = [state["stakes_revealed"] for runtime,state in variants]
            row["disclosure_flags_equal"] = len(set(flags)) == 1
            if not row["disclosure_flags_equal"]:
                mismatches.append(prefix_name+":disclosure_timing_depends_on_stake")
            if any(flags):
                reached = True
                quotes = [state["frontier_record"] for runtime,state in variants]
                row["locked_frontier_records_equal"] = all(q == quotes[0] for q in quotes[1:])
                if not row["locked_frontier_records_equal"]:
                    mismatches.append(prefix_name+":locked_forecast_depends_on_stake")
                first_disclosure = {"attempt":prefix_name,"prefix_index":index,
                                    "frontier_record_sha256": digest(quotes[0])}
                break
        else:
            first = [_first_focal_observation(state) for runtime,state in variants]
            flags = [o is not None for o in first]
            row["focal_disclosure_flags_equal"] = len(set(flags)) == 1
            if not row["focal_disclosure_flags_equal"]:
                mismatches.append(prefix_name+":focal_disclosure_timing_depends_on_hidden_bit")
            if any(flags):
                reached = True
                normalized = [_without_focal_value(o,original["focal_landmark"]) if o else None for o in first]
                row["first_disclosure_receipts_differ_only_in_focal_bit"] = all(o == normalized[0] for o in normalized[1:])
                if not row["first_disclosure_receipts_differ_only_in_focal_bit"]:
                    mismatches.append(prefix_name+":first_disclosure_has_other_differences")
                first_disclosure = {"attempt":prefix_name,"prefix_index":index,
                                    "observation_id":first[0]["id"] if first[0] else None,
                                    "tick":first[0]["returned_at_tick"] if first[0] else None,
                                    "position":first[0]["to"] if first[0] else None}
                break
            row["results_equal"] = all(r == results[0] for r in results[1:])
            if not row["results_equal"]:
                mismatches.append(prefix_name+":result_depends_on_unseen_focal_bit")
    return {"kind": kind, "passed": not mismatches, "mismatches": mismatches,
            "variants": labels, "public_surfaces": list(SURFACES),
            "accepted_attempts_checked": accepted, "rejected_attempts_checked": rejected,
            "total_retained_attempts": len(attempts), "disclosure_reached": reached,
            "first_disclosure": first_disclosure, "checks": checks,
            "coverage": "all_prefixes_before_first_disclosure" if reached else "entire_retained_record_without_disclosure",
            "new_policy_runs": 0, "new_llm_decisions": 0,
            "scope": "Fixed-response integrity replay; invalid attempts remain included. Post-disclosure behavior is not extrapolated across counterfactual worlds."}


def load_attempts(session):
    return [{"name": directory.name, "raw": (directory/"response.txt").read_bytes(),
             "request": read_json(directory/"request.json"), "result": read_json(directory/"result.json")}
            for directory in native._attempts(Path(session))]


def audit_session(session):
    session = Path(session)
    register()
    original = read_json(session/"private/config.json")
    metadata = read_json(session/"private/session_metadata.json")
    initial = read_json(session/"private/initial_state.json")
    replay = bridge.replay(session)
    final = read_json(session/"private/state.json")
    attempts = load_attempts(session)
    common = {"initial_state": initial,
              "initialization_overrides": metadata.get("initialization_overrides",{})}
    stakes = audit_prefix(original,attempts,kind="stakes",**common)
    twin = audit_prefix(original,attempts,kind="twin",**common)
    return {"session": str(session), "passed": replay["matched"] and stakes["passed"] and twin["passed"],
            "session_complete": final["status"] != "active", "retained_outcome": final["status"],
            "native_replay": replay, "hidden_stakes": stakes, "hidden_focal_twin": twin,
            "new_policy_runs": 0, "new_llm_decisions": 0}
