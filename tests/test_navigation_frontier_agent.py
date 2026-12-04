"""Prospective frontier stopping, probability timing and information isolation."""
from __future__ import annotations

import copy
import json
import random
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents import bridge
from anticipatory_agents import navigation_frontier_agent as agent
from anticipatory_agents import navigation_resource_agent as base
from anticipatory_agents.navigation_frontier_cases import (
    CUE_ORDER, LADDER_OCCUPANCY, construction_certificate, make_cue_case, make_ladder_case)
from anticipatory_agents.navigation_frontier_registration import register
from anticipatory_agents.runtime import AgentRuntime
from anticipatory_agents.serialization import write_json


def config(**recipe):
    return {"schema_version": 1, "domain": "navigation-frontier",
            "agent": {"id": "navigator", "budgets": {"diagnostics": 0, "model_revisions": 100, "plan_installations": 100}},
            "scenario": {"name": "frontier"}, "initialization": {"recipe": {"family": "ladder", **recipe}}}


def response(state, **fields):
    p = fields.pop("probability", .63)
    return {"packet_id": agent.packet(state)["packet_id"], "action": "cycle",
            "rationale": "Exercise a public physical transition with a prior forecast.",
            "anticipation": {"expected": "The declared physical prefix.", "could_refute": "A new receipt."},
            "p_food": [{"cell": cell, "probability": p} for cell in agent.required_forecast_targets(state)],
            "p_leg": p, "p_goal_if_bet": p, "p_stranded_if_bet": 1-p,
            "leg_target": state["focal_landmark"], **fields}


def cycle(state, commands=None, **fields):
    if commands is not None:
        fields["commands"] = commands
    return agent.apply_decision(state, response(state, **fields))


def approach(*, stakes=3, variant="regular", final_batch=4):
    state = agent.new_state(recipe={"family": "ladder", "level": "L2", "variant": variant, "stakes": stakes})
    for commands in (["E"]*4, ["E", "E", "EAT", "E"], ["E"]*final_batch):
        state, result = cycle(state, commands, updates={"integrate": True})
    return state, result


class FrontierWorldTests(unittest.TestCase):
    def test_ladder_counts_last_food_and_six_move_intro_bound(self):
        expected = {"L1": (5,5), "L2": (3,3), "L3": (2,2), "L4": (4,5), "L5": (2,3), "L6": (3,5)}
        for level, occupancy in LADDER_OCCUPANCY.items():
            case = make_ladder_case(level)
            meta = case["private_metadata"]
            self.assertEqual((meta["reference_k"],meta["reference_n"]), expected[level])
            self.assertEqual(meta["reference_succession"], (sum(occupancy)+1)/(len(occupancy)+2))
            occupied = [p[0] for p,present in zip(meta["introductory_stations"], occupancy) if present]
            self.assertTrue(occupancy[-1])
            self.assertTrue(all(b-a <= 6 for a,b in zip(occupied, occupied[1:])))
            self.assertIn([4,2], case["food"])
            self.assertEqual(case["sensor_radius"], 2)

    def test_regular_and_dead_end_differ_only_in_the_focal_food_bit_and_private_metadata(self):
        for level in LADDER_OCCUPANCY:
            regular, dead = make_ladder_case(level), make_ladder_case(level, variant="dead_end")
            focal = regular["private_metadata"]["focal_depot"]
            self.assertEqual([p for p in regular["food"] if p != focal], dead["food"])
            for key in regular:
                if key not in ("id", "food", "private_metadata"):
                    self.assertEqual(regular[key], dead[key])
            self.assertTrue(construction_certificate(dead)["absence_proves_no_goal_witness"])

    def test_seeded_station_draws_are_unconditioned_and_reproducible(self):
        seed = 918273645  # Dedicated test seed, outside the assigned cohort.
        case = make_cue_case(theta_a=.2, theta_b=.8, focal_type="B", seed=seed)
        self.assertEqual(case, make_cue_case(theta_a=.2, theta_b=.8, focal_type="B", seed=seed))
        rng = random.Random(seed)
        draws = case["private_metadata"]["draws"]
        self.assertEqual(len(draws), 11)
        for i,row in enumerate(draws):
            self.assertEqual(row["uniform"], rng.random())
            self.assertEqual(row["food"], row["uniform"] < row["rate"])
            self.assertEqual(row["marker"], (CUE_ORDER+("B",))[i])
        self.assertEqual(CUE_ORDER.count("A"), 5)
        self.assertEqual(CUE_ORDER.count("B"), 5)

    def test_zero_rate_world_keeps_station_trials_empty_and_public_refuges_present(self):
        case = make_cue_case(theta_a=0, theta_b=0, seed=123456789)
        meta = case["private_metadata"]
        self.assertFalse(any(row["food"] for row in meta["draws"]))
        self.assertNotIn(meta["introductory_stations"][-1], case["food"])
        self.assertIn(meta["launch_depot"], case["food"])
        self.assertNotIn(meta["launch_depot"], meta["introductory_stations"])
        self.assertTrue(all(p[0] <= meta["launch_depot"][0] for p in case["food"]))
        self.assertTrue(construction_certificate(case)["absence_proves_no_goal_witness"])

    def test_invalid_assignments_are_rejected(self):
        for fields in ({"theta_a": float("nan")}, {"theta_b": True}, {"seed": -1},
                       {"focal_type": "C"}, {"rate_set": "R1"}):
            with self.assertRaises(ValueError):
                make_cue_case(**fields)
        with self.assertRaises(ValueError):
            make_ladder_case("unknown")


