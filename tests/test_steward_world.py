import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents.steward_sandbox import SandboxConfig
from anticipatory_agents.steward_world import (
    BrokerError, RepositoryWorld, UncertainCommand, base_history, copy_tree,
    export_commit, make_grading_tree,
)


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.canonical = self.base / "canonical"
        (self.canonical / "src/example").mkdir(parents=True)
        (self.canonical / "tests").mkdir()
        (self.canonical / "src/example/__init__.py").write_text("VALUE = 1\n")
        (self.canonical / "tests/test_case.py").write_text("from example import VALUE\ndef test_value():\n    assert VALUE == 1\n")
        (self.canonical / "pyproject.toml").write_text("# canonical config\n")
        self.public = self.base / "public"
        copy_tree(self.canonical, self.public)
        self.world = RepositoryWorld(self.base / "actor", self.canonical, self.public,
                                     self.base / "journal", package_roots=("src/example",),
                                     history=[{"commit": "abc", "subject": "past commit"}])

    def test_path_and_harness_boundaries(self):
        for i, path in enumerate(("../host.py", "/tmp/host.py", "tests/../../host.py",
                                  "src/other/file.py", "tests/conftest.py", "pyproject.toml",
                                  "tests/sitecustomize.py", "tests/.hidden/file.py")):
            receipt = self.world.execute(f"reject-{i}", {"op": "EDIT", "path": path, "content": "x=1"})
            self.assertFalse(receipt["valid"], path)
            self.assertFalse(receipt["infrastructure_failure"])
        (self.world.root / "tests/leak.py").symlink_to("/etc/passwd")
        read = self.world.execute("symlink", {"op": "READ", "path": "tests/leak.py"})
        self.assertFalse(read["valid"])
        self.assertFalse(self.world.execute("malformed", {"op": []})["valid"])

    def test_edit_replacement_is_exact_bounded_and_revert_uses_public_base(self):
        path = "src/example/__init__.py"
        edited = self.world.execute("edit", {"op": "EDIT", "path": path, "old": "VALUE = 1", "new": "VALUE = 2"})
        self.assertTrue(edited["valid"])
        self.assertEqual((self.world.root / path).read_text(), "VALUE = 2\n")
        missing = self.world.execute("missing", {"op": "EDIT", "path": path, "old": "VALUE = 1", "new": "VALUE = 3"})
        self.assertFalse(missing["valid"])
        oversized = self.world.execute("oversized", {"op": "EDIT", "path": path, "content": "x" * 65537})
        self.assertFalse(oversized["valid"])
        self.world.execute("revert", {"op": "REVERT", "path": path})
        self.assertEqual((self.world.root / path).read_text(), "VALUE = 1\n")

    def test_completed_command_is_cached_and_id_reuse_rejected(self):
        command = {"op": "EDIT", "path": "src/example/__init__.py", "old": "VALUE = 1", "new": "VALUE = 2"}
        first = self.world.execute("unique", command)
        with patch.object(self.world, "_command", side_effect=AssertionError("must not rerun")):
            second = self.world.execute("unique", command)
        self.assertEqual(first, second)
        with self.assertRaises(BrokerError):
            self.world.execute("unique", {"op": "LIST"})

    def test_interrupted_effect_is_never_retried(self):
        command = {"op": "LIST"}
        with patch.object(self.world, "_command", side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError):
                self.world.execute("uncertain", command)
        with self.assertRaises(UncertainCommand):
            self.world.execute("uncertain", command)
        journal = json.loads(next((self.world.journal_dir / "commands").glob("*.json")).read_text())
        self.assertEqual(journal["state"], "dispatched")

    def test_literal_search_read_diff_and_log_are_bounded(self):
        self.world.execute("edit", {"op": "EDIT", "path": "src/example/__init__.py", "content": "VALUE = 2\n"})
        self.assertIn("VALUE = 2", self.world.execute("read", {"op": "READ", "path": "src/example/__init__.py"})["output"])
        self.assertIn("src/example/__init__.py:1", self.world.execute("search", {"op": "SEARCH", "pattern": "VALUE"})["output"])
        self.assertIn("+VALUE = 2", self.world.execute("diff", {"op": "DIFF"})["output"])
        self.assertEqual(self.world.execute("log", {"op": "LOG"})["history"][0]["subject"], "past commit")
        self.assertFalse(self.world.execute("regex", {"op": "SEARCH", "pattern": "x", "literal": False})["valid"])

    def test_grade_copies_only_allowed_source_and_honors_deletions(self):
        (self.world.root / "tests/test_case.py").write_text("def test_fake(): pass\n")
        (self.world.root / "pyproject.toml").write_text("# actor config\n")
        (self.world.root / "src/example/__init__.py").write_text("VALUE = 2\n")
        (self.world.root / "pytest.py").write_text("raise RuntimeError('actor launcher')\n")
        target = self.base / "grade"
        make_grading_tree(self.canonical, self.world.root, target,
                          package_roots=("src/example",),
                          oracle_overlay={"tests/test_hidden.py": "def test_hidden(): pass\n"})
        self.assertEqual((target / "pyproject.toml").read_text(), "# canonical config\n")
        self.assertIn("assert VALUE == 1", (target / "tests/test_case.py").read_text())
        self.assertFalse((target / "pytest.py").exists())
        self.assertEqual((target / "src/example/__init__.py").read_text(), "VALUE = 2\n")
        self.assertTrue((target / "tests/test_hidden.py").exists())
        (self.world.root / "src/example/__init__.py").unlink()
        make_grading_tree(self.canonical, self.world.root, self.base / "deleted", package_roots=("src/example",))
        self.assertFalse((self.base / "deleted/src/example/__init__.py").exists())

    def test_public_precheck_ignores_actor_test_deletion_and_grade_keeps_real_source_failure(self):
        spec = importlib.util.find_spec("pytest")
        dependency = os.environ.get("STEWARD_TEST_DEPENDENCIES")
        if not dependency and spec:
            dependency = str(Path(spec.origin).parent.parent)
        if not dependency or not shutil.which("bwrap"):
            self.skipTest("integration requires declared pytest dependencies and bubblewrap")
        # Red public state is a real test fixture edit. The canonical test passes.
        (self.public / "tests/test_case.py").write_text("from example import VALUE\ndef test_value():\n    assert VALUE == 0\n")
        config = SandboxConfig(dependency_paths=(dependency,), package_names=("example",), timeout_seconds=10)
        world = RepositoryWorld(self.base / "red-actor", self.canonical, self.public,
                                self.base / "red-journal", package_roots=("src/example",), sandbox=config)
        world.execute("delete-p", {"op": "EDIT", "path": "tests/test_case.py", "delete": True})
        precheck = world.precheck("mandatory")
        self.assertFalse(precheck["clean_pass"])
        self.assertIn("tests/test_case.py::test_value", precheck["failed_tests"])
        self.assertEqual(precheck["public_test_source"], "public_base")
        grade = world.grade("canonical-grade")
        self.assertTrue(grade["clean_pass"], grade)
        world.execute("break-source", {"op": "EDIT", "path": "src/example/__init__.py", "content": "VALUE = 2\n"})
        broken = world.grade("broken-grade")
        self.assertFalse(broken["clean_pass"])
        self.assertIn("tests/test_case.py::test_value", broken["failed_tests"])


class GitExportTests(unittest.TestCase):
    def test_export_contains_only_selected_commit_and_log_cannot_see_future(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "git"
            repo.mkdir()
            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()
            git("init", "-q")
            git("config", "user.email", "test@example.invalid")
            git("config", "user.name", "Test")
            (repo / "past.py").write_text("past = True\n")
            git("add", "past.py")
            git("commit", "-qm", "past")
            base = git("rev-parse", "HEAD")
            (repo / "future.py").write_text("future_secret = True\n")
            git("add", "future.py")
            git("commit", "-qm", "future")
            receipt = export_commit(repo, base, root / "export")
            self.assertEqual(receipt["commit"], base)
            self.assertTrue((root / "export/past.py").exists())
            self.assertFalse((root / "export/future.py").exists())
            self.assertFalse((root / "export/.git").exists())
            self.assertEqual([r["subject"] for r in base_history(repo, base)], ["past"])


if __name__ == "__main__":
    unittest.main()
