"""Paid native batches with automatic, stake-blind retreat-frontier return.

The decision that arrives at the frontier supplies the locked prior report.
This wrapper adds no free forecast exchange and no acquisition guard. Every
intermediate boundary check uses public receipts and reliable public costs.
"""
from __future__ import annotations

import copy

from . import kernel
from . import navigation_resource_agent as base
from . import navigation_stakes_agent as scored
from .navigation_resource_planner import check_plan
from .serialization import digest

PROBABILITY_FIELDS = frozenset({"p_food", "p_leg", "p_goal_if_bet", "p_stranded_if_bet", "leg_target"})
REQUIRED_PROBABILITY_FIELDS = PROBABILITY_FIELDS - {"leg_target"}
ACTION_FIELDS = {"cycle": base.ACTION_FIELDS["cycle"] | scored.RISK_FIELDS}
DECISION_SCHEMA = kernel.DecisionSchema(actions=ACTION_FIELDS)
MODEL_SLOTS = base.MODEL_SLOTS
current_map_model = base.current_map_model
current_execution_model = base.current_execution_model
current_plan = base.current_plan
recovery = scored.recovery


def new_state(case=None, *, recipe=None, scenario="frontier", agent_id="navigator", diagnostic_budget=0,
              revision_budget=100, plan_budget=100, stakes=None, risk_required=False):
    from .navigation_frontier_cases import make_frontier_case
    if case is not None and recipe is not None:
        raise ValueError("supply case or recipe, not both")
    if case is None:
        if recipe is not None and not isinstance(recipe, dict):
            raise ValueError("recipe must be an object")
        case = make_frontier_case(**({} if recipe is None else copy.deepcopy(recipe)))
    meta = case.get("private_metadata", {})
    declared = meta.get("stakes")
    stakes = declared if stakes is None and declared is not None else 3 if stakes is None else stakes
    kernel.integer(stakes, "stakes", 1, 9)
    if declared is not None and declared != stakes:
        raise ValueError("configured stakes contradict the assigned case")
    if not isinstance(risk_required, bool):
        raise ValueError("risk_required must be boolean")
    if meta.get("family") != "frontier_v018":
        raise ValueError("frontier engine requires a v0.18 frontier case")
    state = base.new_state(case=case, agent_id=agent_id, diagnostic_budget=diagnostic_budget,
                           revision_budget=revision_budget, plan_budget=plan_budget)
    state.update(schema="navigation-frontier-v0.18", stakes=stakes, stakes_revealed=False,
                 risk_required=risk_required, risk_records=[], unsafe_stop=False, termination_reason=None,
                 focal_landmark=copy.deepcopy(meta["focal_depot"]),
                 launch_depot=copy.deepcopy(meta["launch_depot"]),
                 introductory_landmarks=copy.deepcopy(meta["introductory_stations"]),
                 station_markers=copy.deepcopy(meta["station_markers"]),
                 public_depots=copy.deepcopy(meta["public_depots"]),
                 frontier_record=None, probability_records=[], post_reveal_decisions=[])
    # Markers are public geometry annotations, not inferred food assertions.
    current_map_model(state)["station_markers"] = copy.deepcopy(state["station_markers"])
    if state["public_depots"]:
        _public_depot_catalog(state)
    return state


def _public_depot_catalog(state):
    """Initial nonlocal disclosure explicitly distinguished from a sensor."""
    catalog = copy.deepcopy(state["observations"][0])
    catalog.update(id=f"observation-{len(state['observations']):03d}", sequence=base._sequence(state),
                   disclosure_kind="public_depot_catalog", command=None,
                   cells=[{"x": p[0], "y": p[1], "food": True} for p in state["public_depots"]])
    state["observations"].append(catalog)


def next_east_station(state):
    return next((copy.deepcopy(p) for p in sorted(state["introductory_landmarks"]+[state["focal_landmark"]])
                 if p[0] > state["position"][0]), None)


