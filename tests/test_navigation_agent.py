"""Agent invariants on synthetic fixtures and declared-map prefixes only."""

import copy
import unittest
from unittest.mock import patch

from anticipatory_agents.navigation_agent import (
    new_state, packet, apply_decision, installed_plan, current_map_model,
    current_execution_model, summary, evaluate_predictions,
)
from anticipatory_agents.navigation_planner import plan_route


def fixture(**updates):
    value = {"id": "synthetic-agent", "layout": "synthetic", "scenario": "clean",
             "grid": ["#########", "#.......#", "#.#####.#", "#.......#", "#########"],
             "start": [1, 1], "goal": [7, 1], "door_cell": [4, 1],
             "change_tick": 2, "horizon": 24}
    value.update(updates)
    return value


def act(state, action, **fields):
    return apply_decision(state, {"packet_id": packet(state)["packet_id"], "action": action,
        "rationale": "Synthetic invariant verification.", **fields})


class NavigationAgentTests(unittest.TestCase):
    def test_same_public_prefix_and_same_ambiguous_failure(self):
        for layout in ("A", "B"):
            states = [new_state(layout=layout, scenario=scenario)
                      for scenario in ("clean", "closure", "rotation", "both")]
            self.assertTrue(all(packet(s) == packet(states[0]) for s in states))
            states = [act(s, "advance", steps=4)[0] for s in states]
            self.assertTrue(all(packet(s) == packet(states[0]) for s in states))
            states = [act(s, "advance", steps=1)[0] for s in states]
            self.assertTrue(all(packet(s) == packet(states[1]) for s in states[1:]))
            self.assertNotEqual(packet(states[0]), packet(states[1]))
            for s in states[1:]:
                last = s["observations"][-1]
                self.assertEqual(last["from"], last["to"])
                self.assertFalse(last["moved"])
                self.assertNotIn("attempted_direction", last)
                self.assertNotIn("attempted_target", last)
                self.assertEqual(s["route_cursor"], 5)
                self.assertEqual(current_map_model(s)["grid"][1][6], ".")
                self.assertEqual(current_execution_model(s)["quarter_turns"], 0)

    def test_return_boundary_scan_does_not_change_model_or_plan(self):
        state = new_state(fixture(scenario="closure"))
        state, _ = act(state, "advance", steps=2)
        old = copy.deepcopy(state)
        state, result = act(state, "scan_map")
        self.assertEqual(result["scan"]["sampled_at_tick"], 3)
        self.assertIn({"x": 4, "y": 1, "blocked": True}, result["scan"]["cells"])
        for field in ("map_models", "execution_models", "plans", "route_cursor", "position"):
            self.assertEqual(state[field], old[field])
        self.assertEqual(state["diagnostic_used"], 1)

    def test_planner_is_given_only_owned_models_pose_and_goal(self):
        state = new_state(fixture(scenario="both"))
        state, _ = act(state, "advance", steps=2)
        state, _ = act(state, "scan_map")
        with patch("anticipatory_agents.navigation_agent.plan_route", wraps=plan_route) as planner:
            updated, _ = act(state, "replan")
            planner.assert_called_once_with(current_map_model(state)["grid"], state["position"],
                                            state["goal"], quarter_turns=0)
        self.assertEqual(installed_plan(updated)["commands"][0], "E")
        self.assertIn([4, 1], installed_plan(updated)["world_path"])
        self.assertEqual(installed_plan(updated)["dependencies"]["map_model_id"], "map-000")

    def test_model_updates_preserve_compiled_route_and_cursor(self):
        state = new_state(fixture())
        state, _ = act(state, "advance", steps=1)
        old = copy.deepcopy(state)
        state, _ = act(state, "revise_models", quarter_turns=1,
                       map_changes=[{"x": 4, "y": 1, "blocked": True}],
                       confidence="supported", evidence_ids=["observation-000"])
        for field in ("plans", "route_cursor", "active_plan_id", "position", "clock"):
            self.assertEqual(state[field], old[field])
        self.assertEqual(state["revision_used"], 1)
        state, _ = act(state, "replan")
        route = installed_plan(state)
        self.assertEqual(route["start_position"], [2, 1])
        self.assertNotIn([4, 1], route["world_path"])
        self.assertEqual(route["dependencies"]["quarter_turns"], 1)
        self.assertNotEqual(route["commands"], old["plans"][0]["commands"])
        self.assertEqual(packet(state)["self_model"]["owns"]["environment_model"], "map-001")
        self.assertEqual(packet(state)["self_model"]["self_reference"], packet(state)["self_model"]["id"])

    def test_false_but_cited_supported_belief_is_not_certified(self):
        state = new_state(fixture())
        state, _ = act(state, "revise_models", quarter_turns=3,
                       confidence="supported", evidence_ids=["setup-000"])
        self.assertEqual(packet(state)["execution_belief"]["confidence"], "supported")
        self.assertNotIn("final_execution_model_correct", summary(state))
        self.assertFalse(summary(state, evaluator=True)["final_execution_model_correct"])

    def test_revision_is_atomic_and_reused_models_keep_identity(self):
        state = new_state(fixture())
        old = copy.deepcopy(state)
        with self.assertRaises(ValueError):
            act(state, "revise_models", quarter_turns=True,
                map_changes=[{"x": 4, "y": 1, "blocked": True}],
                confidence="provisional", evidence_ids=[])
        self.assertEqual(state, old)
        state, _ = act(state, "revise_models", quarter_turns=1,
                       confidence="provisional", evidence_ids=[])
        state, _ = act(state, "revise_models", quarter_turns=0,
                       confidence="uncertain", evidence_ids=[])
        self.assertEqual(state["active_execution_model_id"], "execution-000")
        self.assertEqual(len(state["execution_models"]), 2)

    def test_all_count_budgets_and_stale_packet_bindings(self):
        state = new_state(fixture(), diagnostic_budget=1, plan_budget=1, revision_budget=1)
        stale = packet(state)["packet_id"]
        state, _ = act(state, "scan_map")
        with self.assertRaisesRegex(ValueError, "diagnostic budget"):
            act(state, "probe_move", command="W")
        with self.assertRaisesRegex(ValueError, "installation budget"):
            act(state, "replan")
        state, _ = act(state, "revise_models", quarter_turns=0, confidence="provisional", evidence_ids=[])
        with self.assertRaisesRegex(ValueError, "revision budget"):
            act(state, "revise_models", quarter_turns=1, confidence="provisional", evidence_ids=[])
        with self.assertRaisesRegex(ValueError, "packet_id"):
            apply_decision(state, {"packet_id": stale, "action": "advance", "steps": 1, "rationale": "stale"})

    def test_final_allowed_tick_can_succeed_and_anticipation_is_prospective(self):
        state = new_state(fixture(goal=[3, 1], horizon=2, change_tick=1))
        state, _ = act(state, "advance", steps=4,
                       anticipation={"position_after_action": [3, 1], "goal_by_tick": 2,
                                     "reason": "Two free eastward cells remain."})
        self.assertTrue(state["success"])
        self.assertEqual(state["arrival_tick"], 2)
        self.assertEqual(state["predictions"][0]["created_at_tick"], 0)
        self.assertEqual([c["status"] for c in evaluate_predictions(state)[0]["checks"]],
                         ["fulfilled", "fulfilled"])
        self.assertEqual(len(state["observations"]), 2)
        self.assertNotIn("prediction_check_statuses", packet(state)["summary"])

    def test_prediction_may_be_contradicted_without_rewriting_it(self):
        state = new_state(fixture())
        state, _ = act(state, "advance", steps=1,
                       anticipation={"position_after_action": [3, 1], "goal_by_tick": 1,
                                     "reason": "Deliberately false synthetic prediction."})
        checks = evaluate_predictions(state)[0]["checks"]
        self.assertEqual([c["status"] for c in checks], ["contradicted", "contradicted"])
        self.assertEqual(state["predictions"][0]["prediction"]["position_after_action"], [3, 1])


if __name__ == "__main__":
    unittest.main()
