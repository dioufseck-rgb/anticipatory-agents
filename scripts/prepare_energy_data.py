"""Reproduce the fixed V0.4 demand trace from the official Monash archive.

Standard library only. The series and window are fixed before controller runs.
The measured shape is rescaled using the first 7 days only; demand_kwh is a
virtual load, not a claim about the original client's physical energy units.
Calibration therefore precedes even the earliest retrospective forecast fold,
whose origin requires at least 14 days of observed history.
"""

import argparse
import csv
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import statistics
import urllib.request
import zipfile


SOURCE_URL = "https://zenodo.org/records/4656140/files/electricity_hourly_dataset.zip?download=1"
SOURCE_RECORD = "https://zenodo.org/records/4656140"
SOURCE_MD5 = "18096614662b02640d265ad2a6a416bd"
SOURCE_SHA256 = "eff447075dde68dca0105ab7e2851c5637967ae3bb21556fd8b931f196d5968c"
SERIES_NAME = "T1"
CALIBRATION_HOURS = 7 * 24
WARMUP_HOURS = 21 * 24
TRACE_HOURS = 42 * 24


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_t1(archive: Path) -> bytes:
    raw = archive.read_bytes()
    if hashlib.md5(raw).hexdigest() != SOURCE_MD5 or sha256(raw) != SOURCE_SHA256:
        raise ValueError("Publisher archive checksum mismatch")
    with zipfile.ZipFile(archive) as source:
        body = source.read("electricity_hourly_dataset.tsf")
    header = []
    selected = None
    for line in body.splitlines(keepends=True):
        if line.startswith((b"#", b"@")):
            header.append(line)
        elif line.startswith(b"T1:"):
            selected = line
            break
    if selected is None:
        raise ValueError("Fixed source series T1 is absent")
    return b"".join(header) + selected