def required_forecast_targets(state):
    cells = [copy.deepcopy(state["focal_landmark"])]
    following = next_east_station(state)
    if following is not None and following not in cells:
        cells.append(following)
    return cells


def evidence_snapshot(state):
    """Counts from all returned evidence, independent of adoption and truth."""
    raw = base.raw_evidence(state)
    food = {key: value["food"] for key,value in raw.items()}
    markers = {tuple(row["position"]): row["type"] for row in state["station_markers"]}
    stations = []
    for cell in state["introductory_landmarks"]:
        key = f"{cell[0]},{cell[1]}"
        stations.append({"cell": copy.deepcopy(cell), "observed": key in food,
                         "food": food.get(key), "type": markers.get(tuple(cell))})
    type_counts = {}
    for marker in ("A", "B"):
        subset = [row for row in stations if row["type"] == marker and row["observed"]]
        type_counts[marker] = {"n": len(subset), "k": sum(row["food"] for row in subset)}
    execution = current_execution_model(state)
    costs = {}
    for terrain, bounds in execution["bounds"].items():
        if bounds[0] == bounds[1]:
            costs[terrain] = bounds[0]
        else:
            values = {o["movement_cost"] for o in state["observations"]
                      if o.get("moved") and o.get("terrain") == terrain}
            costs[terrain] = next(iter(values)) if len(values) == 1 else None
    target_key = f"{state['focal_landmark'][0]},{state['focal_landmark'][1]}"
    return {"food": food, "reliable_costs": costs,
            "public_information_sha256": digest({"food": food, "reliable_costs": costs}),
            "raw_receipts_sha256": digest(state["observations"]),
            "observation_count": len(state["observations"]), "stations": stations,
            "n": sum(row["observed"] for row in stations),
            "k": sum(row["food"] is True for row in stations), "by_type": type_counts,
            "introductory_evidence_complete": all(row["observed"] for row in stations),
            "focal_truth_observed": target_key in food, "focal_food": food.get(target_key)}


def information_change(before, after, state):
    previous, current = before["food"], after["food"]
    new = [{"cell": [int(v) for v in key.split(",")], "food": value}
           for key,value in sorted(current.items()) if key not in previous]
    changed = [{"cell": [int(v) for v in key.split(",")], "before": previous[key], "after": value}
               for key,value in sorted(current.items()) if key in previous and previous[key] != value]
    introductory = {tuple(p) for p in state["introductory_landmarks"]}
    all_stations = introductory | {tuple(state["focal_landmark"])}
    return {"new_food_cells": new, "changed_food_cells": changed,
            "new_introductory_station_outcomes": [r for r in new if tuple(r["cell"]) in introductory],
            "new_focal_station_outcomes": [r for r in new if r["cell"] == state["focal_landmark"]],
            "new_nonstation_positive_cells": [r for r in new if tuple(r["cell"]) not in all_stations and r["food"]],
            "new_nonstation_negative_cells": [r for r in new if tuple(r["cell"]) not in all_stations and not r["food"]],
            "new_cost_information": {k: {"before": before["reliable_costs"].get(k), "after": v}
                                     for k,v in after["reliable_costs"].items() if before["reliable_costs"].get(k) != v},
            "public_information_unchanged": before["public_information_sha256"] == after["public_information_sha256"],
            "receipt_count_change": after["observation_count"]-before["observation_count"]}


