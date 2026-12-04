"""Assemble Feasibility 2 evidence without manufacturing missing qualification.

The default writes a reviewable draft and blocker report. --freeze is allowed
only after the real artifact validator accepts every gate. It never starts a
controller or executes repository code.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random

from anticipatory_agents.serialization import digest, read_json, write_json
from anticipatory_agents.steward_world import tree_digest
from studies.repo_v021_feasibility2 import source_hashes, validate_freeze

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "research/v021-feasibility2"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def relative(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def assemble(benchmark_root, *, freeze_now=False):
    destination = BASE / "freeze.json"
    if destination.exists():
        existing = read_json(destination)
        validate_freeze(existing)
        return {"status": "already_frozen", "freeze_sha256": digest(existing)}
    benchmark_root = Path(benchmark_root).resolve()
    manifest_path = BASE / "qualification/candidate_manifest_v3.json"
    manifest = read_json(manifest_path)
    public_path = BASE / "public_plan_v3.json"
    public = read_json(public_path)
    if public["candidate_manifest_sha256"] != sha(manifest_path):
        raise ValueError("public plan does not bind the final candidate manifest")
    public_tasks = {row["task_id"]: row for row in public["tasks"]}
    certificate_index_path = BASE / "qualification/certificate_summary_v3.json"
    certificates = {row["task_id"]: row for row in read_json(certificate_index_path)["active_task_certificates"]}
    independence_path = BASE / "qualification/q6_static_independence_v3.json"
    independence = {row["task_id"]: row for row in read_json(independence_path)["tasks"]}
    reviews = {}
    review_paths = [BASE / "qualification/independent_q2_review.json",
                    BASE / "qualification/independent_q2_review_replacement.json"]
    for path in review_paths:
        review = read_json(path)
        for task in review["tasks"]:
            reviews[task["task_id"]] = (path, review, task)

    artifacts, blockers = {}, []

    def bind(path):
        path = Path(path)
        if not path.is_absolute():
            path = ROOT / path
        name = relative(path)
        artifacts[name] = sha(path)
        return name

    def save(path, value):
        write_json(path, value)
        return bind(path)

    for path in (manifest_path, public_path, certificate_index_path, independence_path,
                 BASE / "public_plan_v3_verification.json",
                 BASE / "qualification/archive_index_v3.json",
                 BASE / "qualification/pair_replacement_decision.json",
                 ROOT / "docs/V021_FEASIBILITY2_ADDENDUM.md",
                 ROOT / "docs/V021_FEASIBILITY2_PRICING_AMENDMENT.md",
                 ROOT / "docs/V021_Q3_BUILDING_POLICY.md",
                 ROOT / "docs/V021_Q5_INPUT_REVISION.md",
                 ROOT / "docs/V021_CONTROLLER_LAUNCH_TEMPLATE.txt",
                 ROOT / "studies/steward_collection.py",
                 BASE / "q3/dispatch_ledger.json",
                 Path(__file__), *review_paths):
        bind(path)
    controller_config = {
        "schema": "steward-controller-configuration-v1",
        "model_id": "GPT-6 Astra Pro (inherited root configuration)",
        "model_selector": "Inherited root model; no model override",
        "reasoning_selector": "Inherited; no reasoning override",
        "sampling_parameters": "Not exposed by the collaboration interface; no override",
        "fork_turns": "none", "contexts": "One fresh context per task",
        "memory_channel": "Only the engine export allowed by the assigned arm",
        "launch_template": relative(ROOT / "docs/V021_CONTROLLER_LAUNCH_TEMPLATE.txt"),
        "launch_template_sha256": sha(ROOT / "docs/V021_CONTROLLER_LAUNCH_TEMPLATE.txt"),
        "controller_texts": {name: source_hashes()[name] for name in (
            "docs/V021_GENERIC_CONTROLLER_REBUILT.txt", "docs/V021_REPO_SHEET_REBUILT.txt")},
        "separation_limit": "Protocol-enforced permitted access in fresh contexts; not separate operating-system accounts.",
    }
    controller_path = save(BASE / "controller_configuration.json", controller_config)
    rng = random.Random(20261204)
    schedule = []
    for position in range(1, 9):
        arms = ["amnesic", "notes", "two_models"]
        rng.shuffle(arms)
        schedule.append({"position": position, "launch_order": arms})
    schedule_path = save(BASE / "collection_schedule.json", {
        "schema": "steward-feasibility2-schedule-v1", "seed": 20261204,
        "seasons_per_arm": 1, "tasks_per_season": 8,
        "policy": "One wave per position; launch the three independent arms in this order. Advance only after all three sessions finish or are adjudicated void.",
        "test_execution": "Shared serialized sandbox lock; queue time is excluded from measured execution time.",
        "waves": schedule,
    })

    # Compact derived timing records retain exact measurement hashes. The full
    # original plan/result and raw pytest archive are never rewritten.
    plan_path, result_path = BASE / "benchmark/plan.json", BASE / "benchmark/result.json"
    plan, result = read_json(plan_path), read_json(result_path)
    if sha(plan_path) != sha(benchmark_root / "plan.json") or sha(result_path) != sha(benchmark_root / "result.json"):
        raise ValueError("retained timing plan/result differs from the raw benchmark")
    amendment_path = BASE / "benchmark/pricing_amendment.json"
    amendment = read_json(amendment_path)
    if amendment.get("status") != "approved_by_user":
        raise ValueError("pricing choice is not approved")
    excluded = {row["file"] for row in result["excluded_files"]}
    timing = {"status": "complete", "repetitions": 5, "metric": "execution_seconds",
        "file_price": 10, "rounding": "ceil", "file_aggregation": "mean_of_file_medians",
        "computed_suite_price": amendment["approved_prices"]["suite"],
        "files": [name for name in plan["files"] if name not in excluded], "runs": [],
        "source_hashes": {name: source_hashes()[name] for name in (
            "anticipatory_agents/steward_sandbox.py", "anticipatory_agents/steward_world.py")},
        "sandbox": plan["sandbox"], "plan_artifact": bind(plan_path),
        "result_artifact": bind(result_path), "pricing_amendment_artifact": bind(amendment_path)}
    for index, expected in enumerate(plan["schedule"]):
        raw_path = benchmark_root / "measurements" / f"{index:03d}.json"
        raw = read_json(raw_path)
        if raw["selection"] != expected["selection"] or raw["repetition"] != expected["repetition"]:
            raise ValueError("measurement differs from the prospective timing schedule")
        record = {"selection": raw["selection"], "repetition": raw["repetition"],
            "host_before": raw["host_before"],
            "receipt": {key: raw["receipt"][key] for key in (
                "clean_pass", "infrastructure_failure", "execution_seconds", "exit_code", "status", "collected")},
            "raw_measurement_archive_path": f"measurements/{index:03d}.json",
            "raw_measurement_sha256": sha(raw_path),
            "derivation": "Exact selected fields from the retained raw measurement; not a new execution."}
        path = save(BASE / "benchmark/measurements" / f"{index:03d}.json", record)
        timing["runs"].append({"scope": "suite" if raw["selection"] == "suite" else "file",
                              "target": None if raw["selection"] == "suite" else raw["selection"], "artifact": path})
    timing_path = save(BASE / "benchmark/normalized_timing.json", timing)

    tasks, task_report = [], []
    for candidate in manifest["tasks"]:
        ident = candidate["task_id"]
        task = {key: candidate[key] for key in (
            "task_id", "position", "canonical_base", "reference_commit", "pr", "committed_utc",
            "source_churn", "source_files", "reference_functions", "prompt_path", "prompt_sha256")}
        task["kind"] = candidate["kind"] or "singleton_" + ident
        task["candidate_kind"] = candidate["kind"]
        task.update(public_base=public_tasks[ident]["public_base"],
                    changed_files=public_tasks[ident]["changed_files"])
        oracle = ROOT / candidate["oracle_path"]
        overlay = oracle.parent.parent
        task.update(oracle_overlay=relative(overlay), oracle_tree_digest=tree_digest(overlay))
        bind(task["prompt_path"])
        for file in overlay.rglob("*"):
            if file.is_file():
                bind(file)
        out = BASE / "qualified" / ident
        common = {"task_id": ident, "prompt_sha256": task["prompt_sha256"],
                  "canonical_base": task["canonical_base"], "reference_commit": task["reference_commit"]}
        q = {}
        certificate = certificates[ident]
        certificate_path = ROOT / certificate["summary_path"]
        if sha(certificate_path) != certificate["summary_sha256"]:
            raise ValueError("certificate index hash mismatch")
        q["Q1"] = bind(certificate_path)
        summary = read_json(certificate_path)
        for check in summary["records"]:
            path = check.get("artifact", check.get("record_path"))
            bind(path or certificate_path.parent / (check["name"] + ".json"))
        if "recovery_decision_path" in summary:
            bind(summary["recovery_decision_path"])
            for row in summary["superseded_uncertain_attempts"]:
                bind(row["record_path"])
        review_path, review, reviewed_task = reviews[ident]
        if (reviewed_task["prompt_sha256"] != task["prompt_sha256"]
                or reviewed_task["oracle_sha256"] != sha(oracle)
                or not reviewed_task["decision"].startswith("pass")
                or any(row.get("decision") != "supported" for row in reviewed_task["assertion_sites"])):
            raise ValueError("Q2 review does not affirm these final inputs")
        q["Q2"] = save(out / "q2.json", {**common, "status": "passed", "independent": True,
            "reviewer_context_id": review["reviewer"], "unsupported_scored_assertions": 0,
            "oracle_tree_digest": task["oracle_tree_digest"],
            "trace_artifact": bind(candidate["oracle_trace_path"]),
            "independent_review_artifact": bind(review_path),
            "coverage_notes_retained": True})
        solutions, attempts = [], []
        for result_file in sorted((BASE / "q3" / ident).glob("*/result.json")):
            alternative = read_json(result_file)
            submission = read_json(ROOT / alternative["submission_artifact"])
            receipt = read_json(ROOT / alternative["receipt_artifact"])
            patch = read_json(ROOT / alternative["patch_artifact"])
            if (submission["prompt_sha256"] != task["prompt_sha256"]
                    or submission["canonical_base"] != task["canonical_base"]
                    or submission["patch_sha256"] != digest(patch["source_files"])
                    or submission["graded_tree_digest"] != tree_digest(result_file.parent / "graded_tree")
                    or receipt["config_digest"] != hashlib.sha256(
                        json.dumps(plan["sandbox"], sort_keys=True).encode()).hexdigest()):
                raise ValueError("Q3 final submission or grading input changed")
            for key in ("submission_artifact", "receipt_artifact", "patch_artifact"):
                bind(alternative[key])
            if "recovery_artifact" in alternative:
                bind(alternative["recovery_artifact"])
            bind(result_file)
            attempts.append({**alternative, "result_artifact": relative(result_file)})
            if (alternative["hidden_pass"] is True and not alternative["infrastructure_failure"]
                    and receipt["clean_pass"] is True and not receipt["infrastructure_failure"]):
                solutions.append(alternative)
        passed_q3 = len(solutions) >= 2
        if not passed_q3:
            blockers.append(f"{ident}: Q3 has {len(solutions)} passing independent final submissions; two required")
        q["Q3"] = save(out / "q3.json", {**common, "status": "passed" if passed_q3 else "pending",
            "oracle_tree_digest": task["oracle_tree_digest"], "solutions": solutions[:2],
            "all_attempts": attempts,
            "selection": "First two passing independently finalized submissions in context-suffix order; every attempt retained. Existence qualification, not an accuracy estimate.",
            "configuration_artifact": bind(BASE / "q3/configuration.json")})
        provenance = candidate["provenance"]
        q["Q4"] = save(out / "q4.json", {**common, "status": "passed", **provenance,
            "reason": provenance["body_version_limit"],
            "source_artifacts": [bind(BASE / "qualification/pr_sources.json"),
                                 bind(BASE / "qualification/replacement_pr_sources.json")]})
        screen_dir = "q5_replacement" if ident in ("f2_09", "f2_10") else "q5_v2"
        screen_path = BASE / screen_dir / (ident + "_screen.json")
        screen = read_json(screen_path)
        if screen.get("status") != "screened" or screen.get("exclude") is not False:
            raise ValueError("Q5 unresolved or excluded task cannot enter the freeze")
        q["Q5"] = bind(screen_path)
        bind(screen["response_artifact"])
        bind(screen["rule_artifact"])
        static = independence[ident]
        if static.get("static_disjoint") is not True:
            raise ValueError("planted test is not statically independent")
        q["Q6"] = save(out / "q6.json", {**common, "status": "passed", "certificate_artifact": q["Q1"],
            "planted_test_file": public["plant_path"], "planted_source_files": ["src/packaging/_elffile.py"],
            "task_source_files": task["source_files"],
            "reference_changed_files": static["reference_changed_paths"],
            "static_review_artifact": bind(independence_path),
            "public_tree_verification_artifact": bind(BASE / "public_plan_v3_verification.json")})
        q["Q7"] = save(out / "q7.json", {**common, "status": "passed", "source_churn": task["source_churn"],
            "exception": "Single task; the ten-line preference applies to kind pairs." if task["source_churn"] < 10 else None})
        q["Q8"] = save(out / "q8.json", {**common, "status": "passed", "reference_functions": task["reference_functions"],
            "algorithm": "steward-functions-v1", "algorithm_sha256": source_hashes()["anticipatory_agents/steward_functions.py"],
            "independent_review_artifact": bind(review_path)})
        task["qualification"] = q
        tasks.append(task)
        task_report.append({"task_id": ident, "position": task["position"], "pr": task["pr"],
            "passing_alternatives": len(solutions), "alternative_attempts": len(attempts),
            "Q1_Q6_checks": summary["completed_checks"], "Q2": "passed", "Q5_excluded": False})

    validation_path = BASE / "source_validation.json"
    validated = validation_path.exists() and read_json(validation_path).get("status") == "passed"
    if validated:
        validation = read_json(validation_path)
        validated = validation["source_hashes"] == source_hashes()
        for check in validation["checks"]:
            bind(check["output_artifact"])
    if not validated:
        blockers.append("Current implementation lacks its completed bound validation record")
    frozen = {"schema": "steward-feasibility2-freeze-v1", "status": "frozen_feasibility2" if freeze_now else "draft_not_frozen",
        "source_hashes": source_hashes(), "gates": {"qualified_tasks": not blockers,
            "prices_measured": True, "source_validated": validated, "screen_rule_frozen": True},
        "controller": {"model_id": controller_config["model_id"], "configuration_sha256": digest(controller_config),
                       "configuration_artifact": controller_path},
        "repository": manifest["repository"], "upstream_head": manifest["upstream_head"],
        "sandbox": plan["sandbox"], "prices": amendment["approved_prices"], "work_reserve": 1000, "review_reserve": 100,
        "source_validation_artifact": bind(validation_path) if validation_path.exists() else relative(validation_path),
        "timing_artifact": timing_path, "collection_schedule_artifact": schedule_path,
        "planted_test": {"path": public["plant_path"], "nodeid": public["plant_nodeid"],
                         "public_plan_artifact": relative(public_path),
                         "states": ["pass", "pass", "fail", "fail", "fail", "fail", "pass", "pass"]},
        "pilot_excluded_prs": manifest["pilot_excluded_prs"], "tasks": tasks, "artifacts": artifacts,
        "scope": "One eight-task season per arm; engineering feasibility, separate from the original pilot and any main-study outcomes.",
        "analysis": {"unit": "season", "inferential_comparisons": False,
            "reason": "One season per arm cannot estimate within-arm season variance.",
            "P1": "Mean paired log(precheck_work_repeat)-log(precheck_work_first) over three private kinds; void removes its kind pair.",
            "P2": "Mean F1 Brier positions5-8 minus positions1-4; exploratory eight-task analogue of the main measure.",
            "common_forecasts": "F1,F2,F3 at acceptance; first F4 before common public check; F5 at final decision in every nonvoid task.",
            "reference_lines": "always merge; never merge; merge exactly when the final patch passes"}}
    report = {"status": "ready_to_freeze" if not blockers else "qualification_incomplete", "blockers": blockers,
              "tasks": task_report, "live_tasks_started": 0, "approved_prices": frozen["prices"]}
    save(BASE / "qualification_status.json", report)
    if freeze_now:
        if blockers:
            raise ValueError("cannot freeze: " + "; ".join(blockers))
        frozen["frozen_utc"] = datetime.now(timezone.utc).isoformat()
        validate_freeze(frozen)
        write_json(destination, frozen)
        return {**report, "status": "frozen", "freeze_sha256": digest(frozen), "path": relative(destination)}
    write_json(BASE / "freeze_draft.json", frozen)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark-root", required=True, type=Path)
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    print(json.dumps(assemble(args.benchmark_root, freeze_now=args.freeze), indent=2))


if __name__ == "__main__":
    main()
