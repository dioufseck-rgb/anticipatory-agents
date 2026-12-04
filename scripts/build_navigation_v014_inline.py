"""Build the compact in-conversation view from validated postrun evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def compact(data):
    runs = []
    for run in data["runs"]:
        forecast_by_id = {f["id"]: f for f in run["forecast_history"]}
        contradictions = {}
        for resolution in run["forecast_resolutions"]:
            if resolution["correct"]:
                continue
            forecast = forecast_by_id[resolution["forecast_id"]]
            contradictions.setdefault(resolution["created_at_decision"], []).append(
                [forecast["x"], forecast["y"]])
        frames = []
        for f in run["frames"]:
            counts = f["map_views"]["counts"]
            progress = f["forecast_progress"]
            frames.append({
                "tick": f["tick"], "stage": f["stage"],
                "g": f["map_views"]["effective"], "s": f["map_views"]["status"],
                "p": f["position"], "trail": f["trail"],
                "r": f["route"]["remaining_path"], "valid": f["route_validity"]["status"],
                "pending": [[c["x"], c["y"]] for c in f["pending_cell_overlay"]],
                "bad": contradictions.get(f["next_decision_index"] - 1, []),
                "counts": [counts[k] for k in ("observed", "predicted", "conflict", "unknown")],
                "disclosed": f["public_disclosed"]["count"],
                "forecasts": [progress[k] for k in ("first_unique_targets", "first_unique_correct", "first_unique_tested")],
            })
        runs.append({"name": run["condition_label"], "condition": run["condition"],
                     "truth": run["retrospective_truth"]["grid"], "goal": run["frames"][0]["goal"],
                     "frames": frames})
    return runs


def build(evidence, output):
    data = json.loads(Path(evidence).read_text())
    if data["summary"]["completed_runs"] != 4 or data["summary"]["exact_replays"] != 4:
        raise ValueError("Only the complete, replay-verified study may be displayed")
    source = (ROOT / "scripts/templates/navigation-v014-inline.html").read_text()
    encoded = json.dumps(compact(data), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    page = source.replace("__NAVIGATION_DATA__", encoded)
    if len(page.encode()) >= 1_000_000:
        raise ValueError("Inline fragment exceeds the size limit")
    output = Path(output)
    output.write_text(page)
    return {"path": str(output), "bytes": output.stat().st_size,
            "runs": len(data["runs"]), "frames": sum(len(r["frames"]) for r in data["runs"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT / "results/v014/navigation-v0.14-evidence.json")
    parser.add_argument("--output", type=Path, default=Path("/workspace/navigation-construction-through-experience.html"))
    args = parser.parse_args()
    print(json.dumps(build(args.evidence, args.output), indent=2))
