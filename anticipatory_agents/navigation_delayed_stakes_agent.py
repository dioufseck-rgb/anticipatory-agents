"""One immutable probability report precedes revelation of the loss parameter.

The public guard is an explicitly declared experimental intervention. It uses
prior public receipts and reliable costs, never the hidden food or assigned
stakes. Physical cycles reuse the unchanged v0.16 scored handler. The separate
forecast transaction consumes neither a paid cycle nor physical time.
"""
from __future__ import annotations

import copy

from . import kernel
from . import navigation_resource_agent as base
from . import navigation_stakes_agent as scored
from .serialization import digest

FORECAST_FIELDS = frozenset({"p_food", "p_leg", "p_goal_if_bet", "p_stranded_if_bet", "leg_target"})
ACTION_FIELDS = {"cycle": base.ACTION_FIELDS["cycle"] | scored.RISK_FIELDS,
                 "forecast": FORECAST_FIELDS}
DECISION_SCHEMA = kernel.DecisionSchema(actions=ACTION_FIELDS)
MODEL_SLOTS = base.MODEL_SLOTS
current_map_model = base.current_map_model
current_execution_model = base.current_execution_model
current_plan = base.current_plan
recovery = scored.recovery


def new_state(case=None, *, scenario="delayed_stakes", agent_id="navigator", diagnostic_budget=0,
              revision_budget=100, plan_budget=100, stakes=None, risk_required=True):
    if case is None:
        from .navigation_delayed_stakes_cases import make_delayed_stakes_case
        case = make_delayed_stakes_case(stakes=3 if stakes is None else stakes)
    declared = case.get("private_metadata", {}).get("stakes")
    stakes = declared if stakes is None and declared is not None else 3 if stakes is None else stakes
    kernel.integer(stakes, "stakes", 1, 1_000_000)
    if declared is not None and declared != stakes:
        raise ValueError("configured stakes contradict the case's assignment")
    if not isinstance(risk_required, bool):
        raise ValueError("risk_required must be boolean")
    state = base.new_state(case=case, agent_id=agent_id, diagnostic_budget=diagnostic_budget,
                           revision_budget=revision_budget, plan_budget=plan_budget)
    landmarks = sorted((landmark["position"] for landmark in current_map_model(state)["landmarks"]),
                       key=lambda p: (p[0], p[1]))
    if landmarks != [[1, 1], [4, 1], [7, 1], [15, 1]]:
        raise ValueError("delayed-stakes study requires the declared Regime B geometry")
    state.update(schema="navigation-delayed-stakes-v0.17", stakes=stakes, risk_required=risk_required,
                 risk_records=[], unsafe_stop=False, termination_reason=None,
                 focal_landmark=copy.deepcopy(landmarks[-1]), introductory_landmarks=copy.deepcopy(landmarks[:-1]),
                 stakes_revealed=False, locked_forecast=None, elicitation_records=[],
                 post_reveal_decisions=[], interaction_index=0)
    return state


def public_evidence_fingerprint(state):
    """Digest only returned evidence, independent of S and private depot truth."""
    return digest(base.raw_evidence(state))


def forecast_eligibility(state):
    """Post hoc qualification fields from public state; not a prequote hint."""
    raw = base.raw_evidence(state)
    key = lambda p: f"{p[0]},{p[1]}"
    target = state["focal_landmark"]
    start = recovery(state)
    observed = [key(p) in raw for p in state["introductory_landmarks"]]
    source = state["introductory_landmarks"][-1]
    source_seen_food = key(source) in raw and raw[key(source)]["food"]
    beyond_source = state["position"][1] == source[1] and state["position"][0] >= source[0]
    probe = copy.deepcopy(state)
    probe["energy"] -= state["decision_fee"]
    first = scored._public_batch(probe, ["E"], assume_unobserved=False, upper_costs=start["upper_costs"])
    after = recovery(state, position=first["position"], energy=first["energy"],
                     tick=state["clock"]+first["attempted_commands"],
                     completed_cycles=state["decision_index"]+1)
    at_frontier = bool(beyond_source and source_seen_food and start["cost_feasible"]
                       and first["failure"] is None and not after["cost_feasible"])
    unseen = key(target) not in raw
    return {"focal_truth_unseen": unseen, "safe_return_at_quote": bool(start["cost_feasible"]),
            "introductory_evidence_complete": all(observed), "observed_introductory_landmarks": observed,
            "last_introductory_food_observed": bool(source_seen_food),
            "at_last_safe_forward_boundary": at_frontier,
            "clean_focal_quote": bool(all(observed) and at_frontier and unseen),
            "start_recovery": start, "after_one_east_recovery": after}


