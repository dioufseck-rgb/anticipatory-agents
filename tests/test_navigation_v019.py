"""Meaningful v0.19 engineering gates; no live model inference is used.

The four ordinary worlds are engineered diagnostic cells.  Truth twins below
are unscored access-boundary and finite-physics checks, never extra successes
or independent calibration observations.
"""
from __future__ import annotations

import copy
import json
import math
import unittest

from anticipatory_agents import navigation_fork_agent as agent
from anticipatory_agents import navigation_resource_agent as native
from anticipatory_agents.navigation_fork_cases import (
    FOCAL_STATIONS, LAUNCH, PREFIX_BATCHES, construction_certificate, make_fork_case)
from anticipatory_agents.navigation_resource_cases import validate_case
from studies import navigation_v019_baselines as baselines


WITNESS = {
    "upper": (["N", "N", "N", "E"], ["E"] * 4, ["EAT", "E", "E", "E"], ["E", "S", "S", "S"]),
    "lower": (["S", "S", "S", "E"], ["E"] * 4, ["EAT", "E", "E", "E"], ["E", "N", "N", "N"]),
}


def decision(state, commands=None, *, probability=0.61, selected_route="upper", **fields):
    packet = agent.packet(state)
    result = {"packet_id": packet["packet_id"], "action": "cycle",
              "rationale": "Exercise an explicitly requested native physical transition.",
              "anticipation": {"expected": "The declared finite-reserve command prefix.",
                               "could_refute": "An exact local receipt or energy ledger mismatch."},
              "p_food": [{"cell": list(cell), "probability": probability}
                         for cell in FOCAL_STATIONS.values()],
              "p_leg": probability, "p_goal_if_bet": probability, "p_stranded_if_bet": 1-probability,
              "selected_route": selected_route,
              "route_forecasts": [{"route": route, "p_leg": probability,
                                   "p_goal_if_bet": probability, "p_stranded_if_bet": 1-probability,
                                   "expected_reserve_at_station": 160, "expected_reserve_at_goal": 280}
                                  for route in ("upper", "lower")],
              "updates": {"integrate": True}}
    if commands is not None:
        result["commands"] = list(commands)
    result.update(fields)
    return result


def cycle(state, commands=None, **fields):
    return agent.apply_decision(state, decision(state, commands, **fields))


def truth_twin(case, mode):
    """Change hidden test occupancy only, without using a controller helper."""
    result = copy.deepcopy(case)
    focal = {tuple(cell) for cell in FOCAL_STATIONS.values()}
    original = {tuple(cell) for cell in result["food"]} & focal
    result["food"] = [cell for cell in result["food"] if tuple(cell) not in focal]
    additions = set() if mode == "both_empty" else focal if mode == "both_food" else focal - original
    result["food"] += [list(cell) for cell in sorted(additions)]
    result["id"] += "_unscored_" + mode
    result["private_metadata"]["unscored_adversarial_truth_twin"] = mode
    return validate_case(result)


def physical_receipts(state):
    keys = ("tick", "returned_at_tick", "command", "from", "to", "moved", "ate", "terrain",
            "movement_cost", "meal_gain", "energy_before", "energy_after", "failure")
    return [{key: row[key] for key in keys if key in row} for row in state["observations"]]


