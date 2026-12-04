"""Frozen-route analysis tests use a separate synthetic layout only."""

import copy
import unittest

from anticipatory_agents.experiment_navigation import compare_scores, frozen_route_checks, BRANCH_NAMES
from anticipatory_agents.navigation_agent import new_state, packet, apply_decision, installed_plan


def fixture():
    return {"id": "synthetic-branches", "layout": "synthetic", "scenario": "both",
            "grid": ["#########", "#.......#", "#.#####.#", "#.......#", "#########"],
            "start": [1, 1], "goal": [7, 1], "door_cell": [4, 1],
            "change_tick": 2, "horizon": 24}


def act(state, action, **fields):
    return apply_decision(state, {"packet_id": packet(state)["packet_id"], "action": action,
        "rationale": "Synthetic branch verification.", **fields})[0]


class NavigationExperimentTests(unittest.TestCase):
    def test_score_success_precedes_time_and_failures_tie(self):
        late = {"success": True, "arrival_tick": 24}
        early = {"success": True, "arrival_tick": 3}
        failure = {"success": False, "arrival_tick": None, "elapsed_ticks": 24}
        self.assertEqual(compare_scores(early, late), -1)
        self.assertEqual(compare_scores(late, failure), -1)
        self.assertEqual(compare_scores(failure, late), 1)
        self.assertEqual(compare_scores(failure, {**failure, "elapsed_ticks": 7}), 0)

    def test_model_branches_share_state_and_separate_dimensions(self):
        initial = new_state(fixture())
        state = act(initial, "advance", steps=2)
        state = act(state, "advance", steps=1)
        state = act(state, "scan_map")
        state = act(state, "probe_move", command="S")
        state = act(state, "revise_models", map_changes=[{"x": 4, "y": 1, "blocked": True}],
                    quarter_turns=1, confidence="supported", evidence_ids=["scan-000", "observation-004"])
        before = copy.deepcopy(state)
        state = act(state, "replan")
        actual_commands = installed_plan(state)["commands"]
        records = frozen_route_checks(initial, state["events"])
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["changed_dimensions"], {"map": True, "execution": True})
        self.assertEqual(set(record["branches"]), set(BRANCH_NAMES))
        for name, branch in record["branches"].items():
            self.assertEqual(branch["start_tick"], 5)
            self.assertEqual(branch["start_position"], [2, 1])
            self.assertEqual(branch["observations"][0]["tick"], 5)
            self.assertEqual(branch["observations"][0]["from"], [2, 1])
            if name != "retain_installed_route":
                self.assertEqual(branch["initial_route_cursor"], 0)
        branches = record["branches"]
        self.assertEqual(branches["actual_replan"]["remaining_commands"], actual_commands)
        self.assertEqual(branches["retain_installed_route"]["initial_route_cursor"], before["route_cursor"])
        self.assertEqual(branches["retain_installed_route"]["installed_route"], installed_plan(before))
        self.assertEqual(branches["prior_map"]["model_ids"], {"map": "map-000", "execution": "execution-001"})
        self.assertEqual(branches["prior_execution"]["model_ids"], {"map": "map-001", "execution": "execution-000"})
        self.assertEqual(branches["prior_both"]["model_ids"], {"map": "map-000", "execution": "execution-000"})
        self.assertTrue(branches["actual_replan"]["summary"]["success"])
        self.assertTrue(all(v["actual_score_comparison"] == -1 for v in record["comparisons"].values()))
        self.assertEqual(initial["clock"], 0)
        self.assertEqual(initial["events"], [])
        self.assertEqual(state["clock"], 5)

    def test_selection_requires_replan_and_changed_route_dependency(self):
        initial = new_state(fixture())
        state = act(initial, "replan")
        self.assertEqual(frozen_route_checks(initial, state["events"]), [])
        state = act(state, "revise_models", quarter_turns=1, confidence="provisional", evidence_ids=[])
        self.assertEqual(frozen_route_checks(initial, state["events"]), [])
        state = act(state, "replan")
        records = frozen_route_checks(initial, state["events"])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["changed_dimensions"], {"map": False, "execution": True})
        self.assertTrue(records[0]["comparisons"]["prior_map"]["remaining_commands_identical"])

    def test_factual_event_tampering_is_rejected(self):
        initial = new_state(fixture())
        state = act(initial, "advance", steps=1)
        events = copy.deepcopy(state["events"])
        events[0]["after"]["position"] = [7, 1]
        with self.assertRaisesRegex(ValueError, "reconstruction differs"):
            frozen_route_checks(initial, events)


if __name__ == "__main__":
    unittest.main()
