"""Bounded, inspectable demand formulas and causal rolling validation.

The LLM authors an expression over supplied historical features. This module
does not fit statistical parameters, execute generated Python, or inspect a
future demand trace. A small AST interpreter evaluates the allowed arithmetic.
Every validation fold computes its features from the prefix before that fold.
"""

from __future__ import annotations

import ast
from datetime import datetime, timedelta
from functools import lru_cache
import hashlib
import math
import statistics
from typing import Any


FEATURES = frozenset({"lag24", "lag168", "mean3", "mean7", "mean14", "median7", "trend", "hour", "weekday"})
MIN_HISTORY_HOURS = 14 * 24
MAX_FORECAST_KWH = 20.0
MAX_EXPRESSION_CHARACTERS = 2048
MAX_AST_NODES = 128
MAX_AST_DEPTH = 16
MAX_LITERAL_MAGNITUDE = 1_000_000.0
MAX_INTERMEDIATE_MAGNITUDE = 1_000_000_000_000.0


def _finite_number(value: Any, *, limit: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("A finite numeric value is required")
    try:
        number = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError("Numeric value is outside finite range") from error
    if not math.isfinite(number) or (limit is not None and abs(number) > limit):
        raise ValueError("Numeric value is outside the permitted finite range")
    return number


def _validate(node: ast.AST, depth: int = 1) -> str:
    """Validate both grammar and numeric/Boolean positions without execution."""
    if depth > MAX_AST_DEPTH:
        raise ValueError("Expression exceeds the depth limit")
    child_depth = depth + 1
    if isinstance(node, ast.Constant):
        _finite_number(node.value, limit=MAX_LITERAL_MAGNITUDE)
        return "number"
    if isinstance(node, ast.Name):
        if node.id not in FEATURES:
            raise ValueError(f"Unknown feature: {node.id}")
        return "number"
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        if _validate(node.operand, child_depth) != "number":
            raise ValueError("Unary arithmetic requires a number")
        return "number"
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        if any(_validate(part, child_depth) != "number" for part in (node.left, node.right)):
            raise ValueError("Arithmetic requires numeric operands")
        return "number"
    if isinstance(node, ast.Compare):
        if not all(isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq)) for op in node.ops):
            raise ValueError("Comparison operator is not allowed")
        if any(_validate(part, child_depth) != "number" for part in (node.left, *node.comparators)):
            raise ValueError("Comparisons require numeric operands")
        return "boolean"
    if isinstance(node, ast.IfExp):
        if _validate(node.test, child_depth) != "boolean":
            raise ValueError("A conditional requires an explicit numeric comparison")
        if _validate(node.body, child_depth) != "number" or _validate(node.orelse, child_depth) != "number":
            raise ValueError("Conditional branches must produce numbers")
        return "number"
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in {"min", "max", "abs"} or node.keywords:
            raise ValueError("Only positional min, max and abs calls are allowed")
        if (node.func.id == "abs" and len(node.args) != 1) or (node.func.id != "abs" and not 2 <= len(node.args) <= 8):
            raise ValueError("abs requires one argument; min/max require two to eight")
        if any(_validate(part, child_depth) != "number" for part in node.args):
            raise ValueError("Function arguments must be numeric")
        return "number"
    raise ValueError(f"Expression syntax is not allowed: {type(node).__name__}")


@lru_cache(maxsize=128)
def _compile_cached(expression: str) -> tuple[ast.AST, str]:
    try:
        parsed = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ValueError("Expression is not valid bounded arithmetic") from error
    if sum(1 for _ in ast.walk(parsed)) > MAX_AST_NODES:
        raise ValueError("Expression exceeds the node limit")
    if _validate(parsed.body) != "number":
        raise ValueError("A forecast expression must produce a number")
    return parsed.body, ast.unparse(parsed.body)


def _compile(expression: str) -> tuple[ast.AST, str]:
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("Expression must be a nonempty string")
    if len(expression) > MAX_EXPRESSION_CHARACTERS:
        raise ValueError("Expression exceeds the character limit")
    return _compile_cached(expression.strip())


