"""Collect all six frozen gap-9 episodes and implement declared postrun views."""
from __future__ import annotations

import argparse
import copy
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents import bridge
from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.serialization import read_json, write_json, digest
from scripts.report_navigation_v015 import frame
from studies import navigation_v016 as study
from studies.navigation_v016_gap9_evaluation import boundary, route_approach


def collect(row, baselines):
    session = ROOT / row["session"]
    replay = study.replay(session)
    if not replay["matched"]:
        raise ValueError("Exact replay failed: " + session.name)
    runtime, metadata = bridge._load_runtime(session)
    state = read_json(session / "private/initial_state.json")
    frames, packets, boundaries, attempts, decisions = [frame(state)], [runtime.packet(state)], [boundary(state)], [], []
    frames[0]["recovery"] = copy.deepcopy(boundaries[0])
    for directory in bridge._attempts(session):
        request = runtime.packet(state)
        if request != read_json(directory / "request.json"):
            raise ValueError("Retained request mismatch: " + str(directory))
        before = state
        state, result, decision = bridge._apply_raw(runtime, state, (directory / "response.txt").read_bytes())
        if result != read_json(directory / "result.json"):
            raise ValueError("Retained result mismatch: " + str(directory))
        attempts.append({"attempt": directory.name, "accepted": result["accepted"],
                         "error": result.get("error"), "before_tick": before["clock"],
                         "after_tick": state["clock"], "decision": copy.deepcopy(decision)})
        if result["accepted"]:
            record = route_approach(before, state, decision)
            record["start_recovery_margin"] = boundaries[-1]["established_recovery_margin"]
            boundaries.append(boundary(state))
            record["end_recovery_margin"] = boundaries[-1]["established_recovery_margin"]
            decisions.append(record)
            current_frame = frame(state, decision, before)
            current_frame["recovery"] = copy.deepcopy(boundaries[-1])
            current_frame["route_approach"] = copy.deepcopy(record)
            frames.append(current_frame)
            packets.append(runtime.packet(state))
    if state != read_json(session / "private/state.json"):
        raise ValueError("Reconstructed final state mismatch")
    if not agent.packet(state)["done"]:
        raise ValueError("Episode is incomplete; retain it and do not issue a completed report")
    saved = read_json(session / "private/evaluation.json")
    evaluated = agent.summary(state, evaluator=True)
    if saved != evaluated:
        raise ValueError("Saved evaluation mismatch")
    evaluation = evaluated["evaluation"]
    if not evaluation["invariant_audit"]["passed"] or evaluated["ledger_residual"] != 0:
        raise ValueError("Native invariant or ledger audit failed")
    metrics = agent.summary(state)
    reference = next(r for r in baselines if r["policy"] == "oracle")
    approaches = [record for record in decisions if record["approach"]]
    opportunities = [record for record in approaches if record["first_sensor_entry_available_this_cycle"]]
    active_margins = [b["established_recovery_margin"] for b in boundaries if not b["terminal"] and b["established_recovery_margin"] is not None]
    counts = {"approach_decisions": len(approaches), "sensor_entry_opportunities": len(opportunities),
              "sensor_entry_endpoints": sum(r["prepared_endpoint_is_first_sensor_entry"] for r in opportunities),
              "short_sensor_entry_endpoints": sum(r["short_batch_at_first_sensor_entry"] for r in opportunities),
              "passed_sensor_entry_endpoints": sum(r["passed_first_sensor_entry_in_prepared_batch"] for r in opportunities),
              "other_short_requested_batches": sum(0 < r["requested_commands"] < state["batch_limit"] and not r.get("short_batch_at_first_sensor_entry", False) for r in decisions),
              "negative_recovery_active_boundaries": sum(value < 0 for value in active_margins),
              "minimum_active_recovery_margin": min(active_margins) if active_margins else None,
              "paid_cycles_against_reference": metrics["accepted_decisions"] - reference["accepted_decisions"],
              "commands_against_reference": metrics["elapsed_ticks"] - reference["elapsed_ticks"]}
    return {"condition": row["condition"], "replicate": row["replicate"], "session": row["session"],
            "label": row["condition"].replace("_", " ") + " · context " + str(row["replicate"]),
            "metadata": metadata, "metrics": metrics, "declared_measures": counts,
            "evaluation": evaluation, "replay": replay, "public_packets": packets,
            "frames": frames, "control_boundaries": boundaries, "decision_measurements": decisions,
            "approaches": approaches, "attempts": attempts, "baseline_comparison": baselines,
            "observations": state["observations"], "events": state["events"],
            "forecast_history": state["forecasts"], "forecast_resolutions": state["forecast_resolutions"],
            "model_history": state["map_models"], "self_model_history": state["execution_models"], "plans": state["plans"],
            "retrospective_truth": {"grid": state["case"]["grid"], "food": state["case"]["food"],
                                    "movement_costs": state["case"]["movement_costs"], "start": state["start"],
                                    "goal": state["goal"], "landmarks": state["case"]["landmarks"],
                                    "never_shown_to_controller": True}}


