"""Protocol identity and relocated-session behavior of the v0.16 runner."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents import navigation_resource_agent as native
from anticipatory_agents.navigation_resource_cases import make_case
from studies import navigation_v016 as study


class StudyTests(unittest.TestCase):
    def test_gap9_initial_public_packets_hide_truth(self):
        first = native.packet(native.new_state(case=make_case(gap=9)))
        second = native.packet(native.new_state(case=make_case(gap=9, exception=True)))
        self.assertEqual(first, second)
        self.assertEqual(first["goal"], [32, 3])
        self.assertEqual(first["decision_fee"], 20)

    def test_view_is_public_only_and_does_not_mutate(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "public"
            p.mkdir()
            request = native.packet(native.new_state(case=make_case(gap=9)))
            (p / "request.json").write_text(json.dumps(request))
            before = (p / "request.json").read_bytes()
            result = study.view(Path(folder))
            self.assertEqual(result["packet_id"], request["packet_id"])
            self.assertEqual(result["pending_observations"], request["pending_observations"])
            self.assertEqual((p / "request.json").read_bytes(), before)
            self.assertFalse((Path(folder) / "private").exists())

    def test_freeze_detects_content_change(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "experiments").mkdir()
            (root / "bound.txt").write_text("before")
            record = {"files": {"bound.txt": study.sha(root / "bound.txt")}}
            (root / "experiments/navigation_v016_gap9_freeze.json").write_text(json.dumps(record))
            with patch.object(study, "ROOT", root):
                self.assertTrue(study.verify("gap9")["matched"])
                (root / "bound.txt").write_text("after")
                self.assertFalse(study.verify("gap9")["matched"])
                with self.assertRaisesRegex(ValueError, "frozen source changed"):
                    study.require_freeze("gap9")

    def test_unknown_study_is_rejected(self):
        with self.assertRaises(ValueError):
            study.paths("../gap9")


if __name__ == "__main__":
    unittest.main()
