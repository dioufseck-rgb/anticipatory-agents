"""Control verification on small synthetic fixtures, not the A/B benchmark."""

import copy
import unittest
from unittest.mock import patch

from anticipatory_agents import navigation_agent as agent
from anticipatory_agents.navigation_experiments import (
    STRATEGIES, _empty_work, _probe_choice, _rotation_from_displacement,
    run_baseline, run_baselines,
)
from anticipatory_agents.navigation_world import move


def fixture(scenario="clean", *, horizon=24):
    # The lower passage detours around [4,1]. At the change boundary the
    # common straight route has passed its junction, allowing the present-
    # state and future-aware references to have different optimal arrivals.
    return {
        "id": f"synthetic-controls-{scenario}", "layout": "synthetic-controls",
        "scenario": scenario,
        "grid": ["#########", "#.......#", "##.##.###", "##....###", "#########"],
        "start": [1, 1], "goal": [6, 1], "door_cell": [4, 1],
        "change_tick": 2, "horizon": horizon,
    }


class NavigationExperimentTests(unittest.TestCase):
    def test_declared_order_common_clean_arrival_and_work_accounting(self):
        records = run_baselines(fixture())
        self.assertEqual(tuple(r["strategy"] for r in records), STRATEGIES)
        for record in records:
            with self.subTest(strategy=record["strategy"]):
                result = record["summary"]
                self.assertTrue(result["completed"])
                self.assertTrue(result["success"])
                self.assertEqual(result["arrival_tick"], 5)
                self.assertEqual(result["plan_installations"], 1)
                self.assertEqual(result["diagnostics_used"], 0)
                self.assertEqual(result["model_revision_operations"], 0)
                self.assertEqual(result["failed_moves"], 0)
                self.assertEqual(result["elapsed_ticks"], len(record["episode"]["observations"]))
                self.assertEqual(record["workcounts"]["planner_expanded_nodes"], result["planner_expanded_nodes"])
                self.assertEqual(record["workcounts"]["llm_calls"], 0)
                self.assertTrue(record["information_scope"])
                self.assertTrue(record["algorithm_assumptions"])

    def test_fixed_models_replan_but_never_repair_models(self):
        record = run_baseline(fixture("closure"), "fixed_models_replan")
        result, episode = record["summary"], record["episode"]
        self.assertFalse(result["success"])
        self.assertEqual(result["elapsed_ticks"], 24)
        self.assertEqual(result["plan_installations"], 6)
        self.assertEqual(result["diagnostics_used"], 0)
        self.assertEqual(result["model_revision_operations"], 0)
        self.assertEqual(len(episode["map_models"]), 1)
        self.assertEqual(len(episode["execution_models"]), 1)
        self.assertTrue(all(p["dependencies"]["map_model_id"] == "map-000" for p in episode["plans"]))
        self.assertTrue(all(p["dependencies"]["quarter_turns"] == 0 for p in episode["plans"]))

    def test_map_repair_adopts_only_scanned_cells_and_holds_rotation(self):
        record = run_baseline(fixture("closure"), "map_repair_only")
        result, episode = record["summary"], record["episode"]
        self.assertTrue(result["success"])
        self.assertEqual(result["arrival_tick"], 13)
        self.assertEqual(result["diagnostics_used"], 1)
        self.assertEqual(result["probes"], 0)
        self.assertEqual(result["execution_model_changes"], 0)
        self.assertEqual([m["quarter_turns"] for m in episode["execution_models"]], [0])
        scans = {scan["id"]: scan for scan in episode["scans"]}
        revisions = [event["decision"] for event in episode["events"]
                     if event["decision"]["action"] == "revise_models"]
        self.assertEqual(len(revisions), 1)
        for revision in revisions:
            self.assertNotIn("quarter_turns", revision)
            scan = scans[revision["evidence_ids"][0]]
            for change in revision["map_changes"]:
                self.assertIn(change, scan["cells"])
        self.assertEqual(revisions[0]["map_changes"], [{"x": 4, "y": 1, "blocked": True}])

    def test_joint_rotation_uses_informative_probe_and_explicit_replan(self):
        record = run_baseline(fixture("rotation"), "joint_adaptive")
        result, episode = record["summary"], record["episode"]
        self.assertTrue(result["success"])
        self.assertEqual(result["arrival_tick"], 7)
        self.assertEqual(result["map_scans"], 1)
        self.assertEqual(result["probes"], 1)
        self.assertTrue(result["final_execution_model_correct"])
        reset = next(item for item in record["controller_log"] if item["kind"] == "candidate_reset")
        self.assertEqual(reset["initial_candidates"], [0, 1, 2, 3])
        self.assertEqual(reset["compatible_candidates"], [1, 3])
        probe = next(item for item in record["controller_log"] if item["kind"] == "probe_result")
        self.assertEqual(probe["selected_command"], "N")
        self.assertEqual(probe["candidates_after"], [1])
        revised = next(i for i, event in enumerate(episode["events"])
                       if event["decision"].get("quarter_turns") == 1)
        self.assertEqual(episode["events"][revised + 1]["decision"]["action"], "replan")
        self.assertEqual(episode["plans"][-1]["start_position"], [4, 1])
        self.assertEqual(episode["plans"][-1]["dependencies"]["quarter_turns"], 1)

    def test_joint_both_resets_candidates_and_uses_only_public_decision_information(self):
        case = fixture("both")
        before = copy.deepcopy(case)
        # These names are privileged reference entry points, never ordinary
        # decision inputs. Evaluator scoring is separate in navigation_agent.
        with patch("anticipatory_agents.navigation_experiments.actual_grid", side_effect=AssertionError("private map read")), \
                patch("anticipatory_agents.navigation_experiments.actual_rotation", side_effect=AssertionError("private rotation read")):
            record = run_baseline(case, "joint_adaptive")
        self.assertEqual(case, before)
        result = record["summary"]
        self.assertTrue(result["success"])
        self.assertEqual(result["arrival_tick"], 17)
        self.assertEqual(result["diagnostics_used"], 4)
        self.assertEqual(result["map_scans"], 2)
        self.assertEqual(result["probes"], 2)
        self.assertEqual(result["plan_installations"], 3)
        self.assertEqual(result["model_revision_operations"], 2)
        resets = [item for item in record["controller_log"] if item["kind"] == "candidate_reset"]
        self.assertEqual([item["initial_candidates"] for item in resets], [[0, 1, 2, 3]] * 2)
        self.assertIn(0, resets[0]["compatible_candidates"])
        self.assertNotIn(0, resets[1]["compatible_candidates"])
        self.assertTrue(any(item["kind"] == "retain_current_rotation" for item in record["controller_log"]))
        probes = [item for item in record["controller_log"] if item["kind"] == "probe_result"]
        self.assertEqual([item["selected_command"] for item in probes], ["N", "E"])
        self.assertEqual([item["candidates_after"] for item in probes], [[1, 2], [1]])
        for obs in record["episode"]["observations"]:
            self.assertNotIn("attempted_direction", obs)
            self.assertNotIn("attempted_target", obs)
        self.assertGreater(record["workcounts"]["candidate_endpoint_predictions"], 0)

    def test_successful_unexpected_move_identifies_rotation_without_a_diagnostic(self):
        case = fixture("rotation")
        case["grid"][2] = "#.......#"
        record = run_baseline(case, "joint_adaptive")
        self.assertTrue(record["summary"]["success"])
        self.assertEqual(record["summary"]["diagnostics_used"], 0)
        self.assertEqual(record["summary"]["execution_model_changes"], 1)
        inferred = next(item for item in record["controller_log"] if item["kind"] == "rotation_from_displacement")
        self.assertEqual(inferred["candidates"], [1])
        self.assertEqual(inferred["evidence_id"], "observation-002")

    def test_exhausted_budgets_do_not_enable_free_repairs(self):
        for budget in ({"diagnostic_budget": 0}, {"plan_budget": 1}, {"revision_budget": 0}):
            with self.subTest(budget=budget):
                record = run_baseline(fixture("both", horizon=12), "joint_adaptive", **budget)
                result = record["summary"]
                self.assertTrue(result["completed"])
                self.assertEqual(result["diagnostics_used"], 0)
                self.assertEqual(result["model_revision_operations"], 0)
                self.assertEqual(result["execution_model_changes"], 0)
                self.assertLessEqual(result["plan_installations"], budget.get("plan_budget", 6))
        ambiguous = run_baseline(fixture("both"), "joint_adaptive", diagnostic_budget=3)
        self.assertEqual(ambiguous["summary"]["diagnostics_used"], 3)
        self.assertEqual(ambiguous["summary"]["execution_model_changes"], 0)
        self.assertTrue(any(item["kind"] == "rotation_unresolved" and item["candidates"] == [1, 2]
                            for item in ambiguous["controller_log"]))

    def test_ordinary_decisions_replay_through_the_same_runtime(self):
        case = fixture("rotation")
        record = run_baseline(case, "joint_adaptive")
        state = agent.new_state(case, agent_id="baseline-joint_adaptive")
        for event in record["episode"]["events"]:
            state, result = agent.apply_decision(state, event["decision"])
            self.assertEqual(result, event["result"])
        self.assertEqual(agent.public_episode(state), record["episode"])
        self.assertEqual(agent.summary(state, evaluator=True), record["summary"])

    def test_current_state_reads_are_free_but_revisions_and_replanning_are_explicit(self):
        record = run_baseline(fixture("both"), "current_state_reference")
        result = record["summary"]
        self.assertTrue(result["success"])
        self.assertEqual(result["arrival_tick"], 11)
        self.assertEqual(result["diagnostics_used"], 0)
        self.assertEqual(result["plan_installations"], 2)
        self.assertEqual(result["model_revision_operations"], 1)
        self.assertEqual(record["workcounts"]["current_state_information_reads"], result["elapsed_ticks"])
        revision = next(event["decision"] for event in record["episode"]["events"]
                        if event["decision"]["action"] == "revise_models")
        self.assertEqual(revision["quarter_turns"], 1)
        self.assertEqual(revision["map_changes"], [{"x": 4, "y": 1, "blocked": True}])
        self.assertEqual(revision["confidence"], "provisional")
        self.assertEqual(revision["evidence_ids"], [])
        self.assertIn("Privileged", record["information_scope"])

    def test_hindsight_avoids_future_dead_end_and_replays_independently(self):
        case = fixture("both")
        with patch("anticipatory_agents.navigation_experiments.agent.new_state", side_effect=AssertionError("unused ordinary planner")), \
                patch("anticipatory_agents.navigation_experiments.move", wraps=move) as physical_replay:
            record = run_baseline(case, "hindsight_optimal")
        result, plan = record["summary"], record["episode"]["plans"][0]
        self.assertTrue(result["success"])
        self.assertEqual(result["arrival_tick"], 9)
        self.assertEqual(result["optimal_arrival_tick"], 9)
        self.assertTrue(result["independent_replay_matched"])
        self.assertEqual(physical_replay.call_count, 9)
        self.assertEqual(plan["world_path"][1:3], [[2, 1], [2, 2]])
        self.assertNotIn([4, 1], plan["world_path"])
        position = case["start"]
        for tick, command in enumerate(plan["commands"]):
            position = move(case, position, command, tick)["to"]
            self.assertEqual(position, plan["predicted_positions"][tick])
        self.assertEqual(position, case["goal"])
        self.assertEqual(record["workcounts"]["future_grid_reads"], case["horizon"] + 1)
        self.assertEqual(record["workcounts"]["future_rotation_reads"], case["horizon"])
        self.assertGreater(record["workcounts"]["search_transition_evaluations"], 9)
        self.assertIsNone(result["final_execution_model_correct"])
        self.assertEqual(record["controller_log"][0]["command_order"], ["N", "E", "S", "W", "WAIT"])

    def test_hindsight_unreachable_horizon_is_a_completed_failure_with_wait_replay(self):
        record = run_baseline(fixture(horizon=4), "hindsight_optimal")
        result = record["summary"]
        self.assertFalse(result["success"])
        self.assertTrue(result["completed"])
        self.assertIsNone(result["optimal_arrival_tick"])
        self.assertEqual(result["elapsed_ticks"], 4)
        self.assertEqual(result["idle_ticks"], 4)
        self.assertEqual(result["final_position"], [1, 1])
        self.assertEqual(record["workcounts"]["independent_replay_steps"], 4)

    def test_probe_choice_uses_owned_map_and_declared_tie_order(self):
        work = _empty_work()
        owned = ["#####", "#...#", "#####"]
        chosen, alternatives = _probe_choice(owned, [2, 1], [1, 3], work)
        self.assertEqual(chosen["command"], "N")
        self.assertEqual(chosen["predicted_endpoints"], [
            {"quarter_turns": 1, "position": [3, 1]},
            {"quarter_turns": 3, "position": [1, 1]},
        ])
        self.assertEqual([a["distinct_endpoints"] for a in alternatives], [2, 1, 2, 1])
        self.assertEqual(work["candidate_endpoint_predictions"], 8)
        for turns, position in enumerate(([2, 1], [1, 2], [0, 1], [1, 0])):
            observation = {"command": "E", "from": [1, 1], "to": position}
            self.assertEqual(_rotation_from_displacement(observation), turns)
        self.assertIsNone(_rotation_from_displacement({"command": "E", "from": [1, 1], "to": [1, 1]}))

    def test_unknown_strategy_rejected(self):
        with self.assertRaises(ValueError):
            run_baseline(fixture(), "clairvoyant_ordinary_controller")


if __name__ == "__main__":
    unittest.main()
