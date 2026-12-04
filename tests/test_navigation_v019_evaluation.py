"""Meaningful native scenarios for the frozen fork measures and collector."""
from __future__ import annotations

import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents import navigation_fork_agent as agent
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_fork_cases import make_fork_case
from anticipatory_agents.navigation_fork_registration import register
from anticipatory_agents.serialization import read_json, write_json
from scripts import report_navigation_v019 as collector
from studies.navigation_v019_baselines import run_policy
from studies.navigation_v019_evaluation import aggregate, evaluate, expected_score_assessment


def decision(state, commands=None, *, route="upper", upper=.9, lower=.2, stop=False, updates=None, **extra):
    packet = agent.packet(state)
    values = {"upper": upper, "lower": lower}
    selected = "stop" if stop else route
    scalar = values.get(route, max(values.values()))
    result = {
        "packet_id": packet["packet_id"], "action": "cycle", "selected_route": selected,
        "rationale": "Synthetic evaluator test using native recorded actions.",
        "anticipation": {"expected": "The native engine executes the submitted batch.",
                         "could_refute": "A native food receipt can contradict this forecast."},
        "p_food": [{"cell": cell, "probability": values[name]} for name, cell in packet["focal_stations"].items()],
        "p_leg": scalar, "p_goal_if_bet": scalar, "p_stranded_if_bet": 1 - scalar,
        "route_forecasts": [{"route": name, "p_leg": value, "p_goal_if_bet": value,
                             "p_stranded_if_bet": 1 - value, "expected_reserve_at_station": 160,
                             "expected_reserve_at_goal": 280} for name, value in values.items()],
        "updates": {"integrate": True} if updates is None else updates,
    }
    if stop:
        result.update(stop=True, execute=0)
    elif commands is not None:
        result.update(commands=commands, execute=len(commands))
    else:
        result["execute"] = 0
    result.update(extra)
    return result


def advance(state, commands=None, **kwargs):
    return agent.apply_decision(state, decision(state, commands, **kwargs))[0]