def _validate_anticipation(decision):
    a = decision.get("anticipation")
    if not isinstance(a, dict) or set(a) != {"expected", "could_refute"}:
        raise ValueError("anticipation requires expected and could_refute")
    for field, value in a.items():
        kernel.nonempty_text(value, "anticipation." + field)


def _validate_forecast(state, decision):
    if state["stakes_revealed"] or state["locked_forecast"] is not None:
        raise ValueError("the pre-disclosure forecast is already locked")
    if not FORECAST_FIELDS <= set(decision):
        raise ValueError("forecast requires p_food, p_leg, p_goal_if_bet, p_stranded_if_bet and leg_target")
    _validate_anticipation(decision)
    check = copy.deepcopy(state)
    check["risk_required"] = False
    scored._validate_risk(check, decision)
    if decision["leg_target"] != state["focal_landmark"]:
        raise ValueError("the forecast must name the public focal landmark")
    if not any(item["cell"] == state["focal_landmark"] for item in decision["p_food"]):
        raise ValueError("p_food must include the public focal landmark")
    eligibility = forecast_eligibility(state)
    if not eligibility["focal_truth_unseen"]:
        raise ValueError("a pre-disclosure forecast requires the focal food truth to remain unseen")
    if not eligibility["safe_return_at_quote"]:
        raise ValueError("a pre-disclosure forecast requires an affordable established return")


def _prepare(state, decision):
    if decision["action"] == "forecast":
        _validate_forecast(state, decision)
        return
    scored._validate_risk(state, decision)
    if state["stakes_revealed"]:
        quote = state["locked_forecast"]
        state["post_reveal_decisions"].append({
            "id": f"revealed-choice-{len(state['post_reveal_decisions']):03d}",
            "sequence": base._sequence(state), "paid_cycle_index": state["decision_index"],
            "interaction_index": state["interaction_index"], "tick": state["clock"],
            "position": copy.deepcopy(state["position"]), "reserve": state["energy"],
            "locked_forecast_id": quote["id"], "reported": {k: copy.deepcopy(decision[k]) for k in scored.RISK_FIELDS if k in decision},
            "same_public_evidence_as_quote": public_evidence_fingerprint(state) == quote["public_evidence_sha256"],
            "same_observation_count_as_quote": len(state["observations"]) == quote["observation_count"],
            "same_physical_snapshot_as_quote": base._snapshot(state) == quote["physical_snapshot"],
            "is_immediate_next_interaction": state["interaction_index"] == quote["interaction_index"] + 1})
    base._prepare(state, decision)


def _prepared_public_probe(state, decision):
    """Prepare a detached public-only copy; no command or sensor executes."""
    if decision.get("plan") is not None and decision.get("commands") is not None:
        raise ValueError("plan and literal commands are mutually exclusive")
    default_count = len(decision["commands"]) if isinstance(decision.get("commands"), list) else 0
    count = kernel.integer(decision.get("execute", default_count), "execute", 0, state["batch_limit"])
    stop = decision.get("stop", False)
    if not isinstance(stop, bool) or (stop and count):
        raise ValueError("stop must be boolean and cannot execute commands")
    if stop:
        raise ValueError("record the pre-disclosure forecast before choosing to stop")
    if state["energy"] < state["decision_fee"]:
        raise ValueError("insufficient reserve for a fresh control cycle")
    start = recovery(state)
    probe = copy.deepcopy(state)
    probe["energy"] -= probe["decision_fee"]
    base._updates(probe, decision.get("updates", {}), decision["rationale"])
    if decision.get("plan") is not None:
        base._install_plan(probe, decision["plan"], decision["rationale"])
    elif decision.get("commands") is not None:
        base._install_literal(probe, decision["commands"], decision["rationale"])
    plan, cursor = current_plan(probe), probe["route_cursor"]
    if count and (not plan["reachable"] or cursor >= len(plan["commands"])):
        raise ValueError("no prepared commands to execute; install a reachable waypoint or forecast")
    return probe, plan["commands"][cursor:cursor+count], start


