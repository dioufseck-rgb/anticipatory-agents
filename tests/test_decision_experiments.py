"""Checks for the V0.5 comparison; fixtures never read the reserved real week."""

import copy
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

from anticipatory_agents.decision_experiments import (
    ADAPTIVE_CANDIDATES, run_baselines, select_candidate,
)
from anticipatory_agents.energy_experiments import run_baselines as run_v04
from anticipatory_agents.energy_models import canonical_expression


def synthetic_trace(days=23):
    start = datetime(2012, 1, 1, 0, 0, 1)
    rows = []
    for index in range(days * 24):
        day, hour = divmod(index, 24)
        # The unseen low-demand days make some requested discharges clip,
        # leaving nontrivial charge to carry into the following real day.
        load = (0.8 + 0.03 * hour + 0.08 * (day % 7 - 3)
                if day < 21 else 0.04 + 0.003 * hour)
        rows.append({"timestamp": (start + timedelta(hours=index)).isoformat(),
                     "demand_kwh": load})
    return rows


class DecisionExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = synthetic_trace()
        cls.before = copy.deepcopy(cls.rows)
        cls.results = run_baselines(cls.rows, days=2, start_origin=504)
        cls.by_name = {record["strategy"]: record for record in cls.results}

    def test_strategies_and_measured_work_are_explicit(self):
        self.assertEqual([record["strategy"] for record in self.results], [
            "no_battery", "tariff_rule", "constant_forecast", "lag24",
            "lag168", "mean7", "adaptive_mae", "adaptive_cost",
            "perfect_forecast_reference",
        ])
        for strategy in ("adaptive_mae", "adaptive_cost"):
            record = self.by_name[strategy]
            self.assertEqual(record["summary"]["compute"], {
                "candidate_evaluations": 12, "historical_forecast_folds": 84,
                "historical_planner_calls": 84, "execution_planner_calls": 2,
            })
            self.assertIn("larger analysis workload", record["selection_scope"])
        for strategy in ("no_battery", "tariff_rule"):
            self.assertTrue(all(count == 0 for count in
                                self.by_name[strategy]["summary"]["compute"].values()))
        oracle = self.by_name["perfect_forecast_reference"]
        self.assertIn("intentionally exposed", oracle["information_scope"])
        self.assertEqual(oracle["summary"]["forecast_mae"], 0.0)
        self.assertIn("no claim of global optimality", oracle["planner_scope"])

    def test_selectors_share_full_evidence_and_matched_historical_windows(self):
        for mae_day, cost_day in zip(self.by_name["adaptive_mae"]["daily_records"],
                                     self.by_name["adaptive_cost"]["daily_records"]):
            left, right = mae_day["selection"], cost_day["selection"]
            self.assertEqual(left["candidates"], right["candidates"])
            self.assertEqual(left["compute"], right["compute"])
            self.assertEqual(len(left["candidates"]), 6)
            for candidate in left["candidates"]:
                self.assertEqual(candidate["history_count"], mae_day["origin_index"])
                self.assertEqual(candidate["validation_end_index_exclusive"], mae_day["origin_index"])
                self.assertEqual(candidate["history_cutoff"], mae_day["observation_cutoff"])
                self.assertEqual(candidate["operational"]["start_soc_kwh"], 2.0)
                self.assertLess(candidate["origin_end"], mae_day["origin_index"])
            self.assertEqual(left["criterion"], "mae")
            self.assertEqual(right["criterion"], "adjusted_objective")

    def test_metric_choice_can_change_selection_without_changing_evidence(self):
        def evaluate(expression, history, **kwargs):
            return {"expression": canonical_expression(expression),
                    "mae": 0.1 if expression == "lag24" else 1.0,
                    "operational": {"adjusted_objective": 0.1 if expression == "mean7" else 1.0},
                    "compute": {"forecast_folds": 7, "planner_calls": 7}}

        with patch("anticipatory_agents.decision_experiments.evaluate_policy", side_effect=evaluate) as mock:
            mae = select_candidate(self.rows[:504], "mae")
            cost = select_candidate(self.rows[:504], "adjusted_objective")
        self.assertEqual(mae["selected_expression"], "lag24")
        self.assertEqual(cost["selected_expression"], "mean7")
        self.assertEqual(mae["candidates"], cost["candidates"])
        self.assertEqual(mock.call_count, 12)
        for call in mock.call_args_list:
            self.assertEqual(call.kwargs["initial_soc"], 2.0)
            self.assertEqual(call.kwargs["planning_margin"], 0.0)
            self.assertEqual(call.kwargs["validation_days"], 7)

    def test_exact_ties_use_canonical_expression_independent_of_candidate_order(self):
        def tied(expression, history, **kwargs):
            return {"expression": canonical_expression(expression), "mae": 1.0,
                    "operational": {"adjusted_objective": 1.0},
                    "compute": {"forecast_folds": 7, "planner_calls": 7}}

        expected = min(map(canonical_expression, ADAPTIVE_CANDIDATES))
        with patch("anticipatory_agents.decision_experiments.evaluate_policy", side_effect=tied):
            for criterion in ("mae", "adjusted_objective"):
                self.assertEqual(select_candidate(self.rows[:504], criterion)["selected_expression"], expected)
                with patch("anticipatory_agents.decision_experiments.ADAPTIVE_CANDIDATES",
                           tuple(reversed(ADAPTIVE_CANDIDATES))):
                    self.assertEqual(select_candidate(self.rows[:504], criterion)["selected_expression"], expected)

    def test_current_and_future_unseen_loads_do_not_change_causal_first_decisions(self):
        altered = copy.deepcopy(self.rows)
        for row in altered[504:]:
            row["demand_kwh"] = row["demand_kwh"] * 4 + 0.8
        changed = run_baselines(altered, days=1, start_origin=504)
        for original, mutated in zip(self.results[:-1], changed[:-1]):
            with self.subTest(strategy=original["strategy"]):
                left, right = original["daily_records"][0], mutated["daily_records"][0]
                for key in ("model_expression", "selection", "forecast_kwh",
                            "actions_delta_kwh", "plan"):
                    self.assertEqual(left[key], right[key])
        self.assertNotEqual(self.results[-1]["daily_records"][0]["forecast_kwh"],
                            changed[-1]["daily_records"][0]["forecast_kwh"])

    def test_actual_charge_carries_and_cost_accounting_reconciles(self):
        self.assertTrue(any(record["daily_records"][0]["outcome"]["end_soc_kwh"] > 2 + 1e-9
                            for record in self.results))
        for record in self.results:
            previous = 2.0
            for day in record["daily_records"]:
                self.assertEqual(day["outcome"]["start_soc_kwh"], previous)
                if day["plan"] is not None:
                    self.assertEqual(day["plan"]["start_soc_kwh"], previous)
                previous = day["outcome"]["end_soc_kwh"]
            summary = record["summary"]
            self.assertEqual(summary["end_soc_kwh"], previous)
            credit = 0.18 * 0.95 * (previous - 2.0)
            self.assertAlmostEqual(summary["terminal_credit"], credit)
            self.assertAlmostEqual(summary["adjusted_objective"], summary["total_cost"] - credit)
            self.assertAlmostEqual(summary["total_cost"], summary["energy_cost"]
                                   + summary["exceedance_cost"] + summary["throughput_cost"])

    def test_nonadaptive_physics_and_decisions_match_v04(self):
        old = run_v04(self.rows, days=2, start_origin=504)
        for record in old:
            if record["strategy"] == "adaptive_validation":
                continue
            current = self.by_name[record["strategy"]]
            self.assertEqual(record["daily_records"], current["daily_records"])
            for key in ("total_cost", "adjusted_objective", "forecast_mae", "end_soc_kwh"):
                self.assertEqual(record["summary"][key], current["summary"][key])

    def test_inputs_unchanged_and_invalid_windows_rejected(self):
        self.assertEqual(self.rows, self.before)
        for days, origin in ((0, 504), (True, 504), (30, 504), (1, 336),
                             (1, 505), (1, True), (1.5, 504)):
            with self.subTest(days=days, origin=origin), self.assertRaises(ValueError):
                run_baselines(self.rows, days=days, start_origin=origin)
        with self.assertRaises(ValueError):
            run_baselines(None)
        with self.assertRaises(ValueError):
            select_candidate(self.rows[:504], "unknown")
        with self.assertRaises(ValueError):
            select_candidate(self.rows[:504], "mae", config={})


if __name__ == "__main__":
    unittest.main()