def canonical_expression(expression: str) -> str:
    """Return a canonical serialization of the validated formula syntax.

    This removes incidental whitespace and parentheses, not mathematical
    differences: `1` and `1.0` need not have the same expression hash.
    """
    return _compile(expression)[1]


def expression_hash(expression: str) -> str:
    return hashlib.sha256(canonical_expression(expression).encode("utf-8")).hexdigest()


def _evaluate(node: ast.AST, features: dict[str, float]) -> float | bool:
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.Name):
        return _finite_number(features[node.id], limit=MAX_INTERMEDIATE_MAGNITUDE)
    if isinstance(node, ast.UnaryOp):
        value = _evaluate(node.operand, features)
        result = value if isinstance(node.op, ast.UAdd) else -value
    elif isinstance(node, ast.BinOp):
        left, right = _evaluate(node.left, features), _evaluate(node.right, features)
        if isinstance(node.op, ast.Add):
            result = left + right
        elif isinstance(node.op, ast.Sub):
            result = left - right
        elif isinstance(node.op, ast.Mult):
            result = left * right
        else:
            if right == 0:
                raise ValueError("Division by zero in forecast expression")
            result = left / right
    elif isinstance(node, ast.Call):
        values = [_evaluate(part, features) for part in node.args]
        result = {"min": min, "max": max, "abs": lambda seq: abs(seq[0])}[node.func.id](values)
    elif isinstance(node, ast.Compare):
        left = _evaluate(node.left, features)
        for operator, comparator in zip(node.ops, node.comparators):
            right = _evaluate(comparator, features)
            if isinstance(operator, ast.Lt):
                matched = left < right
            elif isinstance(operator, ast.LtE):
                matched = left <= right
            elif isinstance(operator, ast.Gt):
                matched = left > right
            elif isinstance(operator, ast.GtE):
                matched = left >= right
            elif isinstance(operator, ast.Eq):
                matched = left == right
            else:
                matched = left != right
            if not matched:
                return False
            left = right
        return True
    elif isinstance(node, ast.IfExp):
        # Evaluate only the selected branch, including any division in it.
        result = _evaluate(node.body if _evaluate(node.test, features) else node.orelse, features)
    else:
        raise ValueError("Unexpected expression node")
    return _finite_number(result, limit=MAX_INTERMEDIATE_MAGNITUDE)


def _observations(history: list[dict]) -> tuple[list[float], list[datetime]]:
    if not isinstance(history, (list, tuple)):
        raise ValueError("History must be an ordered list of observations")
    values, timestamps = [], []
    for observation in history:
        if not isinstance(observation, dict) or "demand_kwh" not in observation or "timestamp" not in observation:
            raise ValueError("Each observation needs timestamp and demand_kwh")
        value = _finite_number(observation["demand_kwh"], limit=MAX_INTERMEDIATE_MAGNITUDE)
        if value < 0:
            raise ValueError("Observed demand must be nonnegative")
        try:
            stamp = datetime.fromisoformat(observation["timestamp"])
        except (TypeError, ValueError) as error:
            raise ValueError("Timestamp must be an ISO datetime string") from error
        if stamp.tzinfo is not None:
            raise ValueError("Expected the trace's naive source-calendar timestamps")
        if timestamps and stamp - timestamps[-1] != timedelta(hours=1):
            raise ValueError("Observed history must be contiguous hourly data")
        values.append(value)
        timestamps.append(stamp)
    return values, timestamps


def _mean(values: list[float]) -> float:
    try:
        result = statistics.fmean(values)
    except (OverflowError, ValueError) as error:
        raise ValueError("Historical feature exceeds finite numeric range") from error
    return _finite_number(result, limit=MAX_INTERMEDIATE_MAGNITUDE)


