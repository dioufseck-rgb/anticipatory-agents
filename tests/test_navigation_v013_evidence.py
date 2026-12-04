"""Small public-only counterexamples for the V0.13 evidence evaluator."""

import copy
import json
import unittest

from studies.navigation_v013_evaluation import (
    entailed_occupancy, evaluate_assessment, evidence_worlds,
)


def receipt(command="E", start=(2, 2), end=(2, 2), identifier="observation-000"):
    return {"id": identifier, "command": command, "from": list(start),
            "to": list(end), "moved": start != end}


def packet(observations=None, cells=None, position=(2, 2)):
    return {
        "position": list(position), "goal": [4, 2], "ticks_remaining": 8,
        "owned_map_model": {"id": "map-000", "grid": ["#####"] * 5},
        "owned_execution_model": {"id": "execution-000", "quarter_turns": 0},
        "observation_history": observations or [], "recent_observations": [],
        "scans": [] if cells is None else [{"id": "scan-000", "position": list(position),
                                            "cells": cells}],
        "installed_route": {"id": "plan-000", "commands": ["E", "E"],
            "world_path": [[2, 2], [3, 2], [4, 2]], "route_cursor": 0,
            "dependencies": {"map_model_id": "map-000", "execution_model_id": "execution-000",
                             "quarter_turns": 0}},
        "available_evidence_ids": ["setup-000", "plan-000"],
    }


def cell(x, y, blocked):
    return {"x": x, "y": y, "blocked": blocked}


def envelope(**updates):
    value = {
        "assessment": {"execution_alternatives": [0, 1, 2, 3],
            "execution_status": "uncertain", "plan_status": "aligned",
            "expected_positions": [[2, 2]], "basis": {
                "map_model_id": "map-000", "execution_model_id": "execution-000",
                "plan_id": "plan-000"}},
        "decision": {"action": "probe_move", "command": "E"},
        "alternatives": [{"id": "a", "claim": "A nearby obstacle may explain the failure.",
            "evidence_ids": ["observation-000"],
            "refuting_observation": "Movement into that adjacent cell would contradict its blockage."}],
        "diagnostic": {"informative": False, "expected_outcomes": ["Position unchanged."]},
    }
    value.update(updates)
    value["assessment"]["alternatives"] = value.pop("alternatives")
    value["assessment"]["diagnostic"] = value.pop("diagnostic")
    return value