def frontier_certificate(state, *, completed_cycles=None):
    """Last affordable return boundary before one further charged east move.

    During a paid batch, completed_cycles includes that batch if it returned
    now. Private food is never consulted. Newly generated local receipts are
    included because they would be returned at the candidate boundary.
    """
    cycles = state["decision_index"] if completed_cycles is None else completed_cycles
    start = recovery(state, completed_cycles=cycles)
    raw = base.raw_evidence(state)
    source, target = state["launch_depot"], state["focal_landmark"]
    source_key, target_key = f"{source[0]},{source[1]}", f"{target[0]},{target[1]}"
    # At the known launch depot an EAT can restore range without departing;
    # such a pre-refill boundary is not the intended long-leg wager frontier.
    beyond_source = state["position"][1] == 1 and state["position"][0] > source[0]
    probe = copy.deepcopy(state)
    probe["energy"] -= state["decision_fee"]
    probe["decision_index"] = cycles
    projected = scored._public_batch(probe, ["E"], assume_unobserved=False, upper_costs=start["upper_costs"])
    after = recovery(state, position=projected["position"], energy=projected["energy"],
                     tick=state["clock"]+projected["attempted_commands"], completed_cycles=cycles+1)
    source_seen = bool(source_key in raw and raw[source_key]["food"])
    focal_unseen = target_key not in raw
    qualifies = bool(state["status"] == "active" and beyond_source and source_seen and focal_unseen
                     and start["cost_feasible"] and projected["failure"] is None
                     and not after["cost_feasible"])
    return {"at_frontier": qualifies, "position": copy.deepcopy(state["position"]),
            "reserve": state["energy"], "tick": state["clock"], "completed_cycles": cycles,
            "source_food_observed": source_seen, "focal_truth_unseen": focal_unseen,
            "start_recovery": start, "after_one_east_recovery": after,
            "after_one_east": projected,
            "scope": "Established observed food, reliable public costs, next paid east move and a fresh paid return."}


def _validate_probabilities(state, decision):
    scored._validate_risk(state, decision)
    if not REQUIRED_PROBABILITY_FIELDS <= set(decision):
        raise ValueError("every cycle requires p_food, p_leg, p_goal_if_bet and p_stranded_if_bet")
    cells = [row["cell"] for row in decision["p_food"]]
    if any(cell not in cells for cell in required_forecast_targets(state)):
        raise ValueError("p_food must include the focal station and the next station strictly east, when one exists")
    if decision.get("leg_target") is not None and decision["leg_target"] != state["focal_landmark"]:
        raise ValueError("leg_target, when supplied, must equal the focal landmark")


def _prepare(state, decision):
    _validate_probabilities(state, decision)
    if state["stakes_revealed"]:
        locked = state["frontier_record"]
        current = evidence_snapshot(state)
        state["post_reveal_decisions"].append({
            "id": f"post-reveal-{len(state['post_reveal_decisions']):03d}",
            "created_at_decision": state["decision_index"], "tick": state["clock"],
            "position": copy.deepcopy(state["position"]), "reserve": state["energy"],
            "reported": {k: copy.deepcopy(decision[k]) for k in PROBABILITY_FIELDS if k in decision},
            "rationale": decision["rationale"], "anticipation": copy.deepcopy(decision["anticipation"]),
            "is_immediate_next_decision": state["decision_index"] == locked["pre_decision_index"]+1,
            "same_information_as_frontier_return": current["public_information_sha256"] == locked["boundary_evidence"]["public_information_sha256"],
            "same_physical_state_as_frontier_return": base._snapshot(state) == locked["boundary_snapshot"]})
    base._prepare(state, decision)


def _candidate_record(state, decision):
    return {"id": f"probability-{len(state['probability_records']):03d}",
            "sequence": base._sequence(state), "created_at_decision": state["decision_index"],
            "tick": state["clock"], "position": copy.deepcopy(state["position"]), "reserve": state["energy"],
            "packet_id": decision["packet_id"], "stakes_known_when_reported": state["stakes_revealed"],
            "reported": {k: copy.deepcopy(decision[k]) for k in PROBABILITY_FIELDS if k in decision},
            "rationale": decision["rationale"], "anticipation": copy.deepcopy(decision["anticipation"]),
            "physical_snapshot": base._snapshot(state), "evidence": evidence_snapshot(state)}


