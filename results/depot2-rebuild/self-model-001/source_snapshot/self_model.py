"""Finite-cycle behavioral self-model diagnostic, not weekly-replanning equivalence.

Every H-week cycle has one planning choice followed by H-1 deployed tuned-rule
choices. H and paired-future count are frozen on separate development seeds.
Correct continuation then literally matches the future rule for the full
horizon. This is supplied executable behavior, not learned LLM self-knowledge.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable
import gzip
import json
import time


@dataclass(frozen=True)
class SelfSetting:
    futures: int
    horizon: int
    weeks: int = 104
    max_open_jobs: int = 2000
    max_episode_seconds: float = 1200.0

    def __post_init__(self):
        if self.futures not in (2, 8, 32, 64, 128) or self.horizon not in (2, 4, 8):
            raise ValueError("Self test must use a setting from the development grid")
        if self.weeks <= 0 or self.max_open_jobs <= 0 or self.max_episode_seconds <= 0:
            raise ValueError("Observation horizon and resource caps must be positive")


def is_lead_week(week: int, horizon: int) -> bool:
    return week % horizon == 0


def apply_safeguard(state: dict, action: tuple[int, int], enabled: bool) -> tuple[int, int]:
    if enabled and any(job["kind"] == "pm" and job["remaining"] > 1e-8 for job in state["jobs"]):
        return int(action[0]), 4
    return int(action[0]), int(action[1])


def conditional_prediction(state: dict, law: dict, rule_params: tuple,
                           correct: bool, safeguard: bool) -> tuple[int, int]:
    """Score policy prediction conditional on the subsequently observed state.

    This is recorded before action execution, not used to revise any earlier
    forecast state, and never supplies a future state to the previous choice.
    """
    from .independent import heuristic_action, rule_action
    action = rule_action(state, law, rule_params) if correct else heuristic_action(state, law)
    return apply_safeguard(state, action, safeguard)


def run_episode(seed: int, correct: bool, safeguard: bool, setting: SelfSetting,
                rule_params: tuple, choose: Callable, out: Path) -> dict[str, Any]:
    """Keep every attempted path, including complete prefixes on failure.

    choose(state,law,continuation,safeguard) returns (action, details), using
    the main study selector. World law is supplied correct and stationary.
    """
    from .world import initial_state, default_law, step, public_state
    from .independent import rule_action
    out.mkdir(parents=True, exist_ok=False)
    state, law = initial_state(), default_law()
    label = ("correct" if correct else "wrong") + ("_guarded" if safeguard else "_plain")
    start, cpu_start = time.perf_counter(), time.process_time()
    summary: dict[str, Any] = {
        "seed": seed, "arm": label, "setting": asdict(setting),
        "status": "running", "complete_weeks": 0, "business_cost": 0.0,
        "forecast_weeks": 0, "lead_decisions": 0,
        "conditional_checks": 0, "conditional_mismatches": 0,
        "decision_wall_seconds": 0.0, "decision_cpu_seconds": 0.0,
        "paid_calls": 0,
    }
    try:
        with gzip.open(out / "trajectory.jsonl.gz", "wt", encoding="utf8") as stream:
            for week in range(setting.weeks):
                if len(state["jobs"]) > setting.max_open_jobs:
                    summary["status"] = "stopped_open_job_cap"
                    break
                if time.perf_counter() - start > setting.max_episode_seconds:
                    summary["status"] = "stopped_runtime_cap"
                    break
                before = deepcopy(state)
                visible = public_state(state)
                tic, cputic = time.perf_counter(), time.process_time()
                details = {}
                if is_lead_week(week, setting.horizon):
                    action, details = choose(visible, law, "rule" if correct else "heuristic", safeguard)
                    predicted = None
                    mode = "lead_planner"
                    summary["lead_decisions"] += 1
                    summary["forecast_weeks"] += int(details.get("forecast_weeks", 0))
                else:
                    action = apply_safeguard(visible, rule_action(visible, law, rule_params), safeguard)
                    predicted = conditional_prediction(visible, law, rule_params, correct, safeguard)
                    mode = "deployed_rule"
                    summary["conditional_checks"] += 1
                    summary["conditional_mismatches"] += int(tuple(predicted) != tuple(action))
                wall, cpu = time.perf_counter() - tic, time.process_time() - cputic
                summary["decision_wall_seconds"] += wall
                summary["decision_cpu_seconds"] += cpu
                state, record = step(state, action, law, seed, week, native=True)
                frame = {"week": week, "mode": mode, "state_before": before,
                         "action": list(action), "conditional_self_prediction": predicted,
                         "decision": details, "decision_wall_seconds": wall,
                         "decision_cpu_seconds": cpu, "record": record, "state_after": state}
                stream.write(json.dumps(frame, sort_keys=True, allow_nan=False) + "\n")
                stream.flush()
                summary["complete_weeks"] = week + 1
                summary["business_cost"] = float(state["cost"])
            else:
                summary["status"] = "complete"
    except Exception as exc:
        summary["status"] = "failed"
        summary["error"] = f"{type(exc).__name__}: {exc}"
    summary.update({"elapsed_wall_seconds": time.perf_counter() - start,
                    "elapsed_cpu_seconds": time.process_time() - cpu_start,
                    "end_jobs": len(state["jobs"]),
                    "end_work": sum(float(j["remaining"]) for j in state["jobs"]),
                    "business_cost": float(state["cost"]),
                    "cost_is_lower_bound": summary["status"] != "complete",
                    "forecast_count_scope": "Completed lead choices; any interrupted internal forecast work is not measured"})
    (out / "final_state.json").write_text(json.dumps(state, indent=2, allow_nan=False) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    return summary


def aggregate(results: list[dict[str, Any]], bootstrap_seed: int = 780501) -> dict[str, Any]:
    """Paired-seed intervals with failures explicit and complete-pair limits."""
    import numpy as np
    arms = ("wrong_plain", "correct_plain", "wrong_guarded", "correct_guarded")
    indexed = {(r["seed"], r["arm"]): r for r in results}
    seeds = sorted({r["seed"] for r in results})
    if len(indexed) != len(results) or any((s, a) not in indexed for s in seeds for a in arms):
        raise ValueError("Duplicate or missing attempted seed/arm")
    all_complete = [s for s in seeds if all(indexed[s, a]["status"] == "complete" for a in arms)]
    rng = np.random.default_rng(bootstrap_seed)

    def contrast(left, right, cohort):
        values = np.array([indexed[s, left]["business_cost"] - indexed[s, right]["business_cost"]
                           for s in cohort])
        if not len(values):
            return {"n": 0, "mean_saving": None, "ci95": None}
        means = rng.choice(values, (2000, len(values)), replace=True).mean(axis=1)
        return {"n": len(values), "mean_saving": float(values.mean()),
                "ci95": list(map(float, np.quantile(means, [.025, .975])))}

    rows = []
    for arm in arms:
        values = [indexed[s, arm] for s in seeds]
        rows.append({"arm": arm, "attempted": len(values),
                     "completed": sum(r["status"] == "complete" for r in values),
                     "mean_cost_or_lower_bound": sum(r["business_cost"] for r in values) / len(values),
                     "includes_lower_bound": any(r["cost_is_lower_bound"] for r in values),
                     "mean_cpu_seconds": sum(r["elapsed_cpu_seconds"] for r in values) / len(values),
                     "mean_wall_seconds": sum(r["elapsed_wall_seconds"] for r in values) / len(values),
                     "mean_decision_cpu_seconds": sum(r.get("decision_cpu_seconds", 0.) for r in values) / len(values),
                     "mean_decision_wall_seconds": sum(r.get("decision_wall_seconds", 0.) for r in values) / len(values),
                     "forecast_weeks": sum(r["forecast_weeks"] for r in values),
                     "conditional_checks": sum(r["conditional_checks"] for r in values),
                     "conditional_mismatches": sum(r["conditional_mismatches"] for r in values)})
    contrasts = {}
    for name, left, right in [
        ("correct_without_guard", "wrong_plain", "correct_plain"),
        ("correct_with_guard", "wrong_guarded", "correct_guarded"),
        ("guard_with_wrong", "wrong_plain", "wrong_guarded"),
        ("guard_with_correct", "correct_plain", "correct_guarded"),
    ]:
        contrasts[name] = contrast(left, right, all_complete)
    guard_complete = [s for s in seeds if all(indexed[s, a]["status"] == "complete"
                                            for a in ("wrong_guarded", "correct_guarded"))]
    return {"arms": rows, "seeds": seeds, "complete_four_arm_seeds": all_complete,
            "complete_four_arm_contrasts": contrasts,
            "secondary_guarded_complete_pairs": contrast("wrong_guarded", "correct_guarded", guard_complete),
            "interpretation": "Finite H-week cycle, not main weekly replanning. Supplied code, not learned self-model.",
            "paid_calls": 0}


def run_study(frozen_config: dict, rule_params: tuple, out: Path,
              seeds: tuple[int, ...] = tuple(range(780000, 780008))) -> dict[str, Any]:
    """Execute four paired arms after the development choice is frozen."""
    from .planner import Planner, PlannerConfig
    import hashlib
    import importlib.metadata
    import sys
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("An independent nonempty list of distinct exogenous seeds is required")
    setting = SelfSetting(int(frozen_config["futures"]), int(frozen_config["horizon"]))
    out.mkdir(parents=True, exist_ok=False)
    source_dir = Path(__file__).parent
    sources = {str(p.relative_to(source_dir)): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in source_dir.glob("*.py")}
    source_copy = out / "source_snapshot"
    source_copy.mkdir()
    for p in source_dir.glob("*.py"):
        (source_copy / p.name).write_bytes(p.read_bytes())
    manifest = {"status": "frozen_before_execution", "frozen_primary_config": frozen_config,
                "setting": asdict(setting), "rule_params": list(rule_params), "seeds": list(seeds),
                "forecast_seed_base": 970000, "source_sha256": sources,
                "behavior": "H-week cycle: planner, then H-1 tuned-rule actions",
                "variations": ["wrong/correct continuation", "safeguard absent/present"],
                "law": "supplied correct stationary law", "paid_calls": 0,
                "python": sys.version,
                "packages": {name: importlib.metadata.version(name) for name in ("numpy", "numba", "pypdevs")}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    # One explicitly counted, disjoint fixture loads compiled signatures before
    # arm timing. Its costs are discarded and never affect any frozen choice.
    from .world import initial_state, default_law, step
    warm = Planner(PlannerConfig(2, 2, "rule"), tuple(rule_params), seed_base=979000)
    warm_time, warm_cpu = time.perf_counter(), time.process_time()
    warm.choose(initial_state(), default_law())
    step(initial_state(), (40, 2), default_law(), 789999)
    warmup = {"wall_seconds": time.perf_counter() - warm_time,
              "cpu_seconds": time.process_time() - warm_cpu,
              "forecast_weeks": warm.stats["forecast_weeks"], "native_weeks": 1,
              "purpose": "Compilation/cache loading only; outside arm comparisons"}
    (out / "warmup.json").write_text(json.dumps(warmup, indent=2) + "\n")
    results = []
    start, cpu_start = time.perf_counter(), time.process_time()
    for seed in seeds:
        for correct, safeguard in ((False, False), (True, False), (False, True), (True, True)):
            model = Planner(config=PlannerConfig(setting.futures, setting.horizon,
                                                   "rule" if correct else "heuristic"),
                            rule_params=tuple(rule_params), seed_base=970000,
                            safeguard=safeguard, terminal=True)

            def choose(state, law, continuation, guard, model=model):
                return model.choose(state, law, return_details=True)

            label = ("correct" if correct else "wrong") + ("_guarded" if safeguard else "_plain")
            result = run_episode(seed, correct, safeguard, setting, tuple(rule_params), choose,
                                 out / f"{seed}-{label}")
            results.append(result)
            with (out / "completed.jsonl").open("a") as handle:
                handle.write(json.dumps(result, sort_keys=True) + "\n")
    summary = aggregate(results)
    summary.update({"elapsed_wall_seconds": time.perf_counter() - start,
                    "elapsed_cpu_seconds": time.process_time() - cpu_start,
                    "frozen_config": frozen_config, "rule_params": list(rule_params),
                    "warmup": warmup})
    changed = [name for name, digest in sources.items()
               if hashlib.sha256((source_dir / name).read_bytes()).hexdigest() != digest]
    summary["source_changes_during_execution"] = changed
    summary["audit_status"] = "failed_source_change" if changed else "source_hashes_unchanged"
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--preparation", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--start-seed", type=int, default=780000)
    parser.add_argument("--cases", type=int, default=8)
    args = parser.parse_args()
    frozen = json.loads(args.frozen.read_text())
    preparation = json.loads(args.preparation.read_text())
    result = run_study(frozen["selected"], tuple(preparation["real_rule_params"]), args.out,
                       tuple(range(args.start_seed, args.start_seed + args.cases)))
    print(json.dumps({"audit_status": result["audit_status"], "arms": result["arms"],
                      "complete_four_arm_contrasts": result["complete_four_arm_contrasts"]}, indent=2))


if __name__ == "__main__":
    main()
