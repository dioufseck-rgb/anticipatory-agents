"""Read-only trajectory evidence for maintenance-starvation failures."""
import argparse
import gzip
import hashlib
from pathlib import Path

from .experiment import dump, load


def diagnose(evaluated, out, condition="capacity", seed=56000):
    evaluated, out = Path(evaluated), Path(out)
    if out.exists():
        raise FileExistsError(out)
    arms = ("fixed", "rule", "refitted_rule", "planner_correct", "planner_fitted",
            "planner_repaired", "model_rule_frozen", "model_rule_repaired")
    rows = {}
    for arm in arms:
        summary_path = evaluated / f"{condition}-{seed}-{arm}.json"
        trace_path = evaluated / f"{condition}-{seed}-{arm}.jsonl.gz"
        summary = load(summary_path)
        with gzip.open(trace_path, "rt") as stream:
            trace = [__import__("json").loads(line) for line in stream]
        post = [t for t in trace if t["record"]["week"] >= 48]
        longest = current = 0
        for t in post:
            current = current + 1 if t["action"][1] == 0 else 0
            longest = max(longest, current)
        checkpoints = []
        for t in trace:
            if t["record"]["week"] in (47, 48, 49, 50, 51, 52, 55, 56, 60, 70, 80, 90, 96, 103):
                checkpoints.append({"week": t["record"]["week"], "action": t["action"],
                    "opening_non_pm_work": sum(j["remaining"] for j in t["before"]["jobs"] if j["kind"] != "pm"),
                    "rule_params": t["decision"].get("rule_params"),
                    "end_pm_jobs": sum(j["kind"] == "pm" for j in t["after"]["jobs"]),
                    "end_jobs": len(t["after"]["jobs"]), "accrued_cost": t["after"]["cost"],
                    "corrective_arrivals": t["record"]["corrective_count"],
                    "pm_exposure": t["record"]["pm_exposure"]})
        zero = [t["record"]["week"] for t in post if t["action"][1] == 0]
        rows[arm] = {"summary_sha256": hashlib.sha256(summary_path.read_bytes()).hexdigest(),
            "trace_sha256": hashlib.sha256(trace_path.read_bytes()).hexdigest(),
            "cost_or_lower_bound": summary["cost"], "is_lower_bound": summary["cost_is_lower_bound"],
            "failure": summary["failure"], "completed_weeks": summary["completed_weeks"],
            "first_post_change_zero_quota_week": zero[0] if zero else None,
            "post_change_zero_quota_weeks": len(zero), "longest_post_change_zero_quota_run": longest,
            "pm_completions_from_week49": sum(j["kind"] == "pm" for t in trace if t["record"]["week"] >= 49 for j in t["record"]["completions"]),
            "corrective_arrivals_from_week49": sum(t["record"]["corrective_count"] for t in trace if t["record"]["week"] >= 49),
            "checkpoints": checkpoints,
            "repair_events": [{"week": a["week"], "reasons": a["reasons"],
                               "productivity": a["after"]["productivity"], "failure_rate": a["after"]["failure_rate"]}
                              for a in summary.get("alerts", [])],
            "retunings": [{"week": t["at_week"], "params": t["params"]} for t in summary.get("model_tuning", [])]}
    result = {"label": "post-hoc descriptive trajectory mechanism audit; no new simulation",
        "condition": condition, "seed": seed, "rows": rows, "paid_calls": 0,
        "interpretation": "Sustained zero preventive quota permits overdue PM accumulation and corrective work, keeping non-PM backlog above the rule's deferral threshold. The planner's supplied guard limits this mechanism; planning benefit requires comparison with guarded rules.",
        "limits": "One deliberately examined failed stream; temporal trace evidence is not a population frequency or standalone causal effect estimate."}
    dump(out, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluated", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--condition", default="capacity")
    parser.add_argument("--seed", type=int, default=56000)
    args = parser.parse_args()
    diagnose(args.evaluated, args.out, args.condition, args.seed)
    print(args.out)