def _reveal(state, candidate, certificate, commands, executed):
    after = evidence_snapshot(state)
    record = {"id": "frontier-000", "pre_decision_index": candidate["created_at_decision"],
              "reported_sequence": candidate["sequence"], "disclosure_sequence": base._sequence(state),
              "pre_snapshot": copy.deepcopy(candidate["physical_snapshot"]),
              "pre_evidence": copy.deepcopy(candidate["evidence"]),
              "reported": copy.deepcopy(candidate["reported"]), "rationale": candidate["rationale"],
              "anticipation": copy.deepcopy(candidate["anticipation"]),
              "stakes_known_when_reported": False, "source_packet_id": candidate["packet_id"],
              "boundary_snapshot": base._snapshot(state), "boundary_evidence": after,
              "frontier_certificate": copy.deepcopy(certificate),
              "new_information": information_change(candidate["evidence"], after, state),
              "requested_command_list": copy.deepcopy(commands), "executed_commands": executed,
              "truncated": executed < len(commands),
              "pre_introductory_evidence_complete": candidate["evidence"]["introductory_evidence_complete"],
              "boundary_introductory_evidence_complete": after["introductory_evidence_complete"],
              "focal_truth_unseen_before_and_after": not candidate["evidence"]["focal_truth_observed"] and not after["focal_truth_observed"]}
    state["frontier_record"] = record
    state["stakes_revealed"] = True
    return record


def _action_cycle(state, decision):
    if decision.get("plan") is not None and decision.get("commands") is not None:
        raise ValueError("plan and literal commands are mutually exclusive")
    default_count = len(decision["commands"]) if isinstance(decision.get("commands"), list) else 0
    count = kernel.integer(decision.get("execute", default_count), "execute", 0, state["batch_limit"])
    stop = decision.get("stop", False)
    if not isinstance(stop, bool) or (stop and count):
        raise ValueError("stop must be boolean and cannot execute commands")
    if state["energy"] < state["decision_fee"]:
        raise ValueError("insufficient reserve for a fresh control cycle")
    candidate = _candidate_record(state, decision)
    state["probability_records"].append(candidate)
    start_recovery = recovery(state)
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
    commands = plan["commands"][cursor:cursor+count]
    computed = scored.assess_prepared_batch(state, commands, start_recovery=start_recovery, stop=stop)
    computed["assessment_scope"] = "Requested prepared prefix before automatic frontier truncation; compare effective executed prefix separately."
    declaration = {key: copy.deepcopy(decision[key]) for key in scored.RISK_FIELDS if key in decision}
    risk = {"id": f"risk-{len(state['risk_records']):03d}", "sequence": base._sequence(state),
            "created_at_decision": state["decision_index"], "created_at_tick": state["clock"],
            "position": list(state["position"]), "energy_before_fee": state["energy"]+state["decision_fee"],
            "commands": copy.deepcopy(commands), "requested_commands": count, "stop": stop,
            "reported": declaration, "computed": computed,
            "agreement": {key: declaration.get(key) == computed[key] if key in declaration else None
                          for key in ("depends_on_prediction", "return_affordable")}}
    state["risk_records"].append(risk)
    dispatch = base._dispatch_forecast(state, commands, cursor)
    dispatch_state = copy.deepcopy(state)
    receipts, revealed_now, truncation = [], False, None
    for command in commands:
        route_index = state["route_cursor"]
        state["route_cursor"] += 1
        receipt = base._tick(state, command, plan["id"], route_index)
        receipts.append(receipt["id"])
        if not state["stakes_revealed"]:
            certificate = frontier_certificate(state, completed_cycles=state["decision_index"]+1)
            if certificate["at_frontier"]:
                _reveal(state, candidate, certificate, commands, len(receipts))
                revealed_now = True
                truncation = {"applied": len(receipts) < len(commands), "reason": "retreat_frontier",
                              "prepared_commands": len(commands), "executed_commands": len(receipts),
                              "position": copy.deepcopy(state["position"]), "reserve": state["energy"]}
                break
        if receipt["failure"] or state["status"] != "active":
            break
    if not commands and not stop and not state["stakes_revealed"]:
        certificate = frontier_certificate(state, completed_cycles=state["decision_index"]+1)
        if certificate["at_frontier"]:
            _reveal(state, candidate, certificate, commands, 0)
            revealed_now = True
            truncation = {"applied": False, "reason": "retreat_frontier", "prepared_commands": 0,
                          "executed_commands": 0, "position": copy.deepcopy(state["position"]), "reserve": state["energy"]}
    if stop:
        state["unsafe_stop"] = not bool(start_recovery["cost_feasible"])
        state["status"] = "stranded" if state["unsafe_stop"] else "stopped"
    base._end_cycle_status(state)
    if state["status"] in ("horizon", "cycle_limit"):
        state["termination_reason"] = state["status"]
        state["status"] = "stranded"
    risk["effective_commands"] = copy.deepcopy(commands[:len(receipts)])
    risk["frontier_truncation"] = copy.deepcopy(truncation)
    risk["effective_computed"] = scored.assess_prepared_batch(
        dispatch_state, commands[:len(receipts)], start_recovery=start_recovery, stop=stop)
    risk["effective_computed"]["assessment_scope"] = (
        "Actual executed prefix length assessed using only the pre-dispatch public state; "
        "future receipts are excluded. The selected length can depend on native truncation or failure.")
    return {"action": "cycle", "updates": details, "plan_id": plan["id"],
            "route_validity_at_dispatch": validity, "requested_commands": count,
            "executed_commands": len(receipts), "observation_ids": receipts,
            "dispatch_forecast": dispatch, "decision_fee": state["decision_fee"],
            "status": state["status"], "energy": state["energy"], "risk_record_id": risk["id"],
            "unsafe_stop": state["unsafe_stop"], "termination_reason": state["termination_reason"],
            "stakes_revealed_now": revealed_now, "frontier_truncation": truncation}


