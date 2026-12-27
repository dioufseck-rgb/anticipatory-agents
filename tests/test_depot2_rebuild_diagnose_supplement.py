import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.depot2_rebuild.diagnose_supplement import difference_summary, select_states
from studies.depot2_rebuild.guard_ablation import GuardedRule
from studies.depot2_rebuild.experiment import Rule


class SupplementTests(unittest.TestCase):
    def test_sampling_covers_late_states_without_using_future_valuations(self):
        prep = {"fixed_action": [48, 4]}
        evaluation = {"seeds": [56000, 56001, 56002], "tables": {
            "capacity": {"fixed": {"mean_cost": 1}, "rule": {"mean_cost": 2},
                         "refitted_rule": {"mean_cost": 3}, "planner_correct": {"mean_cost": 4}}}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for seed in evaluation["seeds"]:
                with gzip.open(root / f"capacity-{seed}-planner_correct.jsonl.gz", "wt") as handle:
                    for week in range(60):
                        handle.write(json.dumps({"before": {"week": week, "jobs": [], "active": None,
                                                            "cost": week * 100},
                                                 "action": [48, 4] if week in (0, 48) else [32, 4],
                                                 "record": {}}) + "\n")
            selected = select_states(prep, evaluation, root)
        self.assertEqual(len(selected), 16)
        self.assertEqual({s["seed"] for s in selected}, {56000, 56001})
        for seed in evaluation["seeds"][:2]:
            self.assertEqual([s["week"] for s in selected if s["seed"] == seed],
                             [1, 2, 3, 4, 49, 50, 51, 52])
        self.assertEqual(selected[0]["law"]["productivity"], 1)
        self.assertEqual(selected[4]["law"]["productivity"], .7)

    def test_intervals_preserve_pairing_not_marginal_variance(self):
        summary = difference_summary([[10, 100, 1000], [8, 98, 998]])
        self.assertEqual(summary["mean"], 2)
        self.assertEqual(summary["standard_error"], 0)
        self.assertEqual(summary["n_futures"], 3)

    def test_guard_preserves_hours_and_only_overrides_with_open_pm(self):
        policy = GuardedRule({}, (.9, 4, 16))
        with patch.object(Rule, "__call__", return_value=((40, 0), {})):
            action, detail = policy({"jobs": []}, None)
            self.assertEqual(action, (40, 0))
            self.assertFalse(detail["safeguard_override"])
            action, detail = policy({"jobs": [{"kind": "pm", "remaining": 1}]}, None)
            self.assertEqual(action, (40, 4))
            self.assertTrue(detail["safeguard_override"])
            self.assertEqual(detail["proposed_action"], [40, 0])
        self.assertEqual(policy.params, (.9, 4, 16))


if __name__ == "__main__":
    unittest.main()
