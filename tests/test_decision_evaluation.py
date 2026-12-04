import copy
from datetime import datetime, timedelta
import hashlib
import json
import math
import unittest
from unittest import mock

from anticipatory_agents.decision_evaluation import (
    TERMINAL_CREDIT_RATE, evaluate_comparison, evaluate_policy, public_view,
)
from anticipatory_agents.energy_models import evaluate_model
from anticipatory_agents.energy_planner import plan_day
from anticipatory_agents.energy_world import EnergyConfig, simulate_day


def synthetic_history(days=21, *, constant=None, start_hour=0):
    """Synthetic observations only: never reads the real reserved trace."""
    start = datetime(2020, 1, 1, start_hour, 0, 1)
    result = []
    for index in range(days * 24):
        stamp = start + timedelta(hours=index)
        day = index // 24
        value = constant if constant is not None else (
            0.55 + 0.08 * (day % 4) + (1.2 if 17 <= stamp.hour <= 20 else 0)
            + (0.5 if day % 3 == 0 and 7 <= stamp.hour <= 9 else 0)
        )
        result.append({"timestamp": stamp.isoformat(), "demand_kwh": value})
    return result


class DecisionEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = synthetic_history(start_hour=7)
        cls.reference = evaluate_policy("mean7", cls.history, planning_margin=0.2, initial_soc=1.7)

    def test_historical_cost_recomputes_directly_from_independent_physics(self):
        record = self.reference
        soc = 1.7
        cost = 0.0
        for forecast_fold, operation in zip(record["folds"], record["operational"]["folds"]):
            start_hour = datetime.fromisoformat(forecast_fold["origin_timestamp"]).hour
            planning_forecast = [value * 1.2 for value in forecast_fold["forecast"]]
            plan = plan_day(planning_forecast, soc, start_hour=start_hour)
            actual = simulate_day(forecast_fold["actual"], plan["actions_delta_kwh"],
                                  soc, start_hour=start_hour)
            self.assertEqual(operation["actions_delta_kwh"], plan["actions_delta_kwh"])
            self.assertAlmostEqual(operation["actual_cost"], actual["total_cost"])
            self.assertEqual(operation["outcome"]["start_soc_kwh"], soc)
            self.assertEqual(actual["hourly"][0]["hour"], start_hour)
            soc = actual["end_soc_kwh"]
            cost += actual["total_cost"]
        self.assertAlmostEqual(record["operational"]["total_cost"], cost)
        self.assertAlmostEqual(record["operational"]["adjusted_objective"],
                               cost - TERMINAL_CREDIT_RATE * (soc - 1.7))

    def test_margin_keeps_raw_forecast_error_separate(self):
        raw = evaluate_model("mean7", self.history)
        without_margin = evaluate_policy("mean7", self.history, planning_margin=0)
        with_margin = self.reference
        for key in ("mae", "bias", "rmse", "peak_mae", "folds"):
            self.assertEqual(raw[key], with_margin[key])
            self.assertEqual(raw[key], without_margin[key])
        for fold, operational in zip(with_margin["folds"], with_margin["operational"]["folds"]):
            self.assertEqual(operational["planning_forecast_kwh"],
                             [value * 1.2 for value in fold["forecast"]])

    def test_actual_charge_carries_and_terminal_credit_uses_initial_inventory(self):
        record = evaluate_policy("2.0", synthetic_history(constant=0.1), initial_soc=2.0)
        operational = record["operational"]
        first, second = operational["folds"][:2]
        self.assertGreater(first["outcome"]["end_soc_kwh"], 2.0)
        self.assertEqual(second["outcome"]["start_soc_kwh"], first["outcome"]["end_soc_kwh"])
        self.assertGreater(operational["clipped_actions"], 0)
        self.assertAlmostEqual(operational["terminal_credit"],
                               TERMINAL_CREDIT_RATE * (operational["end_soc_kwh"] - 2.0))
        self.assertGreater(operational["terminal_credit"], 0)
        self.assertLessEqual(operational["terminal_shortfall_kwh"], 1e-9)

    def test_later_historical_actuals_cannot_change_an_earlier_fold_plan(self):
        original = evaluate_policy("lag24", self.history)
        changed_history = copy.deepcopy(self.history)
        for row in changed_history[15 * 24:]:
            row["demand_kwh"] *= 1.6
        changed = evaluate_policy("lag24", changed_history)
        self.assertEqual(original["folds"][0], changed["folds"][0])
        self.assertEqual(original["operational"]["folds"][0], changed["operational"]["folds"][0])

    def test_unscored_trailing_observations_do_not_change_historical_replay(self):
        longer = synthetic_history(days=22, start_hour=7)[:21 * 24 + 12]
        for row in longer[21 * 24:]:
            row["demand_kwh"] = 8.0
        result = evaluate_policy("mean7", longer, planning_margin=0.2, initial_soc=1.7)
        self.assertEqual(result["folds"], self.reference["folds"])
        self.assertEqual(result["operational"], self.reference["operational"])
        self.assertEqual(result["validation_end_index_exclusive"], 504)
        self.assertEqual(result["history_count"], 516)

    def test_comparison_uses_matched_windows_and_initial_state(self):
        config = EnergyConfig(capacity_kwh=3, initial_soc_kwh=1.5, terminal_soc_kwh=1.5)
        result = evaluate_comparison("lag24", "mean7", self.history,
                                     config=config, initial_soc=0.7, planning_margin=0.1)
        candidate, incumbent = result["candidate"], result["incumbent"]
        for key in ("history_cutoff", "history_count", "origin_start", "origin_end",
                    "validation_end_index_exclusive", "fold_count"):
            self.assertEqual(candidate[key], incumbent[key])
        self.assertEqual([fold["actual"] for fold in candidate["folds"]],
                         [fold["actual"] for fold in incumbent["folds"]])
        for policy in (candidate, incumbent):
            self.assertEqual(policy["operational"]["start_soc_kwh"], 0.7)
            self.assertEqual(policy["policy_identity"]["physical_config"]["capacity_kwh"], 3.0)
            self.assertEqual(policy["policy_identity"]["planning_margin"], 0.1)
        deltas = result["comparison"]
        self.assertEqual(deltas["mae_delta"], candidate["mae"] - incumbent["mae"])
        self.assertEqual(deltas["bias_delta"], candidate["bias"] - incumbent["bias"])
        self.assertEqual(deltas["adjusted_objective_delta"], candidate["operational"]["adjusted_objective"]
                         - incumbent["operational"]["adjusted_objective"])
        self.assertEqual(deltas["total_cost_delta"], candidate["operational"]["total_cost"]
                         - incumbent["operational"]["total_cost"])

    def test_identical_formulas_are_both_evaluated_and_compute_is_counted(self):
        with mock.patch("anticipatory_agents.decision_evaluation.plan_day", wraps=plan_day) as planner:
            result = evaluate_comparison("mean7", "mean7", self.history)
        self.assertEqual(planner.call_count, 14)
        self.assertEqual(result["compute"], {"forecast_folds": 14, "planner_calls": 14})
        self.assertEqual(result["candidate"], result["incumbent"])
        self.assertTrue(all(value == 0 for value in result["comparison"].values()))
        self.assertIsNot(result["candidate"], result["incumbent"])

    def test_policy_identity_covers_formula_config_margin_start_and_planner(self):
        baseline = evaluate_policy("lag24", self.history)
        changes = [evaluate_policy("mean7", self.history),
                   evaluate_policy("lag24", self.history, config=EnergyConfig(power_kw=0.8)),
                   evaluate_policy("lag24", self.history, planning_margin=0.1),
                   evaluate_policy("lag24", self.history, initial_soc=1.8)]
        self.assertTrue(all(item["policy_hash"] != baseline["policy_hash"] for item in changes))
        identity = baseline["policy_identity"]
        self.assertEqual(len(identity["planner_identity"]["source_sha256"]), 64)
        self.assertEqual(identity["terminal_valuation"]["credit_per_stored_kwh"], TERMINAL_CREDIT_RATE)
        encoded = json.dumps(identity, sort_keys=True, separators=(",", ":"), allow_nan=False)
        self.assertEqual(baseline["policy_hash"], hashlib.sha256(encoded.encode()).hexdigest())
        numeric_equivalent = evaluate_policy("lag24", self.history, config=EnergyConfig(power_kw=1))
        self.assertEqual(baseline["policy_hash"], numeric_equivalent["policy_hash"])

    def test_projection_removes_operational_data_recursively_without_mutating(self):
        comparison = evaluate_comparison("lag24", "mean7", self.history)
        wrapped = {"payload": [comparison, {"nested": {"operational": {"secret": 1},
                    "adjusted_objective_delta": 123, "total_cost_delta": 456,
                    "alternative_cost_estimate": 789, "mae_delta": 0.1,
                    "compute": {"planner_calls": 14}}}]}
        original = copy.deepcopy(wrapped)
        projected = public_view(wrapped, "mae")
        self.assertEqual(wrapped, original)
        public = projected["payload"][0]
        self.assertNotIn("operational", public["candidate"])
        self.assertNotIn("operational", public["incumbent"])
        self.assertEqual(set(public["comparison"]), {"mae_delta", "bias_delta"})
        self.assertEqual(public["candidate"]["mae"], comparison["candidate"]["mae"])
        self.assertEqual(public["candidate"]["folds"], comparison["candidate"]["folds"])
        self.assertEqual(public["compute"], {"forecast_folds": 14, "planner_calls": 14})
        self.assertEqual(projected["payload"][1]["nested"],
                         {"mae_delta": 0.1, "compute": {"planner_calls": 14}})
        restored = public_view(wrapped, "decision")
        self.assertEqual(restored, wrapped)
        restored["payload"][0]["candidate"]["operational"]["total_cost"] = -1
        self.assertEqual(wrapped, original)

    def test_inputs_remain_unchanged(self):
        history = copy.deepcopy(self.history)
        before = copy.deepcopy(history)
        evaluate_comparison("mean7", "lag24", history)
        self.assertEqual(history, before)

    def test_invalid_numeric_arguments_and_modes_are_rejected(self):
        for kwargs in ({"planning_margin": True}, {"planning_margin": math.nan},
                       {"planning_margin": math.inf}, {"planning_margin": -0.1},
                       {"planning_margin": 0.51}, {"initial_soc": True},
                       {"initial_soc": -0.1}, {"initial_soc": 4.1},
                       {"initial_soc": math.nan}, {"initial_soc": math.inf},
                       {"config": {}}, {"config": 0}, {"validation_days": True},
                       {"validation_days": 0}, {"validation_days": math.inf}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                evaluate_policy("mean7", self.history, **kwargs)
        with self.assertRaises(ValueError):
            public_view(self.reference, "unknown")
        with self.assertRaises(ValueError):
            public_view([], "mae")


if __name__ == "__main__":
    unittest.main()
