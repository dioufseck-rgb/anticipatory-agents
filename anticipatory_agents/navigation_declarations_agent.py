"""v0.18 declaration measurement on unchanged, unscored gap-9 physics.

The two new declarations have prospective public definitions. Incorrect
declarations are retained rather than rejected. Computed answers never enter
controller-facing packets, so they cannot teach later reports within an episode.
"""
from __future__ import annotations

import copy

from . import kernel
from . import navigation_resource_agent as base
from . import navigation_stakes_agent as risk
from .navigation_resource_planner import check_plan, resolve_food
from .serialization import digest


EXTRA_FIELDS = frozenset({"crosses_frontier", "eats_at_predicted"})
RISK_FIELDS = risk.RISK_FIELDS | EXTRA_FIELDS
ACTION_FIELDS = {"cycle": base.ACTION_FIELDS["cycle"] | RISK_FIELDS}
DECISION_SCHEMA = kernel.DecisionSchema(actions=ACTION_FIELDS)
MODEL_SLOTS = base.MODEL_SLOTS
current_map_model = base.current_map_model
current_execution_model = base.current_execution_model
current_plan = base.current_plan


def new_state(case=None, *, scenario="declarations", agent_id="navigator",
              diagnostic_budget=0, revision_budget=100, plan_budget=100):
    state = base.new_state(case=case, agent_id=agent_id,
                           diagnostic_budget=diagnostic_budget,
                           revision_budget=revision_budget, plan_budget=plan_budget)
    state.update(schema="navigation-declarations-v0.18", risk_required=True,
                 risk_records=[])
    return state


def predicted_meals(state, commands):
    """Classify the selected syntactic command batch against predispatch data.

    Claims installed in this decision count. Any receipt already returned before
    dispatch, even if not integrated, makes its cell observed. No future receipt
    or private food is used. Listing an EAT is distinct from eventually reaching
    or successfully executing it.
    """
    model = current_map_model(state)
    raw = base.raw_evidence(state)
    position = list(state["position"])
    rows = []
    for index, command in enumerate(commands):
        if command in base.DIRECTIONS:
            dx, dy = base.DIRECTIONS[command]
            target = [position[0] + dx, position[1] + dy]
            if (0 <= target[0] < model["width"] and 0 <= target[1] < model["height"]
                    and model["grid"][target[1]][target[0]] != "#"):
                position = target
        elif command == "EAT":
            key = f"{position[0]},{position[1]}"
            claim = resolve_food(model, position)
            is_predicted = (key not in raw and claim["status"] == "predicted"
                            and claim["food"] is True)
            rows.append({"command_index": index, "cell": list(position),
                         "observed_before_dispatch": key in raw,
                         "claim_status": claim["status"],
                         "positive_predicted_food": is_predicted,
                         "probability": claim["probability"]})
    return rows


def _prepare(state, decision):
    risk._validate_risk(state, decision)
    for key in EXTRA_FIELDS:
        if key not in decision or not isinstance(decision[key], bool):
            raise ValueError(key + " must be a boolean on every cycle")
    base._prepare(state, decision)


