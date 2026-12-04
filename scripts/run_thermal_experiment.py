#!/usr/bin/env python3
"""Run frozen engineering controls and collect actual recorded LLM episodes.

This script never emulates an LLM and never creates live controller responses.
Fresh sessions must be operated separately through the public bridge.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from anticipatory_agents.serialization import read_json, write_json, digest
from anticipatory_agents.runtime import AgentRuntime
from anticipatory_agents import bridge
from anticipatory_agents.thermal_agent import new_state, summary, public_episode
from anticipatory_agents.thermal_cases import get_case
from anticipatory_agents.thermal_experiments import run_baselines, frozen_plan_checks
from check_thermal_arithmetic import check_state
from freeze_thermal import require_verified

OUTPUT = ROOT / "results-v0.10/thermal"


def run_baseline_suite(output=OUTPUT):
    freeze = require_verified()
    protocol = read_json(ROOT / "experiments/thermal_protocol.json")
    rows, arithmetic = [], []
    for scenario in ("clean", "loss", "heater", "both"):
        states = run_baselines(get_case(scenario), **protocol["budgets"])
        for strategy, state in states.items():
            path = Path(output) / "baselines" / scenario / strategy
            scored = summary(state, evaluator=True)
            checked = check_state(state, scored)
            if not scored["completed"] or not checked["matched"]:
                raise AssertionError({"scenario": scenario, "strategy": strategy, "audit": checked})
            write_json(path / "state.json", state)
            write_json(path / "episode.json", public_episode(state))
            write_json(path / "summary.json", scored)
            write_json(path / "arithmetic.json", checked)
            rows.append({"scenario": scenario, "controller": strategy, "summary": scored,
                         "state_sha256": digest(state)})
            arithmetic.append({"scenario": scenario, "controller": strategy, **checked})
    report = {"schema": "thermal-baselines-v0.10", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
              "freeze": freeze, "fresh_llm_inference": False, "runs": rows,
              "arithmetic_comparisons": sum(row["comparisons"] for row in arithmetic),
              "all_arithmetic_matched": all(row["matched"] for row in arithmetic)}
    write_json(Path(output) / "baseline-summary.json", report)
    return report


def collect(output=OUTPUT):
    freeze = require_verified()
    output = Path(output)
    protocol = read_json(ROOT / "experiments/thermal_protocol.json")
    baseline = read_json(output / "baseline-summary.json")
    all_rows = list(baseline["runs"])
    replays, audits, local = [], [], []
    chart_runs = []
    for row in baseline["runs"]:
        state = read_json(output / "baselines" / row["scenario"] / row["controller"] / "state.json")
        if digest(state) != row["state_sha256"]:
            raise ValueError("Baseline state identity changed")
        chart_runs.append({**row, "observations": state["observations"], "diagnostics": state["diagnostics"],
                           "world_models": state["world_models"], "execution_models": state["execution_models"],
                           "events": state["events"]})
    for assignment in protocol["sessions"]:
        session = ROOT / "live-thermal" / assignment["id"]
        replay = bridge.replay(session)
        state = read_json(session / "private/state.json")
        initial = read_json(session / "private/initial_state.json")
        scored = summary(state, evaluator=True)
        if state["case"]["scenario"] != assignment["scenario"]:
            raise ValueError("Live session assignment differs from prelive protocol")
        if not replay["matched"] or not scored["completed"]:
            raise ValueError("Live episode incomplete or replay did not match: " + assignment["id"])
        checked = check_state(state, scored)
        if not checked["matched"]:
            raise ValueError("Independent arithmetic did not match: " + json.dumps(checked))
        branches = frozen_plan_checks(initial, state["events"], horizon=protocol["local_branch_horizon"])
        path = output / "live" / assignment["id"]
        write_json(path / "summary.json", scored)
        write_json(path / "replay.json", replay)
        write_json(path / "arithmetic.json", checked)
        write_json(path / "local-checks.json", branches)
        row = {"scenario": assignment["scenario"], "controller": "fresh_llm", "session": assignment["id"],
               "summary": scored, "state_sha256": digest(state)}
        all_rows.append(row)
        chart_runs.append({**row, "observations": state["observations"], "diagnostics": state["diagnostics"],
                           "world_models": state["world_models"], "execution_models": state["execution_models"],
                           "events": state["events"]})
        replays.append({"session": assignment["id"], **replay})
        audits.append({"session": assignment["id"], **checked})
        local.append({"session": assignment["id"], "scenario": assignment["scenario"], "checks": branches})
    report = {"schema": "thermal-results-v0.10", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
              "freeze": freeze, "fresh_llm_episodes": len(replays), "ordinary_and_reference_episodes": len(baseline["runs"]),
              "runs": all_rows, "replays": replays,
              "validation": {"all_replays_matched": all(row["matched"] for row in replays),
                  "live_accepted_decisions": sum(row["accepted_decisions"] for row in replays),
                  "live_rejected_decisions": sum(row["rejected_decisions"] for row in replays),
                  "all_arithmetic_matched": baseline["all_arithmetic_matched"] and all(row["matched"] for row in audits),
                  "arithmetic_comparisons": baseline["arithmetic_comparisons"] + sum(row["comparisons"] for row in audits),
                  "physical_intervals": sum(row["summary"]["steps"] for row in all_rows),
                  "local_replan_checkpoints": sum(len(row["checks"]) for row in local)},
              "limits": ["One LLM episode per condition; no superiority or population inference.",
                         "Synthetic known family, noiseless sensors, exact weather forecast, fixed planner.",
                         "Information boundaries are instruction-enforced in a shared filesystem.",
                         "The true-parameter reference has privileged free information and is not an optimum.",
                         "Local branches freeze at most six intervals, not whole adaptive policies."]}
    write_json(output / "summary.json", report)
    write_json(output / "plot-data.json", {"task": get_case("clean")["public"], "runs": chart_runs, "local_checks": local})
    write_json(ROOT / "validation/v010-postrun.json", {"freeze": freeze, **report["validation"], "replays": replays})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("baselines", "collect"))
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    result = run_baseline_suite(args.output) if args.phase == "baselines" else collect(args.output)
    print(json.dumps({key: value for key, value in result.items() if key not in ("runs", "replays")}, indent=2))