def parse_source(excerpt: bytes) -> tuple[datetime, list[float]]:
    lines = excerpt.decode("cp1252").splitlines()
    if "@frequency hourly" not in lines or "@missing false" not in lines:
        raise ValueError("Unexpected source time series metadata")
    line = next((line for line in lines if line.startswith("T1:")), None)
    if line is None:
        raise ValueError("Fixed source series T1 is absent")
    name, start, fields = line.split(":", 2)
    values = [float(value) for value in fields.split(",")]
    if len(values) < TRACE_HOURS or any(not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Source contains missing, negative or nonfinite demand")
    return datetime.strptime(start, "%Y-%m-%d %H-%M-%S"), values


def normalized_rows(excerpt: bytes) -> tuple[list[dict], float, int]:
    start, values = parse_source(excerpt)
    scale = statistics.fmean(values[:CALIBRATION_HOURS])
    if scale <= 0:
        raise ValueError("Calibration mean must be positive")
    rows = [{
        "timestamp": (start + timedelta(hours=i)).isoformat(),
        "source_value": value,
        "demand_kwh": value / scale,
    } for i, value in enumerate(values[:TRACE_HOURS])]
    return rows, scale, len(values)


def prepare(excerpt: bytes, output: Path) -> dict:
    rows, scale, source_points = normalized_rows(excerpt)
    output.mkdir(parents=True, exist_ok=True)
    (output / "source_t1.tsf").write_bytes(excerpt)
    csv_path = output / "trace.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("timestamp", "source_value", "demand_kwh"), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row,
                "source_value": format(row["source_value"], ".17g"),
                "demand_kwh": format(row["demand_kwh"], ".17g"),
            })
    provenance = {
        "dataset": "Electricity Hourly Dataset, Monash Time Series Forecasting Repository",
        "authors": ["Rakshitha Godahewa", "Christoph Bergmeir", "Geoff Webb", "Rob Hyndman", "Pablo Montero-Manso"],
        "source_record": SOURCE_RECORD,
        "source_doi": "10.5281/zenodo.4656140",
        "download_url": SOURCE_URL,
        "license": "Creative Commons Attribution 4.0 International",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "upstream_source": "https://archive.ics.uci.edu/dataset/321/electricityloaddiagrams20112014",
        "upstream_creator": "Artur Trindade",
        "upstream_doi": "10.24432/C58C86",
        "upstream_conversion_reference": "https://github.com/laiguokun/multivariate-time-series-data",
        "archive_file": "electricity_hourly_dataset.zip",
        "archive_bytes": 11823931,
        "archive_md5": SOURCE_MD5,
        "archive_sha256": SOURCE_SHA256,
        "source_member": "electricity_hourly_dataset.tsf",
        "source_excerpt": "source_t1.tsf",
        "source_excerpt_sha256": sha256(excerpt),
        "source_excerpt_description": "Exact original metadata lines and complete T1 line from the checksum-verified publisher archive; all other clients omitted.",
        "series": SERIES_NAME,
        "source_series_points": source_points,
        "selection_rule": "First named series T1; first 42 chronological days. No choice based on forecast or control results.",
        "timestamp_convention": "Naive source-calendar timestamps reconstructed at the declared hourly frequency, beginning 2012-01-01T00:00:01 exactly as the publisher specifies. These are not asserted to be UTC or exact physical interval boundaries.",
        "calendar_caveat": "The original UCI dataset uses Portuguese local calendar conventions and special daylight-saving treatment. This January-to-February excerpt contains no DST transition. No one-second adjustment was made.",
        "trace_file": "trace.csv",
        "trace_sha256": sha256(csv_path.read_bytes()),
        "trace_points": len(rows),
        "trace_start": rows[0]["timestamp"],
        "trace_end": rows[-1]["timestamp"],
        "interval_hours": 1,
        "transformation": "demand_kwh = source_value / mean(source_value[0:168]) * 1 kWh. This is a declared rescaling of observed demand to a virtual site with mean load 1 kWh per hour over its first 7 calibration days.",
        "source_units_note": "The publisher traces originate in quarter-hour kW measurements and an upstream hourly aggregation. Because upstream documentation describes units inconsistently, source_value preserves the published numerical values without asserting a physical energy unit. All simulated kWh values use the explicit normalization above.",
        "normalization_fit_rows": [0, CALIBRATION_HOURS],
        "normalization_mean_source_value": scale,
        "normalization_target_mean_kwh": 1,
        "normalization_target_window": "First 7 days only; the full 21-day warmup need not average 1 kWh.",
        "normalization_precedes_earliest_validation_origin": True,
        "earliest_validation_origin_index": 336,
        "methodology_corrections": [{
            "change": "Calibration shortened from the first 21 days to the first 7 days before freezing the live experiment.",
            "reason": "The earliest retrospective validation origin is day 14. A 21-day scale would use observations not yet available at that origin. The 7-day scale precedes every validation origin.",
            "selection_basis": "Temporal validity, not controller outcomes; source series, 42-day excerpt and all evaluation windows remain unchanged."
        }],
        "windows_half_open_hour_indices": {"warmup": [0,504], "pilot": [504,672], "baseline_evaluation": [504,840], "reserved": [840,1008]},
        "window_note": "The 7-day pilot is the first half of the 14-day baseline evaluation window, not a disjoint extra week.",
        "missing_value_handling": "None imputed. Source values must be finite and nonnegative; missing markers cause an error.",
        "future_data_used_for_scaling": False,
        "demand_is_synthetic": False,
        "absolute_site_scale_is_assumed": True,
        "pretraining_exposure": "Unknown. Public historical data cannot establish absence of LLM pretraining exposure; source identities and future rows should remain outside controller packets.",
    }
    (output / "provenance.json").write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--archive", type=Path, help="Checksum-verified official .zip archive")
    group.add_argument("--excerpt", type=Path, help="Previously extracted source_t1.tsf")
    group.add_argument("--download", action="store_true", help="Download the official archive into output")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    archive = args.archive
    if args.download:
        args.output.mkdir(parents=True, exist_ok=True)
        archive = args.output / "electricity_hourly_dataset.zip"
        with urllib.request.urlopen(SOURCE_URL, timeout=60) as source, archive.open("wb") as target:
            while chunk := source.read(1024 * 1024):
                target.write(chunk)
    excerpt = args.excerpt.read_bytes() if args.excerpt else extract_t1(archive)
    print(json.dumps(prepare(excerpt, args.output), indent=2))


if __name__ == "__main__":
    main()