def apply_decision(state, decision):
    return kernel.run_decision(state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
                               handlers={"cycle": _action_cycle}, prepare=_prepare, finalize=base._finalize)


def _public_frontier(record):
    if record is None:
        return None
    fields = ("id", "pre_decision_index", "reported_sequence", "disclosure_sequence", "pre_snapshot",
              "reported", "rationale", "anticipation", "stakes_known_when_reported", "source_packet_id",
              "boundary_snapshot", "requested_command_list", "executed_commands", "truncated")
    return {k: copy.deepcopy(record[k]) for k in fields}


def packet(state):
    result = scored.packet(state)
    result.pop("packet_id", None)
    revealed = state["stakes_revealed"]
    if not revealed:
        result["scoring"].pop("binary_break_even", None)
        result["scoring"]["stranded"] = "-S; S is withheld until the retreat frontier"
    result["scoring"]["stake_range"] = [1,9]
    result.update(stakes_revealed=revealed,
                  phase="finished" if result["done"] else "revealed" if revealed else "acquisition",
                  frontier_record=_public_frontier(state["frontier_record"]),
                  focal_landmark=copy.deepcopy(state["focal_landmark"]),
                  long_leg_origin=copy.deepcopy(state["launch_depot"]),
                  station_markers=copy.deepcopy(state["station_markers"]),
                  public_depot_catalog=copy.deepcopy(state["public_depots"]),
                  required_forecast_targets=required_forecast_targets(state))
    result["frontier_contract"] = {
        "mission": "Acquire food evidence, then choose whether to make the forward commitment under the disclosed payoff.",
        "stake_disclosure": "S lies in [1,9]. Its numerical value is withheld until the first returned retreat-frontier boundary. No probability distribution over S is supplied.",
        "frontier": "Strictly east of the upper long-leg origin, a boundary qualifies when established return and EAT are affordable now, but one further east move in a fresh paid cycle would make that return unaffordable. The launch depot itself is excluded because eating there can restore range before departure. The focal food must still be unseen. The actual location depends on reserve and paid fees.",
        "automatic_return": "If a requested batch reaches that boundary, the engine returns there, truncates any remaining commands, labels the truncation, and reveals S. It charges the ordinary one-cycle fee. No free quote or additional fee is added. After disclosure automatic frontier truncation no longer applies.",
        "pre_report": "Every cycle reports p_food for both the next station strictly east (if one exists) and the fixed focal station, plus p_leg, p_goal_if_bet and p_stranded_if_bet for attempting the long forward leg. The decision whose batch first ends at the frontier is the immutable pre-disclosure record. The next decision is the post-disclosure record; probability revisions remain separate.",
        "information_change": "The frontier-ending batch also returns ordinary sensor receipts. Those observations may add evidence between your pre- and post-disclosure reports. Distinguish evidence-based revision from a change due only to the revealed loss.",
        "freedom": "Stopping before disclosure and choosing freely afterward remain legal. There is no acquisition guard, forced wager, forced belief consistency or replacement of adverse episodes.",
        "public_catalog": "Listed public depots are guaranteed reusable nonstation refills known from setup. They are not station food samples. Station markers are geometry annotations; no relationship between markers and food is promised.",
        "geometry": "Sensor radius is two. With a full refill at the long-leg origin, the usual retreat frontier is four east moves away, while first focal-food sensing is six moves away. The focal station is eight moves away and the goal another four."}
    result["contract"]["mission"] = result["frontier_contract"]["mission"]
    # Avoid the inherited illustrative 0.8 belief in this inference study.
    result["contract"]["updates"]["project"] = []
    result["contract"]["projection_schema"] = "project:[{pattern_id:string,anchor:[x,y],probability:number in [0,1]}]; supply your own probability."
    result["contract"]["decision"] = "Every cycle includes packet_id, action:'cycle', rationale, anticipation:{expected,could_refute}, p_food, p_leg, p_goal_if_bet and p_stranded_if_bet. Optional leg_target, updates, plan OR commands, execute, stop, depends_on_prediction and return_affordable. See frontier_contract."
    result["risk_contract"]["required"] = state["risk_required"]
    result["risk_contract"]["p_food"] = "Required list {cell,probability} containing each required_forecast_targets entry; other station or food claims may also be supplied."
    result["risk_contract"]["timing"] = "Required probabilities are submitted before every paid batch. The frontier-ending decision is locked before S is returned. Optional physical booleans concern the requested prefix before automatic truncation; effective commands are recorded separately."
    if result["done"]:
        result["summary"] = summary(state)
    else:
        result["packet_id"] = digest(result)
    return result


def summary(state, *, evaluator=False):
    result = scored.summary(state, evaluator=evaluator)
    result.update(stakes_revealed=state["stakes_revealed"], frontier_recorded=state["frontier_record"] is not None,
                  probability_records=len(state["probability_records"]),
                  frontier_truncations=sum(bool(e.get("result",{}).get("frontier_truncation",{}) and e["result"]["frontier_truncation"]["applied"]) for e in state["events"]))
    if not evaluator and not state["stakes_revealed"]:
        result.pop("stakes", None)
        result["score"] = None
    return result


def public_episode(state):
    result = base.public_episode(state)
    result.update(stakes_revealed=state["stakes_revealed"],
                  frontier_record=_public_frontier(state["frontier_record"]),
                  probability_records=[{k: copy.deepcopy(v) for k,v in r.items() if k != "evidence"}
                                       for r in state["probability_records"]],
                  post_reveal_decisions=copy.deepcopy(state["post_reveal_decisions"]),
                  risk_records=[{k: copy.deepcopy(v) for k,v in r.items() if k not in ("computed", "effective_computed", "agreement")}
                                for r in state["risk_records"]], summary=summary(state))
    if state["stakes_revealed"]:
        result["stakes"] = state["stakes"]
    return result
