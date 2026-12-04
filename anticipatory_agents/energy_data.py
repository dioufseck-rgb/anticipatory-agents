"""Strict loader for the real-trace-derived V0.4 demand data."""

import csv
from datetime import datetime, timedelta
import math
from pathlib import Path
import statistics


def load_trace(path: str | Path) -> list[dict]:
    """Return ordered timestamp/source_value/demand_kwh records.

    This loader validates the packaged data; controllers must receive only the
    prefix available at their current simulation time, never this full list.
    """
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["timestamp", "source_value", "demand_kwh"]:
            raise ValueError("Unexpected demand trace columns")
        rows = []
        previous = None
        for source in reader:
            stamp = datetime.fromisoformat(source["timestamp"])
            if stamp.tzinfo is not None:
                raise ValueError("Source timestamps are naive calendar labels")
            if previous is not None and stamp - previous != timedelta(hours=1):
                raise ValueError("Demand trace must be contiguous hourly observations")
            values = {field: float(source[field]) for field in ("source_value", "demand_kwh")}
            if any(not math.isfinite(v) or v < 0 for v in values.values()):
                raise ValueError("Demand must be finite and nonnegative")
            rows.append({"timestamp": source["timestamp"], **values})
            previous = stamp
    if len(rows) != 42 * 24:
        raise ValueError("Expected the fixed 42-day experiment trace")
    scale = statistics.fmean(row["source_value"] for row in rows[:7 * 24])
    if scale <= 0:
        raise ValueError("Calibration mean must be positive")
    if any(not math.isclose(row["demand_kwh"], row["source_value"] / scale, rel_tol=1e-12, abs_tol=1e-12) for row in rows):
        raise ValueError("Trace normalization must use only the first 7-day calibration mean")
    return rows
