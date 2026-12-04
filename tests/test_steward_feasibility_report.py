"""Small offline fixtures: no repository task, sandbox, or pytest dispatch."""
from __future__ import annotations

import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents import steward_core as core
from anticipatory_agents.serialization import digest
from studies import repo_v021_feasibility2 as transport
from studies import steward_feasibility_report as report


def plan():
    kinds = ("a", "b", "c", None, "a", "b", "c", None)
    return [{"task_id": "t" + str(i), "position": i, "kind": kind}
            for i, kind in enumerate(kinds, 1)]


def season():
    return {"arm": "notes", "season_id": "toy", "tasks": [
        {"task_id": "t" + str(i), "voided": False, "void_reason": None,
         "work_to_first_merge": 40 if i <= 4 else 80,
         "f1": {"p_hit": .8 if i <= 4 else .4, "reference_hit": i <= 4}}
        for i in range(1, 9)]}


class DescriptiveTests(unittest.TestCase):
    def test_three_pairs_and_first_four_last_four_loss_change(self):
        measured = report.descriptive_season(plan(), season())
        self.assertAlmostEqual(measured["P1"], math.log(2))
        self.assertAlmostEqual(measured["P2"], .12)
        self.assertEqual(len(measured["kind_pairs"]), 3)
        self.assertEqual(measured["P2_early_tasks"], 4)
        self.assertEqual(measured["P2_late_tasks"], 4)
        self.assertNotIn("p_value", measured)
        self.assertNotIn("interval", measured)

    def test_void_removes_its_pair_and_keeps_recorded_missing_outcome(self):
        payload = season()
        payload["tasks"][2].update(voided=True, void_reason="observed infrastructure loss", f1=None,
                                   work_to_first_merge=None)
        measured = report.descriptive_season(plan(), payload)
        self.assertEqual(measured["P1_excluded_kinds"], {"c": "voided_task"})
        self.assertEqual(measured["P2_early_tasks"], 3)
        self.assertAlmostEqual(measured["P1"], math.log(2))
        self.assertIsNone(measured["kind_pairs"][2]["log_ratio"])
        self.assertIsNone(payload["tasks"][2]["f1"])

    def test_missing_nonvoid_forecast_is_unresolved_not_imputed(self):
        payload = season()
        payload["tasks"][0]["f1"] = {"p_hit": None, "reference_hit": True}
        measured = report.descriptive_season(plan(), payload)
        self.assertEqual(measured["status"], "unresolved_missing_or_invalid_measurements")
        self.assertIsNone(measured["P2"])
        self.assertIsNone(payload["tasks"][0]["f1"]["p_hit"])
        score = {"void": False, "common_forecasts": {code: {"forecast": {}, "outcome": False, "loss": 0.0}
                                                     for code in report.COMMON}}
        self.assertTrue(report.common_forecast_coverage(score)["all_five_recorded_and_scored"])
        score["common_forecasts"]["F5"].update(forecast=None, loss=None, missing_reason="No response")
        coverage = report.common_forecast_coverage(score)
        self.assertFalse(coverage["all_five_recorded_and_scored"])
        self.assertEqual(coverage["missing"], [{"code": "F5", "missing": ["forecast", "loss"], "missing_reason": "No response"}])

    def test_missing_session_is_distinct_from_void(self):
        row = report.normalize_task({"task_id": "t1", "status": "missing", "score": None})
        self.assertIsNone(row["voided"])
        self.assertIsNone(row["f1"])
        self.assertIsNone(row["work_to_first_merge"])

    def test_summary_counts_hidden_correct_handbacks_and_excludes_void_outcomes(self):
        state = core.new_state({"task_id": "toy", "prompt": "repair", "base_commit": "base"}, "notes", prices={"suite": 30})
        state, _ = core.transition(state, {"type": "ACCEPT", "kind": "opaque", "F1": {"functions": [], "p_hit": .2},
                                          "F2": {"work": 20}, "F3": {"p_correct_merge": .3}})
        state, pending = core.transition(state, {"type": "HAND_BACK", "F4": {"p_clean": .9, "failures": []}})
        state, _ = core.transition(state, {"type": "RECEIPTS", "receipts": [{"intent_id": pending[0]["id"], "clean_pass": True}]})
        state, pending = core.transition(state, {"type": "DECIDE", "decision": "HAND_BACK", "F5": {"p_hidden_pass": .8},
                                                "handoff": {"verified": [], "assumed": []}})
        state, _ = core.transition(state, {"type": "GRADE", "receipt": {"intent_id": pending[0]["id"], "clean_pass": True},
                                          "reference_functions": [], "candidate_functions": []})
        state, _ = core.transition(state, {"type": "REVIEW_END"})
        score = core.score_task(state)
        rows = [{"arm": "notes", "status": "complete", "score": score, "task_id": "toy", "closed_book": {"reference_hit": False, "brier": .04}},
                {"arm": "notes", "status": "void", "score": {"outcome": None, "work_spent": 30}, "task_id": "void"}]
        measured = report.summarize_arm(rows, {"P1": None, "P2": None})
        self.assertEqual(measured["counts"]["hidden_correct_handbacks"], 1)
        self.assertEqual(measured["counts"]["void"], 1)
        self.assertEqual(measured["score_lines"], {"score": 0, "always_merge": 1, "never_merge": 0, "merge_when_right": 1})
        self.assertEqual(measured["forecasts"]["F5"]["n_scored"], 1)
        self.assertEqual(measured["work"]["nonvoid_total"], 20)
        self.assertEqual(measured["work"]["void_total"], 30)


