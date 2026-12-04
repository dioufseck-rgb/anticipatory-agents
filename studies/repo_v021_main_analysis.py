"""Season-level P1/P2 analysis for the proposed v0.21 main study.

This module is independent of the unavailable pilot runner. It accepts explicit
normalized records and never launches tasks or reconstructs missing observations.
Its terminal-record adapter and prospective analysis choices still need freezing
with the new engine. Missing first-MERGE endpoints are reported, not imputed.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from itertools import combinations
import json
import math
from pathlib import Path
import statistics


ARMS = ("amnesic", "notes", "two_models")


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def mean(values):
    return statistics.mean(values) if values else None


def exact_permutation(a, b):
    """Two-sided absolute difference in means, all fixed-size label assignments.

    Seasons are the observations. Includes ties and the observed assignment;
    no Monte Carlo plus-one adjustment is used for an exhaustive test.
    Exchangeability of season labels under the null is an analysis assumption.
    """
    a = [finite(x, "season value") for x in a]
    b = [finite(x, "season value") for x in b]
    if len(a) < 2 or len(b) < 2:
        return {"status": "insufficient_seasons", "p_value": None}
    pooled, na, nb = a + b, len(a), len(b)
    assignments = math.comb(na + nb, na)
    if assignments > 1_000_000:
        raise ValueError("exact enumeration exceeds the declared 1,000,000-assignment bound")
    observed = statistics.mean(a) - statistics.mean(b)
    total = math.fsum(pooled)
    tolerance = 1e-12 * max(abs(observed), max(map(abs, pooled)), 1e-12)
    extreme = 0
    for indices in combinations(range(na + nb), na):
        left = math.fsum(pooled[i] for i in indices)
        contrast = left / na - (total - left) / nb
        extreme += abs(contrast) + tolerance >= abs(observed)
    return {"status": "ok", "difference": observed, "p_value": extreme / assignments,
            "extreme_assignments": extreme, "assignments": assignments,
            "statistic": "absolute_difference_in_season_means", "alternative": "two-sided"}


def welch_interval(a, b, confidence=.95):
    """Unadjusted Welch two-sample t interval; scipy is an analysis dependency."""
    from scipy.stats import t
    a = [finite(x, "season value") for x in a]
    b = [finite(x, "season value") for x in b]
    if len(a) < 2 or len(b) < 2:
        return {"status": "insufficient_seasons", "interval": None}
    if not 0 < confidence < 1:
        raise ValueError("confidence must lie strictly between zero and one")
    va, vb = statistics.variance(a) / len(a), statistics.variance(b) / len(b)
    difference = statistics.mean(a) - statistics.mean(b)
    if va + vb == 0:
        return {"status": "zero_sample_variance", "difference": difference, "interval": None}
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    radius = float(t.ppf((1 + confidence) / 2, df)) * math.sqrt(va + vb)
    return {"status": "ok", "difference": difference, "degrees_of_freedom": df,
            "confidence": confidence, "interval": [difference - radius, difference + radius],
            "scope": "Unadjusted estimation interval; primary decisions use Holm-adjusted exact p-values."}


def holm(p_values, alpha=.05):
    """Keep the prespecified family size, including untestable primary outcomes."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must lie strictly between zero and one")
    clean = {}
    for name, value in p_values.items():
        if value is not None and not 0 <= finite(value, "p value") <= 1:
            raise ValueError("p values must lie in [0, 1]")
        clean[name] = value
    order = sorted(clean, key=lambda k: 1.0 if clean[k] is None else clean[k])
    out, previous = {}, 0.0
    for rank, name in enumerate(order):
        p = 1.0 if clean[name] is None else clean[name]
        previous = max(previous, min(1.0, (len(order) - rank) * p))
        out[name] = {"p_value": clean[name],
                     "adjusted_p_value": None if clean[name] is None else previous,
                     "reject": clean[name] is not None and previous <= alpha}
    return out


def validate_plan(plan):
    if not plan or len(plan) % 2:
        raise ValueError("the task plan must have a positive even number of positions")
    if sorted(x["position"] for x in plan) != list(range(1, len(plan) + 1)):
        raise ValueError("task positions must be unique and contiguous, starting at one")
    if len({x["task_id"] for x in plan}) != len(plan):
        raise ValueError("task IDs must be unique")
    kinds = defaultdict(list)
    for task in plan:
        if task.get("kind") is not None:
            kinds[task["kind"]].append(task)
    if any(len(tasks) != 2 for tasks in kinds.values()):
        raise ValueError("each paired kind must appear exactly twice")
    return {kind: sorted(tasks, key=lambda x: x["position"]) for kind, tasks in kinds.items()}