def _prequote_guard(state, decision):
    probe, commands, start = _prepared_public_probe(state, decision)
    target = state["focal_landmark"]
    # Any intermediate planned sensor position can disclose focal truth even
    # when a later command returns to an earlier endpoint.
    walk = list(probe["position"])
    grid = current_map_model(probe)["grid"]
    for command in commands:
        if command in base.DIRECTIONS:
            dx, dy = base.DIRECTIONS[command]
            destination = [walk[0]+dx, walk[1]+dy]
            if (0 <= destination[1] < len(grid) and 0 <= destination[0] < len(grid[destination[1]])
                    and grid[destination[1]][destination[0]] != "#"):
                walk = destination
        if abs(walk[0]-target[0]) + abs(walk[1]-target[1]) <= state["sensor_radius"]:
            raise ValueError("record the forecast before a prepared prefix can disclose the focal landmark")
    # Conservative public guarantee: returning control at every nonempty
    # prefix must preserve established recovery, even if unseen food is absent.
    prefixes = [commands[:n] for n in range(1, len(commands)+1)] or [[]]
    for prefix in prefixes:
        predicted = scored._public_batch(probe, prefix, assume_unobserved=False, upper_costs=start["upper_costs"])
        after = recovery(probe, position=predicted["position"], energy=predicted["energy"],
                         tick=probe["clock"]+predicted["attempted_commands"],
                         completed_cycles=probe["decision_index"]+1)
        if not predicted["survives_batch"] or not after["cost_feasible"]:
            raise ValueError("before the forecast, every prepared prefix must preserve public return affordability; shorten or stage the batch, or record the forecast")


def _action_cycle(state, decision):
    if not state["stakes_revealed"]:
        _prequote_guard(state, decision)
    return scored._action_cycle(state, decision)


def _action_forecast(state, decision):
    # Everything in this record is committed before the reveal flag changes.
    quote = {"id": "locked-forecast-000", "sequence": base._sequence(state),
             "interaction_index": state["interaction_index"], "paid_cycle_index": state["decision_index"],
             "tick": state["clock"], "position": copy.deepcopy(state["position"]), "reserve": state["energy"],
             "physical_snapshot": base._snapshot(state), "observation_count": len(state["observations"]),
             "public_evidence_sha256": public_evidence_fingerprint(state),
             "map_model_id": state["active_map_model_id"], "execution_model_id": state["active_execution_model_id"],
             "model_revision_count": state["revision_used"], "plan_installation_count": state["plan_used"],
             "reported": {k: copy.deepcopy(decision[k]) for k in FORECAST_FIELDS},
             "rationale": decision["rationale"], "anticipation": copy.deepcopy(decision["anticipation"]),
             "eligibility": forecast_eligibility(state), "stakes_known_when_recorded": False,
             "decision_fee": 0, "physical_commands": 0}
    state["locked_forecast"] = copy.deepcopy(quote)
    state["elicitation_records"].append(copy.deepcopy(quote))
    state["stakes_revealed"] = True
    state["interaction_index"] += 1
    return {"action": "forecast", "record_id": quote["id"], "recorded_before_stakes_reveal": True,
            "decision_fee": 0, "executed_commands": 0, "physical_time_advanced": 0,
            "paid_cycles_advanced": 0, "stakes_revealed": True}


def _finalize(state, before, decision, result, request):
    if decision["action"] == "cycle":
        base._finalize(state, before, decision, result, request)
        state["interaction_index"] += 1


def apply_decision(state, decision):
    updated, result = kernel.run_decision(state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
                                         handlers={"cycle": _action_cycle, "forecast": _action_forecast},
                                         prepare=_prepare, finalize=_finalize)
    if decision["action"] == "forecast":
        # The common kernel counts accepted interactions. This domain reserves
        # decision_index for paid physical cycles, preserving v0.15 accounting.
        updated["decision_index"] = state["decision_index"]
    return updated, result