def _forecast_validated(node: ast.AST, values: list[float], timestamps: list[datetime], horizon: int) -> list[float]:
    size = len(values)
    if size < MIN_HISTORY_HOURS:
        raise ValueError("At least 14 complete days of history are required")
    recent_mean, weekly_mean = _mean(values[-24:]), _mean(values[-168:])
    # With nonnegative demand, a zero weekly mean also means a zero recent mean.
    trend = 1.0 if weekly_mean == 0 else min(2.0, max(0.5, recent_mean / weekly_mean))
    result = []
    for offset in range(horizon):
        preceding_hours = [values[size + offset - 24 * lag] for lag in range(1, 15)]
        stamp = timestamps[-1] + timedelta(hours=offset + 1)
        features = {
            "lag24": preceding_hours[0],
            "lag168": preceding_hours[6],
            "mean3": _mean(preceding_hours[:3]),
            "mean7": _mean(preceding_hours[:7]),
            "mean14": _mean(preceding_hours),
            "median7": statistics.median(preceding_hours[:7]),
            "trend": trend,
            "hour": float(stamp.hour),
            "weekday": float(stamp.weekday()),
        }
        prediction = _finite_number(_evaluate(node, features))
        if not 0 <= prediction <= MAX_FORECAST_KWH:
            raise ValueError("Every demand forecast must lie in [0, 20] kWh")
        result.append(prediction)
    return result


def forecast(expression: str, history: list[dict], horizon: int = 24) -> list[float]:
    """Forecast the next 1–24 hours from observed demand only.

    `lag24`, `lag168`, `mean3`, `mean7`, `mean14` and `median7` are aligned
    to each future hour's previous same-hour observations. `trend` is the mean
    of the last 24 observed hours divided by the last 168 observed hours,
    clipped to [0.5, 2], or 1 for all-zero history. Calendar features describe
    the future timestamp. No recursively generated values enter these features.
    """
    if isinstance(horizon, bool) or not isinstance(horizon, int) or not 1 <= horizon <= 24:
        raise ValueError("Forecast horizon must be an integer from 1 through 24")
    node, _ = _compile(expression)
    values, timestamps = _observations(history)
    return _forecast_validated(node, values, timestamps, horizon)


def evaluate_model(expression: str, history: list[dict], validation_days: int = 7) -> dict:
    """Evaluate a formula on the last complete 24-hour blocks of history.

    At each origin, features use only observations preceding that origin. No
    fitting or normalization is performed. Bias is forecast minus actual.
    origin_start and origin_end are the first and last origin indices inclusive;
    validation_end_index_exclusive is the final scored observation boundary.
    A partial trailing day is available history but is excluded from scoring.
    """
    if isinstance(validation_days, bool) or not isinstance(validation_days, int) or not 1 <= validation_days <= 365:
        raise ValueError("validation_days must be an integer from 1 through 365")
    node, canonical = _compile(expression)
    values, timestamps = _observations(history)
    end = len(values) // 24 * 24
    start = end - validation_days * 24
    if start < MIN_HISTORY_HOURS:
        raise ValueError("Validation requires 14 days of history before the first fold")
    folds, errors, peak_errors = [], [], []
    for origin in range(start, end, 24):
        predicted = _forecast_validated(node, values[:origin], timestamps[:origin], 24)
        actual = values[origin:origin + 24]
        fold_errors = [p - a for p, a in zip(predicted, actual)]
        errors.extend(fold_errors)
        peak_errors.extend(abs(error) for error, observed in zip(fold_errors, actual) if observed >= 1.2)
        folds.append({
            "origin_index": origin,
            "origin_timestamp": timestamps[origin].isoformat(),
            "training_cutoff": timestamps[origin - 1].isoformat(),
            "forecast": predicted,
            "actual": actual,
            "mae": statistics.fmean(abs(error) for error in fold_errors),
            "bias": statistics.fmean(fold_errors),
        })
    return {
        "expression": canonical,
        "expression_hash": expression_hash(canonical),
        "history_cutoff": timestamps[-1].isoformat(),
        "history_count": len(values),
        "origin_start": start,
        "origin_end": end - 24,
        "validation_end_index_exclusive": end,
        "validation_days": validation_days,
        "fold_count": len(folds),
        "folds": folds,
        "mae": statistics.fmean(abs(error) for error in errors),
        "rmse": math.sqrt(statistics.fmean(error * error for error in errors)),
        "bias": statistics.fmean(errors),
        "peak_mae": statistics.fmean(peak_errors) if peak_errors else None,
        "peak_threshold_kwh": 1.2,
        "bias_definition": "forecast_minus_actual",
    }
