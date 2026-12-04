"""Strict loader for the fixed V0.6 facility background-demand trace.

The CSV contains observed baseline demand only. Scenario demand overlays, job
arrivals, and command-delay changes belong to the simulator, not this data.
Controllers must receive only the prefix available at their simulated time.
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
import math
from pathlib import Path
import statistics


CALIBRATION_HOURS = 168
START_ORIGIN = 1008
EPISODE_HOURS = 24
TRACE_HOURS = START_ORIGIN + EPISODE_HOURS
SOURCE_START = "2012-01-01T00:00:01"
CALIBRATION_SOURCE_MEAN = 47.80952380952381
SOURCE_EXCERPT_SHA256 = "66adf3c93023d724b212d80731567bd5c2c5453c2680319ae768efecf216a990"


def load_trace(path: str | Path) -> list[dict]:
    """Load all 1,032 baseline rows after validating the fixed data contract.

    Loading the complete trace is an evaluator/runtime operation. Supplying
    this complete result to a controller would violate the episode's temporal
    information boundary.
    """
    rows = []
    previous = None
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != ["timestamp", "source_value", "demand_kwh"]:
            raise ValueError("Unexpected facility demand trace columns")
        for source in reader:
            try:
                stamp = datetime.fromisoformat(source["timestamp"])
                values = {field: float(source[field]) for field in ("source_value", "demand_kwh")}
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError("Invalid facility observation") from error
            if stamp.tzinfo is not None:
                raise ValueError("Source timestamps must remain naive calendar labels")
            if previous is not None and stamp - previous != timedelta(hours=1):
                raise ValueError("Facility demand trace must be contiguous hourly observations")
            if any(not math.isfinite(value) or value < 0 for value in values.values()):
                raise ValueError("Facility baseline demand must be finite and nonnegative")
            rows.append({"timestamp": source["timestamp"], **values})
            previous = stamp
    if len(rows) != TRACE_HOURS:
        raise ValueError("Expected the fixed 1,032-hour facility trace")
    if rows[0]["timestamp"] != SOURCE_START:
        raise ValueError("The facility trace must retain the publisher's exact start label")
    scale = statistics.fmean(row["source_value"] for row in rows[:CALIBRATION_HOURS])
    if scale != CALIBRATION_SOURCE_MEAN:
        raise ValueError("The original first 168-observation calibration mean must be preserved")
    if any(not math.isclose(row["demand_kwh"], row["source_value"] / scale,
                            rel_tol=1e-12, abs_tol=1e-12) for row in rows):
        raise ValueError("Facility normalization must use only the first 168 observations")
    return rows