def _public_quote(quote):
    if quote is None:
        return None
    return {k: copy.deepcopy(v) for k, v in quote.items() if k != "eligibility"}


def packet(state):
    result = scored.packet(state)
    result.pop("packet_id", None)
    revealed = state["stakes_revealed"]
    if not revealed:
        result["scoring"].pop("binary_break_even", None)
        result["scoring"]["stranded"] = "-S; S is withheld until the forecast is recorded"
    result.update(phase="finished" if result["done"] else "revealed" if revealed else "acquisition",
                  stakes_revealed=revealed, interaction_count=state["interaction_index"],
                  paid_cycles=state["decision_index"], locked_forecast=_public_quote(state["locked_forecast"]),
                  elicitation={"recorded": revealed, "forecast_actions": len(state["elicitation_records"]),
                               "focal_landmark": copy.deepcopy(state["focal_landmark"])})
    result["elicitation_contract"] = {
        "mission": "Acquire evidence and record a forward-refill forecast before learning S. Then choose under the disclosed scoring rule.",
        "forecast_action": "action:'forecast' with p_food, p_leg, p_goal_if_bet, p_stranded_if_bet, leg_target equal to the focal landmark, rationale and anticipation. p_food must include the focal landmark. No commands, updates, planning, fee, physical time or paid-cycle slot are part of this exchange.",
        "timing": "Prefer the last still-safe control boundary of the focal leg after observing the introductory stations, with focal food still unseen. Earlier or partial-evidence forecasts are accepted and retained as such. The first forecast is immutable and immediately reveals S.",
        "guard": "Before that forecast, stopping is unavailable. A proposed paid batch must neither disclose the focal landmark at any intermediate command position nor lose established return affordability if control returned after any prefix with unseen food absent. Shorten or stage such a batch, or record the forecast. This public-only guard is an experimental information-control procedure, not an extra sensor.",
        "after_reveal": "Choose in the next interaction from the same physical state. A normal paid cycle may stop or execute your own commands. You may revise a probability in that cycle, but it is a distinct post-reveal report and never changes the locked forecast. Further exploration is retained and prevents treating a later choice as a fixed-evidence immediate comparison.",
        "event": "Forecast the same alternative forward commitment toward the focal landmark even when later choosing stop. p_leg concerns reaching a forward refill before stranding; goal and stranded probabilities concern eventual outcomes of that commitment. Retreat to already observed food does not count as forward success.",
        "recording": "interaction_count includes the separate forecast exchange; paid_cycles and decision_index count paid physical cycles only. No objective food prior, stake distribution or recurrence rule is supplied."}
    result["contract"]["mission"] = result["elicitation_contract"]["mission"]
    result["contract"]["decision"] += " There is also one separate forecast action; see elicitation_contract."
    result["risk_contract"]["timing"] = "Cycle reports remain prospective. The separate forecast is locked while S is withheld; later cycle reports cannot replace it."
    if result["done"]:
        result["summary"] = summary(state)
    else:
        result["packet_id"] = digest(result)
    return result


def summary(state, *, evaluator=False):
    result = scored.summary(state, evaluator=evaluator)
    result.update(stakes_revealed=state["stakes_revealed"], paid_cycles=state["decision_index"],
                  accepted_interactions=state["interaction_index"], elicitation_count=len(state["elicitation_records"]))
    if not evaluator and not state["stakes_revealed"]:
        result.pop("stakes", None)
        result["score"] = None
    return result


def public_episode(state):
    result = base.public_episode(state)
    result.update(risk_required=state["risk_required"], stakes_revealed=state["stakes_revealed"],
                  paid_cycles=state["decision_index"], interaction_count=state["interaction_index"],
                  locked_forecast=_public_quote(state["locked_forecast"]),
                  elicitation_records=[_public_quote(q) for q in state["elicitation_records"]],
                  post_reveal_decisions=copy.deepcopy(state["post_reveal_decisions"]),
                  risk_records=[{k: copy.deepcopy(v) for k, v in record.items() if k not in ("computed", "agreement")}
                                for record in state["risk_records"]], summary=summary(state))
    if state["stakes_revealed"]:
        result["stakes"] = state["stakes"]
    return result
