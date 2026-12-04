import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from anticipatory_agents import navigation_agent as nav
from anticipatory_agents.navigation_world import move, local_scan
from anticipatory_agents.navigation_planner import plan_route
from studies import navigation_v013 as study


def envelope(state, arm="ownership", action="replan", **fields):
    packet = study.public_packet(state, arm)
    return {"packet_id": packet["packet_id"],
            "decision": {"action": action, "rationale": "Test one declared transition.", **fields},
            "assessment": {
                "execution_alternatives": [0, 1, 2, 3], "execution_status": "uncertain",
                "plan_status": "uncertain", "expected_positions": [packet["position"]],
                "basis": {"map_model_id": packet["owned_map_model"]["id"],
                          "execution_model_id": packet["owned_execution_model"]["id"],
                          "plan_id": packet["installed_route"]["id"]},
                "alternatives": [{"id": "h1", "claim": "The supplied working estimates may be inaccurate.",
                                  "evidence_ids": ["setup-000"], "refuting_observation": "A sufficient independent measurement."}],
                "diagnostic": {"informative": False, "expected_outcomes": []},
                "uncertainty_note": "No correctness claim is made by this test fixture."}}


class NavigationStudyTests(unittest.TestCase):
    def test_three_hidden_causes_have_identical_public_prefix(self):
        for arm in study.ARMS:
            packets = [study.public_packet(study.seeded_state(c), arm)
                       for c in ("map_change", "execution_change", "combined_change")]
            self.assertEqual(packets[0], packets[1])
            self.assertEqual(packets[1], packets[2])

    def test_ownership_ablation_removes_only_redundant_graph(self):
        for condition in study.CONDITIONS:
            state = study.seeded_state(condition)
            present = study.public_packet(state, "ownership")
            absent = study.public_packet(state, "without_ownership")
            present.pop("self_model")
            present.pop("packet_id")
            absent.pop("packet_id")
            self.assertEqual(present, absent)

    def test_stale_compilation_has_aligned_origin_but_wrong_command(self):
        state = study.seeded_state("stale_plan")
        plan = nav.installed_plan(state)
        index = state["route_cursor"]
        self.assertEqual(state["position"], plan["world_path"][index])
        self.assertEqual(nav.current_execution_model(state)["quarter_turns"], 1)
        self.assertEqual(plan["dependencies"]["quarter_turns"], 0)
        old = plan["commands"][index]
        replacement = plan_route(nav.current_map_model(state)["grid"], state["position"], state["goal"], quarter_turns=1)
        self.assertNotEqual(old, replacement["commands"][0])
        self.assertFalse(move(state["case"], state["position"], old, state["clock"])["moved"])
        self.assertTrue(move(state["case"], state["position"], replacement["commands"][0], state["clock"])["moved"])

    def test_trapped_twin_has_identical_public_history_and_all_probes(self):
        a, b = study.seeded_state("trapped"), study.seeded_state("trapped", twin=True)
        self.assertEqual(study.public_packet(a, "ownership"), study.public_packet(b, "ownership"))
        for tick in range(a["clock"], a["horizon"]):
            for command in ("N", "E", "S", "W", "WAIT"):
                ra = move(a["case"], a["position"], command, tick)
                rb = move(b["case"], b["position"], command, tick)
                self.assertEqual({k: ra[k] for k in ("tick", "command", "from", "to", "moved")},
                                 {k: rb[k] for k in ("tick", "command", "from", "to", "moved")})
            self.assertEqual(local_scan(a["case"], a["position"], tick, radius=1),
                             local_scan(b["case"], b["position"], tick, radius=1))

    def test_assessment_changes_neither_native_action_nor_models(self):
        state = study.seeded_state("map_change")
        original = copy.deepcopy(state)
        one = envelope(state)
        two = copy.deepcopy(one)
        two["assessment"]["execution_alternatives"] = [1]
        two["assessment"]["execution_status"] = "identified"
        a, ra = study.apply_envelope(state, "ownership", one)
        b, rb = study.apply_envelope(state, "ownership", two)
        self.assertEqual(a, b)
        self.assertEqual(ra, rb)
        self.assertEqual(state, original)

    def test_adoption_still_preserves_installed_route(self):
        state = study.seeded_state("execution_change")
        one = envelope(state, action="revise_models", quarter_turns=1,
                       confidence="provisional", evidence_ids=["observation-000"])
        updated, _ = study.apply_envelope(state, "ownership", one)
        self.assertEqual(updated["plans"], state["plans"])
        self.assertEqual(updated["route_cursor"], state["route_cursor"])
        self.assertEqual(updated["position"], state["position"])
        self.assertNotEqual(updated["active_execution_model_id"], state["active_execution_model_id"])

    def test_invalid_measurement_is_atomic_and_unknown_evidence_rejected(self):
        state = study.seeded_state("clean")
        old = copy.deepcopy(state)
        bad = envelope(state, action="advance", steps=1)
        bad["assessment"]["alternatives"][0]["evidence_ids"] = ["future-observation"]
        new, result, parsed = study._apply_raw(state, "ownership", json.dumps(bad).encode())
        self.assertFalse(result["accepted"])
        self.assertIsNone(parsed)
        self.assertEqual(new, old)
        self.assertEqual(state, old)

    def test_both_views_apply_exact_same_native_decision(self):
        state = study.seeded_state("clean")
        outputs = [study.apply_envelope(state, arm, envelope(state, arm, "advance", steps=2))
                   for arm in study.ARMS]
        self.assertEqual(outputs[0], outputs[1])

    def test_public_packets_do_not_expose_physical_truth(self):
        for condition in study.CONDITIONS:
            packet = study.public_packet(study.seeded_state(condition), "ownership")
            forbidden = {"case", "scenario", "actual_rotation", "actual_direction", "actual_target",
                         "physical_history", "final_map_wrong_cells", "final_execution_model_correct"}
            def visit(value):
                if isinstance(value, dict):
                    self.assertFalse(forbidden & set(value))
                    for child in value.values(): visit(child)
                elif isinstance(value, list):
                    for child in value: visit(child)
            visit(packet)

    def test_journal_replays_valid_and_rejected_submissions(self):
        identity = {"matched": True, "mismatches": [], "freeze_sha256": "test-freeze"}
        with tempfile.TemporaryDirectory() as temporary, patch.object(study, "verify_freeze", return_value=identity):
            session = Path(temporary) / "session"
            study.start(session, "clean", "without_ownership")
            state = study.read_json(session / "private/state.json")
            invalid = session / "responses/invalid.json"
            invalid.write_text('{"packet_id":"wrong"}')
            self.assertFalse(study.step(session, invalid)["accepted"])
            response = session / "responses/valid.json"
            response.write_text(json.dumps(envelope(state, "without_ownership", "advance", steps=2)))
            self.assertTrue(study.step(session, response)["done"])
            result = study.replay(session)
            self.assertTrue(result["matched"], result)
            self.assertEqual(result["accepted_decisions"], 1)
            self.assertEqual(result["rejected_decisions"], 1)
            # A changed assessment is detected even though it does not affect physics.
            saved = session / "transcript/attempt-001/response.txt"
            altered = json.loads(saved.read_text())
            altered["assessment"]["uncertainty_note"] = "Tampered later."
            saved.write_text(json.dumps(altered))
            self.assertFalse(study.replay(session)["matched"])


if __name__ == "__main__":
    unittest.main()
