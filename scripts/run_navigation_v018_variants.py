"""Freeze, execute once, and export the post-hoc v0.18 factorial variants."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies import navigation_v018_variants as study


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def freeze():
    if study.FREEZE.exists():
        raise ValueError("variants are already frozen")
    if list((ROOT / "results/v018/variants/raw").glob("*")):
        raise ValueError("a variant outcome already exists")
    write_json(study.FREEZE, {
        "study": "navigation-v0.18-post-hoc-variants",
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "before_first_variant_population_rollout": True,
        "prediction_basis": "v0.16/v0.17 recordings, preserved baseline results, source inspection, and synthetic helper tests; no new variant population outcomes",
        "status": "post-hoc hypotheses, prospectively fixed implementation and grid",
        "files": {name: study.sha(ROOT / name) for name in study.FROZEN_FILES},
    })
    return study.verify_freeze()


def csv_rows(path, rows, columns):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    target = output / "navigation-v0.18-variants.json"
    if target.exists():
        raise ValueError("refuse to overwrite completed variant results")
    started = datetime.now(timezone.utc).isoformat()
    result = study.run_sweep(output, progress=lambda row: print(json.dumps(row), flush=True))
    predictions = json.loads((ROOT / "experiments/navigation_v018_variants_predictions.json").read_text())
    lookup = {(r["decision_fee"], r["gap"], r["exception"], r["policy"]): r for r in predictions["rows"]}
    for row in result["rows"]:
        predicted = lookup[(row["decision_fee"], row["gap"], row["exception"], row["policy"])]
        row.update(expected_outcome=predicted["expected_outcome"], prediction_confidence=predicted["confidence"],
                   expected_outcome_matched=row["outcome"] == predicted["expected_outcome"])
    result["prediction_matches"] = sum(row["expected_outcome_matched"] for row in result["rows"])
    result.update(started_utc=started, completed_utc=datetime.now(timezone.utc).isoformat())
    write_json(target, result)
    csv_rows(output / "navigation-v0.18-variants-rollouts.csv", result["rows"],
             ["decision_fee", "gap", "exception", "policy", "feature_count", "outcome", "success",
              "elapsed_ticks", "accepted_decisions", "energy", "movement_cost", "decision_cost",
              "meal_gain", "meals", "ledger_residual", "rejected_submissions", "expected_outcome",
              "prediction_confidence", "expected_outcome_matched"])
    csv_rows(output / "navigation-v0.18-variants-comparisons.csv", result["comparisons"],
             ["policy", "feature_count", "goals", "stranded", "newly_reached", "lost_goals",
              "newly_stranded", "rescued_strandings"])
    if not result["zero_switch_reproduction"]["matched"]:
        raise AssertionError("zero-switch policy did not reproduce the old 96-cell baseline")
    return {"freeze": result["freeze"], "rollouts": len(result["rows"]),
            "zero_switch_reproduction": result["zero_switch_reproduction"],
            "smallest_feature_count": result["smallest_feature_count"],
            "smallest_successful_variants": result["smallest_successful_variants"],
            "outputs": str(output)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "verify", "run"))
    parser.add_argument("--output", type=Path, default=ROOT / "results/v018/variants")
    args = parser.parse_args()
    value = freeze() if args.mode == "freeze" else study.verify_freeze() if args.mode == "verify" else run(args.output)
    print(json.dumps(value, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
