"""Prospective five-repeat ordinary-suite/file timing on one canonical base."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import statistics
import time

from anticipatory_agents.serialization import digest, read_json, write_json
from anticipatory_agents.steward_sandbox import SandboxConfig
from anticipatory_agents.steward_world import RepositoryWorld, copy_tree, export_commit

ROOT = Path(__file__).resolve().parents[1]


def implementation_hashes():
    files = ["anticipatory_agents/steward_world.py", "anticipatory_agents/steward_sandbox.py",
             "studies/steward_benchmark.py", "requirements-steward-runtime.txt"]
    return {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in files}


def host_sample():
    def cpu():
        return list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:]))
    before = cpu()
    time.sleep(.25)
    delta = [b - a for a, b in zip(before, cpu())]
    total = sum(delta)
    return {"utc": datetime.now(timezone.utc).isoformat(), "cpu_count": os.cpu_count(),
            "affinity_count": len(os.sched_getaffinity(0)), "load_average": list(os.getloadavg()),
            "host_cpu_idle_fraction": (delta[3] + delta[4]) / total if total else None,
            "scope": "250ms host aggregate observation; unrelated shared-host processes are not controlled"}


def initialize(root, repo, commit, sandbox):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    existing = root / "plan.json"
    if existing.exists():
        plan = read_json(existing)
        if (plan["commit"] != commit or plan["sandbox"] != asdict(sandbox)
                or plan["implementation_hashes"] != implementation_hashes()):
            # JSON represents tuples as lists, so compare canonical digests.
            if (plan["commit"] != commit or digest(plan["sandbox"]) != digest(asdict(sandbox))
                    or plan["implementation_hashes"] != implementation_hashes()):
                raise ValueError("benchmark inputs changed; preserve this run and start a versioned one")
        return plan
    snapshot = export_commit(repo, commit, root / "canonical")
    copy_tree(root / "canonical", root / "public")
    files = sorted(p.relative_to(root / "canonical").as_posix()
                   for p in (root / "canonical/tests").rglob("test_*.py")
                   if "property" not in p.relative_to(root / "canonical/tests").parts)
    rng = random.Random(20261204)
    schedule = []
    for repetition in range(1, 6):
        selections = ["suite", *files]
        rng.shuffle(selections)
        schedule.extend({"repetition": repetition, "selection": selection}
                        for selection in selections)
    plan = {"schema": "steward-benchmark-plan-v1", "commit": commit,
            "selection_policy": "last canonical base of the eight-task feasibility sequence",
            "snapshot": snapshot, "sandbox": asdict(sandbox), "files": files,
            "schedule": schedule, "seed": 20261204, "warmups": 0,
            "implementation_hashes": implementation_hashes(),
            "metric": "execution_seconds (wall time inside the sandbox subprocess; queue excluded)",
            "file_aggregation": "median of five-run medians across ordinary test files",
            "suite_aggregation": "median of five runs",
            "rounding": "max(10, ceil(10 * suite_median / median_file_median))",
            "host_idle_minimum": .90,
            "platform": {"python": platform.python_version(), "kernel": platform.release(),
                         "machine": platform.machine()}}
    write_json(existing, plan)
    return plan


def summarize(plan, records):
    by_selection = {name: [] for name in ["suite", *plan["files"]]}
    for record in records:
        by_selection[record["selection"]].append(record)
    issues, medians, excluded = [], {}, []
    for name, rows in by_selection.items():
        if len(rows) != 5 or sorted(r["repetition"] for r in rows) != list(range(1, 6)):
            issues.append(name + ": five distinct repetitions not complete")
            continue
        if name != "suite" and all(r["receipt"]["status"] == "no_tests" for r in rows):
            excluded.append({"file": name, "reason": "no ordinary tests in all five repetitions"})
            continue
        if not all(r["receipt"].get("clean_pass") is True for r in rows):
            issues.append(name + ": one or more executions did not cleanly pass")
            continue
        if not all(r["host_before"]["host_cpu_idle_fraction"] >= plan["host_idle_minimum"] for r in rows):
            issues.append(name + ": pre-run host idle observation below the frozen minimum")
        medians[name] = statistics.median(r["receipt"]["execution_seconds"] for r in rows)
    file_medians = [value for name, value in medians.items() if name != "suite"]
    denominator = statistics.median(file_medians) if file_medians else None
    suite = medians.get("suite")
    price = max(10, math.ceil(10 * suite / denominator)) if not issues and suite and denominator else None
    return {"schema": "steward-benchmark-result-v1", "status": "complete" if price else "incomplete",
            "plan_sha256": digest(plan), "commit": plan["commit"], "records": len(records),
            "expected_records": len(plan["schedule"]), "repetitions": 5,
            "medians_seconds": medians, "median_file_seconds": denominator,
            "median_suite_seconds": suite, "prices": {"file": 10, "suite": price},
            "issues": issues, "excluded_files": excluded,
            "host_scope": "Study test jobs paused; shared host sampled before every run, not exclusively owned",
            "metric": plan["metric"], "rounding": plan["rounding"]}


def run(root, repo, commit, sandbox, *, exclusive_study_ack=False):
    if not exclusive_study_ack:
        raise ValueError("pause all other study test jobs and acknowledge runner exclusivity")
    root = Path(root).resolve()
    plan = initialize(root, repo, commit, sandbox)
    world = RepositoryWorld(root / "candidate", root / "canonical", root / "public",
                            root / "broker", sandbox=sandbox)
    records = []
    for index, row in enumerate(plan["schedule"]):
        path = root / "measurements" / f"{index:03d}.json"
        if path.exists():
            record = read_json(path)
        else:
            if implementation_hashes() != plan["implementation_hashes"]:
                raise ValueError("benchmark implementation changed during collection")
            sample = host_sample()
            if sample["host_cpu_idle_fraction"] is None or sample["host_cpu_idle_fraction"] < .90:
                write_json(root / "idle_gate_block.json", {"at_index": index, "sample": sample,
                           "reason": "host was not sufficiently idle before dispatch; no timing was selected"})
                break
            selection = row["selection"]
            command = {"op": "RUN", "scope": "suite" if selection == "suite" else "file"}
            if selection != "suite":
                command["target"] = selection
            receipt = world.execute(f"benchmark/{index:03d}", command)
            record = {**row, "host_before": sample, "receipt": receipt}
            write_json(path, record)
            print(json.dumps({"index": index, **row, "status": receipt["status"],
                              "seconds": receipt["execution_seconds"]}), flush=True)
        records.append(record)
    result = summarize(plan, records)
    write_json(root / "result.json", result)
    print(json.dumps(result, indent=2), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--sandbox-config", required=True, type=Path)
    parser.add_argument("--exclusive-study-ack", action="store_true")
    args = parser.parse_args()
    run(args.root, args.repo, args.commit, SandboxConfig(**read_json(args.sandbox_config)),
        exclusive_study_ack=args.exclusive_study_ack)


if __name__ == "__main__":
    main()