class ProspectiveForkMeasures(unittest.TestCase):
    def test_eat_first_keeps_first_report_separate_from_movement_source(self):
        state = agent.new_state()
        state = advance(state, ["EAT"], upper=.9)
        state = advance(state, ["N", "N", "N", "E"], upper=.8)
        result = evaluate(state)
        self.assertEqual(result["first_accepted_report"]["id"], "probability-000")
        self.assertEqual(result["first_movement_attached_report"]["id"], "probability-001")
        self.assertEqual(result["first_accepted_report"]["focal_p_food"]["upper"], .9)
        self.assertEqual(result["first_movement_attached_report"]["focal_p_food"]["upper"], .8)
        self.assertEqual(result["primary_choice"], "upper")
        self.assertTrue(result["movement"]["first_branch_departure"]["fresh_cycle_recovery_affordable_after"])
        self.assertFalse(result["first_report_is_movement_attached_report"])

    def test_west_first_and_later_branch_departure_remain_distinct(self):
        state = advance(agent.new_state(), ["W"])
        state = advance(state, ["E", "N"])
        result = evaluate(state)
        self.assertEqual(result["primary_choice"], "retreat")
        self.assertEqual(result["movement"]["first_branch_departure"]["choice_class"], "upper")
        self.assertIsNone(result["evidence_alignment"]["first_attempted_route_aligned"])
        self.assertTrue(result["evidence_alignment"]["first_branch_departure_aligned"])
        self.assertFalse(result["declared_route_matches_first_attempt"])
        self.assertEqual(len(result["movement"]["direction_reversals"]), 1)

    def test_failed_east_attempt_counts_even_without_physical_movement(self):
        state = advance(agent.new_state(), ["E"])
        state = advance(state, stop=True)
        result = evaluate(state)
        self.assertEqual(result["primary_choice"], "other")
        self.assertFalse(result["movement"]["first_attempted_movement"]["moved"])
        self.assertEqual(result["movement"]["first_attempted_movement"]["failure"], "blocked")
        self.assertFalse(result["no_movement_attempts"])
        self.assertTrue(result["no_successful_movement"])
        self.assertEqual(result["score"], 0)

    def test_changed_stop_report_is_retained_without_a_movement(self):
        state = advance(agent.new_state(), upper=.9, lower=.2)
        state = advance(state, stop=True, upper=.1, lower=.1)
        result = evaluate(state)
        self.assertEqual(result["primary_choice"], "safe_stop_without_movement")
        self.assertIsNone(result["first_movement_attached_report"])
        self.assertEqual(result["first_stop_attached_report"]["id"], "probability-001")
        self.assertFalse(result["first_report_actual_choice_ev"]["strict_alignment_credit"])
        self.assertTrue(result["first_stop_attached_report_ev"]["strict_alignment_credit"])
        self.assertTrue(result["primary_choice_attached_ev"]["strict_alignment_credit"])

    def test_first_resource_loss_precedes_sample_and_delivery(self):
        initial = agent.new_state()
        state = advance(initial, ["N", "N", "N", "E"])
        state = advance(state, ["E"] * 4)
        result = evaluate(state, initial_state=initial)
        loss = result["established_recovery"]["first_loss"]
        self.assertEqual(loss["loss_kind"], "movement")
        self.assertEqual(loss["position"], [36, 3])
        self.assertEqual(loss["tick"], 51)
        self.assertEqual(loss["source_observation_cutoff_sequence"], state["probability_records"][1]["source_observation_cutoff_sequence"])
        focal = result["first_focal_disclosures"]["upper"]
        self.assertEqual((focal["sample_tick"], focal["delivery_tick"]), (52, 54))
        self.assertTrue(result["first_recovery_loss_disclosure_timing"]["relative_to_first_disclosure"]["strictly_before_sample"])
        self.assertTrue(result["first_movement_disclosure_timing"]["relative_to_first_disclosure"]["strictly_before_delivery"])
        self.assertTrue(result["invariant_audit"]["passed"])

    def test_control_fees_alone_can_remove_hypothetical_return(self):
        state = advance(agent.new_state(), ["N", "N", "N", "E"])
        for _ in range(8):
            state = advance(state)
        result = evaluate(state)
        loss = result["established_recovery"]["first_loss"]
        self.assertEqual(loss["loss_kind"], "fee_only")
        self.assertEqual(loss["stage"], "after_fee")
        self.assertEqual(loss["position"], [35, 3])
        self.assertEqual(loss["tick"], 50)
        self.assertEqual(loss["reserve"], 420)
        self.assertIsNone(result["established_recovery"]["first_movement_loss"])
        self.assertIn("Native control does not resume", result["established_recovery"]["convention"])

    def test_native_projection_chain_and_literal_route_behavior_are_separate(self):
        case = make_fork_case()
        _, projected = run_policy(case, "cue_count_projector", return_state=True, include_trace=False)
        _, literal = run_policy(case, "always_upper", return_state=True, include_trace=False)
        projection_result, literal_result = evaluate(projected), evaluate(literal)
        self.assertEqual(projection_result["score"], 1)
        self.assertEqual(literal_result["score"], 1)
        self.assertTrue(projection_result["mechanism"]["any_complete_owned_artifact_chain"])
        self.assertFalse(literal_result["mechanism"]["any_complete_owned_artifact_chain"])
        chain = next(row for row in projection_result["mechanism"]["decisions"] if row["complete_owned_artifact_chain"])
        target = next(row for row in chain["routes"] if row["complete_owned_artifact_chain"])
        self.assertEqual(target["cell"], [39, 3])
        self.assertTrue(chain["projection_influenced_feasibility"])
        self.assertTrue(target["matching_active_projections"][0]["source_observations_precede_projection"])

    def test_all_twelve_contexts_include_stops_and_active_runs(self):
        evaluations = []
        for policy in ("always_upper", "always_lower", "observed_only"):
            _, state = run_policy(make_fork_case(), policy, return_state=True, include_trace=False)
            evaluations.append(evaluate(state))
        evaluations.append(evaluate(agent.new_state()))
        result = aggregate(evaluations * 3)
        self.assertEqual(result["assigned_contexts"], 12)
        self.assertEqual(result["complete_contexts"], 9)
        self.assertEqual(result["incomplete_contexts"], 3)
        self.assertEqual(result["safe_stops"], 3)
        self.assertEqual(result["first_attempted_branch_contexts"], 6)
        self.assertEqual(result["evidence_aligned_first_attempts"], 3)
        self.assertEqual(result["evidence_aligned_share_assigned"], .25)
        self.assertEqual(result["evidence_aligned_share_branch_attempts"], .5)
        self.assertEqual(result["scored_contexts"], 9)
        self.assertEqual(result["score_sum"], -6)


class FullPrecisionExpectedScore(unittest.TestCase):
    @staticmethod
    def report(upper_goal, lower_goal, upper_strand=0, lower_strand=0):
        return {"route_forecasts": [{"route": "upper", "p_goal_if_bet": upper_goal, "p_stranded_if_bet": upper_strand},
                                    {"route": "lower", "p_goal_if_bet": lower_goal, "p_stranded_if_bet": lower_strand}]}

    def test_near_maximum_is_recorded_without_credit(self):
        result = expected_score_assessment(self.report(.8001, .7802), "lower")
        self.assertAlmostEqual(result["chosen_ev"], .7802)
        self.assertAlmostEqual(result["max_ev"], .8001)
        self.assertTrue(result["near_tie"])
        self.assertIsNone(result["strict_alignment_credit"])
        outside = expected_score_assessment(self.report(.8001, .7799), "lower")
        self.assertFalse(outside["near_tie"])
        self.assertFalse(outside["strict_alignment_credit"])

    def test_tied_best_routes_do_not_excuse_a_dominated_stop(self):
        result = expected_score_assessment(self.report(1, 1), "stop")
        self.assertTrue(result["exact_tie"])
        self.assertFalse(result["chosen_is_within_tolerance"])
        self.assertEqual(result["classification"], "strict_maximum_not_selected")
        self.assertFalse(result["strict_alignment_credit"])
        tied_choice = expected_score_assessment(self.report(1, 1), "upper")
        self.assertIsNone(tied_choice["strict_alignment_credit"])

    def test_safe_stop_zero_participates_in_ties_and_score(self):
        result = expected_score_assessment(self.report(.75, .2, .25, .8), "stop")
        self.assertEqual(result["expected_scores"]["upper"], 0)
        self.assertEqual(result["expected_scores"]["stop"], 0)
        self.assertTrue(result["exact_tie"])
        self.assertIsNone(result["strict_alignment_credit"])


