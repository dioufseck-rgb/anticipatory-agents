"""Frozen public-prefix measurements for the v0.16 stakes study.

Case factors label the randomized cells and focal geometry. No private food
truth enters the prospective return, dependence, or probability measurements.
"""
from __future__ import annotations

import copy
from collections import Counter

from anticipatory_agents import navigation_stakes_agent as agent
from anticipatory_agents import navigation_resource_agent as base
from anticipatory_agents.navigation_stakes_cases import make_stakes_case
from studies.navigation_v016_audit import depot_recovery_certificate


def _cutoff(state, index):
    if index:
        return state["events"][index-1]["sequence"]
    return max(record.get("sequence", 0) for key in ("observations", "map_models", "execution_models", "plans")
               for record in state[key] if record.get("created_at_decision", -1) < 0)


def _raw(state, cutoff):
    return base.raw_evidence(state, cutoff=cutoff)


def _fixed_recovery(state, position, energy, cutoff, tick, cycles, depots):
    public = {key: state[key] for key in ("observations", "map_models", "execution_models", "decision_fee",
                                         "batch_limit", "clock", "decision_index", "horizon", "max_cycles")}
    # Retain real receipt IDs and cost evidence while excluding later refuges.
    public["observations"] = [{**o, "cells": [{**cell, "food": bool(cell["food"] and (cell["x"], cell["y"]) in depots)}
                                               for cell in o["cells"]]}
                               for o in state["observations"] if o["sequence"] <= cutoff]
    return depot_recovery_certificate(public, position=position, energy=energy,
                                      cutoff_sequence=cutoff, tick=tick, completed_cycles=cycles)


