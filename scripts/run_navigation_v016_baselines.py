"""Freeze v0.16 predictions, then run and export deterministic controls."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies import navigation_v016_baselines as study


def freeze():
    if study.FREEZE.exists():
        raise ValueError("deterministic protocol is already frozen")
    record = {"study": "navigation-v0.16-deterministic", "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
              "before_first_new_projector_ladder_or_fee_sweep_rollout": True,
              "prediction_basis": "Source inspection, preserved v0.15 results, and hand resource reasoning; no new projector or sweep outcomes.",
              "files": {name: study.sha(ROOT / name) for name in study.FROZEN_FILES}}
    study.FREEZE.write_text(json.dumps(record, indent=2) + "\n")
    return study.verify_freeze()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def write_csv(path, rows, columns):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run(out):
    check = study._require_freeze()
    started = datetime.now(timezone.utc).isoformat()
    ladder = study.run_ladder()
    predicted = json.loads((ROOT / "experiments/navigation_v016_deterministic_predictions.json").read_text())
    lookup = {(row["gap"], row["exception"], row["policy"]): row for row in predicted["ladder"]}
    for row in ladder["rows"]:
        expected = lookup[row["gap"], row["exception"], row["policy"]]
        row.update(expected_outcome=expected["expected_outcome"], prediction_confidence=expected["confidence"],
                   expected_outcome_matched=row["outcome"] == expected["expected_outcome"])
    ladder["live_fixture_rows"] = [row for row in ladder["rows"] if row["gap"] in (6, 8)]
    ladder["started_at_utc"] = started
    ladder["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(out / "navigation-v0.16-projectors.json", ladder)
    columns = ["case_id", "gap", "exception", "policy", "expected_outcome", "outcome", "expected_outcome_matched",
               "success", "ticks", "accepted_decisions", "energy", "movement_cost", "decision_cost", "meals", "ledger_residual"]
    write_csv(out / "navigation-v0.16-projectors.csv", ladder["rows"], columns)
    print(json.dumps({"stage": "projector_ladder_complete", "rows": len(ladder["rows"]),
                      "goal_count": sum(r["success"] for r in ladder["rows"])}), flush=True)
    sweep = study.run_sweep(progress=lambda value: print(json.dumps({"stage": "fee_gap_progress", **value}), flush=True))
    sweep["started_at_utc"] = started
    sweep["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(out / "navigation-v0.16-fee-gap.json", sweep)
    write_csv(out / "navigation-v0.16-fee-gap-rollouts.csv", sweep["rows"],
              ["decision_fee", "gap", "exception", "policy", "outcome", "success", "ticks", "accepted_decisions", "energy", "movement_cost", "decision_cost", "meals", "ledger_residual"])
    write_csv(out / "navigation-v0.16-fee-gap-cells.csv", sweep["cells"],
              ["fee", "fee_subunits", "gap", "exception", "reference_goal_witness", "any_reactive_goal", "any_preexisting_public_goal", "any_projector_goal", "separating_region", "all_preexisting_public_separation", "projector_covered"])
    return {"freeze": check, "ladder_rollouts": len(ladder["rows"]), "live_fixture_rows": len(ladder["live_fixture_rows"]),
            "fee_gap_rollouts": len(sweep["rows"]), "coverage": sweep["coverage"], "outputs": str(out)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "verify", "run"))
    parser.add_argument("--output", type=Path, default=ROOT / "results/v016")
    args = parser.parse_args()
    result = freeze() if args.mode == "freeze" else study.verify_freeze() if args.mode == "verify" else run(args.output)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
