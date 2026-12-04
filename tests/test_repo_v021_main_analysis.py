import math
import unittest

from studies.repo_v021_main_analysis import analyze, exact_permutation, holm, season_measures, welch_interval


PLAN = [
    {"task_id": "a1", "position": 1, "kind": "a"},
    {"task_id": "b1", "position": 2, "kind": "b"},
    {"task_id": "a2", "position": 3, "kind": "a"},
    {"task_id": "b2", "position": 4, "kind": "b"},
]


def sample(arm="amnesic", season_id="1"):
    return {"arm": arm, "season_id": season_id, "tasks": [
        {"task_id": x["task_id"], "voided": False,
         "work_to_first_merge": 100 if x["position"] <= 2 else 80,
         "f1": {"p_hit": .5 if x["position"] <= 2 else .9, "reference_hit": True}}
        for x in PLAN]}


class SeasonAnalysisTests(unittest.TestCase):
    def test_exact_p_value_resolution(self):
        for n, expected in ((3, .1), (4, 2 / 70), (5, 2 / 252), (6, 2 / 924)):
            result = exact_permutation(list(range(n)), list(range(10, 10 + n)))
            self.assertAlmostEqual(result["p_value"], expected)
            self.assertEqual(result["assignments"], math.comb(2 * n, n))

    def test_ties_and_arm_reversal(self):
        self.assertEqual(exact_permutation([1, 1, 1], [1, 1, 1])["p_value"], 1)
        left = exact_permutation([1, 2, 4], [2, 5, 8])
        right = exact_permutation([2, 5, 8], [1, 2, 4])
        self.assertEqual(left["p_value"], right["p_value"])
        self.assertAlmostEqual(left["difference"], -right["difference"])

    def test_holm_keeps_two_primary_family(self):
        result = holm({"P1": .02, "P2": .04})
        self.assertTrue(all(row["reject"] for row in result.values()))
        self.assertAlmostEqual(result["P1"]["adjusted_p_value"], .04)
        self.assertFalse(holm({"P1": .03, "P2": None})["P1"]["reject"])
        self.assertFalse(any(row["reject"] for row in holm({"P1": 2 / 70, "P2": 2 / 70}).values()))

    def test_season_estimands(self):
        result = season_measures(PLAN, sample())
        self.assertAlmostEqual(result["P1"], math.log(.8))
        self.assertAlmostEqual(result["P2"], .01 - .25)

    def test_void_removes_whole_kind_only(self):
        season = sample()
        season["tasks"][0].update(voided=True, void_reason="isolator unavailable")
        result = season_measures(PLAN, season)
        self.assertEqual(result["P1_excluded_kinds"], {"a": "voided_task"})
        self.assertEqual(set(result["P1_kind_differences"]), {"b"})
        self.assertAlmostEqual(result["P1"], math.log(.8))
        self.assertEqual(result["P2_early_tasks"], 1)

    def test_missing_terminal_endpoint_is_not_silent_imputation(self):
        season = sample()
        season["tasks"][0]["work_to_first_merge"] = None
        result = season_measures(PLAN, season)
        self.assertIsNone(result["P1"])
        self.assertEqual(result["P1_unresolved_endpoint_tasks"], ["a1"])
        season["tasks"][0]["work_to_first_merge"] = 0
        with self.assertRaises(ValueError):
            season_measures(PLAN, season)

    def test_single_task_endpoint_does_not_change_pair_estimand(self):
        plan = [dict(task, kind=None) if task["kind"] == "b" else task for task in PLAN]
        season = sample()
        season["tasks"][1]["work_to_first_merge"] = None
        result = season_measures(plan, season)
        self.assertAlmostEqual(result["P1"], math.log(.8))

    def test_voided_pair_partner_endpoint_does_not_block_remaining_pairs(self):
        season = sample()
        season["tasks"][0].update(voided=True, void_reason="isolator unavailable")
        season["tasks"][2]["work_to_first_merge"] = None
        result = season_measures(PLAN, season)
        self.assertAlmostEqual(result["P1"], math.log(.8))
        self.assertEqual(result["P1_excluded_kinds"], {"a": "voided_task"})

    def test_missing_season_is_visible_and_blocks_inference(self):
        seasons = [sample(arm, str(i)) for arm in ("amnesic", "two_models") for i in range(5)]
        seasons[0]["tasks"][0]["work_to_first_merge"] = None
        result = analyze({"task_plan": PLAN, "seasons": seasons})
        p1 = result["comparisons"]["P1:two_models-amnesic"]
        self.assertEqual(p1["excluded_seasons"], [{"arm": "amnesic", "season_id": "0"}])
        self.assertIsNone(p1["permutation"]["p_value"])
        self.assertFalse(result["primary_holm"]["P1:two_models-amnesic"]["reject"])

    def test_incomplete_or_duplicate_assignment_rejected(self):
        season = sample()
        season["tasks"].pop()
        with self.assertRaises(ValueError):
            season_measures(PLAN, season)
        with self.assertRaises(ValueError):
            analyze({"task_plan": PLAN, "seasons": [sample(), sample()]})

    def test_one_season_is_not_pseudoreplicated_into_tasks(self):
        result = analyze({"task_plan": PLAN, "seasons": [sample(arm) for arm in ("amnesic", "notes", "two_models")]})
        for row in result["comparisons"].values():
            self.assertEqual(row["n_seasons"], [1, 1])
            self.assertIsNone(row["permutation"]["p_value"])
        self.assertFalse(any(x["reject"] for x in result["primary_holm"].values()))

    def test_welch_interval_and_degenerate_variance(self):
        interval = welch_interval([1, 2, 3], [4, 5, 6])
        self.assertAlmostEqual(interval["degrees_of_freedom"], 4)
        self.assertAlmostEqual(sum(interval["interval"]) / 2, -3)
        self.assertAlmostEqual(interval["interval"][1] - interval["difference"], 2.2669579, places=6)
        self.assertIsNone(welch_interval([1, 1], [2, 2])["interval"])


if __name__ == "__main__":
    unittest.main()