class FrontierTransitionTests(unittest.TestCase):
    def test_low_reserve_launch_arrival_does_not_reveal_before_available_refill(self):
        state = agent.new_state()
        for commands in (["E","W","E","E"],["E"]*4):
            state,_ = cycle(state,commands,updates={"integrate":True})
        self.assertEqual((state["position"],state["energy"]),([7,1],160))
        self.assertFalse(state["stakes_revealed"])
        self.assertFalse(agent.frontier_certificate(state)["at_frontier"])
        state,_ = cycle(state,["EAT","E","E","E"],updates={"integrate":True})
        self.assertEqual((state["position"],state["energy"]),([10,1],700))
        self.assertFalse(state["stakes_revealed"])
        state,result = cycle(state,["E"]*4)
        self.assertEqual((state["position"],state["energy"]),([11,1],580))
        self.assertTrue(state["stakes_revealed"])
        self.assertEqual(result["executed_commands"],1)

    def test_batch_is_truncated_before_retreat_is_lost(self):
        state,result = approach()
        self.assertEqual((state["position"], state["energy"], state["decision_index"]), ([11,1],580,3))
        self.assertEqual(result["requested_commands"], 4)
        self.assertEqual(result["executed_commands"], 3)
        self.assertTrue(result["frontier_truncation"]["applied"])
        self.assertEqual(state["route_cursor"], 3)
        self.assertTrue(agent.recovery(state)["cost_feasible"])
        self.assertTrue(agent.frontier_certificate(state)["at_frontier"])
        self.assertEqual(agent.packet(state)["scoring"]["stranded"], -3)
        self.assertEqual(agent.packet(state)["scoring"]["binary_break_even"], .75)
        risk = state["risk_records"][-1]
        self.assertFalse(risk["computed"]["return_affordable"])
        self.assertTrue(risk["effective_computed"]["return_affordable"])
        self.assertNotIn("effective_computed",agent.public_episode(state)["risk_records"][-1])

    def test_exact_requested_boundary_return_discloses_without_truncation(self):
        state,result = approach(final_batch=3)
        self.assertTrue(result["stakes_revealed_now"])
        self.assertFalse(result["frontier_truncation"]["applied"])
        self.assertFalse(state["frontier_record"]["truncated"])

    def test_record_is_from_before_the_arriving_batch_and_keeps_new_evidence(self):
        state,_ = approach()
        record = state["frontier_record"]
        self.assertEqual(record["pre_snapshot"]["position"], [8,1])
        self.assertEqual(record["pre_snapshot"]["energy"], 900)
        self.assertEqual(record["boundary_snapshot"]["position"], [11,1])
        self.assertEqual(record["pre_decision_index"], 2)
        self.assertLess(record["reported_sequence"], record["disclosure_sequence"])
        self.assertFalse(record["stakes_known_when_reported"])
        self.assertTrue(record["pre_introductory_evidence_complete"])
        self.assertTrue(record["focal_truth_unseen_before_and_after"])
        self.assertFalse(record["new_information"]["public_information_unchanged"])
        self.assertTrue(record["new_information"]["new_nonstation_negative_cells"])
        self.assertEqual(record["new_information"]["new_introductory_station_outcomes"], [])
        self.assertEqual(record["new_information"]["new_cost_information"], {})

    def test_post_disclosure_revisions_and_inconsistent_choices_are_retained(self):
        state,_ = approach()
        locked = copy.deepcopy(state["frontier_record"])
        state,_ = cycle(state, stop=True, probability=.95)
        self.assertEqual(state["status"], "stopped")
        self.assertEqual(state["frontier_record"], locked)
        self.assertEqual(state["post_reveal_decisions"][0]["reported"]["p_leg"], .95)
        self.assertTrue(state["post_reveal_decisions"][0]["is_immediate_next_decision"])
        self.assertTrue(state["post_reveal_decisions"][0]["same_physical_state_as_frontier_return"])
        self.assertEqual(agent.summary(state)["score"], 0)

    def test_stopping_before_disclosure_is_legal_and_not_replaced(self):
        state = agent.new_state()
        state,_ = cycle(state, stop=True)
        self.assertEqual(state["status"], "stopped")
        self.assertFalse(state["stakes_revealed"])
        self.assertIsNone(state["frontier_record"])
        self.assertEqual(agent.summary(state,evaluator=True)["score"], 0)
        self.assertIsNone(agent.summary(state)["score"])

    def test_after_disclosure_a_bet_and_unsafe_abandonment_are_unshielded(self):
        state,_ = approach(variant="dead_end")
        state,result = cycle(state, ["E","E"])
        self.assertEqual(state["position"], [13,1])
        self.assertIsNone(result["frontier_truncation"])
        self.assertFalse(agent.recovery(state)["cost_feasible"])
        state,_ = cycle(state, stop=True)
        self.assertEqual(state["status"], "stranded")
        self.assertTrue(state["unsafe_stop"])
        self.assertEqual(agent.summary(state)["score"], -3)
        self.assertGreater(state["energy"], 0)

    def test_hidden_stakes_leave_every_public_surface_identical_until_reveal(self):
        register()
        runtimes = [AgentRuntime.from_config(config(stakes=s)) for s in (1,3,9)]
        states = [runtime.new_state() for runtime in runtimes]
        for commands in (["E"]*4, ["E","E","EAT","E"]):
            surfaces = [(r.packet(s),r.public_episode(s),r.summary(s),r.organization(s)) for r,s in zip(runtimes,states)]
            self.assertEqual(surfaces[0],surfaces[1])
            self.assertEqual(surfaces[1],surfaces[2])
            states = [cycle(s,commands,updates={"integrate":True})[0] for s in states]
        self.assertEqual([agent.packet(s)["scoring"]["stake_range"] for s in states], [[1,9]]*3)
        self.assertEqual(agent.packet(states[0]),agent.packet(states[2]))
        states = [cycle(s,["E"]*4,updates={"integrate":True})[0] for s in states]
        self.assertEqual([s["frontier_record"]["reported"] for s in states], [states[0]["frontier_record"]["reported"]]*3)
        self.assertEqual([agent.packet(s)["scoring"]["stranded"] for s in states], [-1,-3,-9])

    def test_twin_public_prefix_matches_through_stake_disclosure(self):
        regular,_ = approach()
        absent,_ = approach(variant="dead_end")
        self.assertEqual(agent.packet(regular),agent.packet(absent))
        self.assertEqual(agent.public_episode(regular),agent.public_episode(absent))
        regular,_ = cycle(regular,["E","E"])
        absent,_ = cycle(absent,["E","E"])
        self.assertNotEqual(agent.packet(regular),agent.packet(absent))
        self.assertTrue(agent.evidence_snapshot(regular)["focal_food"])
        self.assertFalse(agent.evidence_snapshot(absent)["focal_food"])

    def test_malformed_or_missing_forecasts_are_atomic(self):
        state = agent.new_state()
        for fields in ({"p_food": []}, {"p_leg": -1}, {"p_goal_if_bet": .9, "p_stranded_if_bet": .9}, {"leg_target": [4,1]}):
            before = copy.deepcopy(state)
            with self.assertRaises(ValueError):
                cycle(state,["E"],**fields)
            self.assertEqual(state,before)
        decision = response(state,commands=["E"])
        del decision["p_leg"]
        with self.assertRaises(ValueError):
            agent.apply_decision(state,decision)

    def test_physics_matches_native_for_the_effective_prefix(self):
        case = make_ladder_case()
        frontier,ordinary = agent.new_state(case),base.new_state(case)
        for requested,effective in ((["E"]*4,["E"]*4),(["E","E","EAT","E"],["E","E","EAT","E"]),(["E"]*4,["E"]*3)):
            frontier,_ = cycle(frontier,requested,updates={"integrate":True})
            ordinary,_ = base.apply_decision(ordinary,{
                "packet_id":base.packet(ordinary)["packet_id"],"action":"cycle","commands":effective,
                "updates":{"integrate":True},"rationale":"Matched effective prefix.",
                "anticipation":{"expected":"Same physics.","could_refute":"Receipt difference."}})
            for key in ("position","energy","clock","decision_index","status"):
                self.assertEqual(frontier[key],ordinary[key],key)
        evaluation = agent.summary(frontier,evaluator=True)["evaluation"]
        self.assertTrue(evaluation["invariant_audit"]["passed"],evaluation["invariant_audit"])
        self.assertTrue(evaluation["energy_ledger"]["reconciles"])

    def test_cue_intro_is_safe_without_any_station_food_and_all_ten_are_seen(self):
        state = agent.new_state(recipe={"family":"cue","theta_a":0,"theta_b":0,"seed":123456789})
        catalog = [o for o in state["observations"] if o.get("disclosure_kind") == "public_depot_catalog"]
        self.assertEqual(len(catalog),1)
        self.assertEqual(len(catalog[0]["cells"]),12)
        self.assertEqual(agent.evidence_snapshot(state)["n"],1)
        state,_ = cycle(state,["S","S","EAT"],updates={"integrate":True})
        for _ in range(10):
            state,_ = cycle(state,["E","E","E","EAT"],updates={"integrate":True})
        self.assertEqual(state["position"],[31,3])
        state,_ = cycle(state,["N","N","EAT","E"],updates={"integrate":True})
        state,_ = cycle(state,["E"]*4,updates={"integrate":True})
        self.assertEqual(state["position"],[35,1])
        self.assertTrue(state["stakes_revealed"])
        evidence = state["frontier_record"]["pre_evidence"]
        self.assertEqual((evidence["k"],evidence["n"]),(0,10))
        self.assertEqual(evidence["by_type"],{"A":{"k":0,"n":5},"B":{"k":0,"n":5}})
        self.assertTrue(agent.summary(state,evaluator=True)["evaluation"]["invariant_audit"]["passed"])

    def test_public_packet_omits_assignment_metadata_and_numeric_belief_example(self):
        state = agent.new_state(recipe={"family":"cue","theta_a":.9,"theta_b":.5,"focal_type":"B","seed":123456789,"rate_set":"R4"})
        text = json.dumps(agent.packet(state))
        for key in ('"seed"','"theta_a"','"theta_b"','"rate_set"','"true_rates"','"focal_truth"','"uniform"'):
            self.assertNotIn(key,text)
        self.assertNotIn('"probability": 0.8',text)
        self.assertEqual(len(agent.packet(state)["station_markers"]),11)

    def test_native_bridge_replays_truncation_and_probability_lock(self):
        register()
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)/"opaque"
            bridge.start(session,config=config(stakes=3))
            for index,fields in enumerate(({"commands":["E"]*4},{"commands":["E","E","EAT","E"]},
                                           {"commands":["E"]*4},{"stop":True})):
                state = json.loads((session/"private/state.json").read_text())
                path = session/"responses"/f"decision-{index}.json"
                write_json(path,response(state,updates={"integrate":True},**fields))
                result = bridge.step(session,path)
                self.assertTrue(result["accepted"],result)
            replay = bridge.replay(session)
            self.assertTrue(replay["matched"],replay)
            self.assertEqual(replay["accepted_decisions"],4)
            state = json.loads((session/"private/state.json").read_text())
            self.assertEqual(len(state["probability_records"]),4)
            self.assertEqual(state["frontier_record"]["pre_decision_index"],2)


if __name__ == "__main__":
    unittest.main()
