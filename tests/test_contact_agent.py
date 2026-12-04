"""Public boundaries, prospective commitments and transactions on fresh fixtures."""

import copy
import json
import unittest
from unittest import mock

import anticipatory_agents.contact_agent as agent
from anticipatory_agents.contact_cases import validate_case
from anticipatory_agents.energy_agent import digest


def fixture(scenario="clean", *, length=4, horizon=20_000, body_change=2, offset=-8):
    return validate_case({
        "id": "never-public-fixture-id", "scenario": scenario,
        "grid": ["." * length], "heights_mm": [[0] * length],
        "start": [0, 0], "goal": [length - 1, 0],
        "terrain_cells": [[1, 0]], "terrain_offset_mm": offset,
        "body_change_move_index": body_change, "body_bias_mm": 8,
        "horizon_ms": horizon, "private_fixture_metadata": "never-public-metadata",
    })


def decision(state, action, **fields):
    return {"packet_id": agent.packet(state)["packet_id"], "action": action,
            "rationale": "Independent fixture decision.", **fields}


def act(state, action, **fields):
    return agent.apply_decision(state, decision(state, action, **fields))


def all_keys(value):
    if isinstance(value, dict):
        return set(value).union(*(all_keys(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(all_keys(v) for v in value))
    return set()


class ContactAgentTests(unittest.TestCase):
    def test_initial_public_packets_are_identical_across_private_conditions(self):
        packets = [agent.packet(agent.new_state(fixture(s)))
                   for s in ("clean", "terrain", "body", "both")]
        self.assertTrue(all(p == packets[0] for p in packets))
        forbidden = {"case", "scenario", "terrain_offset_mm", "terrain_cells", "body_bias_mm",
                     "body_change_move_index", "true_delta_mm", "true_bias_mm",
                     "physical_history", "extrapolated_contact_ms", "private_fixture_metadata"}
        self.assertFalse(all_keys(packets[0]) & forbidden)
        text = json.dumps(packets[0])
        self.assertNotIn("never-public-fixture-id", text)
        self.assertNotIn("never-public-metadata", text)
        self_model = packets[0]["self_model"]
        self.assertEqual(self_model["id"], self_model["self_reference"])
        self.assertEqual(self_model["owns"]["self_model"], self_model["id"])

    def test_public_motion_and_episode_never_include_private_physics_fields(self):
        state = agent.new_state(fixture("both", body_change=0))
        state, outcomes = act(state, "advance", steps=1)
        self.assertEqual(outcomes[0]["contact_error_ms"], 80)
        self.assertIn("true_bias_mm", state["physical_history"][0])
        forbidden = {"case", "scenario", "true_delta_mm", "true_bias_mm",
                     "extrapolated_contact_ms", "physical_history", "body_change_move_index"}
        for public in (outcomes, agent.packet(state), agent.public_episode(state), agent.summary(state)):
            self.assertFalse(all_keys(public) & forbidden)
        self.assertEqual(agent.summary(state, evaluator=True)["scenario"], "both")

    def test_height_diagnostic_is_paid_evidence_without_automatic_revision(self):
        state = agent.new_state(fixture("terrain"))
        old_model = copy.deepcopy(agent.terrain_model(state))
        old_plan = copy.deepcopy(agent.installed_plan(state))
        scanned, diagnostic = act(state, "scan_heights")
        seen = next(c for c in diagnostic["evidence"] if c["x"] == 1)
        self.assertEqual(seen["height_mm"], -8)
        self.assertEqual(agent.terrain_model(scanned), old_model)
        self.assertEqual(agent.installed_plan(scanned), old_plan)
        self.assertEqual((scanned["clock_ms"], scanned["route_cursor"], scanned["attempted_moves"]), (250, 0, 0))
        self.assertEqual((scanned["diagnostic_used"], scanned["revision_used"]), (1, 0))
        self.assertEqual(state["clock_ms"], 0)

    def test_body_probe_samples_current_attempt_boundary_not_future_move(self):
        state = agent.new_state(fixture("body", body_change=1))
        first, probe_before = act(state, "probe_body")
        self.assertEqual(probe_before["evidence"]["vertical_bias_mm"], 0)
        moved, _ = act(first, "advance", steps=1)
        after, probe_after = act(moved, "probe_body")
        self.assertEqual(probe_after["evidence"]["vertical_bias_mm"], 8)
        self.assertEqual(probe_after["attempted_moves"], 1)
        self.assertEqual(probe_after["sampled_at_ms"], 900)
        self.assertEqual(agent.body_model(after)["vertical_bias_mm"], 0)
        self.assertEqual(after["route_cursor"], 1)

    def test_revising_models_preserves_command_artifact_and_dependency_ids(self):
        state = agent.new_state(fixture("both", body_change=0))
        previous = copy.deepcopy(agent.installed_plan(state))
        revised, _ = act(state, "revise_models",
                         height_changes=[{"x": 1, "y": 0, "height_mm": -8}],
                         vertical_bias_mm=8, confidence="provisional", evidence_ids=["setup-000"])
        self.assertEqual(agent.installed_plan(revised), previous)
        self.assertEqual(agent.terrain_model(revised)["heights_mm"][0][1], -8)
        self.assertEqual(agent.body_model(revised)["vertical_bias_mm"], 8)
        self.assertEqual(previous["dependencies"], {"terrain_model_id": "terrain-000", "body_model_id": "body-000"})
        self.assertEqual((revised["clock_ms"], revised["revision_used"], revised["plan_used"]), (0, 1, 1))
        replanned, _ = act(revised, "replan")
        command = agent.installed_plan(replanned)["commands"][0]
        self.assertEqual(command["expected_delta_mm"], -8)
        self.assertEqual(command["target_delta_mm"], -16)
        self.assertEqual(agent.installed_plan(replanned)["dependencies"],
                         {"terrain_model_id": "terrain-001", "body_model_id": "body-001"})
        self.assertEqual(replanned["plans"][0], previous)

    def test_correct_body_belief_only_changes_action_after_replanning(self):
        state = agent.new_state(fixture("body", body_change=0))
        revised, _ = act(state, "revise_models", vertical_bias_mm=8,
                         confidence="provisional", evidence_ids=["setup-000"])
        stale_executed, stale = act(revised, "advance", steps=1)
        replanned, _ = act(revised, "replan")
        repaired_executed, repaired = act(replanned, "advance", steps=1)
        self.assertEqual(stale[0]["contact_error_ms"], 40)
        self.assertEqual(repaired[0]["contact_error_ms"], 0)
        self.assertEqual(stale[0]["recovery_delay_ms"] - repaired[0]["recovery_delay_ms"], 600)
        self.assertLess(repaired_executed["clock_ms"], stale_executed["clock_ms"])
        self.assertEqual(stale[0]["issued_command"]["target_delta_mm"], 0)
        self.assertEqual(repaired[0]["issued_command"]["target_delta_mm"], -8)

    def test_expectation_is_hashed_and_present_before_physics_is_called(self):
        state = agent.new_state(fixture("terrain"))
        command = copy.deepcopy(agent.installed_plan(state)["commands"][0])
        real_execute = agent.execute_step
        before_physics = []

        def spy(*args, **kwargs):
            self.assertEqual(len(state["expectations"]), 1)
            expectation = state["expectations"][0]
            self.assertEqual(expectation["committed_at_ms"], 0)
            self.assertEqual(expectation["command_sha256"], digest(command))
            self.assertNotIn("actual_contact_ms", expectation)
            self.assertEqual(state["physical_history"], [])
            self.assertEqual(state["observations"], [])
            before_physics.append(copy.deepcopy(expectation))
            return real_execute(*args, **kwargs)

        anticipation = {"next_contact_error_ms": 40, "reason": "Prospective fixture hypothesis."}
        with mock.patch.object(agent, "execute_step", side_effect=spy):
            observation = agent._advance_one(state, anticipation)
        self.assertEqual(state["expectations"], before_physics)
        commitment = state["expectations"][0]
        self.assertEqual(commitment["commitment_sha256"], digest({k: v for k, v in commitment.items() if k != "commitment_sha256"}))
        self.assertEqual(observation["controller_anticipation_check"]["absolute_error_ms"], 0)
        self.assertEqual(observation["actual_contact_ms"], 340)
        anticipation["next_contact_error_ms"] = 999
        self.assertEqual(commitment["controller_anticipation"]["next_contact_error_ms"], 40)

    def test_batch_anticipation_attaches_only_to_the_first_contact(self):
        state = agent.new_state(fixture())
        state, outputs = act(state, "advance", steps=2,
                             anticipation={"next_contact_error_ms": 0, "reason": "Two-step fixture."})
        self.assertIn("controller_anticipation_check", outputs[0])
        self.assertNotIn("controller_anticipation_check", outputs[1])
        self.assertIsNotNone(state["expectations"][0]["controller_anticipation"])
        self.assertIsNone(state["expectations"][1]["controller_anticipation"])
        self.assertEqual([e["committed_at_ms"] for e in state["expectations"]], [0, 400])

    def test_invalid_combined_revision_does_not_leave_partial_terrain_edit(self):
        state = agent.new_state(fixture())
        original = copy.deepcopy(state)
        invalid = decision(state, "revise_models",
                           height_changes=[{"x": 1, "y": 0, "height_mm": -8}],
                           vertical_bias_mm=41, confidence="supported", evidence_ids=["setup-000"])
        with self.assertRaises(ValueError):
            agent.apply_decision(state, invalid)
        self.assertEqual(state, original)

    def test_unknown_keys_bad_types_stale_packets_and_invalid_anticipations_are_atomic(self):
        state = agent.new_state(fixture())
        original = copy.deepcopy(state)
        bad = [
            decision(state, "advance", steps=1, invisible=1),
            decision(state, [], steps=1),
            decision(state, {}, steps=1),
            decision(state, "advance", steps=True),
            decision(state, "advance", steps=0),
            decision(state, "advance", steps=5),
            decision(state, "scan_heights", height_changes=[]),
            decision(state, "probe_body", anticipation={"next_contact_error_ms": 0, "reason": "x"}),
            decision(state, "advance", steps=1, anticipation={"next_contact_error_ms": float("nan"), "reason": "x"}),
            decision(state, "advance", steps=1, anticipation={"next_contact_error_ms": 10**1000, "reason": "x"}),
            decision(state, "advance", steps=1, anticipation={"next_contact_error_ms": 0, "reason": "x", "extra": 1}),
            decision(state, "revise_models", vertical_bias_mm=8, confidence="supported", evidence_ids=["future-999"]),
            decision(state, "revise_models", vertical_bias_mm=8, confidence="supported", evidence_ids=["setup-000", "setup-000"]),
            decision(state, "revise_models", height_changes=[{"x": 1, "y": 0, "height_mm": -8}, {"x": 1, "y": 0, "height_mm": -8}], confidence="supported", evidence_ids=["setup-000"]),
            {**decision(state, "advance", steps=1), "packet_id": "stale"},
        ]
        for index, payload in enumerate(bad):
            with self.subTest(index=index), self.assertRaises(ValueError):
                agent.apply_decision(state, payload)
            self.assertEqual(state, original)

    def test_budget_failures_are_atomic_and_initial_plan_is_charged(self):
        state = agent.new_state(fixture(), diagnostic_budget=0, plan_budget=1, revision_budget=0)
        original = copy.deepcopy(state)
        self.assertEqual(state["plan_used"], 1)
        for action, fields in (("scan_heights", {}), ("probe_body", {}), ("replan", {}),
                               ("revise_models", {"vertical_bias_mm": 8, "confidence": "provisional", "evidence_ids": ["setup-000"]})):
            with self.subTest(action=action), self.assertRaises(ValueError):
                act(state, action, **fields)
            self.assertEqual(state, original)

    def test_exact_deadline_success_stops_batch_and_late_arrival_fails(self):
        for horizon, success in ((800, True), (799, False)):
            with self.subTest(horizon=horizon):
                state = agent.new_state(fixture(length=3, horizon=horizon))
                state, outputs = act(state, "advance", steps=4)
                self.assertEqual(len(outputs), 2)
                self.assertEqual(state["clock_ms"], 800)
                self.assertEqual(state["position"], [2, 0])
                self.assertEqual(state["success"], success)
                self.assertEqual(state["arrival_ms"], 800 if success else None)
                self.assertTrue(agent.done(state))
                self.assertTrue(agent.packet(state)["done"])
                with self.assertRaises(ValueError):
                    agent.apply_decision(state, {"packet_id": "expired", "action": "scan_heights", "rationale": "Post-termination probe."})

    def test_atomic_stride_crosses_deadline_but_no_later_stride_starts(self):
        state = agent.new_state(fixture(horizon=399))
        state, outputs = act(state, "advance", steps=4)
        self.assertEqual((state["clock_ms"], state["attempted_moves"], len(outputs)), (400, 1, 1))
        self.assertEqual(state["position"], [1, 0])
        self.assertFalse(state["success"])

    def test_failed_stride_then_misaligned_route_retains_observed_history(self):
        state = agent.new_state(fixture("terrain", offset=80))
        state, outputs = act(state, "advance", steps=2)
        self.assertEqual([o["outcome"] for o in outputs], ["outside_modeled_stroke"])
        state, outputs = act(state, "advance", steps=2)
        self.assertEqual([o["outcome"] for o in outputs], ["route_misaligned"])
        self.assertEqual(state["position"], [0, 0])
        self.assertEqual((state["clock_ms"], state["attempted_moves"]), (1250, 1))
        self.assertEqual(len(state["physical_history"]), 1)
        self.assertEqual(len(state["expectations"]), 1)
        self.assertEqual(len(state["events"]), 2)
        self.assertEqual(state["decision_index"], 2)
        replanned, _ = act(state, "replan")
        self.assertEqual(agent.installed_plan(replanned)["commands"][0]["target"], [1, 0])

    def test_no_path_plan_idles_without_inventing_contact_expectations(self):
        case = fixture(length=3)
        case["grid"] = [".#."]
        case["heights_mm"] = [[0, None, 0]]
        case["terrain_cells"] = []
        state = agent.new_state(case)
        self.assertEqual(agent.installed_plan(state)["status"], "no_path")
        with self.assertRaises(ValueError):
            act(state, "advance", steps=1, anticipation={"next_contact_error_ms": 0, "reason": "x"})
        state, outputs = act(state, "advance", steps=2)
        self.assertEqual([o["outcome"] for o in outputs], ["idle"])
        self.assertEqual((state["clock_ms"], state["attempted_moves"]), (250, 0))
        self.assertEqual(state["expectations"], [])

    def test_public_views_and_returned_results_do_not_alias_private_state(self):
        state = agent.new_state(fixture())
        original = copy.deepcopy(state)
        view = agent.packet(state)
        view["owned_terrain_model"]["heights_mm"][0][1] = 999
        view["installed_plan"]["commands"][0]["target"][0] = 999
        self.assertEqual(state, original)
        moved, outputs = act(state, "advance", steps=1)
        outputs[0]["to"][0] = 999
        outputs[0]["issued_command"]["target"][0] = 999
        self.assertEqual(moved["position"], [1, 0])
        self.assertEqual(moved["observations"][0]["to"], [1, 0])
        self.assertEqual(moved["observations"][0]["issued_command"]["target"], [1, 0])
        episode = agent.public_episode(moved)
        episode["plans"][0]["commands"][0]["target"][0] = 999
        self.assertEqual(agent.installed_plan(moved)["commands"][0]["target"], [1, 0])


if __name__ == "__main__":
    unittest.main()
