"""Scientific readiness gates must fail before freezing or replacing a run."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies import navigation_v020 as study


class PreliveGateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.spec_path = self.root / "experiments/navigation_v020_twomodel_spec.json"
        self.stack = []
        for name, value in (("ROOT", self.root), ("SPEC", self.spec_path),
                            ("FREEZE", self.root / "freeze.json"),
                            ("RUN_ROOT", self.root / "runs/v020"),
                            ("PRIOR_FREEZES", ())):
            context = patch.object(study, name, value)
            context.start()
            self.addCleanup(context.stop)
        for name in study.REQUIRED_FROZEN_FILES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture for " + name + "\n")
        self.spec = {
            "study": "twomodel", "frozen_files": sorted(study.REQUIRED_FROZEN_FILES),
            "population": [{"condition": f"world-{world}", "replicate": replica}
                           for world in range(14) for replica in (1, 2)],
        }
        self.write(self.spec_path, self.spec)
        self.write(study.LIVE_PREDICTIONS, {"declared_before_live": True, "population_size": 28})
        (self.root / study.REVIEW).write_text("Review-Status: APPROVED\n")
        self.write(study.PREFLIGHT, {
            "passed": True,
            "source_sha256": {name: study.sha(self.root / name) for name in (
                "scripts/preflight_navigation_v020.py",
                "anticipatory_agents/navigation_twomodel_agent.py",
                "anticipatory_agents/navigation_twomodel_cases.py")},
        })
        self.write(study.BASELINES, {
            "all_predictions_matched": True, "mismatches": [], "worlds": 14,
            "rows": [{"matches_prediction": True} for _ in range(98)],
            "predictions_sha256": study.sha(self.root / "experiments/navigation_v020_baseline_predictions.json"),
        })
        self.refresh_validation()

    def write(self, name, value):
        path = Path(name)
        if not path.is_absolute():
            path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value) + "\n")

    def refresh_validation(self):
        self.write(study.VALIDATION, {
            "passed": True, "exit_code": 0, "tests_run": 422,
            "test_log_sha256": study.sha(self.root / study.TEST_LOG),
            "source_sha256": {name: study.sha(self.root / name)
                              for name in study.validation_sources(self.spec)},
        })

    def test_complete_current_gates_allow_one_freeze_and_verify(self):
        result = study.freeze()
        self.assertTrue(result["matched"])
        record = json.loads(study.FREEZE.read_text())
        self.assertTrue(all(record["prelive_gates"].values()))
        self.assertEqual(record["population_size"], 28)
        with self.assertRaisesRegex(ValueError, "already frozen"):
            study.freeze()

    def test_missing_gate_file_prevents_freeze(self):
        (self.root / study.PREFLIGHT).unlink()
        with self.assertRaisesRegex(ValueError, "missing pre-live artifact"):
            study.freeze()
        self.assertFalse(study.FREEZE.exists())

    def test_failed_public_audit_prevents_freeze(self):
        audit = json.loads((self.root / study.PREFLIGHT).read_text())
        audit["passed"] = False
        self.write(study.PREFLIGHT, audit)
        with self.assertRaisesRegex(ValueError, "preflight has not passed"):
            study.freeze()

    def test_changed_audited_source_invalidates_gate(self):
        (self.root / "anticipatory_agents/navigation_twomodel_cases.py").write_text("changed")
        with self.assertRaisesRegex(ValueError, "preflight source changed"):
            study.freeze()

    def test_changed_tested_source_invalidates_gate(self):
        (self.root / "studies/navigation_v020_evaluation.py").write_text("changed")
        with self.assertRaisesRegex(ValueError, "test validation source changed"):
            study.freeze()

    def test_failed_or_missing_baseline_predictions_prevent_freeze(self):
        baselines = json.loads((self.root / study.BASELINES).read_text())
        baselines["rows"].pop()
        self.write(study.BASELINES, baselines)
        with self.assertRaisesRegex(ValueError, "baseline preflight"):
            study.freeze()

    def test_pending_review_prevents_freeze(self):
        (self.root / study.REVIEW).write_text("Review-Status: PENDING\n")
        with self.assertRaisesRegex(ValueError, "review has not approved"):
            study.freeze()

    def test_changed_test_log_invalidates_gate(self):
        (self.root / study.TEST_LOG).write_text("different log")
        with self.assertRaisesRegex(ValueError, "navigation test gate"):
            study.freeze()

    def test_missing_test_source_coverage_prevents_freeze(self):
        validation = json.loads((self.root / study.VALIDATION).read_text())
        del validation["source_sha256"]["studies/navigation_v020_evaluation.py"]
        self.write(study.VALIDATION, validation)
        with self.assertRaisesRegex(ValueError, "required source inputs"):
            study.freeze()

    def test_duplicate_assignment_prevents_freeze(self):
        self.spec["population"][-1] = self.spec["population"][0]
        self.write(self.spec_path, self.spec)
        with self.assertRaisesRegex(ValueError, "distinct contexts"):
            study.freeze()

    def test_gate_cannot_be_omitted_from_frozen_file_list(self):
        self.spec["frozen_files"].remove("studies/navigation_v020_evaluation.py")
        self.write(self.spec_path, self.spec)
        with self.assertRaisesRegex(ValueError, "omitted from freeze"):
            study.freeze()

    def test_partial_initialization_cannot_be_overwritten(self):
        study.RUN_ROOT.mkdir(parents=True)
        (study.RUN_ROOT / "partial-session").mkdir()
        with patch.object(study, "require_freeze", return_value={"matched": True}):
            with self.assertRaisesRegex(ValueError, "nonempty"):
                study.initialize()
        self.assertTrue((study.RUN_ROOT / "partial-session").is_dir())


if __name__ == "__main__":
    unittest.main()
