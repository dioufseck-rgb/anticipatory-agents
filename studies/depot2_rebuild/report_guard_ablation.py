"""Combine completed guard-only diagnostics; no new simulation or tuning."""
import argparse
import hashlib
from pathlib import Path

import numpy as np

from .experiment import dump, load, paired_interval


def report(base):
    base = Path(base)
    main_path = base / "evaluation-001/summary.json"
    main = load(main_path)
    main_rows = {(r["condition"], r["seed"], r["arm"]): r for r in main["rows"]}
    tables, sources, additional_weeks, episodes = {}, {}, 0, 0
    sources[str(main_path.relative_to(base))] = hashlib.sha256(main_path.read_bytes()).hexdigest()
    for condition in main["tables"]:
        path = base / f"guard-ablation-{condition}-001/summary.json"
        guarded = load(path)
        sources[str(path.relative_to(base))] = hashlib.sha256(path.read_bytes()).hexdigest()
        additional_weeks += guarded["additional_native_weeks"]
        episodes += guarded["additional_episodes"]
        tables[condition] = {}
        for arm in ("rule_guarded", "refitted_rule_guarded"):
            rows = [r for r in guarded["rows"] if r["condition"] == condition and r["arm"] == arm]
            assert sorted(r["seed"] for r in rows) == main["seeds"]
            contrasts = {}
            for comparator in ("fixed", "planner_correct", "planner_fitted", "planner_repaired"):
                pairs = [(r, main_rows[condition, r["seed"], comparator]) for r in rows]
                differences = [a["cost"] - b["cost"] for a, b in pairs if a["failure"] is None and b["failure"] is None]
                interval = paired_interval(differences)
                contrasts[comparator] = {"guarded_minus_comparator": interval,
                    "incomplete_pair_count": len(pairs) - len(differences),
                    "comparator_mean_accrued_cost_or_bound": float(np.mean([b["cost"] for a, b in pairs])),
                    "comparator_failure_count": sum(b["failure"] is not None for a, b in pairs)}
            tables[condition][arm] = {
                "n": len(rows), "failure_count": sum(r["failure"] is not None for r in rows),
                "mean_accrued_cost_or_bound": float(np.mean([r["cost"] for r in rows])),
                "mean_is_lower_bound": any(r["failure"] is not None for r in rows),
                "contrasts": contrasts,
                "unguarded_reference": guarded["tables"][condition][arm.removesuffix("_guarded")]}
    result = {"label": "post-hoc guard-only comparison on reused seeds; not independent efficacy evidence",
        "source_receipt_hashes": sources, "tables": tables, "additional_native_weeks": additional_weeks,
        "additional_episodes": episodes, "new_independent_exogenous_seeds": 0,
        "paid_calls": 0, "llm_calls": 0,
        "contrast_sign": "positive guarded minus comparator means guarded rule costs more",
        "limits": ["rule coefficients and hours are unchanged by guard application",
            "all conditions reuse the same eight exogenous evaluation seeds",
            "contrasts condition on complete pairs; failure-inclusive costs remain separately labeled",
            "correct planner receives privileged current law, guarded rules use public-evidence estimates",
            "fitted planner and guarded once-tuned rule share the initial fit, but differ in action selection",
            "repair schedules differ for repaired planner and refitted rule",
            "bootstrap intervals are descriptive post-hoc comparisons without multiplicity adjustment"]}
    dump(base / "GUARD_COMPARISON.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="results/depot2-rebuild")
    args = parser.parse_args()
    result = report(args.base)
    print({"additional_native_weeks": result["additional_native_weeks"], "additional_episodes": result["additional_episodes"]})