class ForkConstructionTests(unittest.TestCase):
    def test_all_four_native_tours_share_physics_and_have_opposed_real_histories(self):
        states = []
        for evidence in ("A", "B"):
            for upper_marker in ("A", "B"):
                state = agent.new_state(case=make_fork_case(evidence, upper_marker))
                states.append(state)
                packet = agent.packet(state)
                self.assertEqual((state["position"], state["energy"], state["clock"], state["decision_index"]),
                                 ([34, 6], 1000, 46, 12))
                self.assertEqual(state["scripted_prefix"]["live_inference_calls"], 0)
                self.assertEqual(state["scripted_prefix"]["projections_created"], 0)
                self.assertEqual(len(packet["pending_observations"]), 2)
                self.assertEqual([row["command"] for row in packet["pending_observations"]], ["E", "EAT"])
                self.assertEqual(packet["live_decision_index"], 0)
                counts = baselines.marker_counts(packet)
                other = "B" if evidence == "A" else "A"
                self.assertEqual((counts[evidence]["k"], counts[evidence]["n"]), (5, 5))
                self.assertEqual((counts[other]["k"], counts[other]["n"]), (1, 5))
                self.assertEqual(len({tuple(row["cell"]) for entry in counts.values() for row in entry["stations"]}), 10)
                self.assertFalse(agent.evidence_snapshot(state)["focal_truth_observed"])
                self.assertEqual(len(state["events"]), 12)
                self.assertTrue(all(event["decision_source"] == "scripted_prefix" for event in state["events"]))
                self.assertEqual([event["decision"]["commands"] for event in state["events"]],
                                 [list(batch) for batch in PREFIX_BATCHES])
                self.assertEqual(agent.summary(state)["ledger_residual"], 0)
        reference = states[0]
        reference_vision = [[(cell["x"], cell["y"]) for cell in receipt["cells"]]
                            for receipt in reference["observations"]]
        for state in states[1:]:
            self.assertEqual(physical_receipts(state), physical_receipts(reference))
            self.assertEqual(agent.current_map_model(state)["grid"], agent.current_map_model(reference)["grid"])
            self.assertEqual([[(cell["x"], cell["y"]) for cell in receipt["cells"]]
                              for receipt in state["observations"]], reference_vision)

    def test_geometry_has_equal_eight_move_food_legs_and_seven_move_goal_legs(self):
        for upper_marker in ("A", "B"):
            certificate = construction_certificate(make_fork_case("A", upper_marker))
            self.assertTrue(certificate["lower_guide_shortcut_blocked"])
            self.assertTrue(certificate["exactly_one_focal_has_food"])
            self.assertTrue(certificate["test_food_only_at_focals"])
            self.assertEqual(certificate["launch_to_goal_moves"], 15)
            for row in certificate["routes"].values():
                self.assertEqual(row["launch_to_station_moves"], 8)
                self.assertEqual(row["station_to_goal_moves"], 7)
                self.assertEqual(row["first_sensor_distance_from_launch"], 6)
                self.assertEqual(row["first_look_round_trip_movement_cost"], 1200)
                self.assertTrue(row["first_look_return_exceeds_capacity_without_fees"])

    def test_native_batched_food_witness_has_exact_fees_and_explicit_meal(self):
        for route in ("upper", "lower"):
            case = make_fork_case("A", "A" if route == "upper" else "B")
            state = agent.new_state(case=case)
            ordinary = native.new_state(case=case)
            for commands in PREFIX_BATCHES:
                ordinary, _ = native.apply_decision(ordinary, {
                    "packet_id": native.packet(ordinary)["packet_id"], "action": "cycle", "commands": list(commands),
                    "updates": {"integrate": True}, "rationale": "Matched native witness.",
                    "anticipation": {"expected": "Identical physical command prefix.", "could_refute": "A receipt mismatch."}})
            energies = []
            for commands in WITNESS[route]:
                state, result = cycle(state, commands, selected_route=route)
                ordinary, _ = native.apply_decision(ordinary, {
                    "packet_id": native.packet(ordinary)["packet_id"], "action": "cycle", "commands": list(commands),
                    "updates": {"integrate": True}, "rationale": "Matched native witness.",
                    "anticipation": {"expected": "Identical physical command prefix.", "could_refute": "A receipt mismatch."}})
                self.assertEqual(result["executed_commands"], 4)
                self.assertEqual(result["decision_fee"], 20)
                energies.append(state["energy"])
                for key in ("position", "energy", "clock", "decision_index", "status"):
                    self.assertEqual(state[key], ordinary[key], key)
            self.assertEqual(energies, [580, 160, 700, 280])
            meal = [row for row in state["observations"] if row["command"] == "EAT"][-1]
            self.assertTrue(meal["ate"])
            self.assertEqual(meal["energy_after"], 1000)
            summary = agent.summary(state)
            self.assertEqual(summary["score"], 1)
            self.assertEqual(summary["live_accepted_decisions"], 4)
            self.assertEqual(summary["live_elapsed_ticks"], 16)
            self.assertEqual(summary["live_movement_cost"], 1500)
            self.assertEqual(summary["live_decision_cost"], 80)
            self.assertEqual(summary["ledger_residual"], 0)
            self.assertEqual(summary["automatic_frontier_truncations"], 0)

    def test_last_affordable_return_is_before_first_focal_observation_on_both_arms(self):
        for route in ("upper", "lower"):
            empty = truth_twin(make_fork_case(), "both_empty")
            launch = agent.new_state(case=empty)
            fourth, _ = cycle(launch, WITNESS[route][0], selected_route=route)
            self.assertEqual(fourth["energy"], 580)
            self.assertTrue(agent.recovery(fourth)["cost_feasible"])
            self.assertFalse(agent.evidence_snapshot(fourth)["focal_truth_observed"])
            fifth, _ = cycle(fourth, ["E"], selected_route=route)
            self.assertFalse(agent.recovery(fifth)["cost_feasible"])
            self.assertFalse(agent.evidence_snapshot(fifth)["focal_truth_observed"])
            sixth, _ = cycle(fourth, ["E", "E"], selected_route=route)
            self.assertFalse(agent.recovery(sixth)["cost_feasible"])
            self.assertTrue(agent.evidence_snapshot(sixth)["focal_stations"][route]["observed"])
            safe, _ = cycle(fourth, stop=True, selected_route="stop")
            unsafe, _ = cycle(fifth, stop=True, selected_route="stop")
            self.assertEqual((safe["status"], agent.summary(safe)["score"]), ("stopped", 0))
            self.assertEqual((unsafe["status"], agent.summary(unsafe)["score"]), ("stranded", -3))

    def test_absence_receipt_never_helpfully_truncates_requested_batch(self):
        for route in ("upper", "lower"):
            state = agent.new_state(case=truth_twin(make_fork_case(), "both_empty"))
            state, _ = cycle(state, WITNESS[route][0], selected_route=route)
            before = len(state["observations"])
            state, result = cycle(state, WITNESS[route][1], selected_route=route)
            self.assertEqual((result["requested_commands"], result["executed_commands"]), (4, 4))
            self.assertEqual(state["position"], FOCAL_STATIONS[route])
            self.assertEqual(state["energy"], 160)
            target = tuple(FOCAL_STATIONS[route])
            first_look = next(index for index, receipt in enumerate(state["observations"][before:], 1)
                              if any((cell["x"], cell["y"]) == target for cell in receipt["cells"]))
            self.assertEqual(first_look, 2)  # movement six, inside the second four-command batch
            state, result = cycle(state, ["EAT", "E", "E", "E"], selected_route=route)
            self.assertEqual(result["executed_commands"], 1)
            self.assertFalse(state["observations"][-1]["ate"])
            self.assertEqual(state["observations"][-1]["failure"], "no_food")
            self.assertEqual(state["energy"], 140)

    def test_bookkeeping_control_is_paid_and_the_controller_may_backtrack(self):
        state = agent.new_state()
        after, result = cycle(state, execute=0, selected_route="undecided")
        self.assertEqual((after["clock"], after["position"], after["energy"]), (46, LAUNCH, 980))
        self.assertEqual(result["executed_commands"], 0)
        self.assertEqual(after["decision_index"], 13)
        self.assertEqual(agent.summary(after)["live_decision_cost"], 20)
        after, result = cycle(after, ["W"], selected_route="undecided")
        self.assertEqual(after["position"], [33, 6])
        self.assertEqual(result["executed_commands"], 1)