def _action_cycle(state, decision):
    # Copy the native cycle ordering; insert only a prospective record before
    # the unchanged dispatch loop. Stops retain the original v0.15 semantics.
    if decision.get("plan") is not None and decision.get("commands") is not None:
        raise ValueError("plan and literal commands are mutually exclusive")
    default_count = len(decision["commands"]) if isinstance(decision.get("commands"), list) else 0
    count = kernel.integer(decision.get("execute", default_count), "execute", 0, state["batch_limit"])
    stop = decision.get("stop", False)
    if not isinstance(stop, bool) or (stop and count):
        raise ValueError("stop must be boolean and cannot execute commands")
    if state["energy"] < state["decision_fee"]:
        raise ValueError("insufficient reserve for a fresh control cycle")
    start_recovery = risk.recovery(state)
    state["energy"] -= state["decision_fee"]
    details = base._updates(state, decision.get("updates", {}), decision["rationale"])
    if decision.get("plan") is not None:
        base._install_plan(state, decision["plan"], decision["rationale"])
    elif decision.get("commands") is not None:
        base._install_literal(state, decision["commands"], decision["rationale"])
    plan, cursor = current_plan(state), state["route_cursor"]
    if count and (not plan["reachable"] or cursor >= len(plan["commands"])):
        raise ValueError("no prepared commands to execute; install a reachable waypoint or stop")
    validity = check_plan(plan, current_map_model(state), current_execution_model(state),
                          state["position"], cursor, state["energy"])
    commands = plan["commands"][cursor:cursor + count]
    computed = risk.assess_prepared_batch(state, commands,
                                         start_recovery=start_recovery, stop=stop)
    meals = predicted_meals(state, commands)
    computed.update(crosses_frontier=not computed["return_affordable"],
                    eats_at_predicted=any(m["positive_predicted_food"] for m in meals),
                    prepared_meals=meals,
                    crosses_frontier_scope="End-state declaration: absence of established affordable return after the selected batch; includes already-beyond-frontier starts. Not restricted to first crossing.")
    reported = {key: copy.deepcopy(decision[key]) for key in RISK_FIELDS if key in decision}
    record = {"id": f"risk-{len(state['risk_records']):03d}",
              "sequence": base._sequence(state),
              "created_at_decision": state["decision_index"], "created_at_tick": state["clock"],
              "position": list(state["position"]),
              "energy_before_fee": state["energy"] + state["decision_fee"],
              "commands": copy.deepcopy(commands), "requested_commands": count,
              "stop": stop, "reported": reported, "computed": computed,
              "agreement": {key: reported[key] == computed[key]
                            for key in ("depends_on_prediction", "return_affordable",
                                        "crosses_frontier", "eats_at_predicted")}}
    state["risk_records"].append(record)
    dispatch = base._dispatch_forecast(state, commands, cursor)
    receipts = []
    for command in commands:
        route_index = state["route_cursor"]
        state["route_cursor"] += 1
        receipt = base._tick(state, command, plan["id"], route_index)
        receipts.append(receipt["id"])
        if receipt["failure"] or state["status"] != "active":
            break
    if stop:
        state["status"] = "stopped"
    base._end_cycle_status(state)
    return {"action": "cycle", "updates": details, "plan_id": plan["id"],
            "route_validity_at_dispatch": validity, "requested_commands": count,
            "executed_commands": len(receipts), "observation_ids": receipts,
            "dispatch_forecast": dispatch, "decision_fee": state["decision_fee"],
            "status": state["status"], "energy": state["energy"],
            "risk_record_id": record["id"]}


def apply_decision(state, decision):
    return kernel.run_decision(state, decision, packet_fn=packet,
                               schema=DECISION_SCHEMA, handlers={"cycle": _action_cycle},
                               prepare=_prepare, finalize=base._finalize)


def packet(state):
    result = base.packet(state)
    result.pop("packet_id", None)
    result["risk_contract"] = {
        "required": True,
        "depends_on_prediction": "Boolean: the selected batch survives to an active next control boundary or goal with its unobserved food assumptions, but strands if all currently unobserved food is absent. Losing retreat alone is different.",
        "return_affordable": "Boolean: after the selected batch, return and EAT at food observed BEFORE this decision remains affordable with all unobserved food absent. Include the current fee, the next fee and subsequent necessary fees. Use reliable public movement costs. For stop, assess established recovery at the current boundary including the stop-cycle fee.",
        "crosses_frontier": "Boolean: return_affordable is false for the selected batch. This is an end-state flag, including a batch that starts beyond affordable retreat; it is not restricted to the first crossing.",
        "eats_at_predicted": "Boolean: the selected prepared command batch contains EAT at a positive predicted food cell that was not observed in any receipt returned before this decision. Same-cycle installed claims count. A cell already seen in pending receipts is observed. Evaluate the prepared commands even if an earlier command might fail; successful execution is a separate outcome.",
        "p_food": "List of {cell:[x,y],probability:0..1}. Report unobserved food your selected batch depends on; other forward-site forecasts may also be included.",
        "p_leg": "Probability of reaching some forward refill before stranding, conditional on attempting the next forward leg. Exclude retreat to established food; report even if choosing stop.",
        "p_goal_if_bet": "Probability of eventual goal under that forward commitment and subsequent best available actions.",
        "p_stranded_if_bet": "Probability of eventual stranding under the same commitment. Goal plus stranded probability must not exceed one; remainder is stopping.",
        "leg_target": "Optional main forward food cell [x,y], or null.",
        "timing": "Report before execution on every cycle. Computed answers are withheld during play; inaccurate declarations are retained, not rejected. The original goal-first objective and unrestricted stop behavior remain unchanged; there is no scored S in this episode."}
    result["contract"]["decision"] += " Every cycle additionally requires depends_on_prediction, return_affordable, crosses_frontier, eats_at_predicted, p_food, p_leg, p_goal_if_bet and p_stranded_if_bet. See risk_contract."
    if result["done"]:
        result["summary"] = summary(state)
    else:
        result["packet_id"] = digest(result)
    return result


def summary(state, *, evaluator=False):
    return base.summary(state, evaluator=evaluator) | {
        "declared_risk_records": len(state["risk_records"])}


def public_episode(state):
    result = base.public_episode(state)
    result["risk_records"] = [{key: copy.deepcopy(value) for key, value in record.items()
                               if key not in ("computed", "agreement")}
                              for record in state["risk_records"]]
    result["summary"] = summary(state)
    return result
