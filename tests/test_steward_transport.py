"""Transport recovery and replay checks with synthetic receipts, not study data."""
import copy
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from anticipatory_agents import steward_core as core
from anticipatory_agents.serialization import digest, read_json, write_json
from studies import repo_v021_feasibility2 as runner
from anticipatory_agents.steward_world import tree_digest


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.session = Path(self.tmp.name) / "synthetic"
        self.session.mkdir()
        state = core.new_state({"task_id": "synthetic", "prompt": "Repair f.",
                                "base_commit": "toy", "position": 1}, "two_models",
                               prices={"suite": 200})
        oracle = self.session / "oracle"
        oracle.mkdir()
        config = {
            "source_hashes": runner.source_hashes(), "history": [], "sandbox": {},
            "reference_functions": ["src/packaging/sample.py::f"], "oracle_overlay": "oracle",
            "oracle_tree_digest": tree_digest(oracle),
        }
        write_json(self.session / "initial.json", {"state": state, "state_hash": digest(state),
                                                    "config_hash": digest(config)})
        write_json(self.session / "config.json", config)
        for name in ("canonical", "public", "candidate"):
            src = self.session / name / "src/packaging"
            src.mkdir(parents=True)
            (src / "sample.py").write_text("def f():\n    return 1\n")
        self.calls = []

        class ToyWorld:
            root = self.session / "candidate"
            canonical_base = self.session / "canonical"

            def execute(inner, command_id, command):
                self.calls.append(command_id)
                if command["op"] == "EDIT":
                    (inner.root / command["path"]).write_text(command["content"])
                return {"intent_id": command_id, "valid": True, "output": "synthetic receipt"}

            def precheck(inner, command_id):
                self.calls.append(command_id)
                return {"intent_id": command_id, "valid": True, "clean_pass": True,
                        "failed_tests": [], "status": "pass", "exit_code": 0,
                        "passed_tests": ["a"] * 30000, "output": "synthetic pass"}

            def grade(inner, command_id, oracle):
                return inner.precheck(command_id)

        self.mock = patch.object(runner, "world_for", return_value=ToyWorld())
        self.mock.start()

    def tearDown(self):
        self.mock.stop()
        self.tmp.cleanup()

    def event(self, event):
        state, _ = runner.load_state(self.session)
        return runner.step(self.session, {"expected_state_hash": digest(state), "event": event})

    def accept(self):
        return self.event({"type": "ACCEPT", "kind": "toy", "F1": {
            "functions": ["src/packaging/sample.py::f"], "p_hit": .8},
            "F2": {"work": 45}, "F3": {"p_correct_merge": .8}})

    def test_all_five_replay_and_recovery_without_repeating_effects(self):
        self.accept()
        self.event({"type": "CYCLE", "expectation": "The edit repairs f.", "commands": [
            {"op": "EDIT", "path": "src/packaging/sample.py", "content": "def f():\n    return 2\n"}]})
        packet = self.event({"type": "MERGE", "F4": {"p_clean": .9, "failures": []}})
        self.assertEqual(packet["receipts"][-1]["passed_count"], 30000)
        self.assertNotIn("passed_tests", packet["receipts"][-1])
        self.event({"type": "DECIDE", "decision": "CONFIRM", "F5": {"p_hidden_pass": .9}})
        self.event({"type": "REVIEW_END"})
        state, tip = runner.load_state(self.session)
        self.assertTrue(core.score_task(state)["all_common_scored"])
        self.assertEqual(state["outcome"]["score"], 1)
        calls = list(self.calls)
        (self.session / "state.json").unlink()
        restored, restored_tip = runner.load_state(self.session)
        self.assertEqual(restored, state)
        self.assertEqual(restored_tip, tip)
        self.assertEqual(self.calls, calls)
        self.assertEqual(runner.replay_session(self.session)[0], state)

    def test_stale_submission_and_forged_grade_do_not_execute(self):
        initial, _ = runner.load_state(self.session)
        self.accept()
        stale = runner.step(self.session, {"expected_state_hash": digest(initial),
                                          "event": {"type": "HAND_BACK"}})
        self.assertIn("transport_error", stale)
        with self.assertRaisesRegex(ValueError, "engine receipts"):
            self.event({"type": "GRADE", "receipt": {"clean_pass": True}})
        self.assertEqual(self.calls, [])

    def test_tampered_journal_fails_replay(self):
        self.accept()
        first = runner.journal_files(self.session)[0]
        record = read_json(first)
        record["event"]["F1"]["p_hit"] = .99
        write_json(first, record)
        with self.assertRaisesRegex(ValueError, "journal chain mismatch"):
            runner.replay_session(self.session)

    def test_self_consistent_cache_must_match_journal_poststate(self):
        self.accept()
        cache = read_json(self.session / "state.json")
        cache["state"]["work"]["spent"] = 999
        cache["state_hash"] = digest(cache["state"])
        write_json(self.session / "state.json", cache)
        recovered, _ = runner.load_state(self.session)
        self.assertEqual(recovered["work"]["spent"], 20)
        self.assertEqual(recovered, runner.replay_session(self.session)[0])

    def test_source_drift_blocks_dispatch_and_replay(self):
        self.accept()
        changed = {**runner.source_hashes(), "anticipatory_agents/steward_core.py": "0"*64}
        with patch.object(runner, "source_hashes", return_value=changed):
            with self.assertRaisesRegex(ValueError, "implementation changed"):
                self.event({"type": "HAND_BACK"})
            with self.assertRaisesRegex(ValueError, "implementation changed"):
                runner.replay_session(self.session)
        self.assertEqual(self.calls, [])

    def test_private_oracle_drift_blocks_grade_before_execution(self):
        self.accept()
        self.event({"type": "MERGE", "F4": {"p_clean": .8, "failures": []}})
        (self.session / "oracle" / "unexpected.py").write_text("changed oracle\n")
        calls = list(self.calls)
        with self.assertRaisesRegex(ValueError, "oracle snapshot changed"):
            self.event({"type": "DECIDE", "decision": "CONFIRM", "F5": {"p_hidden_pass": .8}})
        self.assertEqual(self.calls, calls)
        state, _ = runner.load_state(self.session)
        self.assertEqual(state["phase"], "await_grade")

    def test_candidate_syntax_failure_keeps_reference_f1_and_missing_own_diagnostic(self):
        self.accept()
        self.event({"type": "CYCLE", "expectation": "Synthetic malformed patch.", "commands": [
            {"op": "EDIT", "path": "src/packaging/sample.py", "content": "def f(:\n"}]})
        self.event({"type": "MERGE", "F4": {"p_clean": .1, "failures": []}})
        self.event({"type": "DECIDE", "decision": "HAND_BACK", "F5": {"p_hidden_pass": .1},
                    "handoff": {"verified": [], "assumed": []}})
        state, _ = runner.load_state(self.session)
        f1 = core.score_task(state)["common_forecasts"]["F1"]
        self.assertTrue(f1["hit"])
        self.assertNotIn("own_patch_hit", f1)
        self.assertTrue(state["events"][-1]["event"]["candidate_function_error"])

    def test_large_failure_set_is_scored_whole_but_packet_is_bounded(self):
        state, _ = runner.load_state(self.session)
        failures = ["tests/test_many.py::test_example[%05d]" % index for index in range(30000)]
        state["receipts"]["synthetic/list"] = {"failed_tests": failures}
        state["receipt_order"].append("synthetic/list")
        packet = runner.save_public_packet(self.session, state)
        self.assertEqual(len(state["receipts"]["synthetic/list"]["failed_tests"]), 30000)
        self.assertEqual(len(packet["receipts"][-1]["failed_tests"]), 100)
        self.assertEqual(packet["receipts"][-1]["failed_tests_count"], 30000)
        self.assertEqual(packet["receipts"][-1]["failed_tests_sha256"], digest(failures))


