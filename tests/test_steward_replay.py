"""Verify archived edits and tested-tree identity without executing tests."""
from dataclasses import asdict
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents.serialization import digest, read_json, write_json
from anticipatory_agents.steward_replay import verify_world_replay
from anticipatory_agents.steward_sandbox import SandboxConfig
from anticipatory_agents.steward_world import RepositoryWorld, copy_tree, tree_digest


class SourceReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.session = Path(self.tmp.name) / "session"
        (self.session / "canonical/src/packaging").mkdir(parents=True)
        (self.session / "canonical/tests").mkdir()
        (self.session / "canonical/src/packaging/example.py").write_text("def f():\n    return 1\n")
        (self.session / "canonical/tests/test_example.py").write_text("def test_example():\n    assert True\n")
        copy_tree(self.session / "canonical", self.session / "public")
        (self.session / "oracle/tests").mkdir(parents=True)
        (self.session / "oracle/tests/test_hidden.py").write_text("def test_hidden():\n    assert True\n")
        config = {"history": [], "sandbox": asdict(SandboxConfig()), "oracle_overlay": "oracle",
                  "oracle_tree_digest": tree_digest(self.session / "oracle")}
        write_json(self.session / "config.json", config)
        self.world = RepositoryWorld(self.session / "candidate", self.session / "canonical",
                                     self.session / "public", self.session / "broker")
        self.index = 0

    def tearDown(self):
        self.tmp.cleanup()

    def record(self, intent, receipt):
        write_json(self.session / "journal" / f"{self.index:06d}.json", {
            "intents": [intent], "event": {"type": "CYCLE"}, "rejected": False})
        self.index += 1
        summary = {"intent_id": intent["id"], "raw_receipt_sha256": digest(receipt)}
        event = ({"type": "GRADE", "receipt": summary} if intent["op"] == "trusted_grade"
                 else {"type": "RECEIPTS", "receipts": [summary]})
        write_json(self.session / "journal" / f"{self.index:06d}.json", {
            "intents": [], "event": event, "rejected": False})
        self.index += 1

    def populate(self):
        commands = [
            {"op": "READ", "path": "src/packaging/example.py"},
            {"op": "EDIT", "path": "src/packaging/example.py", "old": "return 1", "new": "return 2"},
            {"op": "DIFF"},
        ]
        for n, command in enumerate(commands):
            identity = f"toy/effect/{n}"
            self.record({"id": identity, "op": "command", "command": command},
                        self.world.execute(identity, command))
        synthetic = {"valid": True, "infrastructure_failure": False, "clean_pass": True,
                     "status": "pass", "exit_code": 0, "failed_tests": [], "output": "synthetic fixture"}
        with patch("anticipatory_agents.steward_world.run_pytest", return_value=synthetic):
            self.record({"id": "precheck", "op": "public_precheck"}, self.world.precheck("precheck"))
            self.record({"id": "grade", "op": "trusted_grade"},
                        self.world.grade("grade", self.session / "oracle"))

    def test_source_and_fixed_test_trees_replay_after_relocation(self):
        self.populate()
        moved = Path(self.tmp.name) / "relocated"
        self.session.rename(moved)
        result = verify_world_replay(moved)
        self.assertTrue(result["exact"])
        self.assertEqual(result["non_execution_receipts_reproduced"], 3)
        self.assertEqual(result["execution_receipts_consumed"], 2)
        self.assertEqual(result["repository_tests_rerun"], 0)

    def test_unrecorded_candidate_change_fails_replay(self):
        self.populate()
        (self.session / "candidate/src/packaging/example.py").write_text("def f():\n    return 3\n")
        with self.assertRaisesRegex(ValueError, "final candidate differs"):
            verify_world_replay(self.session)

    def test_mutated_execution_receipt_fails_hash_check(self):
        self.populate()
        key = hashlib.sha256(b"grade").hexdigest()
        path = self.session / "broker/commands" / (key + ".json")
        raw = read_json(path)
        raw["receipt"]["clean_pass"] = False
        write_json(path, raw)
        with self.assertRaisesRegex(ValueError, "raw receipt differs"):
            verify_world_replay(self.session)


if __name__ == "__main__":
    unittest.main()