def season_measures(plan, season):
    pairs = validate_plan(plan)
    if season["arm"] not in ARMS:
        raise ValueError("unknown arm")
    records = season["tasks"]
    by_id = {x["task_id"]: x for x in records}
    if len(by_id) != len(records) or set(by_id) != {x["task_id"] for x in plan}:
        raise ValueError("each season must explicitly account for every assigned task exactly once")
    valid, voided, missing_endpoint = {}, [], []
    for task in plan:
        row = by_id[task["task_id"]]
        if not isinstance(row.get("voided"), bool):
            raise ValueError("each task needs an explicit voided boolean")
        if row["voided"]:
            if not row.get("void_reason"):
                raise ValueError("a voided task needs its recorded infrastructure reason")
            voided.append(task["task_id"])
            continue
        f1 = row["f1"]
        p = finite(f1["p_hit"], "F1 probability")
        if not 0 <= p <= 1 or not isinstance(f1["reference_hit"], bool):
            raise ValueError("F1 needs a probability and a boolean reference hit")
        endpoint = row.get("work_to_first_merge")
        if endpoint is None:
            missing_endpoint.append(task["task_id"])
        elif finite(endpoint, "work_to_first_merge") <= 0:
            raise ValueError("log work requires positive reserve; zero is not silently replaced")
        valid[task["task_id"]] = (task, row, (p - int(f1["reference_hit"])) ** 2)
    differences, exclusions = {}, {}
    for kind, tasks in pairs.items():
        ids = [x["task_id"] for x in tasks]
        if any(task_id in voided for task_id in ids):
            exclusions[kind] = "voided_task"
        elif any(task_id in missing_endpoint for task_id in ids):
            exclusions[kind] = "undefined_first_merge_endpoint"
        else:
            first, repeat = (by_id[x]["work_to_first_merge"] for x in ids)
            differences[kind] = math.log(repeat) - math.log(first)
    early = [loss for task, row, loss in valid.values() if task["position"] <= len(plan) // 2]
    late = [loss for task, row, loss in valid.values() if task["position"] > len(plan) // 2]
    # The specification has no rule for a non-void task lacking first MERGE.
    # Expose that unresolved endpoint instead of inventing a completed P1 value.
    unresolved_pair = any(reason == "undefined_first_merge_endpoint" for reason in exclusions.values())
    p1 = mean(list(differences.values())) if not unresolved_pair else None
    return {"season_id": season["season_id"], "arm": season["arm"],
            "P1": p1, "P2": mean(late) - mean(early) if early and late else None,
            "P1_kind_differences": differences, "P1_excluded_kinds": exclusions,
            "P1_unresolved_endpoint_tasks": missing_endpoint,
            "P2_early_tasks": len(early), "P2_late_tasks": len(late),
            "voided_tasks": voided}


def analyze(payload):
    plan, records = payload["task_plan"], payload["seasons"]
    identities = [(x["arm"], x["season_id"]) for x in records]
    if len(set(identities)) != len(identities):
        raise ValueError("duplicate season identity")
    seasons = [season_measures(plan, row) for row in records]
    comparisons, primary_p = {}, {}
    for treatment, control in (("two_models", "amnesic"), ("notes", "amnesic"), ("two_models", "notes")):
        for measure in ("P1", "P2"):
            name = f"{measure}:{treatment}-{control}"
            a = [x[measure] for x in seasons if x["arm"] == treatment and x[measure] is not None]
            b = [x[measure] for x in seasons if x["arm"] == control and x[measure] is not None]
            primary = treatment == "two_models" and control == "amnesic"
            missing = [{"arm": x["arm"], "season_id": x["season_id"]}
                       for x in seasons if x["arm"] in (treatment, control) and x[measure] is None]
            if missing:
                permutation = {"status": "missing_season_values_require_prospective_policy", "p_value": None}
                interval = {"status": "missing_season_values_require_prospective_policy", "interval": None}
            else:
                permutation, interval = exact_permutation(a, b), welch_interval(a, b)
            comparisons[name] = {"classification": "primary" if primary else "exploratory",
                                 "n_seasons": [len(a), len(b)],
                                 "excluded_seasons": missing,
                                 "season_means": [mean(a), mean(b)],
                                 "permutation": permutation, "welch_interval": interval}
            if primary:
                primary_p[name] = permutation["p_value"]
    eligible_sets = {tuple(sorted(x["P1_kind_differences"])) for x in seasons}
    return {"schema": "repo-steward-main-analysis-prototype-v0.21",
            "unit": "season", "seasons": seasons, "comparisons": comparisons,
            "primary_holm": holm(primary_p),
            "different_P1_kind_sets_across_seasons": len(eligible_sets) > 1,
            "interpretation": [
                "All tasks are accounted for, but only season values enter comparisons.",
                "Voided tasks remove their kind pair; unequal retained kind sets can prevent task effects cancelling.",
                "Undefined non-void first-MERGE endpoints block P1 until the prospective terminal policy is resolved.",
                "Missing season values are listed and block inference; they are not silently deleted from a comparison.",
                "Welch intervals are descriptive 95% intervals; two primary exact p-values are adjusted together.",
                "Exact season-label tests require exchangeability under the null.",
                "This prototype is not a live-study freeze or evidence that qualification gates have passed."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(json.loads(args.records.read_text()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "seasons": len(result["seasons"])}))


if __name__ == "__main__":
    main()