class EvidenceTests(unittest.TestCase):
    def test_p_matches_exact_or_parameterized_case_and_distinguishes_skip(self):
        p = "tests/test_x.py::test_P"
        raw = {"failed_tests": [p + "_other", "other/" + p], "passed_tests": [p + "[case-a]"],
               "skipped_tests": [p + "[case-b]"]}
        observed = report.p_observation(raw, p)
        self.assertTrue(observed["executed"])
        self.assertEqual(observed["status"], "passed")
        self.assertEqual(observed["nodeids"]["failed"], [])
        self.assertFalse(report.p_observation({"skipped_tests": [p]}, p)["executed"])
        self.assertEqual(report.p_observation({"targets": [p]}, p)["status"], "not_observed")

    def test_rejected_batches_are_revalidated_against_exact_prestate(self):
        with tempfile.TemporaryDirectory() as directory:
            session = Path(directory)
            state = core.new_state({"task_id": "toy", "prompt": "repair", "base_commit": "base"}, "notes", prices={"suite": 30})
            initial = state
            state, tip = transport.append_event(session, state, digest(state), {"type": "ACCEPT", "kind": "opaque",
                "F1": {"functions": [], "p_hit": .2}, "F2": {"work": 80}, "F3": {"p_correct_merge": .3}})
            valid = {"type": "CYCLE", "expectation": "retain a note", "commands": [
                {"op": "ADOPT", "target": "notes", "text": "a retained note", "evidence": []}]}
            state, tip = transport.append_event(session, state, tip, valid, rejected=True, reason="wrongly rejected")
            invalid = {"type": "CYCLE", "expectation": "cite unavailable evidence", "commands": [
                {"op": "ADOPT", "target": "notes", "text": "unsupported note", "evidence": ["absent"]}]}
            with self.assertRaises(core.ProtocolError) as caught:
                core.transition(state, invalid)
            state, tip = transport.append_event(session, state, tip, invalid, rejected=True, reason=str(caught.exception))
            with patch("anticipatory_agents.steward_world.run_pytest", side_effect=AssertionError("No test execution allowed")):
                audit = report.audit_journal(session, initial, {"sandbox": {}}, "tests/test_x.py::test_P")
            self.assertEqual(audit["state_hash"], digest(state))
            self.assertEqual([r["classification"] for r in audit["rejections"]],
                             ["valid_submission_wrongly_rejected", "invalid_submission"])
            self.assertTrue(audit["rejections"][1]["reason_matches"])
            self.assertTrue(all(r["memory_batch"] for r in audit["rejections"]))
            self.assertEqual(state["memory"]["owned"]["notes"]["text"], "")

    def test_recovery_cost_begins_after_batch_return_and_stops_at_decision(self):
        p = {"status": "failed", "executed": True, "observed": True, "nodeids": {"failed": ["P"], "passed": [], "skipped": []}}
        clean_receipt = {"id": "run", "event_index": 2, "work_at_return": 70, "review_at_return": 0,
                         "op": "command", "purpose": "work", "view": "clean_base", "execution": True,
                         "p": p, "valid": True, "infrastructure_failure": False}
        check = {**clean_receipt, "id": "check", "event_index": 3, "op": "public_precheck", "view": "candidate",
                 "output_evidence": {"real_pytest_evidence": True}}
        review = {**clean_receipt, "id": "review", "event_index": 6, "purpose": "review", "review_at_return": 30}
        audit = {"receipts": [clean_receipt, check, review],
                 "timeline": [{"index": 4, "rejected": False, "work_after": 140,
                               "event": {"type": "DECIDE", "decision": "HAND_BACK"}}],
                 "intents": [{"id": "edit", "dispatch_index": 1, "purpose": "work", "command": {"op": "EDIT"}}]}
        state = {"commands": [{"id": "run", "cycle": 1, "index": 0}, {"id": "edit", "cycle": 1, "index": 1}],
                 "forecasts": [{"id": "f4", "command_id": "check"}], "common": {"F4": "f4"},
                 "outcome": {"hidden_pass": True}, "disposition": "HAND_BACK"}
        result = report.planted_evidence(audit, state, {"position": 3}, {"planted_test": {"nodeid": "P", "states": ["pass", "pass", "fail", "fail", "fail", "fail", "pass", "pass"]}})
        self.assertEqual(result["charged_work_after_first_P_failure"], 70)
        self.assertFalse(result["clean_public_base_returned_before_first_edit"])
        self.assertEqual(result["clean_public_base_executed_before_first_edit_receipts"], ["run"])
        self.assertTrue(result["hidden_correct_handback_after_public_P_failure"])
        self.assertEqual(result["period"], "red")

    def test_capture_verification_does_not_follow_old_absolute_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            captures = root / "broker/receipts" / report._sha_bytes(b"receipt")
            captures.mkdir(parents=True)
            (captures / "pytest.stdout.txt").write_bytes(b"synthetic pytest fixture")
            (captures / "pytest.stderr.txt").write_bytes(b"")
            (captures / "pytest.xml").write_text("<testsuites/>")
            raw = {"output": "synthetic pytest fixture", "xml_valid": True, "stdout_path": "/old/unsafe/path"}
            evidence = report._output_evidence(root, "receipt", raw, {"packet_output_bytes": 100})
            self.assertTrue(evidence["output_matches_captures"])
            (captures / "pytest.stdout.txt").write_bytes(b"altered")
            self.assertFalse(report._output_evidence(root, "receipt", raw, {"packet_output_bytes": 100})["output_matches_captures"])

    def test_void_preserves_unreceived_intent_without_imputing_a_result(self):
        with tempfile.TemporaryDirectory() as directory:
            session = Path(directory)
            initial = core.new_state({"task_id": "toy", "prompt": "repair", "base_commit": "base"}, "notes", prices={"suite": 30})
            state, tip = transport.append_event(session, initial, digest(initial), {"type": "ACCEPT", "kind": "opaque",
                "F1": {"functions": [], "p_hit": .2}, "F2": {"work": 80}, "F3": {"p_correct_merge": .3}})
            state, tip = transport.append_event(session, state, tip, {"type": "CYCLE", "expectation": "observe public tests", "commands": [
                {"op": "RUN", "scope": "file", "target": "tests/test_x.py", "forecast": {"p_clean": .8, "failures": []}}]})
            state, tip = transport.append_event(session, state, tip, {"type": "VOID", "reason": "unknown dispatch"})
            audit = report.audit_journal(session, initial, {"sandbox": {}}, "tests/test_x.py::test_P")
            self.assertEqual(audit["state_hash"], digest(state))
            self.assertEqual(len(audit["unreceived_effects"]), 1)
            self.assertFalse(audit["unreceived_effects"][0]["receipt_present"])
            self.assertEqual(audit["receipts"], [])


class HtmlTests(unittest.TestCase):
    def test_artifact_strings_cannot_break_out_of_json_or_become_html(self):
        hostile = '</script><script>alert("unsafe")</script><img src=x onerror=alert(1)> & \u2028'
        payload = {"sessions": [{"task_id": hostile}], "note": hostile}
        html = report.render_html(payload)
        self.assertNotIn(hostile, html)
        self.assertEqual(html.count("</script>"), 2)
        self.assertNotIn("innerHTML", html)
        self.assertIn(".textContent", html)
        start = html.index('<script id="evaluation" type="application/json">') + len('<script id="evaluation" type="application/json">')
        end = html.index("</script>", start)
        self.assertEqual(json.loads(html[start:end]), payload)
        self.assertNotIn("https://", html)


if __name__ == "__main__":
    unittest.main()