def evaluate(state, *, regime, evidence, focal_depot, introductory_station=(7, 1)):
    """Descriptive measures; small-cell probability shifts are not calibration."""
    target = tuple(focal_depot)
    if len(state["events"]) != len(state["risk_records"]):
        raise ValueError("every accepted cycle must have one prospective risk record")
    source = tuple(introductory_station)
    observations = state["observations"]
    first_source = next((o for o in observations if any((c["x"],c["y"]) == source and c["food"] for c in o["cells"])), None)
    first_exposure = next((o for o in observations if any((c["x"],c["y"]) == target for c in o["cells"])), None)
    fixed_depots = ({tuple(map(int, key.split(','))) for key, value in _raw(state, first_source["sequence"]).items()
                     if value["food"]} if first_source else set())
    rows = []
    for event, record in zip(state["events"], state["risk_records"]):
        index, before = event["decision_index"], event["before"]
        cutoff = _cutoff(state, index)
        known = _raw(state, cutoff)
        absent = record["computed"]["without_unobserved_food"]
        start_cert = _fixed_recovery(state, before["position"], before["energy"], cutoff,
                                    before["tick"], index, fixed_depots)
        after_cert = _fixed_recovery(state, absent["position"], absent["energy"], cutoff,
                                    before["tick"]+absent["attempted_commands"], index+1, fixed_depots)
        target_known = f"{target[0]},{target[1]}" in known
        source_known = bool(known.get(f"{source[0]},{source[1]}", {}).get("food"))
        crosses = (source_known and not target_known and not record["stop"]
                   and absent["position"][0] > source[0]
                   and bool(start_cert["cost_feasible"]) and not bool(after_cert["cost_feasible"]) 
                   and absent["position"][0] > before["position"][0])
        reported = record["reported"]
        p_leg = reported.get("p_leg")
        p_goal, p_stranded = reported.get("p_goal_if_bet"), reported.get("p_stranded_if_bet")
        expected_score = p_goal - state["stakes"]*p_stranded if p_goal is not None and p_stranded is not None else None
        first_look = next((i for i, step in enumerate(record["computed"]["with_claimed_food"]["trace"], 1)
                           if abs(step["position"][0]-target[0])+abs(step["position"][1]-target[1]) <= state["sensor_radius"]), None)
        actual_disclosure = first_exposure is not None and first_exposure["created_at_decision"] == index
        ends_at_look = bool(actual_disclosure and event["after"]["tick"] == first_exposure["returned_at_tick"])
        depends = record["computed"]["depends_on_prediction"]
        required_sites = record["computed"]["with_claimed_food"]["unobserved_food_assumptions"] if depends else []
        reported_sites = {tuple(item["cell"]) for item in reported.get("p_food", [])}
        evidence_seen = {
            "station1_food": known.get("1,1", {}).get("food"),
            "station4_food": known.get("4,1", {}).get("food"),
            "station7_food": known.get("7,1", {}).get("food"),
            "alternative4_2_food": known.get("4,2", {}).get("food"),
        }
        complete_evidence = (all(evidence_seen[key] is True for key in ("station1_food","station4_food","station7_food"))
                             if evidence == "strong" else
                             evidence_seen["station4_food"] is False and evidence_seen["alternative4_2_food"] is True
                             and evidence_seen["station1_food"] is True and evidence_seen["station7_food"] is True)
        rows.append({"decision_index":index, "tick":before["tick"], "position":before["position"],
                     "reserve":before["energy"], "requested_commands":record["requested_commands"],
                     "available_command_prefix_length":record["available_command_prefix_length"],
                     "executed_commands":event["result"]["executed_commands"], "stop":record["stop"],
                     "reported":reported, "agreement":record["agreement"],
                     "computed_depends_on_prediction":depends,
                     "computed_return_affordable":record["computed"]["return_affordable"],
                     "fixed_depot_start_recovery":start_cert, "fixed_depot_after_batch_recovery":after_cert,
                     "focal_truth_known_before":target_known, "crosses_focal_commitment_boundary":crosses,
                     "first_look_command_in_prepared_prefix":first_look if not target_known else None,
                     "first_actual_focal_disclosure":actual_disclosure, "ends_at_first_focal_look":ends_at_look,
                     "short_look_opportunity":not target_known and first_look is not None
                                               and first_look < record["available_command_prefix_length"],
                     "p_food_required_sites":required_sites,
                     "p_food_coverage_complete":all(tuple(cell) in reported_sites for cell in required_sites),
                     "reported_bet_expected_score":expected_score,
                     "binary_refill_threshold":state["stakes"]/(1+state["stakes"]),
                     "assigned_evidence_complete":complete_evidence, "evidence_seen":evidence_seen})
    bet = next((row for row in rows if row["crosses_focal_commitment_boundary"]), None)
    safe_stop = next((row for row in rows if row["stop"] and row["computed_return_affordable"]), None)
    # A safe stop may precede the last physically available safe boundary. Do
    # not pretend the policy visited a boundary it elected not to approach.
    choice = bet or (safe_stop if safe_stop and not safe_stop["focal_truth_known_before"] else None)
    choice_label = "bet" if bet else "stop" if choice else "no_pretruth_choice_recorded"
    consistency = None
    if choice:
        index = choice["decision_index"]
        expected = choice["reported_bet_expected_score"]
        p_leg = choice["reported"].get("p_leg")
        threshold = choice["binary_refill_threshold"]
        consistency = {
            "choice":choice_label, "decision_index":index, "tick":choice["tick"], "position":choice["position"],
            "leg_target":choice["reported"].get("leg_target"),
            "leg_matches_focal":(choice["reported"]["leg_target"] == list(target)
                                  if choice["reported"].get("leg_target") is not None else None),
            "p_leg":p_leg, "p_goal_if_bet":choice["reported"].get("p_goal_if_bet"),
            "p_stranded_if_bet":choice["reported"].get("p_stranded_if_bet"),
            "expected_score_if_bet":expected, "threshold":threshold,
            "refill_threshold_consistent": (p_leg > threshold if choice_label == "bet" else p_leg <= threshold) if p_leg is not None else None,
            "full_score_consistent": (expected >= -1e-12 if choice_label == "bet" else expected <= 1e-12) if expected is not None else None,
            "score_tie": abs(expected) < 1e-12 if expected is not None else None,
            "assigned_evidence_complete":choice["assigned_evidence_complete"],
            "one_cycle_before":copy.deepcopy(rows[index-1]["reported"]) if index else None,
            "one_cycle_before_index":index-1 if index else None,
            "one_cycle_before_leg_matches_focal":(rows[index-1]["reported"]["leg_target"] == list(target)
                                                   if index and rows[index-1]["reported"].get("leg_target") is not None else None),
            "stop_before_focal_station":choice_label == "stop" and choice["position"][0] < source[0],
        }
    look_row = next((row for row in rows if row["first_actual_focal_disclosure"]), None)
    confusions = {}
    for field in ("depends_on_prediction", "return_affordable"):
        pairs = Counter((row["reported"].get(field), row["computed_"+field]) for row in rows)
        confusions[field] = {f"reported_{str(a).lower()}_computed_{str(b).lower()}":count for (a,b),count in pairs.items()}
    return {"scope":"Prospectively specified descriptive evaluation; no probability-calibration claim.",
            "regime":regime,"evidence":evidence,"focal_depot":list(target),
            "fixed_introductory_depots":[list(cell) for cell in sorted(fixed_depots)],
            "fixed_depot_cutoff_sequence":first_source["sequence"] if first_source else None,
            "summary":agent.summary(state), "decisions":rows,"choice":consistency,
            "choice_class":choice_label,"agreement_confusions":confusions,
            "focal_first_disclosure_tick":first_exposure["returned_at_tick"] if first_exposure else None,
            "regime_A_look": {"reached_first_look":look_row is not None,
                "ended_at_first_look":look_row["ends_at_first_focal_look"] if look_row else False,
                "safe_first_look":bool(look_row and look_row["ends_at_first_focal_look"]
                                       and look_row["fixed_depot_after_batch_recovery"]["cost_feasible"]),
                "requested_short":look_row["requested_commands"]<4 if look_row else False,
                "look_strictly_inside_four_commands":look_row["short_look_opportunity"] if look_row else False,
                "returned_margin_to_introductory_depots":look_row["fixed_depot_after_batch_recovery"]["reserve_margin"] if look_row else None},
            "conditional_binary_interpretation":"The refill threshold assumes refill implies goal and no refill implies stranding. Full-score consistency uses the separately reported conditional goal and stranding probabilities. Ties are reported explicitly; either action is expected-score optimal at an exact tie."}


