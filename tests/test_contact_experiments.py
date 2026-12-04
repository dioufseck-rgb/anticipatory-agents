"""Independent synthetic fixtures for controls and frozen-route attribution."""

import copy
import unittest
from unittest.mock import patch

from anticipatory_agents.contact_agent import apply_decision, body_model, new_state, packet, terrain_model
from anticipatory_agents.contact_experiments import decide_residual, frozen_route_checks, run_control


def fixture(scenario="both"):
    return {"id": "synthetic-controls", "scenario": scenario, "grid": ["......"],
            "heights_mm": [[0, 0, 0, 0, 0, 0]], "start": [0, 0], "goal": [5, 0],
            "terrain_cells": [[2, 0]], "terrain_offset_mm": -6,
            "body_change_move_index": 1, "body_bias_mm": 6, "horizon_ms": 10000}


def step(state, action, **arguments):
    return apply_decision(state, {"packet_id": packet(state)["packet_id"], "action": action,
                                  "rationale": "Synthetic fixture action.", **arguments})[0]


class ContactExperimentsTests(unittest.TestCase):
    def test_public_rule_jointly_identifies_two_errors_with_one_scan(self):
        with patch("anticipatory_agents.contact_experiments.actual_heights", side_effect=AssertionError("truth leak")), \
             patch("anticipatory_agents.contact_experiments.actual_bias", side_effect=AssertionError("truth leak")):
            state = run_control(fixture(), "residual_adaptive")
        self.assertTrue(state["success"])
        self.assertEqual(state["diagnostic_used"], 1)
        self.assertEqual(state["revision_used"], 1)
        self.assertEqual(body_model(state)["vertical_bias_mm"], 6)
        self.assertEqual(terrain_model(state)["heights_mm"][0][2], -6)
        self.assertEqual([o["contact_error_ms"] for o in state["observations"]], [0, 60, 0, 0, 0])
        self.assertEqual([e["decision"]["action"] for e in state["events"]][2:5],
                         ["scan_heights", "revise_models", "replan"])

    def test_individual_disturbances_change_only_the_inferred_wrong_model(self):
        terrain = run_control(fixture("terrain"), "residual_adaptive")
        body = run_control(fixture("body"), "residual_adaptive")
        self.assertEqual((len(terrain["terrain_models"]), len(terrain["body_models"])), (2, 1))
        self.assertEqual((len(body["terrain_models"]), len(body["body_models"])), (1, 2))
        self.assertEqual((terrain["diagnostic_used"], body["diagnostic_used"]), (1, 1))

    def test_zero_residual_causes_no_diagnostic_or_edit(self):
        state = run_control(fixture("clean"), "residual_adaptive")
        self.assertEqual((state["diagnostic_used"], state["revision_used"], state["plan_used"]), (0, 0, 1))
        self.assertTrue(state["success"])

    def test_fixed_controls_preserve_models_and_cautious_uses_broader_margin(self):
        fast = run_control(fixture("body"), "fixed_fast")
        cautious = run_control(fixture("body"), "cautious_fixed")
        self.assertEqual((fast["revision_used"], cautious["revision_used"]), (0, 0))
        self.assertEqual((fast["diagnostic_used"], cautious["diagnostic_used"]), (0, 0))
        self.assertEqual((fast["plan_used"], cautious["plan_used"]), (1, 2))
        self.assertEqual(sum(o["recovery_required"] for o in fast["observations"]), 4)
        self.assertEqual(sum(o["recovery_required"] for o in cautious["observations"]), 0)
        self.assertEqual([o["contact_error_ms"] for o in fast["observations"]],
                         [o["contact_error_ms"] for o in cautious["observations"]])

    def test_truth_reference_is_explicit_and_uses_plan_revision_budgets(self):
        state = run_control(fixture(), "current_truth_reference")
        self.assertTrue(state["success"])
        self.assertTrue(all(o["contact_error_ms"] == 0 for o in state["observations"]))
        self.assertEqual((state["diagnostic_used"], state["revision_used"], state["plan_used"]), (0, 2, 3))
        self.assertTrue(all(d["kind"] == "privileged_current_truth" for d in state["diagnostics"]))
        self.assertEqual(len(state["diagnostics"]), 2)

    def test_stateless_rule_does_not_rescan_an_observation_after_correcting_it(self):
        state = new_state(fixture())
        for _ in range(2):
            state = step(state, "advance", steps=1)
        for action in ("scan_heights", "revise_models", "replan", "advance"):
            public = packet(state)
            self.assertNotIn("case", public)
            decision = decide_residual(public)
            self.assertEqual(decision["action"], action)
            state, _ = apply_decision(state, decision)

    def test_frozen_branches_preserve_factual_gait_and_reveal_cancellation_pattern(self):
        initial = new_state(fixture(), agent_id="synthetic-replay")
        state = copy.deepcopy(initial)
        for _ in range(2):
            state = step(state, "advance", steps=1)
        state = step(state, "scan_heights")
        revision = decide_residual(packet(state))
        state, _ = apply_decision(state, revision)
        state = step(state, "replan", gait="cautious")
        original = copy.deepcopy(state)
        result = frozen_route_checks(initial, state["events"])
        self.assertEqual(state, original)
        self.assertEqual(result["verified_event_count"], len(state["events"]))
        self.assertEqual(len(result["checkpoints"]), 1)
        branches = result["checkpoints"][0]["branches"]
        self.assertEqual(set(branches), {"actual_replan", "prior_terrain", "prior_body", "prior_both", "retain_installed_route"})
        for name in ("actual_replan", "prior_terrain", "prior_body", "prior_both"):
            self.assertEqual(branches[name]["installed_plan"]["gait"], "cautious")
        self.assertEqual(branches["retain_installed_route"]["installed_plan"]["gait"], "fast")
        self.assertEqual(branches["actual_replan"]["future_summary"]["all_contact_errors_ms"], [0, 0, 0])
        # Both wrong estimates cancel at the exit edge but not on following flat ground.
        self.assertEqual(branches["prior_both"]["future_summary"]["first_two_contact_errors_ms"], [0, 30])
        self.assertEqual(branches["prior_terrain"]["future_summary"]["first_two_contact_errors_ms"], [-30, 0])
        self.assertEqual(branches["prior_body"]["future_summary"]["first_two_contact_errors_ms"], [30, 30])
        self.assertEqual(branches["retain_installed_route"]["route_cursor_at_checkpoint"], 2)

    def test_gait_only_replan_does_not_create_a_model_correction_checkpoint(self):
        initial = new_state(fixture("clean"))
        state = step(initial, "replan", gait="cautious")
        result = frozen_route_checks(initial, state["events"])
        self.assertEqual(result["checkpoints"], [])

    def test_factual_replay_detects_modified_result(self):
        initial = new_state(fixture("clean"))
        state = step(initial, "advance", steps=1)
        events = copy.deepcopy(state["events"])
        events[0]["result"][0]["elapsed_ms"] += 1
        with self.assertRaisesRegex(ValueError, "result mismatch"):
            frozen_route_checks(initial, events)

    def test_invalid_strategy_and_insufficient_cautious_plan_budget(self):
        with self.assertRaises(ValueError):
            run_control(fixture(), "clairvoyant")
        with self.assertRaises(ValueError):
            run_control(fixture(), "cautious_fixed", plan_budget=1)


if __name__ == "__main__":
    unittest.main()