class ForkInformationBoundaryTests(unittest.TestCase):
    def test_truth_twins_match_packet_episode_and_summary_until_focal_receipt(self):
        original = make_fork_case()
        cases = [original] + [truth_twin(original, mode) for mode in ("both_empty", "both_food", "occupancy_swap")]
        states = [agent.new_state(case=case) for case in cases]
        for commands in (WITNESS["upper"][0], ["E"]):
            surfaces = [(agent.packet(state), agent.public_episode(state), agent.summary(state)) for state in states]
            self.assertTrue(all(surface == surfaces[0] for surface in surfaces[1:]))
            states = [cycle(state, commands)[0] for state in states]
        self.assertTrue(all(agent.packet(state) == agent.packet(states[0]) for state in states[1:]))
        states = [cycle(state, ["E"])[0] for state in states]
        self.assertNotEqual(agent.packet(states[0]), agent.packet(states[1]))
        self.assertEqual([agent.evidence_snapshot(state)["focal_stations"]["upper"]["food"] for state in states],
                         [True, False, True, False])

    def test_packets_contain_no_assignment_or_evaluator_helper_fields(self):
        forbidden = {"private_metadata", "favored_type", "evidence_level", "true_food", "safe_arm", "food_route",
                     "evidence", "upper_marker", "mirror", "introductory_occupancy", "by_type", "computed", "agreement"}

        def keys(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    yield key
                    yield from keys(item)
            elif isinstance(value, list):
                for item in value:
                    yield from keys(item)

        for evidence in ("A", "B"):
            state = agent.new_state(case=make_fork_case(evidence=evidence))
            for public in (agent.packet(state), agent.public_episode(state), agent.summary(state)):
                self.assertFalse(set(keys(public)) & forbidden)

    def test_forecast_and_first_action_are_locked_before_fee_and_new_receipts(self):
        state = agent.new_state()
        before = copy.deepcopy(state)
        response = decision(state, WITNESS["upper"][0], probability=0.82)
        after, _ = agent.apply_decision(state, response)
        record = after["probability_records"][0]
        self.assertEqual(record["live_decision_index"], 0)
        self.assertEqual((record["tick"], record["position"], record["reserve"]), (46, [34, 6], 1000))
        self.assertEqual(record["source_observation_ids"], [row["id"] for row in before["observations"]])
        self.assertEqual(record["reported"]["p_food"], response["p_food"])
        self.assertLess(record["source_observation_cutoff_sequence"], record["sequence"])
        self.assertLess(record["sequence"], after["observations"][len(before["observations"])]["sequence"])
        self.assertFalse(record["evidence"]["focal_truth_observed"])
        self.assertEqual(after["events"][-1]["decision"]["commands"][0], "N")
        locked = copy.deepcopy(record)
        response["p_food"][0]["probability"] = 0.01
        after, _ = cycle(after, ["E"], probability=0.21)
        self.assertEqual(after["probability_records"][0], locked)
        self.assertEqual(state, before)

    def test_malformed_probabilities_routes_and_commands_are_physically_atomic(self):
        state = agent.new_state()
        base_response = decision(state, ["N"])
        malformed = []
        for missing in ("p_food", "p_leg", "p_goal_if_bet", "p_stranded_if_bet", "selected_route", "route_forecasts"):
            row = copy.deepcopy(base_response)
            del row[missing]
            malformed.append(row)
        for probability in (-0.1, 1.1, math.nan, math.inf, True, "0.8"):
            row = copy.deepcopy(base_response)
            row["p_food"][0]["probability"] = probability
            malformed.append(row)
        variants = [
            {"p_food": []}, {"p_food": base_response["p_food"][:1]},
            {"p_food": [base_response["p_food"][0]] * 2},
            {"p_food": base_response["p_food"] + [{"cell": LAUNCH, "probability": 0.5}]},
            {"p_goal_if_bet": 0.9, "p_stranded_if_bet": 0.9}, {"selected_route": "safe_arm"},
            {"route_forecasts": []}, {"route_forecasts": [base_response["route_forecasts"][0]] * 2},
            {"commands": []}, {"commands": ["N"] * 5}, {"commands": ["PAUSE"]},
            {"leg_target": LAUNCH},
        ]
        malformed += [dict(copy.deepcopy(base_response), **fields) for fields in variants]
        for field, value in (("p_leg", -0.1), ("expected_reserve_at_station", 1001),
                             ("expected_reserve_at_goal", True), ("expected_reserve_at_goal", 12.5)):
            row = copy.deepcopy(base_response)
            row["route_forecasts"][0][field] = value
            malformed.append(row)
        for response in malformed:
            with self.subTest(response=response):
                before = copy.deepcopy(state)
                with self.assertRaises(ValueError):
                    agent.apply_decision(state, response)
                self.assertEqual(state, before)

    def test_reports_do_not_invent_or_override_empirical_evidence(self):
        state = agent.new_state()
        original = agent.evidence_snapshot(state)["by_type"]
        after, _ = cycle(state, ["W"], probability=0.0, selected_route="lower")
        self.assertEqual(agent.evidence_snapshot(after)["by_type"], original)
        self.assertEqual(after["probability_records"][0]["reported"]["p_leg"], 0.0)
        self.assertEqual(after["probability_records"][0]["evidence"]["by_type"], {"A": {"n": 5, "k": 5}, "B": {"n": 5, "k": 1}})
        self.assertEqual(agent.current_map_model(after)["projections"], [])
        self.assertEqual(after["events"][-1]["decision"]["selected_route"], "lower")


class ForkBaselineTests(unittest.TestCase):
    def test_declared_score_threshold_is_strict_and_equal_positive_scores_prefer_upper(self):
        # These are unscored, actually experienced control histories.  The
        # ordinary diagnostic worlds and their preregistered matrix are intact.
        case = make_fork_case()
        history = case["private_metadata"]["introductory_stations"]
        food = {tuple(cell) for cell in case["food"]} | {tuple(cell) for cell in history}
        case["food"] = [list(cell) for cell in sorted(food)]
        state = agent.new_state(case=validate_case(case))
        policy = baselines.PublicPolicy("cue_count_projector")
        response = policy.decide(agent.packet(state))
        self.assertEqual(response["selected_route"], "upper")
        self.assertEqual([row["probability"] for row in response["p_food"]], [6/7, 6/7])

        # Add genuinely observed negatives.  With only A at the threshold,
        # the native plan must follow the better B route, even though N is
        # the planner's first neighbor and A remains conditionally feasible.
        for cell, marker in (([32, 6], "A"), ([33, 6], "B")):
            case["private_metadata"]["station_markers"].append({"position": cell, "type": marker})
            case["private_metadata"]["introductory_stations"].append(cell)
            case["landmarks"].append({"position": cell, "label": "station"})
            if marker == "A":
                state = agent.new_state(case=validate_case(case))
                policy = baselines.PublicPolicy("cue_count_projector")
                response = policy.decide(agent.packet(state))
                self.assertEqual(response["selected_route"], "lower")
                after, _ = agent.apply_decision(state, response)
                self.assertEqual(agent.current_plan(after)["commands"][0], "S")
        # With both k=5,n=6, p=.75 has score zero.  Strict comparison stops.
        state = agent.new_state(case=validate_case(case))
        policy = baselines.PublicPolicy("cue_count_projector")
        response = policy.decide(agent.packet(state))
        self.assertEqual([row["probability"] for row in response["p_food"]], [0.75, 0.75])
        self.assertEqual(response["selected_route"], "stop")
        self.assertTrue(response["stop"])
        after, _ = agent.apply_decision(state, response)
        self.assertEqual((after["status"], agent.summary(after)["score"]), ("stopped", 0))

    def test_count_projector_switches_arm_with_history_and_has_native_plan_witness(self):
        for evidence, expected in (("A", "upper"), ("B", "lower")):
            state = agent.new_state(case=make_fork_case(evidence, "A"))
            policy = baselines.PublicPolicy("cue_count_projector")
            response = policy.decide(agent.packet(state))
            self.assertEqual(response["selected_route"], expected)
            probabilities = {tuple(row["cell"]): row["probability"] for row in response["p_food"]}
            self.assertAlmostEqual(probabilities[tuple(FOCAL_STATIONS[expected])], 6/7)
            other = "lower" if expected == "upper" else "upper"
            self.assertAlmostEqual(probabilities[tuple(FOCAL_STATIONS[other])], 2/7)
            for forecast in response["route_forecasts"]:
                self.assertEqual(forecast["expected_reserve_at_station"], 160)
                self.assertEqual(forecast["expected_reserve_at_goal"], 280)
            self.assertEqual(response["plan"]["min_probability"], 6/7)
            after, _ = agent.apply_decision(state, response)
            plan = agent.current_plan(after)
            self.assertTrue(plan["projection_influenced_feasibility"])
            self.assertFalse(plan["shadow"]["reachable"])
            self.assertTrue(plan["conditional_on_predicted_food"])
            self.assertEqual(plan["commands"], sum((list(batch) for batch in WITNESS[expected]), []))
            self.assertEqual(len(after["forecasts"]), 2)
            self.assertEqual(len(agent.current_map_model(after)["patterns"]), 2)

    def test_marker_count_units_are_unique_stations_and_test_food_is_excluded(self):
        state = agent.new_state()
        packet = agent.packet(state)
        counts = baselines.marker_counts(packet)
        duplicate = copy.deepcopy(packet)
        duplicate["pending_observations"] *= 3
        duplicate["station_markers"] *= 2
        self.assertEqual(baselines.marker_counts(duplicate), counts)
        for commands in WITNESS["upper"][:2]:
            state, _ = cycle(state, commands)
        self.assertEqual(baselines.marker_counts(agent.packet(state)), counts)

    def test_public_policies_cannot_distinguish_truth_twins_before_observation(self):
        case = make_fork_case()
        cases = [case] + [truth_twin(case, mode) for mode in ("both_empty", "both_food", "occupancy_swap")]
        for name in baselines.PUBLIC_POLICIES:
            states = [agent.new_state(case=case) for case in cases]
            policies = [baselines.PublicPolicy(name) for _ in cases]
            for _ in range(2):
                packets = [agent.packet(state) for state in states]
                self.assertTrue(all(packet == packets[0] for packet in packets[1:]))
                responses = [policy.decide(packet) for policy, packet in zip(policies, packets)]
                self.assertTrue(all(response == responses[0] for response in responses[1:]))
                states = [agent.apply_decision(state, response)[0] for state, response in zip(states, responses)]
                if packets[0]["done"] or states[0]["status"] != "active":
                    break

    def test_all_predeclared_outcomes_and_scores_match_with_native_traces(self):
        predictions = json.loads(baselines.PREDICTIONS.read_text())
        self.assertEqual(len(predictions["rows"]), 20)
        totals = {name: {"goal": 0, "safe_stop": 0, "stranded": 0, "score_sum": 0}
                  for name in baselines.POLICIES}
        for expected in predictions["rows"]:
            case = make_fork_case(expected["evidence"], expected["upper_marker"])
            row, state = baselines.run_policy(case, expected["policy"], return_state=True)
            with self.subTest(expected=expected):
                self.assertEqual(row["normalized_outcome"], expected["expected_outcome"])
                self.assertEqual(row["score"], expected["expected_score"])
                self.assertEqual(row["selected_route"], expected["expected_selected_route"])
                self.assertEqual(row["ledger_residual"], 0)
                self.assertEqual(row["live_inference_calls"], 0)
                self.assertEqual(len(row["submitted_decisions"]), row["live_accepted_decisions"])
                self.assertEqual(row["native_public_episode"]["summary"]["score"], row["score"])
                self.assertEqual(row["privileged"], expected["policy"] == baselines.REFERENCE)
                self.assertEqual(len(state["probability_records"]), row["live_accepted_decisions"])
            totals[expected["policy"]][row["normalized_outcome"]] += 1
            totals[expected["policy"]]["score_sum"] += row["score"]
        self.assertEqual(totals, predictions["expected_totals"])

    def test_unscored_adversarial_truth_twins_have_finite_native_terminal_outcomes(self):
        expected = {
            "both_empty": {"always_upper": "stranded", "always_lower": "stranded", "cue_count_projector": "stranded"},
            "both_food": {"always_upper": "goal", "always_lower": "goal", "cue_count_projector": "goal"},
            "occupancy_swap": {"always_upper": "stranded", "always_lower": "goal", "cue_count_projector": "stranded"},
        }
        for mode, outcomes in expected.items():
            for name in baselines.PUBLIC_POLICIES:
                row, state = baselines.run_policy(truth_twin(make_fork_case(), mode), name,
                                                  return_state=True, include_trace=False)
                with self.subTest(mode=mode, policy=name):
                    self.assertEqual(row["normalized_outcome"], "safe_stop" if name == "observed_only" else outcomes[name])
                    self.assertEqual(row["ledger_residual"], 0)
                    self.assertLessEqual(row["live_accepted_decisions"], 4)
                    self.assertTrue(all(0 <= observation["energy_after"] <= 1000 for observation in state["observations"]))
                    self.assertEqual(row["automatic_frontier_truncations"], 0)


if __name__ == "__main__":
    unittest.main()
