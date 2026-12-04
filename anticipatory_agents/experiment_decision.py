"""Reproduce the frozen V0.5 comparison and recorded live-controller evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import statistics

from .decision_agent import rankings_disagree
from .decision_bridge import read_json, write_json, replay
from .decision_experiments import run_baselines
from .energy_data import load_trace


ROOT = Path(__file__).resolve().parents[1]


def check_frozen_plan(plan):
    mismatches = []
    for relative, expected in plan["source_sha256"].items():
        actual = hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
        if actual != expected:
            mismatches.append(relative)
    if hashlib.sha256((ROOT / "data/energy/trace.csv").read_bytes()).hexdigest() != plan["trace_sha256"]:
        mismatches.append("data/energy/trace.csv")
    for case in plan["sessions"]:
        for file, key in (("controller_assignment.txt", "assignment_sha256"),
                          ("launcher_prompt.txt", "launcher_prompt_sha256")):
            actual = hashlib.sha256((ROOT / case["session"] / file).read_bytes()).hexdigest()
            if actual != case[key]:
                mismatches.append(case["session"] + "/" + file)
    if mismatches:
        raise ValueError("Frozen inputs changed: " + ", ".join(mismatches))
    return {"matched": True, "source_files": len(plan["source_sha256"]),
            "controller_assignments": len(plan["sessions"]), "trace_matched": True}


def _comparison_records(state):
    comparisons = {v["id"]: v for v in state["comparisons"]}
    records = []
    for event in state["events"]:
        if event["decision"]["action"] != "analyze":
            continue
        record = comparisons[event["result"]["evaluation"]["id"]]
        future_events = [e for e in state["events"] if e["decision_index"] > event["decision_index"]]
        following = next((e for e in future_events if e["decision"]["action"] == "operate"), None)
        next_expression = following["result"]["day"]["expression"] if following else None
        delta = record["comparison"]
        if abs(delta["adjusted_objective_delta"]) <= 1e-9:
            cheaper = None
        else:
            cheaper = record["candidate" if delta["adjusted_objective_delta"] < 0 else "incumbent"]["expression"]
        if abs(delta["mae_delta"]) <= 1e-9:
            more_accurate = None
        else:
            more_accurate = record["candidate" if delta["mae_delta"] < 0 else "incumbent"]["expression"]
        choices = {record["candidate"]["expression"], record["incumbent"]["expression"]}
        records.append({
            "id": record["id"], "decision_index": event["decision_index"],
            "operating_days_completed": (record["candidate"]["history_count"] - state["start_origin"]) // 24,
            "candidate": record["candidate"]["expression"], "incumbent": record["incumbent"]["expression"],
            "window": [record["candidate"]["origin_start"], record["candidate"]["validation_end_index_exclusive"]],
            "candidate_mae": record["candidate"]["mae"], "incumbent_mae": record["incumbent"]["mae"],
            "candidate_objective": record["candidate"]["operational"]["adjusted_objective"],
            "incumbent_objective": record["incumbent"]["operational"]["adjusted_objective"],
            **delta, "rankings_disagree": rankings_disagree(delta),
            "cost_was_visible_to_controller": state["evidence_mode"] == "decision",
            "next_selected_expression": next_expression,
            "next_selection_metric": following["criterion_after"]["selection_metric"] if following else None,
            "intervening_diagnostics": (sum(e["decision_index"] < following["decision_index"] for e in future_events)
                                         if following else None),
            "next_selection_is_compared_model": next_expression in choices if following else None,
            "next_selection_follows_cost_rank": next_expression == cheaper if cheaper and next_expression in choices else None,
            "next_selection_follows_mae_rank": next_expression == more_accurate if more_accurate and next_expression in choices else None,
        })
    return records


def collect_live(plan):
    records = []
    for case in plan["sessions"]:
        session = ROOT / case["session"]
        state = read_json(session / "private/state.json")
        if state["cursor"] != state["stop"] or len(state["daily"]) != plan["live_design"]["days_per_episode"]:
            raise ValueError("Frozen live episode is incomplete: " + case["session"])
        if state["evidence_mode"] != case["evidence_mode"] or state["start_origin"] != plan["prospective_window"][0]:
            raise ValueError("Session does not match the frozen design")
        verification = replay(session)
        if not verification["matched"]:
            raise ValueError("Recorded replay differs: " + case["session"])
        records.append({"session": case["session"], "block": case["block"],
                        "evidence_mode": case["evidence_mode"],
                        "summary": read_json(session / "private/evaluation.json"),
                        "episode": read_json(session / "public/episode.json"),
                        "comparisons": _comparison_records(state), "replay": verification})
    return records


def aggregate(baselines, live):
    arms = {}
    for mode in ("mae", "decision"):
        members = [r for r in live if r["evidence_mode"] == mode]
        costs = [r["summary"]["adjusted_objective"] for r in members]
        maes = [r["summary"]["forecast_mae"] for r in members]
        arms[mode] = {"episodes": len(members), "mean_objective": statistics.fmean(costs),
                      "median_objective": statistics.median(costs),
                      "min_objective": min(costs), "max_objective": max(costs),
                      "sample_sd_objective": statistics.stdev(costs) if len(costs) > 1 else None,
                      "mean_forecast_mae": statistics.fmean(maes),
                      "analysis_operations": sum(r["summary"]["analysis_operations"] for r in members),
                      "validation_planner_calls": sum(r["summary"]["validation_planner_calls"] for r in members),
                      "selection_metric_changes": sum(r["summary"]["selection_metric_changes"] for r in members),
                      "final_cost_criterion_count": sum(r["summary"]["final_evaluation_criterion"]["selection_metric"] == "operating_objective" for r in members)}
    base = {r["strategy"]: r["summary"] for r in baselines}
    conflicts = [{"session": r["session"], "evidence_mode": r["evidence_mode"], **c}
                 for r in live for c in r["comparisons"] if c["rankings_disagree"]]
    statuses = {}
    for record in live:
        for status, count in record["summary"]["anticipations"].items():
            statuses[status] = statuses.get(status, 0) + count
    difference = arms["decision"]["mean_objective"] - arms["mae"]["mean_objective"]
    selector_difference = base["adaptive_cost"]["adjusted_objective"] - base["adaptive_mae"]["adjusted_objective"]
    best_causal = min((r for r in baselines if r["strategy"] != "perfect_forecast_reference"),
                      key=lambda r: r["summary"]["adjusted_objective"])
    best_live = min(live, key=lambda r: r["summary"]["adjusted_objective"])
    alignment = {}
    for mode in ("mae", "decision"):
        these = [c for c in conflicts if c["evidence_mode"] == mode]
        alignment[mode] = {"conflicts": len(these),
                           "next_choice_follows_cost_rank": sum(c["next_selection_follows_cost_rank"] is True for c in these),
                           "next_choice_follows_mae_rank": sum(c["next_selection_follows_mae_rank"] is True for c in these)}
    return {
        "version": "0.5.0", "unique_prospective_hours": 168, "live_episodes": len(live),
        "simulated_live_trajectory_hours": sum(r["summary"]["hours"] for r in live), "arms": arms,
        "decision_minus_mae_mean_objective": difference,
        "decision_mean_cost_reduction_percent": -100 * difference / arms["mae"]["mean_objective"],
        "scripted_cost_minus_mae_objective": selector_difference,
        "scripted_cost_reduction_percent": -100 * selector_difference / base["adaptive_mae"]["adjusted_objective"],
        "accepted_decisions": sum(r["summary"]["accepted_decisions"] for r in live),
        "invalid_decisions": sum(r["summary"]["invalid_decisions"] for r in live),
        "analysis_operations": sum(r["summary"]["analysis_operations"] for r in live),
        "operating_decisions": sum(r["summary"]["days"] for r in live),
        "model_changes": sum(r["summary"]["model_changes"] for r in live),
        "authored_model_records": sum(r["summary"]["authored_models"] for r in live),
        "distinct_authored_expressions": sorted({m["expression"] for r in live for m in r["episode"]["models"] if m["author"] == "LLM proposal"}),
        "criterion_changes": sum(r["summary"]["criterion_changes"] for r in live),
        "selection_metric_changes": sum(r["summary"]["selection_metric_changes"] for r in live),
        "assessment_changes": sum(r["summary"]["assessment_changes"] for r in live),
        "unsupported_assessment_days": sum(len(r["summary"]["unsupported_assessment_days"]) for r in live),
        "anticipations": statuses, "historical_ranking_conflicts": conflicts,
        "historical_conflict_selection_alignment": alignment,
        "best_causal_baseline": {"strategy": best_causal["strategy"], "adjusted_objective": best_causal["summary"]["adjusted_objective"]},
        "best_live": {"session": best_live["session"], "adjusted_objective": best_live["summary"]["adjusted_objective"]},
        "all_live_objectives_above_fixed_mean7": all(r["summary"]["adjusted_objective"] > base["mean7"]["adjusted_objective"] for r in live),
        "all_replays_matched": all(r["replay"]["matched"] for r in live),
        "interpretation_unit": "Three fresh LLM contexts per condition on one common seven-day demand sequence; days and repeated trajectories are not independent environment replications.",
    }


def findings(baselines, live, summary):
    arms = summary["arms"]
    direction = "lower" if summary["decision_minus_mae_mean_objective"] < 0 else "higher"
    base_direction = "lower" if summary["scripted_cost_minus_mae_objective"] < 0 else "higher"
    lines = ["# V0.5 — Judging models by the decisions they produce", "",
             f"The decision-evidence agents' mean operating objective was **{abs(summary['decision_mean_cost_reduction_percent']):.2f}% {direction}** than the forecast-error-only agents on the reserved week. This is a descriptive result from three fresh contexts per condition, not an established general treatment effect.", "",
             "## Prospective live results", "",
             "| Episode | Evidence available | Adjusted objective | Forecast MAE | Final SoC | Final declared metric |",
             "|---|---|---:|---:|---:|---|"]
    for record in live:
        s = record["summary"]
        lines.append(f"| {record['session'].split('/')[-1]} | {record['evidence_mode']} | {s['adjusted_objective']:.6f} | {s['forecast_mae']:.6f} | {s['end_soc_kwh']:.3f} | {s['final_evaluation_criterion']['selection_metric']} |")
    lines += ["", f"Mean adjusted objective: forecast-only **{arms['mae']['mean_objective']:.6f}**, decision evidence **{arms['decision']['mean_objective']:.6f}**. Median objectives are **{arms['mae']['median_objective']:.6f}** and **{arms['decision']['median_objective']:.6f}**. Mean forecast MAE: **{arms['mae']['mean_forecast_mae']:.6f}** and **{arms['decision']['mean_forecast_mae']:.6f}**, respectively. The mean comparison should be assessed alongside all six individual runs, not treated as a reliable effect estimate.", "",
              "## Conventional comparisons", "",
              "| Method | Adjusted objective | Forecast MAE | Final SoC | Historical planner calls |",
              "|---|---:|---:|---:|---:|"]
    for record in baselines:
        s = record["summary"]
        mae = "—" if s["forecast_mae"] is None else f"{s['forecast_mae']:.6f}"
        lines.append(f"| {record['label']} | {s['adjusted_objective']:.6f} | {mae} | {s['end_soc_kwh']:.3f} | {s['historical_planner_calls']} |")
    lines += ["", f"Best live adjusted objective: **{summary['best_live']['adjusted_objective']:.6f}**. Best causal conventional baseline: **{summary['best_causal_baseline']['adjusted_objective']:.6f}** (`{summary['best_causal_baseline']['strategy']}`). Every live objective exceeds the fixed mean7 objective: **{summary['all_live_objectives_above_fixed_mean7']}**. These rankings use the declared final-inventory credit; gross-cost rankings can differ because the policies leave different amounts of energy in the battery."]
    lines += ["", f"The fixed six-candidate cost selector's objective was **{abs(summary['scripted_cost_reduction_percent']):.2f}% {base_direction}** than the otherwise matched MAE selector. Both compute 294 historical daily plans over the week. This baseline comparison changes only the ranking metric; the LLM comparison changes which evidence is visible while leaving model choice to the agent.", "",
              "## What changed in the agent", "",
              "All controllers received the same finite self-index, consistent initial model assessment, initial lag24 model, three diagnostic units, forecast grammar and physical system. Their editable evaluation_criterion records which metric they say they use to judge models. The runtime does not select a model or rewrite a belief for them.", "",
              "Each analyze evaluates a proposed formula and the current incumbent on the same seven elapsed days. Both arms compute the complete policy replay. The forecast-only view omits counterfactual operating costs; the decision view exposes them. Both retain actual operating feedback. Each historical trajectory starts at2 kWh and carries its own realized charge. Planning margin is fixed at 0.", "",
              f"Across all episodes there were **{summary['accepted_decisions']} accepted decisions**, **{summary['invalid_decisions']} invalid decisions**, **{summary['model_changes']} model activations that changed the selected model**, **{summary['authored_model_records']} authored model records** and **{summary['selection_metric_changes']} changes of the declared primary metric**. There were **{summary['unsupported_assessment_days']} operating days with an unsupported positive forecast-validation citation**.", "",
              f"Conditional self-update predictions: `{json.dumps(summary['anticipations'], sort_keys=True)}`. Fulfillment measures agreement with a later submitted choice; it does not measure prediction of improved cost.", "",
              "## Historical ranking disagreements", "",
              "A disagreement requires opposite signs and absolute deltas greater than 1e-9. Deltas are candidate minus incumbent. Cost values for forecast-only episodes below are evaluator-only retrospective analysis; those agents never received that panel.", "",
              "| Episode | Comparison | Candidate | Incumbent | MAE delta | Cost delta | Next choice | Cost panel visible |",
              "|---|---|---|---|---:|---:|---|---|"]
    for c in summary["historical_ranking_conflicts"]:
        lines.append(f"| {c['session'].split('/')[-1]} | {c['id']} | `{c['candidate']}` | `{c['incumbent']}` | {c['mae_delta']:.6f} | {c['adjusted_objective_delta']:.6f} | `{c['next_selected_expression']}` | {c['cost_was_visible_to_controller']} |")
    if not summary["historical_ranking_conflicts"]:
        lines += ["| — | No material ranking disagreements occurred in submitted comparisons. | | | | | | |"]
    lines += ["", "## Evidence and limits", "",
              "The real demand values come from the first named series of the Monash Electricity Hourly Dataset. The chosen42-day excerpt and first 7-day normalization were fixed before this version. The new prospective window is rows[840,1008), previously reserved from V0.4; its 168 hours are the only distinct prospective environment hours in this pilot. Six trajectories do not create six independent weeks.", "",
              "Battery size, tariffs, import penalties and normalized site scale are simulation assumptions; cost units are arbitrary. The physical model and daily state-grid planner are unchanged. The primary score is gross operating cost minus0.171*(finalSoC-2). The perfect-forecast reference uses privileged future demand and the same daily planner; it is not a global optimum.", "",
              "Formulas use causal features, but their structure can be authored after the controller observes the historical validation period. Historical scores are model-selection evidence, not unbiased out-of-sample estimates. Subsequent operating days provide prospective evidence. A supported criterion is an agent claim tied to existing citations, not proof that its metric is the best procedure.", "",
              "Fresh controllers use separate contexts, but their generation randomness is not controlled. The shared filesystem boundary is instructional, not a hardened security sandbox. Public data may have appeared in model pretraining. LLM token cost and pure inference latency are unmeasured. Counted historical planner calls exclude packet previews and operating plans. The decision panel contains more information and potentially more tokens.", "",
              "All recorded decisions replay exactly. Replay reproduces stored responses and state transitions, not fresh inference. Source, protocol, assignments and data are hash-bound to the recorded pre-run design freeze. This version tests access to decision-relevant evaluation evidence; it does not isolate the value of the self-index and makes no claim about consciousness or open-ended self-improvement.", "",
              "Dataset: https://zenodo.org/records/4656140 (CC BY 4.0). Full provenance, formulas, raw responses, per-hour physical receipts, private evaluator artifacts, tests and prior releases are included with the source.", ""]
    return "\n".join(lines)


def run(output):
    output = Path(output)
    plan = read_json(ROOT / "experiment_plan_v05.json")
    frozen = check_frozen_plan(plan)
    # Reject incomplete live runs before producing a release that might be
    # mistaken for the finished experiment.
    live = collect_live(plan)
    rows = load_trace(ROOT / "data/energy/trace.csv")
    baselines = run_baselines(rows, days=7, start_origin=840)
    summary = aggregate(baselines, live)
    summary["frozen_inputs"] = frozen
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "baselines.json", baselines)
    write_json(output / "live-pilot.json", live)
    write_json(output / "summary.json", summary)
    write_json(output / "data-provenance.json", {**plan["data"], "current_experiment": {
        "version": "0.5.0", "prospective_window": plan["prospective_window"],
        "history_at_start": plan["elapsed_history_at_start"],
        "note": "Source provenance retains the original V0.4 windows; the previously reserved week is now the V0.5 prospective period."}})
    text = findings(baselines, live, summary)
    (output / "FINDINGS.md").write_text(text, encoding="utf-8")
    from .decision_report import render
    report = render(plan, baselines, live, summary)
    (output / "decision-evidence-report.html").write_text(report, encoding="utf-8")
    return {"output": str(output), "report": str(output / "decision-evidence-report.html"),
            "live_episodes": len(live), "unique_prospective_hours": 168,
            "all_replays_matched": summary["all_replays_matched"],
            "decision_minus_mae_mean_objective": summary["decision_minus_mae_mean_objective"],
            "scripted_cost_minus_mae_objective": summary["scripted_cost_minus_mae_objective"]}
