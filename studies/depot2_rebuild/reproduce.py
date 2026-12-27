"""Reproduce the frozen offline study, including its 104-week tuning amendment.

This wrapper does not change the six frozen numerical modules. It verifies their
hashes before every stage, preserves the 52-week precursor, and reuses original
native evidence rather than rerunning it during the amendment. No network or
provider interface is present. Every output directory must be new.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import time

from . import experiment


DEFAULT_REFERENCE = Path("results/depot2-rebuild/development-001/FROZEN_SETTING.json")
SOURCE_NAMES = {"world.py", "independent.py", "planner.py", "baselines.py",
                "novelty.py", "experiment.py"}
SYNTHETIC_SEEDS = (54000, 54001)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_equal(actual, expected, label: str) -> None:
    if actual != expected:
        raise ValueError(label)


def verify_sources(reference: Path, *manifests: Path) -> dict[str, str]:
    """Fail before creating output or simulating when a freeze does not match."""
    reference = Path(reference)
    expected = experiment.load(reference).get("source_hashes")
    if not isinstance(expected, dict) or set(expected) != SOURCE_NAMES:
        raise ValueError("Reference must contain the complete six-source freeze")
    require_equal(experiment.hashes(), expected, "Current numerical source differs from reference freeze")
    for path in manifests:
        require_equal(experiment.load(path).get("source_hashes"), expected,
                      f"Input source freeze differs: {path}")
    return expected


def original_counts(prep: dict, history: list) -> dict[str, int]:
    history_weeks = sum(row["completed_weeks"] for row in prep["history_summaries"])
    fixed_weeks = sum(row["completed_weeks"] for candidate in prep["fixed_grid"]
                      for row in candidate["episodes"])
    rule_weeks = sum(row["completed_weeks"] for candidate in prep["rule_grid"]
                     for row in candidate["episodes"])
    episodes = sum(len(candidate["episodes"]) for family in ("fixed_grid", "rule_grid")
                   for candidate in prep[family])
    require_equal(history_weeks, len(history), "History records do not match native-week count")
    require_equal(history_weeks, prep["history_native_weeks"], "History accounting mismatch")
    require_equal(fixed_weeks + rule_weeks, prep["real_tuning_native_weeks"], "Native tuning accounting mismatch")
    require_equal(episodes, prep["real_tuning_episodes"], "Native tuning episode mismatch")
    return {"history_native_weeks": history_weeks, "fixed_tuning_native_weeks": fixed_weeks,
            "rule_tuning_native_weeks": rule_weeks,
            "unique_native_weeks": history_weeks + fixed_weeks + rule_weeks,
            "native_tuning_episodes": episodes}


def amend_preparation(prepared: Path, out: Path, reference: Path = DEFAULT_REFERENCE) -> dict:
    """Run only the declared synthetic 104-week grid and retain original evidence."""
    prepared, out, reference = map(Path, (prepared, out, reference))
    source = verify_sources(reference, prepared / "preparation.json")
    if out.exists():
        raise FileExistsError(f"Output directory must be new: {out}")
    prep = experiment.load(prepared / "preparation.json")
    if "amendment" in prep or "original_synthetic_tuning_52" in prep:
        raise ValueError("Amendment requires the unamended 52-week preparation")
    history_bytes = (prepared / "history_records.json").read_bytes()
    history = json.loads(history_bytes)
    counts = original_counts(prep, history)
    require_equal(experiment.fit_law(history), prep["initial_model"], "Initial model differs from recorded history fit")
    require_equal(prep["history_seeds"], list(range(51000, 51004)), "Unexpected history seeds")
    require_equal(prep["real_trial_seeds"], [52000, 52001], "Unexpected native trial seeds")
    require_equal(prep["synthetic_tuning"]["simulated_weeks"], 1872, "Expected retained 52-week synthetic grid")
    require_equal(prep["synthetic_tuning"]["real_weeks"], 0, "Synthetic precursor consumed native experience")
    input_hashes = {name: digest(prepared / name)
                    for name in ("preparation.json", "history_records.json")}
    out.mkdir(parents=True, exist_ok=False)
    plan = {"stage": "initial_synthetic_104_week_amendment", "source_hashes": source,
            "original_archive": str(prepared), "input_sha256": input_hashes,
            "synthetic_seeds": list(SYNTHETIC_SEEDS), "weeks_per_trial": 104,
            "rule_grid": [list(params) for params in experiment.RULE_GRID],
            "additional_native_weeks": 0, "paid_calls": 0, "llm_calls": 0}
    experiment.dump(out / "AMENDMENT_PLAN.json", plan)
    started = time.perf_counter()
    # This interface receives only the fitted law and synthetic trial settings.
    # It cannot read the original candidate scores or their winning parameters.
    synthetic = experiment.tune_synthetic(prep["initial_model"], seeds=SYNTHETIC_SEEDS, weeks=104)
    require_equal(synthetic["simulated_weeks"], 3744, "Incomplete 104-week synthetic grid")
    require_equal(synthetic["real_weeks"], 0, "Amendment consumed native experience")
    amendment = {
        "stage": "before fresh evaluation",
        "reason": "Match initial synthetic and operating-trial tuning horizons at104weeks",
        "original_archive": str(prepared),
        "history_and_real_trials_reused_not_rerun": True,
        "development_setting_selection_unaffected":
            "development uses real_rule_params and initial_model, not synthetic tuning winner",
        "additional_simulated_weeks": synthetic["simulated_weeks"],
    }
    amended = copy.deepcopy(prep)
    amended["original_synthetic_tuning_52"] = copy.deepcopy(prep["synthetic_tuning"])
    amended["synthetic_tuning"] = synthetic
    amended["amendment"] = amendment
    verify_sources(reference, prepared / "preparation.json")
    for name, value in input_hashes.items():
        require_equal(digest(prepared / name), value, f"Preparation changed during amendment: {name}")
    (out / "history_records.json").write_bytes(history_bytes)
    experiment.dump(out / "preparation.json", amended)
    experiment.dump(out / "AMENDMENT.json", amendment)
    ledger = {
        **counts, "original_archive": str(prepared),
        "native_evidence_reused": True, "additional_native_weeks": 0,
        "additional_native_tuning_episodes": 0,
        "retained_synthetic_52_week_attempt": prep["synthetic_tuning"]["simulated_weeks"],
        "additional_synthetic_104_week_tuning": synthetic["simulated_weeks"],
        "total_initial_synthetic_weeks": prep["synthetic_tuning"]["simulated_weeks"] + synthetic["simulated_weeks"],
        "accounting_rule": "Native evidence appears once; copied records are not new experience. Both synthetic attempts are charged.",
        "paid_calls": 0,
    }
    experiment.dump(out / "EXPERIENCE_LEDGER.json", ledger)
    experiment.dump(out / "REPRODUCTION_RECEIPT.json", {
        **plan, "status": "complete", "elapsed_wall_seconds": time.perf_counter() - started,
        "selected_model_rule_params": synthetic["params"],
        "output_sha256": {name: digest(out / name) for name in
                          ("preparation.json", "history_records.json", "AMENDMENT.json", "EXPERIENCE_LEDGER.json")},
    })
    return amended


def run_stage(stage: str, out: Path, *, reference: Path = DEFAULT_REFERENCE,
              prepared: Path | None = None, frozen: Path | None = None,
              evaluated: Path | None = None) -> dict:
    """Guard the original entry points without modifying their frozen sources."""
    out, reference = Path(out), Path(reference)
    required = {"prepare": (), "amend": ("prepared",), "development": ("prepared",),
                "evaluate": ("prepared", "frozen"), "diagnose": ("prepared", "evaluated"),
                "self": ("prepared", "frozen")}
    if stage not in required:
        raise ValueError(f"Unknown stage: {stage}")
    locations = {"prepared": prepared, "frozen": frozen, "evaluated": evaluated}
    manifest_names = {"prepared": "preparation.json", "frozen": "FROZEN_SETTING.json",
                      "evaluated": "summary.json"}
    if any(locations[name] is None for name in required[stage]):
        raise ValueError(f"{stage} requires {', '.join(required[stage])}")
    manifests = [Path(locations[name]) / manifest_names[name] for name in required[stage]]
    source = verify_sources(reference, *manifests)
    if out.exists():
        raise FileExistsError(f"Output directory must be new: {out}")
    if stage == "amend":
        return amend_preparation(Path(prepared), out, reference)
    if stage in ("evaluate", "diagnose"):
        prep = experiment.load(Path(prepared) / "preparation.json")
        if not prep.get("amendment", {}).get("history_and_real_trials_reused_not_rerun"):
            raise ValueError("Fresh evaluation and diagnosis require the declared 104-week amendment")
        require_equal(prep["synthetic_tuning"]["simulated_weeks"], 3744, "Missing amended synthetic grid")
    if stage == "prepare":
        result = experiment.prepare(out)
    elif stage == "development":
        result = experiment.development(out, prepared)
    elif stage == "evaluate":
        result = experiment.evaluate(out, prepared, frozen)
    elif stage == "diagnose":
        result = experiment.diagnose(out, prepared, evaluated)
    else:
        from .self_model import run_study
        freeze = experiment.load(Path(frozen) / "FROZEN_SETTING.json")
        prep = experiment.load(Path(prepared) / "preparation.json")
        result = run_study(freeze["selected"], tuple(prep["real_rule_params"]), out)
    verify_sources(reference, *manifests)
    experiment.dump(out / "REPRODUCTION_RECEIPT.json", {
        "status": "complete", "stage": stage, "source_hashes": source,
        "reference_freeze": str(reference), "input_manifests": [str(p) for p in manifests],
        "paid_calls": 0, "llm_calls": 0,
    })
    return result


def run_all(out: Path, reference: Path = DEFAULT_REFERENCE) -> dict:
    """Recreate every stage in order; this intentionally reruns the full study."""
    out, reference = Path(out), Path(reference)
    verify_sources(reference)
    out.mkdir(parents=True, exist_ok=False)
    original, amended = out / "prepare-001", out / "prepare-002"
    frozen, evaluated = out / "development-001", out / "evaluation-001"
    run_stage("prepare", original, reference=reference)
    run_stage("amend", amended, reference=reference, prepared=original)
    run_stage("development", frozen, reference=reference, prepared=original)
    run_stage("evaluate", evaluated, reference=reference, prepared=amended, frozen=frozen)
    from .audit_planner import audit as audit_planner
    from .audit_trajectories import audit as audit_trajectories
    experiment.dump(evaluated / "audit.json", audit_planner(amended, frozen, evaluated))
    experiment.dump(evaluated / "trajectory_audit.json", audit_trajectories(evaluated, amended, frozen))
    run_stage("diagnose", out / "diagnosis-001", reference=reference, prepared=amended, evaluated=evaluated)
    run_stage("self", out / "self-model-001", reference=reference, prepared=amended, frozen=frozen)
    from .self_model_audit import audit as audit_self
    audit_self(out / "self-model-001")
    result = {"status": "complete", "root": str(out), "source_hashes": verify_sources(reference),
              "paid_calls": 0, "llm_calls": 0,
              "note": "New reproduction evidence; native histories are generated once, then reused by the amendment."}
    experiment.dump(out / "REPRODUCTION_RECEIPT.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "amend", "development", "evaluate", "diagnose", "self", "all"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reference-freeze", type=Path, default=DEFAULT_REFERENCE)
    parser.add_argument("--prepared", type=Path)
    parser.add_argument("--frozen", type=Path)
    parser.add_argument("--evaluated", type=Path)
    args = parser.parse_args()
    if args.stage == "all":
        run_all(args.out, args.reference_freeze)
    else:
        run_stage(args.stage, args.out, reference=args.reference_freeze,
                  prepared=args.prepared, frozen=args.frozen, evaluated=args.evaluated)
    print(json.dumps({"stage": args.stage, "out": str(args.out), "status": "complete", "paid_calls": 0}))


if __name__ == "__main__":
    main()