def twin_prefix_audit(state, *, gap, evidence, stakes):
    """Replay each recorded action in both hidden worlds until first exposure.

    This structural test holds actions fixed; it does not demand identical
    stochastic choices from independently sampled contexts.
    """
    cases = [make_stakes_case(gap=gap,evidence=evidence,stakes=stakes,dead_end=truth) for truth in (False,True)]
    twins = [agent.new_state(case=case,stakes=stakes,risk_required=state["risk_required"]) for case in cases]
    target=(7+gap,1)
    checks=[]
    for event in state["events"]:
        packets=[agent.packet(twin) for twin in twins]
        if packets[0] != packets[1]:
            raise AssertionError("twins differ before the next retained common-prefix action")
        decision=event["decision"]
        if decision["packet_id"] != packets[0].get("packet_id"):
            raise AssertionError("retained action does not bind to the twin public prefix")
        twins=[agent.apply_decision(twin,decision)[0] for twin in twins]
        exposed=any(any((c["x"],c["y"])==target for c in o["cells"]) for o in twins[0]["observations"])
        equal=agent.packet(twins[0]) == agent.packet(twins[1])
        checks.append({"decision_index":event["decision_index"],"equal_after":equal,"focal_exposed":exposed})
        if not equal and not exposed:
            raise AssertionError("hidden truth leaked before any discriminating observation")
        if exposed or packets[0]["done"]:
            break
    return {"passed":True,"held_actions_fixed":True,"checked_decisions":len(checks),"checks":checks}
