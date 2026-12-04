"""Build the compact replay from complete, verified v0.15 evidence."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def compact(data):
    runs = []
    for run in data["runs"]:
        truth = run["retrospective_truth"]
        frames = []
        for f in run["frames"]:
            cells = [{**{k: c[k] for k in ("cell", "status", "food", "probability", "raw_food", "pending")},
                      "support": [{"source_cell": s["source_cell"]} for s in c["support"] if "source_cell" in s]}
                     for c in f["cells"]]
            frames.append({"tick": f["tick"], "position": f["position"], "energy": f["energy"],
                           "status": f["status"], "stage": f["stage"], "cells": cells, "bad": f["bad"],
                           "rough": f["costs"]["rough"], "patterns": f["pattern_count"],
                           "projections": f["projection_count"], "tested": f["forecast_progress"]["tested"],
                           "route": {"path": f["route"]["remaining_path"], "valid": f["route"]["validity"].get("valid", False),
                                     "remaining": len(f["route"]["remaining_commands"]),
                                     "min": f["route"]["next_cycle_minimum"]}})
        runs.append({"label": run["label"], "condition": run["condition"], "grid": truth["grid"],
                     "food": truth["food"], "goal": truth["goal"],
                     "stations": [l["position"] for l in truth["landmarks"]], "frames": frames})
    return runs


def build(evidence, output):
    data = json.loads(Path(evidence).read_text())
    if any(data["summary"][k] != 4 for k in ("completed_runs", "exact_replays", "invariant_audits_passed")):
        raise ValueError("Only the full verified population can be displayed")
    template = (ROOT / "scripts/templates/navigation-v015-inline.html").read_text()
    content = template.replace("__RESOURCE_DATA__", json.dumps(compact(data), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c"))
    if len(content.encode()) >= 1_000_000:
        raise ValueError("Inline size limit exceeded")
    Path(output).write_text(content)
    return {"path": str(output), "bytes": len(content.encode()), "runs": len(data["runs"]),
            "frames": sum(len(r["frames"]) for r in data["runs"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT / "results/v015/navigation-v0.15-evidence.json")
    parser.add_argument("--output", type=Path, default=Path("/workspace/resource-map-and-energy.html"))
    args = parser.parse_args()
    print(json.dumps(build(args.evidence, args.output), indent=2))
