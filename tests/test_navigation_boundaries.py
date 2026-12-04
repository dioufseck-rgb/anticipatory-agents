"""Independent pre-live information and boundary checks on synthetic fixtures.

These tests do not execute complete declared A/B benchmark episodes.
"""

import copy
import unittest
from unittest.mock import patch

from anticipatory_agents.navigation_agent import (
    apply_decision, current_map_model, installed_plan, new_state, packet,
    public_episode, summary,
)
from anticipatory_agents.navigation_planner import plan_route


def fixture(**updates):
    value = {
        "id": "audit-private-case", "layout": "audit-private-layout",
        "scenario": "clean",
        "grid": ["#########", "#.......#", "#.#####.#", "#.......#", "#########"],
        "start": [1, 1], "goal": [7, 3], "door_cell": [6, 1],
        "change_tick": 4, "horizon": 64,
    }
    value.update(updates)
    return value


def act(state, action, **fields):
    return apply_decision(state, {
        "packet_id": packet(state)["packet_id"], "action": action,
        "rationale": "Independent synthetic boundary verification.", **fields,
    })


class NavigationBoundaryTests(unittest.TestCase):
    def test_private_truth_cannot_change_packets_or_owned_model_plans(self):
        original = new_state(fixture())
        original, _ = act(original, "advance", steps=2)
        altered = copy.deepcopy(original)
        altered["case"]["id"] = "different-private-case"
        altered["case"]["layout"] = "different-private-layout"
        altered["case"]["scenario"] = "both"
        altered["case"]["change_tick"] = 1
        altered["case"]["door_cell"] = [5, 1]
        altered["case"]["grid"][3] = "#..#....#"
        altered["physical_history"][0]["attempted_target"] = [7, 3]
        altered["physical_history"][0]["attempted_direction"] = "S"

        self.assertEqual(packet(original), packet(altered))
        self.assertEqual(public_episode(original), public_episode(altered))
        planned = []
        for state in (original, altered):
            with patch("anticipatory_agents.navigation_agent.plan_route", wraps=plan_route) as spy:
                next_state, _ = act(state, "replan")
                spy.assert_called_once_with(
                    current_map_model(state)["grid"], state["position"],
                    state["goal"], quarter_turns=0,
                )
            planned.append(next_state)
        self.assertEqual(installed_plan(planned[0]), installed_plan(planned[1]))
        self.assertEqual(packet(planned[0]), packet(planned[1]))
        self.assertEqual(public_episode(planned[0]), public_episode(planned[1]))

    def test_scan_samples_the_new_geometry_on_its_exact_return_boundary(self):
        state = new_state(fixture(scenario="closure", change_tick=5))
        state, _ = act(state, "advance", steps=4)
        before = copy.deepcopy(state)
        self.assertEqual((state["clock"], state["position"]), (4, [5, 1]))
        state, result = act(state, "scan_map")
        self.assertEqual(result["scan"]["sampled_at_tick"], 5)
        self.assertEqual(result["scan"]["returned_at_tick"], 5)
        self.assertIn({"x": 6, "y": 1, "blocked": True}, result["scan"]["cells"])
        self.assertEqual(result["observations"][0]["tick"], 4)
        self.assertEqual(result["observations"][0]["returned_at_tick"], 5)
        for key in ("position", "map_models", "execution_models", "plans", "route_cursor"):
            self.assertEqual(state[key], before[key], key)
        self.assertEqual(state["diagnostic_used"], before["diagnostic_used"] + 1)

    def test_final_tick_probe_can_finish_without_consuming_route(self):
        state = new_state(fixture(goal=[3, 1], horizon=2, change_tick=1))
        state, _ = act(state, "advance", steps=1)
        previous_plan = copy.deepcopy(installed_plan(state))
        state, result = act(state, "probe_move", command="E")
        self.assertTrue(state["success"])
        self.assertEqual(state["arrival_tick"], 2)
        self.assertEqual(state["clock"], state["horizon"])
        self.assertEqual(state["route_cursor"], 1)
        self.assertEqual(installed_plan(state), previous_plan)
        self.assertIsNone(result["observations"][0]["route_index"])
        self.assertEqual(result["observations"][0]["source"], "probe_move")
        self.assertTrue(packet(state)["done"])
        self.assertEqual(summary(state)["probes"], 1)
        with self.assertRaisesRegex(ValueError, "ended"):
            apply_decision(state, {"packet_id": "already-ended", "action": "replan",
                                   "rationale": "Terminal actions are rejected."})

    def test_disconnected_owned_map_can_be_repaired_after_route_exhaustion(self):
        state = new_state(fixture())
        state, _ = act(
            state, "revise_models",
            map_changes=[{"x": 2, "y": 1, "blocked": True},
                         {"x": 1, "y": 2, "blocked": True}],
            confidence="provisional", evidence_ids=[],
        )
        state, _ = act(state, "replan")
        empty = copy.deepcopy(installed_plan(state))
        self.assertEqual(empty["status"], "no_route")
        self.assertEqual(empty["commands"], [])
        state, _ = act(state, "advance", steps=2)
        self.assertFalse(packet(state)["done"])
        self.assertEqual((state["clock"], state["position"], state["route_cursor"]),
                         (2, [1, 1], 0))
        self.assertEqual(summary(state)["route_exhausted_ticks"], 2)
        state, _ = act(state, "scan_map")
        self.assertEqual(installed_plan(state), empty)
        self.assertEqual(current_map_model(state)["grid"][1][2], "#")
        state, _ = act(
            state, "revise_models", map_changes=[{"x": 2, "y": 1, "blocked": False}],
            confidence="supported", evidence_ids=["scan-000"],
        )
        self.assertEqual(installed_plan(state), empty)
        state, _ = act(state, "replan")
        repaired = installed_plan(state)
        self.assertEqual(repaired["status"], "route")
        self.assertEqual(repaired["start_position"], [1, 1])
        self.assertEqual(repaired["commands"][0], "E")
        state, result = act(state, "advance", steps=1)
        self.assertEqual(state["position"], repaired["predicted_positions"][0])
        self.assertEqual(result["observations"][0]["source"], "route")


if __name__ == "__main__":
    unittest.main()
