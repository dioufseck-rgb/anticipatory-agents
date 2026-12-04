import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents.steward_sandbox import SandboxConfig, run_pytest


def sandbox_config(**changes):
    spec = importlib.util.find_spec("pytest")
    dependency = os.environ.get("STEWARD_TEST_DEPENDENCIES")
    if dependency is None and spec is not None:
        dependency = str(Path(spec.origin).parent.parent)
    if not dependency or not shutil.which("bwrap"):
        raise unittest.SkipTest("integration requires declared pytest dependencies and bubblewrap")
    values = dict(dependency_paths=(dependency,), package_names=("example",),
                  timeout_seconds=10)
    values.update(changes)
    return SandboxConfig(**values)


class SandboxTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.tree = self.base / "tree"
        (self.tree / "tests").mkdir(parents=True)
        (self.tree / "src/example").mkdir(parents=True)
        (self.tree / "src/example/__init__.py").write_text("VALUE = 7\n")
        self.receipt_number = 0

    def run_test(self, source, targets=(), **options):
        (self.tree / "tests/test_case.py").write_text(source)
        self.receipt_number += 1
        return run_pytest(self.tree, targets, config=sandbox_config(**options),
                          receipt_dir=self.base / f"receipt-{self.receipt_number}")

    def test_real_pytest_pass_and_failed_nodeids(self):
        receipt = self.run_test("from example import VALUE\ndef test_value():\n    assert VALUE == 7\n")
        self.assertTrue(receipt["clean_pass"], receipt)
        self.assertEqual(receipt["passed_tests"], ["tests/test_case.py::test_value"])
        self.assertEqual(receipt["package_imports"]["example"], "/work/src/example/__init__.py")
        self.assertIn("tests.test_case", Path(receipt["xml_path"]).read_text())
        failure = self.run_test("def test_value():\n    assert False\n")
        self.assertEqual(failure["status"], "fail")
        self.assertFalse(failure["clean_pass"])
        self.assertEqual(failure["failed_tests"], ["tests/test_case.py::test_value"])
        self.assertFalse(failure["infrastructure_failure"])

    def test_usage_and_collection_errors_are_scored_failures(self):
        usage = self.run_test("def test_ok():\n    pass\n", ["tests/missing.py"])
        self.assertEqual(usage["exit_code"], 4)
        self.assertEqual(usage["status"], "usage_error")
        self.assertIs(usage["clean_pass"], False)
        self.assertTrue(usage["valid"])
        self.assertFalse(usage["infrastructure_failure"])
        collection = self.run_test("raise RuntimeError('candidate collection failure')\n")
        self.assertEqual(collection["status"], "collection_error")
        self.assertIn("tests/test_case.py", collection["failed_tests"])
        self.assertIs(collection["clean_pass"], False)

    def test_socket_process_exec_host_read_and_write_are_denied(self):
        sentinel = self.base / "host-secret.txt"
        sentinel.write_text("host-only")
        source = f'''import os, pathlib, socket, subprocess, pytest
def test_network_denied():
    with pytest.raises(OSError):
        socket.socket()
def test_process_denied():
    with pytest.raises(OSError):
        subprocess.run(['/usr/bin/true'], check=True)
def test_exec_denied():
    with pytest.raises(OSError):
        os.execv('/usr/bin/true', ['/usr/bin/true'])
def test_host_not_mounted():
    assert not pathlib.Path({str(sentinel)!r}).exists()
    assert not pathlib.Path('/etc/passwd').exists()
def test_repository_read_only():
    with pytest.raises(OSError):
        pathlib.Path('/work/src/example/__init__.py').write_text('VALUE=0')
def test_root_read_only():
    with pytest.raises(OSError):
        pathlib.Path('/host-write').write_text('bad')
'''
        receipt = self.run_test(source)
        self.assertTrue(receipt["clean_pass"], receipt)
        self.assertEqual(receipt["collected"], 6)
        self.assertEqual(sentinel.read_text(), "host-only")
        self.assertEqual((self.tree / "src/example/__init__.py").read_text(), "VALUE = 7\n")

    def test_candidate_configuration_and_root_shadow_modules_are_ignored(self):
        (self.tree / "pytest.py").write_text("raise RuntimeError('shadowed pytest')\n")
        (self.tree / "sitecustomize.py").write_text("raise RuntimeError('sitecustomize ran')\n")
        (self.tree / "pytest.ini").write_text("[pytest]\naddopts = --nonsense\n")
        (self.tree / "pyproject.toml").write_text("[tool.pytest.ini_options]\naddopts='--nonsense'\n")
        result = self.run_test("def test_ok():\n    pass\n")
        self.assertTrue(result["clean_pass"], result)

    def test_installed_distribution_cannot_rescue_missing_candidate_source(self):
        # packaging is installed alongside pytest, but the declared candidate
        # has no packaging package. Importing that installed copy must fail.
        result = self.run_test("import packaging\ndef test_package():\n    assert packaging\n",
                               package_names=("packaging",))
        self.assertFalse(result["clean_pass"], result)
        self.assertFalse(result["infrastructure_failure"])
        self.assertIn("declared candidate package is missing", result["output"])

    def test_absent_isolator_fails_closed(self):
        (self.tree / "tests/test_case.py").write_text("def test_ok():\n    pass\n")
        with patch("anticipatory_agents.steward_sandbox.shutil.which", return_value=None):
            result = run_pytest(self.tree, config=SandboxConfig(), receipt_dir=self.base / "receipt")
        self.assertFalse(result["valid"])
        self.assertTrue(result["infrastructure_failure"])
        self.assertIsNone(result["clean_pass"])
        self.assertIn("bubblewrap", result["error"])

    def test_timeout_is_candidate_failure_and_output_is_bounded(self):
        result = self.run_test("def test_loop():\n    while True:\n        pass\n", timeout_seconds=0.7)
        self.assertEqual(result["status"], "timeout", result)
        self.assertIs(result["clean_pass"], False)
        self.assertFalse(result["infrastructure_failure"])
        bounded = self.run_test("def test_loud():\n    print('x' * 30000)\n    assert False\n",
                                capture_bytes=2048, packet_output_bytes=256)
        self.assertLessEqual(len(bounded["output"].encode()), 256)
        self.assertTrue(bounded["stdout_truncated"])
        self.assertLessEqual(Path(bounded["stdout_path"]).stat().st_size, 2048)
        self.assertEqual(bounded["failed_tests"], ["tests/test_case.py::test_loud"])

    def test_symlink_and_git_objects_cannot_enter_execution_tree(self):
        (self.tree / "tests/leak.py").symlink_to("/etc/passwd")
        with self.assertRaises(ValueError):
            run_pytest(self.tree, config=SandboxConfig(), receipt_dir=self.base / "receipt")
        (self.tree / "tests/leak.py").unlink()
        (self.tree / ".git").mkdir()
        with self.assertRaises(ValueError):
            run_pytest(self.tree, config=SandboxConfig(), receipt_dir=self.base / "receipt")


if __name__ == "__main__":
    unittest.main()