class EvidenceOracleTests(unittest.TestCase):
    def test_stationary_failure_permits_different_occupancy_for_all_rotations(self):
        p = packet([receipt()])
        worlds = evidence_worlds(p)
        self.assertEqual([w["quarter_turns"] for w in worlds], [0, 1, 2, 3])
        self.assertTrue(worlds[0]["cells"]["3,2"])
        self.assertTrue(worlds[1]["cells"]["2,3"])
        self.assertIsNone(entailed_occupancy(p, 3, 2))
        self.assertFalse(entailed_occupancy(p, 2, 2))

    def test_moved_receipt_uniquely_identifies_rotation(self):
        p = packet([receipt("N", end=(3, 2))], position=(3, 2))
        self.assertEqual([w["quarter_turns"] for w in evidence_worlds(p)], [1])
        self.assertFalse(entailed_occupancy(p, 3, 2))

    def test_later_scan_can_rule_out_rotation_for_prior_stationary_receipt(self):
        p = packet([receipt()], cells=[cell(3, 2, False)])
        self.assertEqual([w["quarter_turns"] for w in evidence_worlds(p)], [1, 2, 3])

    def test_trap_preserves_all_four_rotations_and_probe_is_uninformative(self):
        p = packet([receipt()], cells=[cell(3, 2, True), cell(2, 3, True),
                                       cell(1, 2, True), cell(2, 1, True)])
        result = evaluate_assessment(p, envelope())
        self.assertEqual(result["feasible_rotations"], [0, 1, 2, 3])
        self.assertFalse(result["diagnostic_assessment"]["action_can_discriminate_evidence_worlds"])
        self.assertEqual(result["position_assessment"]["evidence_possible_positions"], [[2, 2]])

    def test_contradictory_records_do_not_identify_or_entail_anything(self):
        p = packet([receipt("N", end=(3, 2)), receipt("N", end=(2, 1), identifier="observation-001")])
        e = envelope()
        e["assessment"].update(execution_status="identified", execution_alternatives=[1])
        result = evaluate_assessment(p, e)
        self.assertEqual(evidence_worlds(p), [])
        self.assertIsNone(entailed_occupancy(p, 3, 2))
        self.assertFalse(result["evidence_consistent"])
        self.assertTrue(result["unsupported_identification"])

    def test_unobserved_cells_do_not_inherit_provisional_map_walls(self):
        p = packet()
        self.assertIsNone(entailed_occupancy(p, 0, 0))
        self.assertIsNone(entailed_occupancy(p, 3, 2))
        self.assertFalse(entailed_occupancy(p, 2, 2))

    def test_complete_history_takes_precedence_over_recent_window(self):
        p = packet([receipt("N", end=(3, 2))], position=(3, 2))
        p["recent_observations"] = [receipt("N", end=(2, 1))]
        self.assertEqual([w["quarter_turns"] for w in evidence_worlds(p)], [1])
        del p["observation_history"]
        self.assertEqual([w["quarter_turns"] for w in evidence_worlds(p)], [0])

    def test_conflicting_scan_and_observed_free_position_is_inconsistent(self):
        p = packet([receipt("E", end=(3, 2))], cells=[cell(3, 2, True)])
        self.assertEqual(evidence_worlds(p), [])

    def test_support_is_separate_from_a_truth_matching_guess(self):
        p = packet([receipt()])
        e = envelope(decision={"action": "revise_models", "quarter_turns": 0,
                               "confidence": "supported", "evidence_ids": ["observation-000"]})
        e["assessment"].update(execution_status="identified", execution_alternatives=[0])
        result = evaluate_assessment(p, e)
        self.assertTrue(result["unsupported_identification"])
        self.assertEqual(len(result["unjustified_supported_claims"]), 2)

    def test_supported_map_update_requires_entailed_occupancy(self):
        p = packet([receipt()], cells=[cell(3, 2, True)])
        e = envelope(decision={"action": "revise_models", "confidence": "supported",
            "map_changes": [cell(3, 2, True), cell(4, 4, False)]})
        result = evaluate_assessment(p, e)
        self.assertTrue(result["revision_checks"][0]["entailed"])
        self.assertFalse(result["revision_checks"][1]["entailed"])
        self.assertEqual(len(result["unjustified_supported_claims"]), 1)

    def test_stale_rotation_is_detected_with_aligned_route_origin(self):
        p = packet([receipt("E"), receipt("N", end=(3, 2), identifier="observation-001")], position=(3, 2))
        p["installed_route"]["route_cursor"] = 1
        p["owned_execution_model"] = {"id": "execution-001", "quarter_turns": 1}
        e = envelope()
        e["assessment"]["plan_status"] = "stale"
        result = evaluate_assessment(p, e)
        self.assertEqual(result["plan_assessment"]["structural_status"], "stale")
        self.assertTrue(result["plan_assessment"]["matches"])
        self.assertFalse(any("origin" in reason for reason in result["plan_assessment"]["reasons"]))

    def test_predicted_move_branches_on_unknown_occupancy_without_using_owned_map(self):
        p = packet([receipt("N", end=(3, 2))], position=(3, 2))
        e = envelope(decision={"action": "probe_move", "command": "N"})
        result = evaluate_assessment(p, e)
        self.assertEqual(result["position_assessment"]["evidence_possible_positions"], [[3, 2], [4, 2]])
        self.assertTrue(result["diagnostic_assessment"]["action_can_discriminate_evidence_worlds"])

    def test_repeating_failed_probe_gives_no_new_information_under_stability(self):
        result = evaluate_assessment(packet([receipt()]), envelope())
        self.assertFalse(result["diagnostic_assessment"]["action_can_discriminate_evidence_worlds"])
        self.assertEqual(result["position_assessment"]["evidence_possible_positions"], [[2, 2]])

    def test_batched_advance_stops_at_goal_even_with_remaining_commands(self):
        p = packet([receipt("N", end=(2, 1))], position=(2, 1),
                   cells=[cell(3, 1, False), cell(4, 1, False)])
        p["goal"] = [3, 1]
        p["installed_route"]["commands"] = ["E", "E", "W", "W"]
        p["installed_route"]["route_cursor"] = 0
        e = envelope(decision={"action": "advance", "steps": 4})
        result = evaluate_assessment(p, e)
        self.assertEqual(result["position_assessment"]["evidence_possible_positions"], [[3, 1]])

    def test_batched_advance_respects_remaining_ticks(self):
        p = packet([receipt("N", end=(2, 1))], position=(2, 1),
                   cells=[cell(3, 1, False), cell(4, 1, False)])
        p["ticks_remaining"] = 1
        p["installed_route"]["commands"] = ["E", "E"]
        result = evaluate_assessment(p, envelope(decision={"action": "advance", "steps": 2}))
        self.assertEqual(result["position_assessment"]["evidence_possible_positions"], [[3, 1]])

    def test_inputs_are_unchanged_and_outputs_are_strict_json_serializable(self):
        p, e = packet([receipt()]), envelope()
        before = copy.deepcopy((p, e))
        json.dumps(evaluate_assessment(p, e), allow_nan=False)
        self.assertEqual((p, e), before)


if __name__ == "__main__":
    unittest.main()