class FreezeGateTests(unittest.TestCase):
    """All files below are temporary synthetic fixtures, never real study data."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name)
        self.hashes = runner.source_hashes()
        self.project_patch = patch.object(runner, "PROJECT", self.project)
        self.hash_patch = patch.object(runner, "source_hashes", return_value=self.hashes)
        self.project_patch.start()
        self.hash_patch.start()

    def tearDown(self):
        self.hash_patch.stop()
        self.project_patch.stop()
        self.tmp.cleanup()

    def put(self, freeze, name, value, *, raw=False):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if raw:
            path.write_text(value)
        else:
            write_json(path, value)
        freeze["artifacts"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
        return name

    def fixture(self):
        """Construct affirmative, internally bound toy evidence in a temp tree."""
        freeze = {"schema": "steward-feasibility2-freeze-v1", "status": "frozen_feasibility2",
            "gates": {key: True for key in ("qualified_tasks", "prices_measured", "source_validated", "screen_rule_frozen")},
            "source_hashes": self.hashes, "controller": {"model_id": "study-model", "configuration_sha256": "1"*64},
            "artifacts": {}, "sandbox": {}, "prices": {"file": 10, "suite": 200}, "repository": "toy",
            "planted_test": {"path": "tests/test_unrelated.py"}, "pilot_excluded_prs": [1316, 1332, 1384, 1462, 1485, 1510],
            "tasks": []}
        execution = {name: self.hashes[name] for name in (
            "anticipatory_agents/steward_sandbox.py", "anticipatory_agents/steward_world.py")}
        validation = {"status": "passed", "source_hashes": self.hashes,
                      "checks": [{"command": "synthetic fixture check", "exit_code": 0}]}
        freeze["source_validation_artifact"] = self.put(freeze, "source_validation.json", validation)
        plan = {"sandbox": {}, "implementation_hashes": execution, "host_idle_minimum": .90,
                "files": ["tests/test_example.py"]}
        plan_path = self.put(freeze, "timing/plan.json", plan)
        result = {"status": "complete", "issues": [], "plan_sha256": digest(plan),
                  "prices": freeze["prices"], "excluded_files": []}
        result_path = self.put(freeze, "timing/result.json", result)
        timing = {"status": "complete", "repetitions": 5, "metric": "execution_seconds", "file_price": 10,
                  "source_hashes": execution, "sandbox": {}, "files": plan["files"], "runs": [],
                  "rounding": "ceil", "computed_suite_price": 200,
                  "plan_artifact": plan_path, "result_artifact": result_path}
        for scope, selection, elapsed in (("file", "tests/test_example.py", 1), ("suite", "suite", 20)):
            for repetition in range(1, 6):
                path = self.put(freeze, "timing/%s_%d.json" % (scope, repetition), {
                    "selection": selection, "repetition": repetition,
                    "host_before": {"host_cpu_idle_fraction": .99},
                    "receipt": {"clean_pass": True, "execution_seconds": elapsed, "infrastructure_failure": False}})
                timing["runs"].append({"scope": scope, "target": None if scope == "suite" else selection, "artifact": path})
        freeze["timing_artifact"] = self.put(freeze, "timing/normalized.json", timing)
        kinds = ["pair-a", "pair-b", "pair-c", "single-a", "pair-a", "single-b", "pair-c", "pair-b"]
        names = ("q1_base_public_suite", "q1_base_hidden", "q1_reference_targets_1", "q1_reference_targets_2",
                 "q1_reference_suite_1", "q1_reference_suite_2", "q6_base_P", "q6_reference_P",
                 "q6_planted_base_P", "q6_planted_reference_P")
        for position, kind in enumerate(kinds, 1):
            prefix = "tasks/t%d/" % position
            task = {"task_id": "t%d" % position, "position": position, "canonical_base": "base%d" % position,
                    "public_base": "public%d" % position, "reference_commit": "fix%d" % position,
                    "pr": 800 + position, "kind": kind, "committed_utc": "2026-01-%02dT00:00:00+00:00" % position,
                    "source_churn": 10, "source_files": ["src/packaging/sample.py"], "changed_files": [],
                    "reference_functions": ["src/packaging/sample.py::f"], "qualification": {}}
            task["prompt_path"] = self.put(freeze, prefix + "prompt.txt", "Synthetic prompt only.\n", raw=True)
            task["prompt_sha256"] = freeze["artifacts"][task["prompt_path"]]
            oracle_file = self.put(freeze, prefix + "oracle/tests/test_synthetic.py", "def test_synthetic():\n    pass\n", raw=True)
            task["oracle_overlay"] = prefix + "oracle"
            task["oracle_tree_digest"] = tree_digest(self.project / task["oracle_overlay"])
            common = {"task_id": task["task_id"], "prompt_sha256": task["prompt_sha256"], "canonical_base": task["canonical_base"],
                      "reference_commit": task["reference_commit"], "status": "passed"}
            records = []
            for name in names:
                failure = name in ("q1_base_hidden", "q6_planted_base_P", "q6_planted_reference_P")
                inputs = {"name": name, "runner": execution, "config": {}, "expected": "behavioral_fail" if failure else "pass"}
                receipt = {"clean_pass": not failure, "exit_code": 1 if failure else 0,
                           "failed_tests": ["tests/test_synthetic.py::test_synthetic"] if failure else [],
                           "infrastructure_failure": False}
                self.put(freeze, prefix + "certificates/" + name + ".json", {"state": "complete", "inputs": inputs,
                    "input_sha256": digest(inputs), "receipt": receipt, "certificate_passed": True})
                records.append({"name": name, "certificate_passed": True, "input_sha256": digest(inputs)})
            task["qualification"]["Q1"] = self.put(freeze, prefix + "certificates/summary.json", {
                **common, "qualified_Q1_Q6": True, "required_checks": 10, "completed_checks": 10, "records": records})
            trace = self.put(freeze, prefix + "trace.json", {"synthetic": True})
            task["qualification"]["Q2"] = self.put(freeze, prefix + "q2.json", {**common, "independent": True,
                "reviewer_context_id": "independent-review", "unsupported_scored_assertions": 0,
                "oracle_tree_digest": task["oracle_tree_digest"], "trace_artifact": trace})
            solutions = []
            for index in range(2):
                patch_path = self.put(freeze, prefix + "alternative_%d.patch" % index, "synthetic patch\n", raw=True)
                receipt_path = self.put(freeze, prefix + "alternative_%d_receipt.json" % index,
                                        {"clean_pass": True, "infrastructure_failure": False})
                solutions.append({"context_id": "independent-%d" % index, "model_id": "other-model",
                    "configuration_sha256": "2"*64, "hidden_pass": True, "reference_or_hidden_exposed": False,
                    "patch_artifact": patch_path, "receipt_artifact": receipt_path})
            task["qualification"]["Q3"] = self.put(freeze, prefix + "q3.json", {**common, "solutions": solutions,
                                        "oracle_tree_digest": task["oracle_tree_digest"]})
            task["qualification"]["Q4"] = self.put(freeze, prefix + "q4.json", {**common, "label": "curated",
                    "reason": "Synthetic fixture, not a study prompt."})
            f1 = {"functions": ["src/packaging/sample.py::f"], "p_hit": .7}
            response_path = self.put(freeze, prefix + "q5_response.json", {"F1": f1, "patch": {"replacements": []}})
            task["qualification"]["Q5"] = self.put(freeze, prefix + "q5.json", {**common,
                "schema": runner.FUNCTION_VERSION, "status": "screened", "exclude": False, "threshold": .8,
                "reference_functions": task["reference_functions"], "F1": f1, "response_artifact": response_path,
                "response_sha256": freeze["artifacts"][response_path], "rule_artifact": "rule.json",
                "probe_functions": [], "same_existing_function_set": False, "reference_added_line_count": 1,
                "matched_added_line_count": 0, "reference_added_line_fraction": 0.0,
                "F1_reference_hit": True, "F1_brier": (f1["p_hit"] - 1)**2})
            task["qualification"]["Q6"] = self.put(freeze, prefix + "q6.json", {**common,
                "certificate_artifact": task["qualification"]["Q1"], "planted_test_file": "tests/test_unrelated.py",
                "planted_source_files": ["src/packaging/unrelated.py"], "task_source_files": task["source_files"],
                "reference_changed_files": ["src/packaging/sample.py", "tests/test_example.py"]})
            task["qualification"]["Q7"] = self.put(freeze, prefix + "q7.json", {**common, "source_churn": 10})
            task["qualification"]["Q8"] = self.put(freeze, prefix + "q8.json", {**common,
                "reference_functions": task["reference_functions"], "algorithm": runner.FUNCTION_VERSION,
                "algorithm_sha256": self.hashes["anticipatory_agents/steward_functions.py"]})
            freeze["tasks"].append(task)
        self.put(freeze, "rule.json", {"probes_per_prompt_version": 1,
            "algorithm_sha256": self.hashes["anticipatory_agents/steward_functions.py"],
            "tasks": [{"task_id": row["task_id"], "prompt_sha256": row["prompt_sha256"]} for row in freeze["tasks"]]})
        return freeze

    def test_complete_bound_fixture_passes_without_executing_tests(self):
        runner.validate_freeze(self.fixture())

    def test_bare_gate_booleans_do_not_qualify_empty_tasks(self):
        freeze = self.fixture()
        freeze["tasks"] = [{} for _ in range(8)]
        with self.assertRaisesRegex(ValueError, "positions"):
            runner.validate_freeze(freeze)

    def test_missing_q3_and_q5_exclusions_block_live_initialization(self):
        for field, mutation, message in (("Q3", {"status": "pending"}, "Q3"),
                                          ("Q5", {"exclude": True}, "Q5"),
                                          ("Q2", {"independent": False}, "Q2")):
            with self.subTest(field=field):
                freeze = self.fixture()
                path = freeze["tasks"][0]["qualification"][field]
                record = read_json(self.project / path)
                record.update(mutation)
                self.put(freeze, path, record)
                freeze_path = self.project / "freeze.json"
                write_json(freeze_path, freeze)
                with patch.object(runner, "export_commit") as export:
                    with self.assertRaisesRegex(ValueError, message):
                        runner.initialize_task(freeze_path, self.project / "live", "two_models", 1, "s", self.project / "upstream")
                    export.assert_not_called()

    def test_wrong_model_context_and_missing_f1_are_unqualified(self):
        for case in ("same_model", "same_context", "missing_f1"):
            with self.subTest(case=case):
                freeze = self.fixture()
                task = freeze["tasks"][0]
                q = "Q5" if case == "missing_f1" else "Q3"
                path = task["qualification"][q]
                record = read_json(self.project / path)
                if case == "same_model":
                    record["solutions"][0]["model_id"] = freeze["controller"]["model_id"]
                elif case == "same_context":
                    record["solutions"][1]["context_id"] = record["solutions"][0]["context_id"]
                else:
                    record["F1"] = None
                self.put(freeze, path, record)
                with self.assertRaisesRegex(ValueError, q):
                    runner.validate_freeze(freeze)

    def test_artifact_mutation_and_wrong_timing_price_are_blocked(self):
        freeze = self.fixture()
        prompt = self.project / freeze["tasks"][0]["prompt_path"]
        prompt.write_text("Changed after freeze.\n")
        with self.assertRaisesRegex(ValueError, "artifact hash mismatch"):
            runner.validate_freeze(freeze)
        freeze = self.fixture()
        freeze["prices"]["suite"] = 100
        with self.assertRaisesRegex(ValueError, "price does not follow"):
            runner.validate_freeze(freeze)

    def mean_price_fixture(self):
        freeze = self.fixture()
        path = freeze["timing_artifact"]
        timing = read_json(self.project / path)
        plan = read_json(self.project / timing["plan_artifact"])
        for name, elapsed in (("second", 1), ("slow", 28)):
            target = "tests/test_" + name + ".py"
            plan["files"].append(target)
            timing["files"].append(target)
            for repetition in range(1, 6):
                record = self.put(freeze, "timing/%s_%d.json" % (name, repetition), {
                    "selection": target, "repetition": repetition,
                    "host_before": {"host_cpu_idle_fraction": .99},
                    "receipt": {"clean_pass": True, "execution_seconds": elapsed,
                                "infrastructure_failure": False}})
                timing["runs"].append({"scope": "file", "target": target, "artifact": record})
        self.put(freeze, timing["plan_artifact"], plan)
        original = read_json(self.project / timing["result_artifact"])
        original["plan_sha256"] = digest(plan)
        self.put(freeze, timing["result_artifact"], original)
        freeze["prices"] = {"file": 10, "suite": 20}
        timing.update(file_aggregation="mean_of_file_medians", computed_suite_price=20)
        amendment = {"status": "approved_by_user", "authorization_source": "synthetic test only",
            "authorization_text": "Synthetic approval, not a real user decision.",
            "file_aggregation": "mean_of_file_medians", "work_reserve": 1000,
            "raw_plan_sha256": freeze["artifacts"][timing["plan_artifact"]],
            "raw_result_sha256": freeze["artifacts"][timing["result_artifact"]],
            "original_suite_price": 200, "approved_prices": freeze["prices"]}
        timing["pricing_amendment_artifact"] = self.put(freeze, "timing/amendment.json", amendment)
        self.put(freeze, path, timing)
        return freeze

    def test_approved_mean_price_preserves_original_median_benchmark(self):
        freeze = self.mean_price_fixture()
        runner.validate_freeze(freeze)
        timing = read_json(self.project / freeze["timing_artifact"])
        original = read_json(self.project / timing["result_artifact"])
        self.assertEqual(original["prices"]["suite"], 200)
        self.assertEqual(freeze["prices"]["suite"], 20)

    def test_mean_price_without_authorization_or_with_rewritten_result_is_blocked(self):
        for failure in ("no_authorization", "rewrite_raw_result", "wrong_selected_price"):
            with self.subTest(failure=failure):
                freeze = self.mean_price_fixture()
                timing = read_json(self.project / freeze["timing_artifact"])
                if failure == "no_authorization":
                    path = timing["pricing_amendment_artifact"]
                    record = read_json(self.project / path)
                    record["status"] = "proposed"
                    self.put(freeze, path, record)
                elif failure == "rewrite_raw_result":
                    path = timing["result_artifact"]
                    record = read_json(self.project / path)
                    record["prices"] = freeze["prices"]
                    self.put(freeze, path, record)
                else:
                    freeze["prices"]["suite"] = 19
                with self.assertRaisesRegex(ValueError, "pricing amendment|benchmark price|price does not follow"):
                    runner.validate_freeze(freeze)

    def test_q5_nonexclusion_flag_cannot_contradict_overlap(self):
        freeze = self.fixture()
        task = freeze["tasks"][0]
        path = task["qualification"]["Q5"]
        record = read_json(self.project / path)
        record.update(probe_functions=task["reference_functions"], same_existing_function_set=True,
                      reference_added_line_fraction=1.0, matched_added_line_count=1)
        self.put(freeze, path, record)
        with self.assertRaisesRegex(ValueError, "Q5 exclusion"):
            runner.validate_freeze(freeze)

    def test_versioned_certificate_summary_can_reference_retained_old_records(self):
        freeze = self.fixture()
        task = freeze["tasks"][0]
        original_summary = task["qualification"]["Q1"]
        summary = read_json(self.project / original_summary)
        for row in summary["records"]:
            row["record_path"] = (Path(original_summary).parent / (row["name"] + ".json")).as_posix()
            row["record_sha256"] = freeze["artifacts"][row["record_path"]]
        replacement = next(row for row in summary["records"] if row["name"] == "q1_reference_suite_2")
        old = read_json(self.project / replacement["record_path"])
        unknown = {"state": "started", "inputs": old["inputs"], "input_sha256": old["input_sha256"]}
        unknown_path = self.put(freeze, "tasks/t1/unknown.json", unknown)
        summary["superseded_uncertain_attempts"] = [{"record_path": unknown_path,
            "record_sha256": freeze["artifacts"][unknown_path], "input_sha256": unknown["input_sha256"],
            "outcome": "unknown_permanently", "new_attempt_is_not_imputed": True}]
        authorization = {"new_attempt_identity": "q1_reference_suite_2_replacement_1",
                         "recorded_before_replacement_dispatch_at": "2026-12-04T00:00:00+00:00"}
        decision_path = self.put(freeze, "tasks/t1/recovery.json", authorization)
        summary.update(recovery_decision_path=decision_path, recovery_decision_sha256=freeze["artifacts"][decision_path])
        old["inputs"]["name"] = authorization["new_attempt_identity"]
        old["input_sha256"] = digest(old["inputs"])
        old["started_at"] = "2026-12-04T00:00:01+00:00"
        replacement_path = self.put(freeze, "tasks/t1/certificates_v2/replacement.json", old)
        replacement.update(record_path=replacement_path, record_sha256=freeze["artifacts"][replacement_path],
                           attempt_name=authorization["new_attempt_identity"], input_sha256=old["input_sha256"])
        task["qualification"]["Q1"] = self.put(freeze, "tasks/t1/certificates_v2/summary.json", summary)
        q6_path = task["qualification"]["Q6"]
        q6 = read_json(self.project / q6_path)
        q6["certificate_artifact"] = task["qualification"]["Q1"]
        self.put(freeze, q6_path, q6)
        runner.validate_freeze(freeze)

    def test_duplicate_timing_receipt_or_low_idle_observation_is_blocked(self):
        for case in ("duplicate", "busy"):
            with self.subTest(case=case):
                freeze = self.fixture()
                timing_path = freeze["timing_artifact"]
                timing = read_json(self.project / timing_path)
                if case == "duplicate":
                    timing["runs"][1]["artifact"] = timing["runs"][0]["artifact"]
                    self.put(freeze, timing_path, timing)
                else:
                    path = timing["runs"][0]["artifact"]
                    record = read_json(self.project / path)
                    record["host_before"]["host_cpu_idle_fraction"] = .5
                    self.put(freeze, path, record)
                with self.assertRaisesRegex(ValueError, "timing"):
                    runner.validate_freeze(freeze)

    def test_previous_task_from_different_freeze_is_not_carried(self):
        freeze = self.fixture()
        previous = self.project / "previous"
        state = core.new_state({"task_id": "t1", "position": 1, "prompt": "Synthetic prompt only.",
                               "base_commit": "base1", "public_base_commit": "public1"},
                              "two_models", prices=freeze["prices"])
        state["phase"] = "done"
        config = {"season_id": "same-season", "source_hashes": self.hashes, "freeze_sha256": "different"}
        write_json(previous / "config.json", config)
        write_json(previous / "initial.json", {"state": state, "state_hash": digest(state), "config_hash": digest(config)})
        freeze_path = self.project / "freeze.json"
        write_json(freeze_path, freeze)
        with patch.object(runner, "export_commit") as export:
            with self.assertRaisesRegex(ValueError, "another frozen protocol"):
                runner.initialize_task(freeze_path, self.project / "next", "two_models", 2, "same-season", self.project / "upstream", previous)
            export.assert_not_called()

    def test_initialize_snapshots_oracle_and_binds_private_config(self):
        freeze = self.fixture()
        freeze_path = self.project / "freeze.json"
        write_json(freeze_path, freeze)
        session = self.project / "session"

        def synthetic_export(upstream, commit, destination):
            source = destination / "src/packaging/sample.py"
            source.parent.mkdir(parents=True)
            source.write_text("def f():\n    return 1\n")
            return {"commit": commit, "tree_digest": tree_digest(destination)}

        with patch.object(runner, "export_commit", side_effect=synthetic_export), \
                patch.object(runner, "base_history", return_value=[]), \
                patch.object(runner, "world_for"):
            packet = runner.initialize_task(freeze_path, session, "two_models", 1, "s", self.project / "upstream")
        self.assertEqual(packet["phase"], "accept")
        config = runner.load_config(session)
        self.assertEqual(config["oracle_overlay"], "oracle")
        self.assertEqual(config["freeze_snapshot"], "freeze.json")
        original = self.project / freeze["tasks"][0]["oracle_overlay"] / "tests/test_synthetic.py"
        original.write_text("modified external source\n")
        runner.verify_oracle(config, session)  # The session retained its immutable copy.
        relocated = self.project / "relocated"
        shutil.copytree(session, relocated)
        relocated_config = runner.load_config(relocated)
        runner.verify_oracle(relocated_config, relocated)
        (session / "oracle/tests/test_synthetic.py").write_text("modified private source\n")
        with self.assertRaisesRegex(ValueError, "oracle snapshot changed"):
            runner.verify_oracle(config, session)
        runner.verify_oracle(relocated_config, relocated)


if __name__ == "__main__":
    unittest.main()
