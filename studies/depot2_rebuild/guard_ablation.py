"""Post-hoc guard-only comparison for unchanged rule coefficients.

Reuses declared evaluation seeds to diagnose a failure mechanism. This is not
an independent efficacy sample and does not replace unguarded primary results.
"""
import argparse
import hashlib
from pathlib import Path
import time

import numpy as np

from .experiment import Rule, dump, episode, hashes, load, paired_interval
from .planner import legal_candidates


class GuardedRule(Rule):
    def __call__(self, state, law):
        proposed, detail = super().__call__(state, law)
        candidates = legal_candidates(state, safeguard=True)
        action = proposed if proposed in candidates else (proposed[0], 4)
        detail.update(proposed_action=list(proposed), safeguard_override=action != proposed)
        return action, detail


def run(out, prepared, evaluated, conditions):
    out, prepared, evaluated = map(Path, (out, prepared, evaluated))
    prep = load(prepared / "preparation.json")
    plan = load(evaluated / "EVALUATION_PLAN.json")
    source = hashes()
    if source != plan["source_hashes"]:
        raise RuntimeError("Main numerical sources changed")
    source["guard_ablation.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    # Resolve all primary records before starting any additional operation.
    originals = {(condition, seed, arm): load(evaluated / f"{condition}-{seed}-{arm}.json")
                 for condition in conditions for seed in plan["seeds"] for arm in ("rule", "refitted_rule")}
    out.mkdir(parents=True, exist_ok=False)
    dump(out / "PLAN.json", {"label": "post-hoc safeguard ablation on reused evaluation seeds",
        "source_hashes": source, "conditions": conditions, "seeds": plan["seeds"],
        "weeks": plan["weeks"], "arms": ["rule_guarded", "refitted_rule_guarded"],
        "rule_params": prep["real_rule_params"], "initial_model": prep["initial_model"],
        "intervention": "force quota4 when opening PM backlog exists, exactly legal_candidates(state, True); retain proposed hours and coefficients",
        "retuning": False, "extra_operating_experience_counted": True, "paid_calls": 0})
    started = time.perf_counter()
    rows = []
    for condition in conditions:
        for seed in plan["seeds"]:
            for arm in ("rule", "refitted_rule"):
                policy = GuardedRule(prep["initial_model"], prep["real_rule_params"], arm == "refitted_rule")
                result, records = episode(seed, condition, policy, weeks=plan["weeks"],
                    path=out / f"{condition}-{seed}-{arm}_guarded.jsonl.gz")
                result["arm"] = arm + "_guarded"
                result["primary_original"] = originals[(condition, seed, arm)]
                if result["failure"] is None:
                    original = result["primary_original"]
                    result["unguarded_minus_guarded"] = {
                        "value": original["cost"] - result["cost"],
                        "is_lower_bound": original["failure"] is not None}
                rows.append(result)
                dump(out / f"{condition}-{seed}-{arm}_guarded.json", result)
    tables = {}
    for condition in conditions:
        tables[condition] = {}
        for arm in ("rule", "refitted_rule"):
            group = [r for r in rows if r["condition"] == condition and r["arm"] == arm + "_guarded"]
            original_failures = sum(r["primary_original"]["failure"] is not None for r in group)
            guard_failures = sum(r["failure"] is not None for r in group)
            contrasts = [r["primary_original"]["cost"] - r["cost"] for r in group
                         if r["failure"] is None and r["primary_original"]["failure"] is None]
            tables[condition][arm] = {
                "n": len(group), "unguarded_failures": original_failures, "guarded_failures": guard_failures,
                "unguarded_mean_cost_or_lower_bound": float(np.mean([r["primary_original"]["cost"] for r in group])),
                "unguarded_mean_is_lower_bound": bool(original_failures),
                "guarded_mean_cost_or_lower_bound": float(np.mean([r["cost"] for r in group])),
                "guarded_mean_is_lower_bound": bool(guard_failures),
                "complete_pair_saving": paired_interval(contrasts),
                "all_attempt_mean_saving_or_lower_bound": None if guard_failures else float(np.mean([r["unguarded_minus_guarded"]["value"] for r in group])),
                "all_attempt_saving_is_lower_bound": bool(original_failures) if not guard_failures else None,
                "native_weeks": sum(r["completed_weeks"] for r in group)}
    current = hashes()
    current["guard_ablation.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if current != source:
        raise RuntimeError("Sources changed during ablation")
    result = {"label": "post-hoc safeguard ablation; unchanged coefficients; reused evaluation seeds",
        "source_hashes": source, "rows": rows, "tables": tables,
        "additional_native_weeks": sum(r["completed_weeks"] for r in rows),
        "additional_episodes": len(rows), "new_independent_exogenous_seeds": 0,
        "failures": sum(r["failure"] is not None for r in rows),
        "paid_calls": 0, "llm_calls": 0, "wall_seconds": time.perf_counter() - started,
        "limits": "Post-hoc reused-seed mechanism check; guard is supplied, not learned. Lower-bound savings are sample arithmetic, not a population interval. Complete-pair intervals exclude unguarded failures."}
    dump(out / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("out", "prepared", "evaluated"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--conditions", nargs="+", default=["capacity"])
    args = parser.parse_args()
    result = run(args.out, args.prepared, args.evaluated, args.conditions)
    print({"tables": result["tables"], "additional_native_weeks": result["additional_native_weeks"]})
