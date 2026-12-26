"""Post-hoc, matched-compute diagnosis; never changes the frozen controller.

Sample early and late disagreements before valuing them. Reuse calculations
only for identical states, current laws and first-action pairs. These are local
first-action comparisons, not another policy efficacy experiment.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np

from .experiment import Fixed, Rule, dump, hashes, load
from .independent import forecast_values
from .planner import legal_candidates
from .world import current_law, public_state


def source_hashes():
    result = hashes()
    result["diagnose_supplement.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return result


def difference_summary(samples):
    """Normal interval for paired Monte Carlo draws, not operating-seed CI."""
    values = np.asarray(samples[0], dtype=float) - np.asarray(samples[1], dtype=float)
    mean = float(values.mean())
    se = float(values.std(ddof=1) / math.sqrt(len(values)))
    return {"mean": mean, "standard_error": se, "low": mean - 1.96 * se,
            "high": mean + 1.96 * se, "n_futures": len(values),
            "interval": "normal 95% paired Monte Carlo interval; conditional on snapshot and supplied law"}


def select_states(prep, evaluation, evaluated):
    """First four disagreements per epoch/seed; selection never sees valuations."""
    selected = []
    for condition, table in evaluation["tables"].items():
        best = min(("fixed", "rule", "refitted_rule"), key=lambda arm: table[arm]["mean_cost"])
        if table["planner_correct"]["mean_cost"] <= table[best]["mean_cost"]:
            continue
        for seed in evaluation["seeds"][:2]:
            comparator = Fixed(prep["fixed_action"]) if best == "fixed" else Rule(
                prep["initial_model"], prep["real_rule_params"], best == "refitted_rule")
            counts = {"before_week_48": 0, "week_48_onward": 0}
            path = evaluated / f"{condition}-{seed}-planner_correct.jsonl.gz"
            with gzip.open(path, "rt") as handle:
                for line in handle:
                    trace = json.loads(line)
                    state = public_state(trace["before"])
                    action = tuple(trace["action"])
                    alternative, _ = comparator(state, None)
                    # The alternative is chosen before this week's observations.
                    if hasattr(comparator, "observe"):
                        comparator.observe(trace["record"])
                    epoch = "before_week_48" if state["week"] < 48 else "week_48_onward"
                    if action == tuple(alternative) or counts[epoch] >= 4:
                        continue
                    counts[epoch] += 1
                    selected.append({"condition": condition, "seed": seed,
                        "week": state["week"], "epoch": epoch, "state": state,
                        "law": current_law(condition, state["week"]), "comparator": best,
                        "planner_action": list(action), "comparator_action": list(alternative),
                        "comparator_excluded_by_guard": tuple(alternative) not in legal_candidates(state, True)})
    return selected


def diagnose(out, prepared, evaluated, frozen):
    out, prepared, evaluated, frozen = map(Path, (out, prepared, evaluated, frozen))
    prep = load(prepared / "preparation.json")
    evaluation = load(evaluated / "summary.json")
    freeze = load(frozen / "FROZEN_SETTING.json")
    if hashes() != evaluation["source_hashes"] or hashes() != freeze["source_hashes"]:
        raise RuntimeError("Frozen numerical source mismatch")
    if evaluation["config"] != freeze["selected"]:
        raise RuntimeError("Evaluation did not use the frozen setting")
    out.mkdir(parents=True, exist_ok=False)
    source = source_hashes()
    states = select_states(prep, evaluation, evaluated)
    config = evaluation["config"]
    alternative = "heuristic" if config["continuation"] == "rule" else "rule"
    designs = [
        ("short", config["horizon"], config["continuation"], True),
        ("short_no_terminal", config["horizon"], config["continuation"], False),
        ("short_other_continuation", config["horizon"], alternative, True),
        ("immediate", 1, "rule", False),
        ("long_rule", 52, "rule", False),
    ]
    plan = {"label": "post-hoc explanation, not independent efficacy evidence",
            "source_hashes": source, "frozen_config": config,
            "selection": "first four disagreements before week 48 and first four from week 48; first two evaluation seeds; conditions where correct planner loses to strongest simple mean-cost arm",
            "epoch_note": "week 48 is nominal intervention onset; no_change has early/late epochs without an intervention",
            "futures": 512, "forecast_seeds": [980000, 980511],
            "designs": [{"name": n, "horizon": h, "continuation": c, "terminal": t}
                        for n, h, c, t in designs],
            "selected_states": states, "paid_calls": 0, "llm_calls": 0,
            "sampling_note": "condition/seed/state comparisons are dependent; Monte Carlo intervals are conditional local valuations"}
    dump(out / "PLAN.json", plan)
    started, cpu = time.perf_counter(), time.process_time()
    cache, rows, actual_weeks = {}, [], 0
    for index, selected in enumerate(states):
        key_state = copy.deepcopy(selected["state"])
        key_state.pop("cost", None)  # Forecasts evaluate future increments only.
        signature = {"state": key_state, "law": selected["law"],
                     "actions": [selected["planner_action"], selected["comparator_action"]]}
        key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        reused = key in cache
        if not reused:
            experiments = {}
            for name, horizon, continuation, terminal in designs:
                forecast = forecast_values(selected["state"], signature["actions"], selected["law"],
                    range(980000, 980512), horizon, continuation, prep["real_rule_params"], True, terminal)
                sample_path = out / f"samples-{key}-{name}.json.gz"
                with gzip.open(sample_path, "wt") as handle:
                    json.dump({"signature": signature, "forecast": forecast}, handle, allow_nan=False)
                experiments[name] = {"values": forecast["values"],
                    "planner_extra_cost": difference_summary(forecast["samples"]),
                    "forecast_weeks": forecast["forecast_weeks"],
                    "samples_path": sample_path.name,
                    "samples_sha256": hashlib.sha256(sample_path.read_bytes()).hexdigest()}
                actual_weeks += forecast["forecast_weeks"]
            cache[key] = experiments
        row = dict(selected, experiment_key=key, reused_calculation=reused, experiments=cache[key])
        rows.append(row)
        dump(out / f"state-{index:03d}.json", row)
        print(json.dumps({"state": index + 1, "total": len(states), "condition": row["condition"],
                          "week": row["week"], "reused": reused}), flush=True)
    groups = {}
    for condition in evaluation["tables"]:
        for epoch in ("before_week_48", "week_48_onward"):
            sample = [r for r in rows if r["condition"] == condition and r["epoch"] == epoch]
            if not sample:
                continue
            def delta(r, name):
                return r["experiments"][name]["planner_extra_cost"]["mean"]
            groups[condition + "/" + epoch] = {
                "n_states": len(sample),
                "guard_exclusions": sum(r["comparator_excluded_by_guard"] for r in sample),
                "mean_extra_cost": {name: float(np.mean([delta(r, name) for r in sample])) for name, *_ in designs},
                "states_favoring_planner": {name: sum(delta(r, name) < 0 for r in sample) for name, *_ in designs},
                "short_favors_planner_long_favors_comparator": sum(delta(r, "short") < 0 < delta(r, "long_rule") for r in sample),
                "terminal_changes_preference": sum((delta(r, "short") < 0) != (delta(r, "short_no_terminal") < 0) for r in sample),
                "continuation_changes_preference": sum((delta(r, "short") < 0) != (delta(r, "short_other_continuation") < 0) for r in sample),
            }
    if source != source_hashes():
        raise RuntimeError("Source changed during supplementary diagnosis")
    result = {"label": plan["label"], "plan_path": "PLAN.json", "source_hashes": source,
        "rows": rows, "groups": groups, "states": len(rows), "unique_experiments": len(cache),
        "actual_forecast_weeks": actual_weeks, "paid_calls": 0, "llm_calls": 0,
        "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu,
        "limits": ["current law held fixed; future change timing unavailable to forecasts",
                   "supplied guarded rule continuation is not the full future replanning controller",
                   "first-action comparisons do not causally decompose full operating-policy gaps",
                   "no efficacy retuning or frozen-source modification"]}
    dump(out / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for argument in ("out", "prepared", "evaluated", "frozen"):
        parser.add_argument("--" + argument, required=True)
    args = parser.parse_args()
    result = diagnose(args.out, args.prepared, args.evaluated, args.frozen)
    print(json.dumps({k: result[k] for k in ("states", "unique_experiments", "actual_forecast_weeks", "wall_seconds")}))
