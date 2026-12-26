"""Evidence boundaries and controlled behavioral tests for reconstruction."""
import json
import unittest
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory

from studies.depot2_rebuild.novelty import UnfamiliarTypeCheck, category_estimates
from studies.depot2_rebuild.self_model import SelfSetting, apply_safeguard, is_lead_week, aggregate, run_episode


def arrival(i, category="ordinary", work=4.0):
    return {"id": i, "job_type": category, "work": work, "release": 0.0}


class NoveltyTests(unittest.TestCase):
    def test_first_visible_type_only_and_no_named_change_input(self):
        monitor = UnfamiliarTypeCheck.from_history([arrival(1), arrival(2, "PM", 6)])
        self.assertEqual(monitor.observe(0, [arrival(3)]), [])
        self.assertEqual(monitor.observe(1, []), [])
        alerts = monitor.observe(2, [arrival(4, "unfamiliar", 10), arrival(5, "unfamiliar", 12)])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].job_type, "unfamiliar")
        self.assertEqual(alerts[0].week, 2)
        self.assertEqual(alerts[0].observed_work, (10.0, 12.0))
        self.assertEqual(monitor.observe(3, [arrival(6, "unfamiliar", 10)]), [])

    def test_previously_observed_category_is_not_novel(self):
        monitor = UnfamiliarTypeCheck.from_history([arrival(1, "new")])
        self.assertEqual(monitor.observe(0, [arrival(2, "new", 10)]), [])

    def test_extra_hidden_fields_have_no_effect(self):
        a, b = UnfamiliarTypeCheck({"ordinary"}), UnfamiliarTypeCheck({"ordinary"})
        public = arrival(1, "label-never-mentioned-in-code", 9)
        enriched = dict(public, true_share=.9, hidden_change_time=-999, oracle_action=[48, 4])
        self.assertEqual(a.observe(7, [public]), b.observe(7, [enriched]))

    def test_native_record_flags_first_visible_new_type(self):
        from studies.depot2_rebuild.world import initial_state, default_law, current_law, step
        historical = []
        state = initial_state()
        for week in range(4):
            state, record = step(state, (48, 4), default_law(), 780100)
            historical.extend(record["arrivals"])
        monitor = UnfamiliarTypeCheck.from_history(historical)
        state = initial_state()
        first_observed = None
        first_alert = None
        for week in range(12):
            state, record = step(state, (48, 4), current_law("new_type", week, onset=3), 780101)
            if first_observed is None and any(j["job_type"] == "new" for j in record["arrivals"]):
                first_observed = week
            alerts = monitor.observe(week, record["arrivals"])
            if alerts and first_alert is None:
                first_alert = week
        self.assertIsNotNone(first_observed)
        self.assertEqual(first_alert, first_observed)
        self.assertEqual(len(monitor.alerts), 1)

    def test_known_types_survive_year_end_serialization(self):
        monitor = UnfamiliarTypeCheck({"ordinary"})
        monitor.observe(51, [arrival(1, "new", 10)])
        restored = UnfamiliarTypeCheck.restore(json.loads(json.dumps(monitor.snapshot())))
        self.assertEqual(restored.observe(52, [arrival(2, "new", 10)]), [])
        self.assertEqual(restored.alerts[0].week, 51)

    def test_invalid_and_duplicate_records_do_not_silently_recalibrate(self):
        monitor = UnfamiliarTypeCheck({"ordinary"})
        with self.assertRaises(ValueError):
            monitor.observe(0, [arrival(1, "new", float("nan"))])
        monitor.observe(0, [])
        with self.assertRaises(ValueError):
            monitor.observe(0, [])

    def test_estimator_counts_empty_weeks_and_does_not_invent_dispersion(self):
        result = category_estimates([{"arrivals": [arrival(1, "new", 10)]}, {"arrivals": []}])
        self.assertEqual(result["completed_records"], 2)
        self.assertEqual(result["categories"]["new"]["rate_per_record"], .5)
        self.assertIsNone(result["categories"]["new"]["work_sample_variance"])


class SelfModelTests(unittest.TestCase):
    def test_native_cycle_saves_actions_and_matches_correct_behavior(self):
        from studies.depot2_rebuild.planner import Planner, PlannerConfig
        planner = Planner(PlannerConfig(2, 2, "rule"), rule_params=(1.2, 4, 16),
                          seed_base=970000, safeguard=True)
        def choose(state, law, continuation, guard):
            return planner.choose(state, law, return_details=True)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "episode"
            result = run_episode(780099, True, True, SelfSetting(2, 2, weeks=4),
                                 (1.2, 4, 16), choose, path)
            self.assertEqual(result["status"], "complete", result.get("error"))
            self.assertEqual(result["conditional_checks"], 2)
            self.assertEqual(result["conditional_mismatches"], 0)
            with gzip.open(path / "trajectory.jsonl.gz", "rt") as handle:
                frames = [json.loads(line) for line in handle]
            self.assertEqual(len(frames), 4)
            self.assertEqual([f["mode"] for f in frames],
                             ["lead_planner", "deployed_rule", "lead_planner", "deployed_rule"])
            for a, b in zip(frames, frames[1:]):
                self.assertEqual(a["state_after"], b["state_before"])
            self.assertEqual(frames[-1]["state_after"], json.loads((path / "final_state.json").read_text()))

    def test_finite_cycle_covers_full_selected_horizon(self):
        for horizon in (2, 4, 8):
            for cycle in range(104 // horizon):
                first = cycle * horizon
                self.assertTrue(is_lead_week(first, horizon))
                self.assertTrue(all(not is_lead_week(w, horizon)
                                    for w in range(first + 1, first + horizon)))

    def test_safeguard_is_explicit_management_restriction(self):
        state = {"jobs": [{"kind": "pm", "remaining": 3, "start": 0.0}]}
        self.assertEqual(apply_safeguard(state, (32, 0), True), (32, 4))
        self.assertEqual(apply_safeguard(state, (32, 0), False), (32, 0))
        self.assertEqual(apply_safeguard({"jobs": []}, (32, 0), True), (32, 0))
        self.assertEqual(state["jobs"][0]["remaining"], 3)

    def test_unfrozen_candidate_budget_is_rejected(self):
        with self.assertRaises(ValueError):
            SelfSetting(7, 3)

    def test_failed_episode_remains_primary_cost_account(self):
        rows = []
        for seed in (1, 2):
            for arm in ("wrong_plain", "correct_plain", "wrong_guarded", "correct_guarded"):
                failed = seed == 2 and arm == "wrong_plain"
                rows.append({"seed": seed, "arm": arm,
                             "status": "stopped_open_job_cap" if failed else "complete",
                             "business_cost": 1000 if failed else 10,
                             "cost_is_lower_bound": failed, "elapsed_cpu_seconds": .1,
                             "elapsed_wall_seconds": .2, "forecast_weeks": 2,
                             "conditional_checks": 1, "conditional_mismatches": 0})
        result = aggregate(rows)
        wrong = next(row for row in result["arms"] if row["arm"] == "wrong_plain")
        self.assertEqual(wrong["attempted"], 2)
        self.assertEqual(wrong["completed"], 1)
        self.assertEqual(wrong["mean_cost_or_lower_bound"], 505)
        self.assertEqual(result["complete_four_arm_seeds"], [1])
        self.assertEqual(result["secondary_guarded_complete_pairs"]["n"], 2)
        with self.assertRaises(ValueError):
            aggregate(rows[:-1])


if __name__ == "__main__":
    unittest.main()
