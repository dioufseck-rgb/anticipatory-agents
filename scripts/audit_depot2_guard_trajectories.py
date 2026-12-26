"""Audit saved guard-only paths without simulating any operating future."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studies.depot2_rebuild.audit_trajectories import check_frame, close, equal
from studies.depot2_rebuild.experiment import Rule
from studies.depot2_rebuild.planner import legal_candidates
from studies.depot2_rebuild.world import initial_state, public_state


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(base: Path) -> dict:
    started = time.perf_counter()
    source = Path(__file__).resolve().parents[1] / "studies" / "depot2_rebuild"
    main_plan = load(base / "evaluation-001/EVALUATION_PLAN.json")
    preparation = load(base / "prepare-002/preparation.json")
    historical = load(base / "prepare-002/history_records.json")
    known_initial = {str(j["job_type"]) for r in historical for j in r["arrivals"]}
    all_paths, groups, source_sets = [], {}, {}
    for condition in main_plan["conditions"]:
        directory = base / f"guard-ablation-{condition}-001"
        plan, summary = load(directory / "PLAN.json"), load(directory / "summary.json")
        equal(plan["conditions"], [condition], "Condition plan")
        equal(plan["seeds"], main_plan["seeds"], "Paired seed plan")
        equal(plan["weeks"], main_plan["weeks"], "Horizon plan")
        equal(plan["rule_params"], preparation["real_rule_params"], "Frozen coefficients")
        equal(plan["initial_model"], preparation["initial_model"], "Initial evidence model")
        equal(plan["retuning"], False, "No coefficient retuning")
        equal(plan["source_hashes"], summary["source_hashes"], "Plan/summary hashes")
        for name, digest in main_plan["source_hashes"].items():
            equal(plan["source_hashes"][name], digest, "Primary frozen source " + name)
        for name, digest in plan["source_hashes"].items():
            equal(sha(source / name), digest, "Source changed " + name)
        source_sets[condition] = plan["source_hashes"]
        indexed = {(r["seed"], r["arm"]): r for r in summary["rows"]}
        expected = {(s, a) for s in plan["seeds"] for a in plan["arms"]}
        equal(set(indexed), expected, "Episode coverage")
        equal(len(indexed), len(summary["rows"]), "No duplicate episodes")
        condition_weeks = 0
        for (seed, arm), row in sorted(indexed.items()):
            equal(row, load(directory / f"{condition}-{seed}-{arm}.json"), "Episode receipt")
            original = load(base / "evaluation-001" / f"{condition}-{seed}-{arm.removesuffix('_guarded')}.json")
            equal(row["primary_original"], original, "Original primary comparison")
            policy = Rule(plan["initial_model"], plan["rule_params"], arm == "refitted_rule_guarded")
            previous, known = initial_state(), set(known_initial)
            count = overrides = pm_openings = 0
            components = {"labor": 0.0, "delay": 0.0, "incident": 0.0}
            with gzip.open(directory / f"{condition}-{seed}-{arm}.jsonl.gz", "rt") as stream:
                for line in stream:
                    frame = json.loads(line)
                    before, detail = frame["before"], frame["decision"]
                    expected_proposed, expected_detail = policy(public_state(before), None)
                    proposed, action = tuple(detail["proposed_action"]), tuple(frame["action"])
                    equal(proposed, tuple(expected_proposed), "Ungarded rule proposal")
                    equal(detail["model"], expected_detail["model"], "Evidence-only model evolution")
                    equal(detail["rule_params"], plan["rule_params"], "Coefficients unchanged")
                    opening_pm = any(j["kind"] == "pm" and j["remaining"] > 1e-8 for j in before["jobs"])
                    expected_action = (proposed[0], 4) if opening_pm else proposed
                    equal(action, expected_action, "Exact catch-up intervention")
                    equal(action[0], proposed[0], "Proposed hours retained")
                    equal(detail["safeguard_override"], action != proposed, "Override ledger")
                    if action not in legal_candidates(before, safeguard=True):
                        raise AssertionError("Safeguard action outside admitted candidates")
                    if action != proposed and not opening_pm:
                        raise AssertionError("Override without opening PM backlog")
                    expected_alert = policy.observe(frame["record"])
                    equal(detail.get("alert"), expected_alert, "Unchanged refitting schedule")
                    previous, _, _ = check_frame(frame, previous, known, arm)
                    for component in components:
                        components[component] += frame["record"]["cost_components"][component]
                    count += 1
                    overrides += action != proposed
                    pm_openings += opening_pm
            equal(count, row["completed_weeks"], "Trajectory length")
            equal(previous, row["final_state"], "Final state")
            close(previous["cost"], row["cost"], "Final cost")
            for component, value in components.items():
                close(value, row["cost_components"][component], "Accumulated " + component)
            equal(len(previous["jobs"]), row["end_jobs"], "Ending backlog")
            close(sum(j["remaining"] for j in previous["jobs"]), row["end_work"], "Ending work")
            if row["failure"] is None:
                equal(count, plan["weeks"], "Complete horizon")
            equal(row["cost_is_lower_bound"], row["failure"] is not None, "Failure flag")
            close(row["unguarded_minus_guarded"]["value"], original["cost"] - row["cost"], "Saved contrast")
            equal(row["unguarded_minus_guarded"]["is_lower_bound"], original["failure"] is not None, "Saved contrast bound")
            group = groups.setdefault(condition + "/" + arm, {
                "episodes": 0, "weeks": 0, "opening_pm_weeks": 0, "quota_overrides": 0, "failures": 0})
            group["episodes"] += 1
            group["weeks"] += count
            group["opening_pm_weeks"] += pm_openings
            group["quota_overrides"] += overrides
            group["failures"] += row["failure"] is not None
            all_paths.append({"condition": condition, "seed": seed, "arm": arm,
                              "weeks": count, "quota_overrides": overrides, "failure": row["failure"]})
            condition_weeks += count
        equal(condition_weeks, summary["additional_native_weeks"], "Condition week accounting")
        equal(len(indexed), summary["additional_episodes"], "Condition episode accounting")
        equal(sum(r["failure"] is not None for r in indexed.values()), summary["failures"], "Condition failure accounting")
        for arm in plan["arms"]:
            rows = [r for (_, name), r in indexed.items() if name == arm]
            table = summary["tables"][condition][arm.removesuffix("_guarded")]
            close(sum(r["cost"] for r in rows) / len(rows), table["guarded_mean_cost_or_lower_bound"], "Mean guarded cost")
            close(sum(r["primary_original"]["cost"] for r in rows) / len(rows), table["unguarded_mean_cost_or_lower_bound"], "Mean original cost")
            equal(sum(r["completed_weeks"] for r in rows), table["native_weeks"], "Arm week accounting")
    return {"status": "passed", "scope": "Every guard-only trajectory; physical invariants and exact quota-only intervention; no new simulation",
            "episodes": len(all_paths), "archived_native_weeks": sum(r["weeks"] for r in all_paths),
            "quota_overrides": sum(r["quota_overrides"] for r in all_paths),
            "proposed_hours_changed": 0, "coefficient_changes": 0, "overrides_without_opening_pm": 0,
            "failures": sum(r["failure"] is not None for r in all_paths),
            "groups": groups, "paths": all_paths, "source_hashes_by_condition": source_sets,
            "audit_script_sha256": sha(__file__),
            "physical_auditor_sha256": sha(source / "audit_trajectories.py"),
            "wall_seconds": time.perf_counter() - started, "paid_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=Path("results/depot2-rebuild"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Audit receipts are immutable")
    result = audit(args.base)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("paths", "source_hashes_by_condition")}, indent=2))
