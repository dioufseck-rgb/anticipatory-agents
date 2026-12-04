import copy
from pathlib import Path
import unittest

from anticipatory_agents.energy_data import load_trace
from anticipatory_agents.energy_experiments import ADAPTIVE_CANDIDATES, run_baselines


ROOT = Path(__file__).resolve().parents[1]


class EnergyExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_trace(ROOT / "data/energy/trace.csv")
        cls.seven_days = run_baselines(cls.rows, days=7)

    def test_all_fixed_strategies_and_reference_are_explicit(self):
        self.assertEqual([item["strategy"] for item in self.seven_days], [
            "no_battery", "tariff_rule", "constant_forecast", "lag24", "lag168",
            "mean7", "adaptive_validation", "perfect_forecast_reference",
        ])
        oracle = self.seven_days[-1]
        self.assertIn("intentionally exposed", oracle["information_scope"])
        self.assertEqual(oracle["summary"]["forecast_mae"], 0.0)
        self.assertIn("no claim of global optimality", oracle["planner_scope"])

    def test_future_trace_cannot_change_first_day_decisions(self):
        altered = copy.deepcopy(self.rows)
        for row in altered[528:]:
            row["demand_kwh"] = row["demand_kwh"] * 1.7 + 0.1
        changed = run_baselines(altered, days=2)
        for original, mutated in zip(self.seven_days, changed):
            with self.subTest(strategy=original["strategy"]):
                self.assertEqual(original["daily_records"][0], mutated["daily_records"][0])

    def test_validation_uses_past_fold_cutoffs_and_declared_selection(self):
        adaptive = next(row for row in self.seven_days if row["strategy"] == "adaptive_validation")
        for day in adaptive["daily_records"]:
            selection = day["selection"]
            self.assertEqual(len(selection["candidates"]), len(ADAPTIVE_CANDIDATES))
            winner = min(selection["candidates"], key=lambda row: (row["mae"], row["expression"]))
            self.assertEqual(selection["selected_expression"], winner["expression"])
            for candidate in selection["candidates"]:
                self.assertEqual(candidate["history_count"], day["origin_index"])
                self.assertEqual(candidate["validation_end_index_exclusive"], day["origin_index"])
                self.assertEqual(candidate["history_cutoff"], day["observation_cutoff"])
                self.assertLess(candidate["origin_end"], day["origin_index"])

    def test_current_unseen_day_is_not_used_by_causal_strategies(self):
        altered = copy.deepcopy(self.rows)
        for row in altered[504:528]:
            row["demand_kwh"] = row["demand_kwh"] * 1.5 + 0.2
        changed = run_baselines(altered, days=1)
        for original, mutated in zip(self.seven_days[:-1], changed[:-1]):
            with self.subTest(strategy=original["strategy"]):
                left, right = original["daily_records"][0], mutated["daily_records"][0]
                for key in ("model_expression", "selection", "forecast_kwh", "actions_delta_kwh", "plan"):
                    self.assertEqual(left[key], right[key])

    def test_credit_and_cost_components_are_reconciled(self):
        for row in self.seven_days:
            with self.subTest(strategy=row["strategy"]):
                summary = row["summary"]
                expected_credit = 0.18 * 0.95 * (summary["end_soc_kwh"] - 2.0)
                self.assertAlmostEqual(summary["terminal_credit"], expected_credit)
                self.assertAlmostEqual(summary["adjusted_objective"], summary["total_cost"] - expected_credit)
                self.assertAlmostEqual(summary["total_cost"], summary["energy_cost"]
                                       + summary["exceedance_cost"] + summary["throughput_cost"])

    def test_actual_soc_carries_between_days_and_targets_are_met(self):
        for row in self.seven_days:
            self.assertLessEqual(row["summary"]["terminal_shortfall_kwh"], 1e-9)
            previous = 2.0
            for day in row["daily_records"]:
                self.assertEqual(day["outcome"]["start_soc_kwh"], previous)
                previous = day["outcome"]["end_soc_kwh"]
            self.assertEqual(row["summary"]["end_soc_kwh"], previous)

    def test_inputs_are_not_modified_and_invalid_windows_rejected(self):
        rows = copy.deepcopy(self.rows)
        before = copy.deepcopy(rows)
        run_baselines(rows, days=1)
        self.assertEqual(rows, before)
        for days, origin in ((0, 504), (True, 504), (30, 504), (1, 336), (1, 505)):
            with self.subTest(days=days, origin=origin), self.assertRaises(ValueError):
                run_baselines(rows, days=days, start_origin=origin)


if __name__ == "__main__":
    unittest.main()
