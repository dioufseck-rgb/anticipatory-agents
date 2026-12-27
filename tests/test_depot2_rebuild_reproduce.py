"""Integrity guards for the nonnumerical reproduction wrapper."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studies.depot2_rebuild import experiment, reproduce


class ReproductionGuards(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = experiment.hashes()
        self.reference = self.root / "freeze.json"
        self.write(self.reference, {"source_hashes": self.source})

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def test_modified_reference_stops_before_prepare(self):
        changed = copy.deepcopy(self.source)
        changed["world.py"] = "0" * 64
        self.write(self.reference, {"source_hashes": changed})
        out = self.root / "new"
        with patch.object(experiment, "prepare") as simulation:
            with self.assertRaisesRegex(ValueError, "Current numerical source differs"):
                reproduce.run_stage("prepare", out, reference=self.reference)
            simulation.assert_not_called()
        self.assertFalse(out.exists())

    def test_incomplete_reference_is_rejected(self):
        self.write(self.reference, {"source_hashes": {"world.py": self.source["world.py"]}})
        with self.assertRaisesRegex(ValueError, "complete six-source"):
            reproduce.verify_sources(self.reference)

    def test_input_mismatch_stops_before_development(self):
        prepared = self.root / "prepared"
        changed = copy.deepcopy(self.source)
        changed["planner.py"] = "0" * 64
        self.write(prepared / "preparation.json", {"source_hashes": changed})
        out = self.root / "new"
        with patch.object(experiment, "development") as simulation:
            with self.assertRaisesRegex(ValueError, "Input source freeze differs"):
                reproduce.run_stage("development", out, reference=self.reference, prepared=prepared)
            simulation.assert_not_called()
        self.assertFalse(out.exists())

    def test_repeated_amendment_cannot_double_charge_evidence(self):
        prepared = self.root / "prepared"
        self.write(prepared / "preparation.json", {"source_hashes": self.source, "amendment": {}})
        out = self.root / "new"
        with patch.object(experiment, "tune_synthetic") as simulation:
            with self.assertRaisesRegex(ValueError, "unamended 52-week"):
                reproduce.amend_preparation(prepared, out, self.reference)
            simulation.assert_not_called()
        self.assertFalse(out.exists())

    def test_evaluation_requires_amended_preparation(self):
        prepared, frozen = self.root / "prepared", self.root / "frozen"
        self.write(prepared / "preparation.json", {"source_hashes": self.source})
        self.write(frozen / "FROZEN_SETTING.json", {"source_hashes": self.source})
        out = self.root / "new"
        with patch.object(experiment, "evaluate") as simulation:
            with self.assertRaisesRegex(ValueError, "104-week amendment"):
                reproduce.run_stage("evaluate", out, reference=self.reference,
                                    prepared=prepared, frozen=frozen)
            simulation.assert_not_called()
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