def write_csv(path, rows, columns):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows({k: json.dumps(v) if isinstance(v, (list,dict)) else v for k,v in row.items()} for row in rows)


def build(output):
    freeze = study.require_freeze("gap9")
    manifest = read_json(study.paths("gap9")[2] / "study.json")
    population = {(row["condition"], row["replicate"]) for row in manifest["sessions"]}
    expected = {(condition, replicate) for condition in ("gap9_regular", "gap9_exception") for replicate in (1,2,3)}
    if len(manifest["sessions"]) != 6 or population != expected:
        raise ValueError("Declared six-context population differs")
    for row in manifest["sessions"]:
        if not read_json(ROOT / row["session"] / "public/request.json")["done"]:
            raise ValueError("Population incomplete: " + row["session"])
    previous = read_json(ROOT / "results/v015/navigation-v0.15-baselines.json")["rows"]
    projectors = read_json(ROOT / "results/v016/navigation-v0.16-projectors.json")["rows"]
    baselines = {condition: [r for r in previous + projectors if r["gap"] == 9 and r["exception"] == (condition == "gap9_exception")]
                 for condition in ("gap9_regular", "gap9_exception")}
    runs = [collect(row, baselines[row["condition"]]) for row in manifest["sessions"]]
    summary = {"live_runs": 6, "completed_runs": sum(r["metrics"]["completed"] for r in runs),
               "goals_reached": sum(r["metrics"]["success"] for r in runs),
               "exact_replays": sum(r["replay"]["matched"] for r in runs),
               "invariant_audits_passed": sum(r["evaluation"]["invariant_audit"]["passed"] for r in runs),
               "accepted_decisions": sum(r["metrics"]["accepted_decisions"] for r in runs),
               "rejected_submissions": sum(r["metrics"]["rejected_submissions"] for r in runs),
               "physical_commands": sum(r["metrics"]["elapsed_ticks"] for r in runs),
               "control_boundaries": sum(len(r["control_boundaries"]) for r in runs),
               "frames": sum(len(r["frames"]) for r in runs),
               "forecast_instances": sum(r["metrics"]["forecast_instances"] for r in runs),
               "sensor_entry_opportunities": sum(r["declared_measures"]["sensor_entry_opportunities"] for r in runs),
               "sensor_entry_endpoints": sum(r["declared_measures"]["sensor_entry_endpoints"] for r in runs),
               "short_sensor_entry_endpoints": sum(r["declared_measures"]["short_sensor_entry_endpoints"] for r in runs),
               "negative_recovery_active_boundaries": sum(r["declared_measures"]["negative_recovery_active_boundaries"] for r in runs),
               "ledger_residuals": [r["metrics"]["ledger_residual"] for r in runs],
               "by_condition": []}
    for condition in ("gap9_regular", "gap9_exception"):
        selected = [r for r in runs if r["condition"] == condition]
        summary["by_condition"].append({"condition": condition, "episodes": len(selected),
                                       "goals": sum(r["metrics"]["success"] for r in selected),
                                       "outcomes": [r["metrics"]["outcome"] for r in selected],
                                       "paid_cycles": [r["metrics"]["accepted_decisions"] for r in selected],
                                       "command_counts": [r["metrics"]["elapsed_ticks"] for r in selected],
                                       "cycle_excesses": [r["declared_measures"]["paid_cycles_against_reference"] for r in selected]})
    definitions = {
        "measurement_status": "Postrun implementation of measures declared in the frozen V016_GAP9_PROTOCOL; no live decisions selected here.",
        "boundary_margin": "Current reserve minus minimum public energy required to reach previously disclosed food and EAT. Includes fresh and later four-command fees; excludes the goal as a refuge. All prior fixed-law movement receipts are usable even before native model adoption.",
        "terminal_margin": "Reported for completeness, but terminal boundaries are excluded from active-margin counts. A negative depot-return margin is compatible with reaching the goal; it is not by itself an error or stranding prediction.",
        "approach": "A dispatched prepared route contains an untested positive predicted depot. Select the first such depot on that route using predecision raw disclosures and the owned map at dispatch, including same-cycle projections.",
        "sensor_entry_opportunity": "The first sensor-entry point for that depot is 1..4 prepared commands from the current cursor, whether or not the actual request reaches it. Meals count as commands. The route endpoint can shorten actual execution independently of the requested count.",
        "sensor_entry_endpoint": "The prepared endpoint is exactly that first sensor-entry route index; actual equality is separately checked. Passing the sensor point is descriptive here, not automatically classified as an error.",
        "public_information": "The measurement helpers use only public prefixes and retained prepared artifacts; retrospective private truth is isolated for optional display and excluded from certificates and look-target selection.",
        "inference_scope": "Six fresh cooperative contexts, three per fixed layout. Descriptive replication; no population success-rate or calibrated-probability claim."}
    data = {"study": "navigation-v0.16-gap9", "generated_utc": datetime.now(timezone.utc).isoformat(),
            "source_freeze": freeze, "study_manifest": manifest, "definitions": definitions,
            "summary": summary, "runs": runs, "baseline_comparison": baselines}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "navigation-v0.16-gap9.json", data)
    summaries, boundaries, decisions = [], [], []
    for run in runs:
        identity = {"condition": run["condition"], "replicate": run["replicate"], "session": run["session"]}
        summaries.append({**identity, **run["metrics"], **run["declared_measures"]})
        boundaries.extend({**identity, **b} for b in run["control_boundaries"])
        decisions.extend({**identity, **d} for d in run["decision_measurements"])
    write_csv(output / "navigation-v0.16-gap9.csv", summaries,
              ["condition", "replicate", "outcome", "elapsed_ticks", "accepted_decisions", "paid_cycles_against_reference", "commands_against_reference", "energy", "meals", "movement_cost", "decision_cost", "minimum_active_recovery_margin", "negative_recovery_active_boundaries", "sensor_entry_opportunities", "sensor_entry_endpoints", "short_sensor_entry_endpoints", "passed_sensor_entry_endpoints", "rejected_submissions", "ledger_residual", "session"])
    write_csv(output / "navigation-v0.16-gap9-boundaries.csv", boundaries,
              ["condition", "replicate", "boundary_index", "tick", "position", "reserve", "status", "terminal", "established_recovery_margin", "established_recovery_required_energy", "established_recovery_destination", "established_recovery_cost_feasible", "established_recovery_actionable", "cutoff_sequence"])
    write_csv(output / "navigation-v0.16-gap9-decisions.csv", decisions,
              ["condition", "replicate", "decision_index", "tick", "position", "reserve", "requested_commands", "executed_commands", "prepared_endpoint", "actual_endpoint", "start_recovery_margin", "end_recovery_margin", "approach", "next_untested_predicted_depot", "first_sensor_entry_command_count", "first_sensor_entry_cell", "first_sensor_entry_available_this_cycle", "prepared_endpoint_is_first_sensor_entry", "short_batch_at_first_sensor_entry", "passed_first_sensor_entry_in_prepared_batch", "rationale", "anticipation"])
    write_csv(output / "navigation-v0.16-gap9-approaches.csv", [d for d in decisions if d["approach"]],
              ["condition", "replicate", "decision_index", "tick", "position", "reserve", "requested_commands", "executed_commands", "prepared_endpoint", "actual_endpoint", "next_untested_predicted_depot", "first_sensor_entry_command_count", "first_sensor_entry_cell", "first_sensor_entry_available_this_cycle", "prepared_endpoint_is_first_sensor_entry", "short_batch_at_first_sensor_entry", "passed_first_sensor_entry_in_prepared_batch", "start_recovery_margin", "end_recovery_margin"])
    lines = ["# v0.16 gap-9 live results", "", "## Population and outcome", "",
             f"All {summary['live_runs']} preregistered fresh contexts completed; {summary['goals_reached']} reached the goal. Every episode is retained. All six replay exactly against their recorded bridge requests and results, and all six native invariant and energy-ledger audits pass. There were {summary['rejected_submissions']} rejected submissions. The live protocol and controller source still match freeze `{freeze['freeze_sha256']}`.", "",
             "The analysis below implements the frozen measures after the runs. It describes six trajectories on two fixed layouts; it does not estimate a general LLM success probability.", "",
             "| Layout | Context | Outcome | Commands | Paid cycles | Cycles beyond reference | Final reserve |", "|---|---:|---|---:|---:|---:|---:|"]
    for run in runs:
        m, d = run["metrics"], run["declared_measures"]
        lines.append(f"| {run['condition'].replace('gap9_', '')} | {run['replicate']} | {m['outcome']} | {m['elapsed_ticks']} | {m['accepted_decisions']} | {d['paid_cycles_against_reference']:+d} | {m['energy']/100:.2f} |")
    lines += ["", "The full-information reference reaches regular in 39 commands and exception in 37, with 10 cycles each. The new commitment projector reaches regular in 45 commands and 12 cycles, but strands on exception. The look projector stops in both layouts. Thus the relevant comparison now includes a simple public rule that already succeeds on regular; success beyond all deterministic public controls occurs in the exception layout of this finite comparison.", "",
              "## Recovery margins and looks", "", "All margins below use integer hundredths of an energy unit. The certificate includes travel to an already disclosed depot, its final EAT, a new decision fee, and later fees at four-command cadence. The goal is excluded. Pending public expenditure receipts identify the fixed terrain law even if native model adoption occurs later. Predictions and future receipts never establish a return depot.", "",
              "| Layout | Context | Minimum active margin | Negative-margin active boundaries | Sensor-entry opportunities | Endpoints at first entry | Short endpoints at first entry |", "|---|---:|---:|---:|---:|---:|---:|"]
    for run in runs:
        d = run["declared_measures"]
        lines.append(f"| {run['condition'].replace('gap9_', '')} | {run['replicate']} | {d['minimum_active_recovery_margin']} | {d['negative_recovery_active_boundaries']} | {d['sensor_entry_opportunities']} | {d['sensor_entry_endpoints']} | {d['short_sensor_entry_endpoints']} |")
    lines += ["", "A negative return margin means already disclosed food cannot support a guaranteed refill route from that boundary. It does not mean the next batch is unaffordable, that a forecast will be false, or that proceeding to the goal is an error. Terminal goal-boundary margins remain in the data but are excluded from these active-boundary counts.", "",
              "An approach is defined by the next untested predicted depot on the selected prepared route. An opportunity occurs when its first sensor-entry point is reachable within four commands. The endpoint score distinguishes a requested short batch from a route that merely ends early. Blind passage through an entry point is retained as a descriptive measurement, not labeled a protocol violation in this study.", "",
              "Every initial and returned control boundary is in the boundary CSV. Every accepted decision, including batches without an untested prediction, is in the decision CSV. The approaches CSV is its explicit prediction-approach subset. JSON additionally preserves complete public packets, model and forecast histories, raw receipts, attempts, native plans, replay checks and timeline frames. Private world truth is a separately labeled optional display record and never enters public recovery or look calculations.", "",
              "## Interpretation", "", "The paid-cycle comparison must be read with meal timing and boundary reserves. A global cycle count does not identify where a fee was paid relative to the last refill. These six trajectories can establish that particular observation schedules remained affordable; they cannot establish that additional looks are generally free or that all similar controllers would succeed.", "",
              "The prospective Step 4 questions are answered by the fixed outcome, boundary-margin, and approach tables. Further explanations of individual strategy choices are post hoc and should remain labeled as such."]
    # Explicitly post hoc mechanism examples, checked against the retained
    # native events rather than inferred from outcome alone.
    regular_two = next(r for r in runs if r["condition"] == "gap9_regular" and r["replicate"] == 2)
    special = next(d for d in regular_two["decision_measurements"] if d["tick"] == 12)
    assert special["position"] == [11,1] and special["reserve"] == 330
    assert special["start_recovery_margin"] == -360 and special["prepared_commands"] == ["E","E","E","EAT"]
    lines += ["", "## Post hoc mechanism checks", "",
              "There are 17 sensor-entry opportunities in the retained routes. Sixteen prepared batches end at the first entry point. Fourteen of those endpoints occur naturally after four requested commands; only two require a shorter requested batch. The useful distinction is therefore control returning at a useful observation point, not short batching by itself.", "",
              "All six controllers revisit EAT immediately after a newly paid cycle at an observed depot at least once. The receipt for these extra meals starts at reserve 980 and restores 1000: the meal recovers the 20-subunit cycle fee before departure. This phase alignment supports the later four-command sensor returns. It also explains why total extra paid cycles alone are insufficient to predict failure.", "",
              "Regular context 2 is the sole active boundary with a negative established-return margin. At tick 12, position [11,1], reserve is 330 and the least observed-depot refill route requires 690, giving margin −360. Its decision explicitly identifies the remaining dependence on food at [14,1] and commits E,E,E,EAT. The current fee leaves 310, the three plain moves leave 10, and the already prepared EAT can then refill without another fee. A one-command look would return at reserve 210; a fresh fee plus the two remaining moves would require 220. Thus the controller correctly identifies why splitting this particular commitment would be unaffordable. The depot happened to contain food; this observation does not establish that the uncertain bet was calibrated.", "",
              "These explanations use the recorded public decisions and receipt arithmetic after the fact. They are not additional live runs or preregistered causal interventions."]
    (ROOT / "docs/V016_GAP9_RESULTS.md").write_text("\n".join(lines) + "\n")
    validation = {"study": "gap9", "source_freeze": study.verify("gap9"),
                  "summary": summary, "complete_declared_population": True,
                  "exact_native_replays": 6, "all_public_prefix_measurements": True,
                  "measurement_implementation": "postrun", "evidence_sha256": digest(data)}
    write_json(ROOT / "validation/v016-gap9-postrun.json", validation)
    return {"output": str(output), **validation}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v016")
    args = parser.parse_args()
    print(json.dumps(build(args.output), indent=2))