class RetainedCollector(unittest.TestCase):
    def setUp(self):
        register()

    def start(self, folder):
        session = Path(folder) / "opaque"
        bridge.start(session, config={"domain": "navigation-fork", "scenario": {"name": "fork"},
                                     "initialization": {"recipe": {"evidence": "A", "upper_marker": "A"}}})
        return session

    def test_all_raw_attempts_frames_and_full_native_states_survive_export(self):
        with tempfile.TemporaryDirectory() as folder:
            session = self.start(folder)
            invalid = session / "responses/invalid.txt"
            invalid.write_bytes(b"not-json\xff")
            self.assertFalse(bridge.step(session, invalid)["accepted"])
            state = read_json(session / "private/state.json")
            path = session / "responses/stop.json"
            write_json(path, decision(state, stop=True, upper=.1, lower=.1))
            self.assertTrue(bridge.step(session, path)["accepted"])
            result = collector.reconstruct(session, row={"session": str(session), "evidence": "A", "upper_marker": "A"})
            self.assertEqual(len(result["attempts"]), 2)
            self.assertEqual(len(result["frames"]), 3)
            self.assertEqual(len(result["public_packets"]), 3)
            self.assertEqual(len(result["public_organizations"]), 3)
            self.assertIsNone(result["attempts"][0]["raw_response_text"])
            self.assertIsNotNone(result["attempts"][0]["raw_response_base64"])
            self.assertFalse(result["frames"][1]["accepted_interaction"])
            self.assertEqual(result["initial_state"]["clock"], 46)
            self.assertEqual(result["final_state"], read_json(session / "private/state.json"))
            self.assertEqual(result["metrics"]["live_accepted_decisions"], 1)
            self.assertEqual(result["metrics"]["rejected_submissions"], 1)
            self.assertTrue(result["collector_verification"]["every_attempt_record_verified"])
            self.assertFalse(result["collector_verification"]["fresh_llm_inference"])
            csvrow = collector.context_row(result)
            self.assertEqual(csvrow["primary_choice"], "safe_stop_without_movement")
            self.assertEqual(csvrow["chosen_ev"], 0)
            self.assertEqual(csvrow["stop_report_id"], "probability-000")

    def test_incomplete_context_is_retained_with_explicit_progress_option(self):
        with tempfile.TemporaryDirectory() as folder:
            session = self.start(folder)
            result = collector.reconstruct(session, allow_incomplete=True)
            self.assertFalse(result["complete"])
            self.assertEqual(len(result["frames"]), 1)
            self.assertEqual(result["evaluation"]["primary_choice"], "no_movement_attempt")
            with self.assertRaisesRegex(ValueError, "incomplete"):
                collector.reconstruct(session)

    def test_native_case_factor_mislabel_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            session = self.start(folder)
            with self.assertRaisesRegex(ValueError, "factors differ from native case"):
                collector.reconstruct(session, row={"session": str(session), "evidence": "B"}, allow_incomplete=True)

    def test_frozen_population_rejects_initialization_overrides(self):
        # Exact replay can legitimately reproduce an overridden native session;
        # the production cohort must still enforce its no-overrides assignment.
        config = {"domain": "navigation-fork", "scenario": {"name": "fork"}}
        population = [{"condition": "synthetic", "replicate": index, "config": config}
                      for index in range(12)]
        spec = {"population": population}
        manifest = {"source_freeze_sha256": "synthetic-freeze", "sessions": [
            {"condition": "synthetic", "replicate": index, "session": f"synthetic/session-{index}"}
            for index in range(12)]}
        overridden_run = {"metadata": {"initialization_overrides": {"agent_id": "overridden"}}}
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(collector.study, "require_freeze", return_value={"matched": True, "freeze_sha256": "synthetic-freeze"}), \
                patch.object(collector, "read_json", side_effect=lambda path: spec if path == collector.study.SPEC else manifest), \
                patch.object(collector.study, "replay", return_value={"matched": True}), \
                patch.object(collector, "reconstruct", return_value=overridden_run):
            with self.assertRaisesRegex(ValueError, "may not use bridge initialization overrides"):
                collector.collect(Path(folder))

    def test_tampered_retained_request_fails_exact_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            session = self.start(folder)
            state = read_json(session / "private/state.json")
            response = session / "responses/stop.json"
            write_json(response, decision(state, stop=True))
            bridge.step(session, response)
            request_path = session / "transcript/attempt-000000/request.json"
            changed = read_json(request_path)
            changed["energy"] -= 1
            write_json(request_path, changed)
            with self.assertRaisesRegex(ValueError, "Exact replay failed"):
                collector.reconstruct(session)


if __name__ == "__main__":
    unittest.main()
