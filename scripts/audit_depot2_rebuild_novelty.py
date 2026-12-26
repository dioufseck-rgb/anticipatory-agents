"""Check novelty alerts against first observed category labels in saved paths.

This post-run audit reads public records only. It does not infer the hidden
change time or treat a label alert as identification of a novel mechanism.
"""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path


def audit(evaluated: Path, prepared: Path, output: Path) -> dict:
    summary = json.loads((evaluated / "summary.json").read_text())
    history = json.loads((prepared / "history_records.json").read_text())
    known_initial = {str(job["job_type"]) for r in history for job in r["arrivals"]}
    rows = []
    record_count = 0
    for episode in summary["rows"]:
        arm, condition, seed = episode["arm"], episode["condition"], episode["seed"]
        if arm not in ("planner_repaired", "model_rule_repaired"):
            continue
        known = set(known_initial)
        appearances = []
        actual_alerts = []
        episode_records = 0
        path = evaluated / f"{condition}-{seed}-{arm}.jsonl.gz"
        with gzip.open(path, "rt") as stream:
            for line in stream:
                frame = json.loads(line)
                record = frame["record"]
                first_types = sorted({str(j["job_type"]) for j in record["arrivals"]} - known)
                known.update(first_types)
                event = frame["decision"].get("alert")
                alerted = sorted(event.get("unfamiliar_types", [])) if event else []
                if first_types != alerted:
                    raise AssertionError(f"{path.name} week {record['week']}: first types {first_types}, alerts {alerted}")
                if first_types:
                    assert event["week"] == record["week"]
                    assert "unfamiliar_job_type" in event["reasons"]
                    appearances.append({"week": record["week"], "types": first_types})
                    actual_alerts.append(event)
                record_count += 1
                episode_records += 1
        if episode_records != episode["completed_weeks"]:
            raise AssertionError(f"Saved-prefix length differs from summary: {path.name}")
        archived = [e for e in episode["alerts"] if "unfamiliar_job_type" in e["reasons"]]
        if archived != actual_alerts:
            raise AssertionError(f"Summary/trajectory novelty alerts differ: {path.name}")
        rows.append({"seed": seed, "condition": condition, "arm": arm,
                     "completed_records": episode_records, "failure": episode["failure"],
                     "first_observed_types": appearances, "alert_lag_records": [0] * len(appearances)})
    groups = {}
    for row in rows:
        key = row["condition"] + "/" + row["arm"]
        group = groups.setdefault(key, {"episodes": 0, "episodes_with_new_label": 0, "alerts": 0,
                                       "stopped_or_failed_episodes": 0, "completed_records": 0})
        group["episodes"] += 1
        group["episodes_with_new_label"] += bool(row["first_observed_types"])
        group["alerts"] += len(row["first_observed_types"])
        group["stopped_or_failed_episodes"] += row["failure"] is not None
        group["completed_records"] += row["completed_records"]
    result = {"status": "passed", "public_records_checked": record_count,
              "episodes_checked": len(rows), "known_historical_labels": sorted(known_initial),
              "all_alert_lags_from_first_visible_record": 0,
              "groups": groups, "rows": rows,
              "interpretation": "First visible label mismatch only; no hidden onset or mechanism-identification claim.",
              "paid_calls": 0}
    output.write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluated", type=Path, required=True)
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.evaluated, args.prepared, args.out)
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, indent=2))
