"""Reproduce the V0.6 baseline trace without inspecting control outcomes.

Use the exact publisher-derived T1 excerpt retained with V0.4/V0.5. The first
1,008 rows remain byte-for-byte unchanged, followed by the next 24 chronological
hours. Only the first 168 observations determine the virtual-site normalization.
No scenario overlay or synthetic job is written into the observed baseline CSV.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta
import hashlib
import io
import json
import math
from pathlib import Path
import statistics


ROOT = Path(__file__).resolve().parents[1]
CALIBRATION_HOURS = 168
START_ORIGIN = 1008
EPISODE_HOURS = 24
TRACE_HOURS = START_ORIGIN + EPISODE_HOURS
SOURCE_POINTS = 26304
SOURCE_EXCERPT_SHA256 = "66adf3c93023d724b212d80731567bd5c2c5453c2680319ae768efecf216a990"
PREVIOUS_TRACE_SHA256 = "1bd71459330ea5aa8fa662c548c5348de12c4c4f265d20dbaffc003aa04c3c0d"
CALIBRATION_SOURCE_MEAN = 47.80952380952381
SOURCE_START = datetime(2012, 1, 1, 0, 0, 1)
PROVENANCE_FIELDS = (
    "dataset", "authors", "source_record", "source_doi", "download_url",
    "license", "license_url", "upstream_source", "upstream_creator",
    "upstream_doi", "upstream_conversion_reference", "archive_file",
    "archive_bytes", "archive_md5", "archive_sha256", "source_member",
    "source_excerpt_description", "source_units_note", "timestamp_convention",
    "calendar_caveat", "methodology_corrections", "pretraining_exposure",
)


def sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def parse_source(excerpt: bytes) -> tuple[datetime, list[float]]:
    """Validate the retained publisher excerpt before interpreting its values."""
    if not isinstance(excerpt, bytes) or sha256(excerpt) != SOURCE_EXCERPT_SHA256:
        raise ValueError("Publisher T1 excerpt checksum mismatch")
    lines = excerpt.decode("cp1252").splitlines()
    if "@frequency hourly" not in lines or "@missing false" not in lines:
        raise ValueError("Unexpected publisher frequency or missing-value declaration")
    selected = [line for line in lines if line.startswith("T1:")]
    if len(selected) != 1:
        raise ValueError("The retained excerpt must contain one T1 record")
    _, start, fields = selected[0].split(":", 2)
    start = datetime.strptime(start, "%Y-%m-%d %H-%M-%S")
    if start != SOURCE_START:
        raise ValueError("Unexpected publisher start timestamp")
    values = [float(value) for value in fields.split(",")]
    if len(values) != SOURCE_POINTS or any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Unexpected source length, missing value, or nonfinite demand")
    return start, values


def _normalize_values(start: datetime, values: list[float]) -> tuple[list[dict], float]:
    """Pure chronological transformation, also used with synthetic test values."""
    if len(values) < TRACE_HOURS:
        raise ValueError("Insufficient source history for the fixed facility window")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0
           for v in values):
        raise ValueError("Source observations must be finite and nonnegative")
    scale = statistics.fmean(values[:CALIBRATION_HOURS])
    if scale <= 0:
        raise ValueError("Calibration mean must be positive")
    rows = [{"timestamp": (start + timedelta(hours=i)).isoformat(),
             "source_value": value, "demand_kwh": value / scale}
            for i, value in enumerate(values[:TRACE_HOURS])]
    return rows, scale


def normalized_rows(excerpt: bytes) -> tuple[list[dict], float, int]:
    start, values = parse_source(excerpt)
    rows, scale = _normalize_values(start, values)
    if scale != CALIBRATION_SOURCE_MEAN:
        raise ValueError("The original first 168-observation calibration mean changed")
    return rows, scale, len(values)


def _csv_bytes(rows: list[dict]) -> bytes:
    handle = io.StringIO(newline="")
    writer = csv.DictWriter(handle, fieldnames=("timestamp", "source_value", "demand_kwh"),
                            lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({"timestamp": row["timestamp"],
                         "source_value": format(row["source_value"], ".17g"),
                         "demand_kwh": format(row["demand_kwh"], ".17g")})
    return handle.getvalue().encode("utf-8")


def prepare(excerpt: bytes, output: Path) -> dict:
    """Write trace/provenance, preserving the complete earlier CSV prefix."""
    rows, scale, source_points = normalized_rows(excerpt)
    previous = (ROOT / "data/energy/trace.csv").read_bytes()
    if sha256(previous) != PREVIOUS_TRACE_SHA256:
        raise ValueError("The preserved V0.4/V0.5 trace checksum changed")
    body = _csv_bytes(rows)
    prefix = b"".join(body.splitlines(keepends=True)[:START_ORIGIN + 1])
    if prefix != previous:
        raise ValueError("New facility data does not preserve the preceding 1,008 rows exactly")
    original_provenance = json.loads((ROOT / "data/energy/provenance.json").read_text())
    provenance = {key: original_provenance[key] for key in PROVENANCE_FIELDS}
    provenance.update({
        "release": "0.6.0",
        "series": "T1",
        "source_excerpt": "../energy/source_t1.tsf",
        "source_excerpt_sha256": SOURCE_EXCERPT_SHA256,
        "source_series_points": source_points,
        "selection_rule": "Preserve the first 1,008 chronological observations used in earlier versions and append the immediately following 24 observations, without selecting on forecasting or control results.",
        "prospective_selection_scope": "The range [1008,1032) was selected chronologically before prospective forecasting or control outcomes were inspected. Preparation performs source-integrity, normalization and structural checks only.",
        "trace_file": "trace.csv",
        "trace_sha256": sha256(body),
        "trace_points": len(rows),
        "trace_start": rows[0]["timestamp"],
        "trace_end": rows[-1]["timestamp"],
        "interval_hours": 1,
        "previous_trace": "../energy/trace.csv",
        "previous_trace_sha256": PREVIOUS_TRACE_SHA256,
        "previous_prefix_rows": START_ORIGIN,
        "previous_csv_prefix_preserved_byte_for_byte": True,
        "normalization_fit_rows": [0, CALIBRATION_HOURS],
        "normalization_mean_source_value": scale,
        "normalization_target_mean_kwh": 1,
        "normalization_target_window": "First168 observations only; no assertion about the mean of later demand.",
        "future_data_used_for_scaling": False,
        "normalization_precedes_earliest_validation_origin": True,
        "earliest_validation_origin_index": 336,
        "transformation": "demand_kwh = source_value / mean(source_value[0:168]) * 1 virtual kWh.",
        "absolute_site_scale_is_assumed": True,
        "baseline_demand_is_synthetic": False,
        "scenario_overlays_are_stored_in_baseline_csv": False,
        "missing_value_handling": "No interpolation, filling, smoothing, clipping, or generated replacement. Missing, negative or nonfinite values are rejected.",
        "windows_half_open_hour_indices": {
            "calibration": [0, CALIBRATION_HOURS],
            "initial_history": [0, START_ORIGIN],
            "prospective_facility_episode": [START_ORIGIN, TRACE_HOURS],
        },
        "prospective_source_calendar_start": rows[START_ORIGIN]["timestamp"],
        "prospective_source_calendar_end": rows[-1]["timestamp"],
        "simulated_scenario_inputs": {
            "jobs": "Job releases, energy requirements and deadlines are declared synthetic task inputs, not measurements in the electricity dataset.",
            "demand_intervention": "The demand-change scenario adds 0.6 virtual kWh per hourly interval from relative hour 6. This is a declared simulator overlay, not observed source demand and not a change to this CSV.",
            "execution_intervention": "Command-adapter timing changes are synthetic interventions within the agent model, not electricity-dataset observations.",
        },
        "controller_information_boundary": "Publish only the baseline prefix plus any already-observed scenario effects at simulated time. Keep the complete CSV, full T1 excerpt, source identity, future jobs and latent intervention configuration outside controller-visible files.",
    })
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "trace.csv").write_bytes(body)
    (output / "provenance.json").write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--excerpt", type=Path, default=ROOT / "data/energy/source_t1.tsf")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    provenance = prepare(args.excerpt.read_bytes(), args.output)
    # Preparation does not print prospective observations or forecast/control
    # scores. Structural metadata is sufficient to verify the produced files.
    print(json.dumps({key: provenance[key] for key in (
        "trace_points", "trace_sha256", "source_excerpt_sha256",
        "previous_csv_prefix_preserved_byte_for_byte", "windows_half_open_hour_indices")}, indent=2))


if __name__ == "__main__":
    main()
