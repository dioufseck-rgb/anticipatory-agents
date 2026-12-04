import copy
from datetime import datetime, timedelta
import statistics
import unittest

from anticipatory_agents.energy_models import canonical_expression, evaluate_model, expression_hash, forecast


def history(days=21, value_function=None):
    start = datetime(2012, 1, 1, 0, 0, 1)
    fn = value_function or (lambda i: 1.0)
    return [{"timestamp": (start + timedelta(hours=i)).isoformat(), "demand_kwh": fn(i)} for i in range(days * 24)]


class EnergyModelTests(unittest.TestCase):
    def test_canonical_form_and_hash_ignore_incidental_whitespace(self):
        self.assertEqual(canonical_expression(" ( lag24 +  mean7 ) / 2 "), "(lag24 + mean7) / 2")
        self.assertEqual(expression_hash("(lag24+mean7)/2"), expression_hash(" (lag24 + mean7) / 2 "))
        self.assertNotEqual(expression_hash("lag24"), expression_hash("mean7"))

    def test_same_hour_lags_means_and_median(self):
        observed = history(21, lambda i: i / 1000)
        n = len(observed)
        for expr, days in (("lag24", [1]), ("lag168", [7]), ("mean3", [1, 2, 3]), ("mean7", range(1, 8)), ("mean14", range(1, 15))):
            expected = [statistics.fmean((n + h - 24 * day) / 1000 for day in days) for h in range(24)]
            self.assertEqual(forecast(expr, observed), expected)
        expected = [statistics.median((n + h - 24 * day) / 1000 for day in range(1, 8)) for h in range(24)]
        self.assertEqual(forecast("median7", observed), expected)

    def test_calendar_features_describe_next_day(self):
        observed = history(21)
        predicted = forecast("hour / 24 + weekday", observed)
        self.assertEqual(predicted, [6 + h / 24 for h in range(24)])  # January 22, 2012 is Sunday.

    def test_trend_clamps_and_handles_zero_history(self):
        self.assertEqual(forecast("trend", history(14, lambda i: 0)), [1.0] * 24)
        rising = history(14, lambda i: 0.0 if i < 312 else 1.0)
        self.assertEqual(forecast("trend", rising), [2.0] * 24)
        falling = history(14, lambda i: 1.0 if i < 312 else 0.0)
        self.assertEqual(forecast("trend", falling), [0.5] * 24)

    def test_bounded_calls_and_lazy_conditional(self):
        observed = history(14)
        self.assertEqual(forecast("min(20, max(0, abs(-lag24)))", observed), [1.0] * 24)
        self.assertEqual(forecast("lag24 if 0 < lag24 <= 2 else 1 / 0", observed), [1.0] * 24)
        with self.assertRaises(ValueError):
            forecast("1 / 0 if lag24 > 0 else 0", observed)

    def test_unsafe_and_non_numeric_syntax_rejected(self):
        expressions = ["__import__('os')", "lag24.__class__", "[lag24][0]", "(lambda: 1)()", "sum([1, 2])", "2 ** 3", "lag24 // 2", "True", "'1'", "[x for x in []]", "open('x')", "min(1, x=2)", "hour > 1", "1 if lag24 else 0", "1 if True else 0", "unknown", "min(1)"]
        for expr in expressions:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                canonical_expression(expr)

    def test_size_depth_and_literal_limits(self):
        for expr in ("1e309", "1000001", "+" * 20 + "1", "+".join(["1"] * 100), " " * 2049 + "1"):
            with self.subTest(expr=expr[:30]), self.assertRaises(ValueError):
                canonical_expression(expr)

    def test_runtime_numeric_limits(self):
        observed = history(14)
        for expr in ("-1", "21", "1 / 0", "1 / 1e-320", "1000000 * 1000000 * 2 / 1000000 / 1000000"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                forecast(expr, observed)
        self.assertEqual(forecast("20", observed), [20.0] * 24)

    def test_history_and_horizon_constraints(self):
        with self.assertRaises(ValueError):
            forecast("lag24", history(13))
        for horizon in (0, 25, True, 1.5):
            with self.subTest(horizon=horizon), self.assertRaises(ValueError):
                forecast("lag24", history(14), horizon=horizon)
        self.assertEqual(len(forecast("lag24", history(14), horizon=1)), 1)
        for bad_value in (float("nan"), float("inf"), 1e308, -1, True):
            altered = history(14)
            altered[0]["demand_kwh"] = bad_value
            with self.subTest(bad_value=bad_value), self.assertRaises(ValueError):
                forecast("lag24", altered)
        altered = history(14)
        altered[5]["timestamp"] = altered[6]["timestamp"]
        with self.assertRaises(ValueError):
            forecast("lag24", altered)

    def test_validation_origins_and_metrics(self):
        observed = history(21, lambda i: 1.0 if i < 336 else 2.0)
        result = evaluate_model("1", observed)
        self.assertEqual([f["origin_index"] for f in result["folds"]], list(range(336, 504, 24)))
        self.assertEqual(result["origin_start"], 336)
        self.assertEqual(result["origin_end"], 480)
        self.assertEqual(result["validation_end_index_exclusive"], 504)
        self.assertEqual(result["history_cutoff"], observed[-1]["timestamp"])
        self.assertEqual(result["mae"], 1.0)
        self.assertEqual(result["rmse"], 1.0)
        self.assertEqual(result["bias"], -1.0)
        self.assertEqual(result["peak_mae"], 1.0)
        self.assertIsNone(evaluate_model("1", history(21))["peak_mae"])

    def test_validation_fold_never_uses_its_future_actuals(self):
        observed = history(21, lambda i: 1 + (i % 24) / 100)
        original = evaluate_model("(lag24 + mean7 + trend) / 3", observed)
        changed = copy.deepcopy(observed)
        for row in changed[336:]:
            row["demand_kwh"] = 8.0
        revised = evaluate_model("(lag24 + mean7 + trend) / 3", changed)
        self.assertEqual(original["folds"][0]["forecast"], revised["folds"][0]["forecast"])
        self.assertNotEqual(original["folds"][0]["actual"], revised["folds"][0]["actual"])
        self.assertNotEqual(original["folds"][1]["forecast"], revised["folds"][1]["forecast"])
        for fold in original["folds"]:
            origin = fold["origin_index"]
            self.assertEqual(fold["forecast"], forecast("(lag24 + mean7 + trend) / 3", observed[:origin]))
            self.assertEqual(fold["training_cutoff"], observed[origin - 1]["timestamp"])

    def test_validation_skips_partial_trailing_day(self):
        observed = history(22)[:507]
        result = evaluate_model("lag24", observed)
        self.assertEqual(result["history_count"], 507)
        self.assertEqual(result["validation_end_index_exclusive"], 504)
        self.assertEqual(result["history_cutoff"], observed[506]["timestamp"])
        with self.assertRaises(ValueError):
            evaluate_model("1", history(20))
        for days in (0, True, 1.5):
            with self.subTest(days=days), self.assertRaises(ValueError):
                evaluate_model("1", history(21), days)


if __name__ == "__main__":
    unittest.main()
