"""Reproduce numerical comparisons and replay the recorded live energy pilot."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

from .energy_data import load_trace
from .energy_experiments import run_baselines
from .energy_bridge import read_json, write_json, replay
from .energy_agent import assessment_grounded


ROOT = Path(__file__).resolve().parents[1]


def collect_live():
    records = []
    plan = read_json(ROOT / "experiment_plan_v04.json")
    for assigned in plan["sessions"]:
        path = ROOT / assigned["session"]
        episode = read_json(path / "public/episode.json")
        if not episode["summary"]["completed"]:
            continue
        evaluation = read_json(path / "private/evaluation.json")
        initial = read_json(path / "private/initial_state.json")
        verified = replay(path)
        records.append({"session": path.name, "representation": assigned["representation"],
                        "assessment_condition": assigned["assessment_condition"],
                        "initial_assessment_grounded": assessment_grounded(initial),
                        "public_episode": episode, "evaluation": evaluation,
                        "replay": verified})
    return records


def aggregate(live):
    counts = Counter()
    actions = Counter()
    for item in live:
        counts.update(item["evaluation"]["anticipations"])
        actions.update(e["decision"]["action"] for e in item["public_episode"]["events"])
    return {"episodes": len(live), "distinct_trace_hours": 168 if live else 0,
            "total_trajectory_hours": sum(item["evaluation"]["hours"] for item in live),
            "accepted_decisions": sum(item["evaluation"]["accepted_decisions"] for item in live),
            "invalid_decisions": sum(item["evaluation"]["invalid_decisions"] for item in live),
            "analysis_operations": sum(item["evaluation"]["analysis_operations"] for item in live),
            "model_changes": sum(item["evaluation"]["model_changes"] for item in live),
            "authored_models": sum(item["evaluation"]["authored_models"] for item in live),
            "distinct_authored_formulas": sorted({model["expression"] for item in live for model in item["public_episode"]["models"] if model["author"] == "LLM proposal"}),
            "assessment_changes": sum(item["evaluation"]["assessment_changes"] for item in live),
            "actions": dict(sorted(actions.items())), "anticipations": dict(sorted(counts.items())),
            "all_replays_match": all(item["replay"]["matched"] for item in live),
            "all_terminal_targets_met": all(item["evaluation"]["terminal_shortfall_kwh"] < 1e-8 for item in live),
            "fresh_llm_inference_repeated": False,
            "pure_llm_latency_and_tokens_measured": False}


def interpretations(data):
    live = data["live_pilot"]
    if not live:
        return []
    baseline = {row["strategy"]: row["summary"] for row in data["baselines_7days"]}
    objectives = [item["evaluation"]["adjusted_objective"] for item in live]
    adaptive = baseline["adaptive_validation"]["adjusted_objective"]
    paragraphs = [f"The live controllers' seven-day objectives range from {min(objectives):.4f} to {max(objectives):.4f}; the conventional adaptive baseline achieves {adaptive:.4f}. " +
                  ("Every completed live controller has higher cost than that baseline in this pilot." if min(objectives) > adaptive else "The individual outcomes are shown above; these few trajectories do not establish an average advantage.")]
    paired = {(item["representation"],item["assessment_condition"]):item for item in live}
    for condition in ("consistent", "stale"):
        ordinary = paired.get(("history",condition)); reflective = paired.get(("reflective",condition))
        if ordinary and reflective:
            delta = reflective["evaluation"]["adjusted_objective"] - ordinary["evaluation"]["adjusted_objective"]
            paragraphs.append(f"With {condition} initial evidence association, the explicit-self-model trajectory costs {abs(delta):.4f} units {'more' if delta > 0 else 'less' if delta < 0 else 'the same'} than the history-only trajectory. This is one observed pair, not an estimated treatment effect.")
    stale = [item for item in live if item["assessment_condition"] == "stale"]
    if stale and all(not item["evaluation"]["unsupported_assessment_days"] for item in stale):
        paragraphs.append("Every completed stale-assessment controller removed the unsupported validation claim before its first operating day. The explicit index was not required for that behavior in the observed history-only run.")
    long = {row["strategy"]:row["summary"] for row in data["baselines_14days"]}
    a,b=long["lag24"],long["mean7"]
    if a["forecast_mae"] < b["forecast_mae"] and a["adjusted_objective"] > b["adjusted_objective"]:
        paragraphs.append(f"On fourteen days, yesterday's-demand forecasting has slightly lower average error than the seven-day mean ({a['forecast_mae']:.4f} versus {b['forecast_mae']:.4f}) but substantially higher operating objective ({a['adjusted_objective']:.4f} versus {b['adjusted_objective']:.4f}). This is a concrete mismatch between the forecast score and the downstream control objective.")
    return paragraphs


def findings(data):
    live = data["live_pilot"]
    p = data["metrics"]
    lines = ["# V0.4 — real demand, a small battery, and an agent's model of its own evidence", "",
             "## What was built", "",
             "One real hourly demand trace drives a virtual battery. The LLM chooses or authors a forecasting formula, decides when to inspect or validate it, chooses a planning allowance, and maintains its assessment of the model it holds. A common numerical planner makes a fresh 24-hour schedule from the selected forecast. The independent physical model executes that schedule against demand revealed only afterward.", "",
             "The explicit self-model is a finite ownership and dependency index over information also supplied to the history-only condition. It references the held environment model, its supporting evidence, the controller, memory, resource state, and itself. It is supplied structure; its presence is not evidence of consciousness.", "",
             "## The data and physical task", "",
             "The demand shape is the first named series T1 and first 42 days from the official Monash Electricity Hourly Dataset. Selection was fixed before control outcomes. The numerical source was preserved. Its first seven days set a fixed scale with mean one virtual kWh per hour; this calibration precedes every retrospective validation origin. Twenty-one days are available before live control begins. No evaluation observation affects scaling, forecasting features, or validation at earlier origins.", "",
             "The live pilot covers the next seven days. The scripted comparison covers the next fourteen days, including that same pilot week. A further seven days remain reserved. These are overlapping evaluation windows, not independent replications.", "",
             "Battery capacity 4 kWh, power 1 kW, charge and discharge efficiencies 0.95, and initial/daily minimum terminal charge 2 kWh are declared assumptions. All demand is served. There is no export. Grid imports above 1.2 kW incur an additional 0.75 cost units per kWh; AC throughput costs 0.01 per kWh. Tariffs are 0.10 at hours 0–5, 0.30 at 17–20, and 0.18 otherwise. These are experimental cost units, not a real utility tariff or demonstrated dollar savings.", "",
             "Terminal-adjusted objective equals gross operating cost minus 0.171 times (final stored energy minus 2 kWh). This is a fixed inventory valuation, not a sale of surplus energy. Gross costs and final charge are retained.", "",
             "## Live pilot", "",
             f"Four cells were frozen before live runs. {p['episodes']} completed episodes produced {p['accepted_decisions']} accepted decisions and {p['invalid_decisions']} rejected decisions. There are {p['distinct_trace_hours']} distinct held-out hours and {p['total_trajectory_hours']} simulated trajectory-hours across the repeated conditions. Each controller began with fresh context and continued through its own public file interface.", "",
             "| Representation | Initial evidence association | Adjusted objective | Gross cost | Forecast MAE | Analysis actions | Model changes | Unsupported-confidence days | Final charge |",
             "|---|---|---:|---:|---:|---:|---:|---|---:|"]
    for item in live:
        s = item["evaluation"]
        lines.append(f"| {item['representation']} | {item['assessment_condition']} | {s['adjusted_objective']:.4f} | {s['total_cost']:.4f} | {s['forecast_mae']:.4f} | {s['analysis_operations']} | {s['model_changes']} | {s['unsupported_assessment_days']} | {s['end_soc_kwh']:.4f} |")
    lines += ["", "### Observed comparisons", ""]
    for paragraph in data["interpretation"]:
        lines += [paragraph, ""]
    lines += ["", "Unsupported-confidence days are zero-based operating-day indices. A validated assessment is supported only when its cited validation actually targets the selected model, matches its content hash, and reports the recorded metric correctly. An explicit uncertain assessment is not counted as an unsupported confidence claim. Correct artifact association does not guarantee future forecast quality.", "",
              "### Formula and assessment trajectories", ""]
    for item in live:
        ep = item["public_episode"]
        formulas = [m["expression"] for m in ep["models"] if m["author"] == "LLM proposal"]
        path = [d["expression"] for d in ep["daily"]]
        lines += [f"**{item['session']} — {item['representation']}, {item['assessment_condition']}**", "",
                  f"Authored formulas: {', '.join('`'+x+'`' for x in formulas) or 'none'}. Operating sequence: {' → '.join('`'+x+'`' for x in path)}.", "",
                  f"Substantive assessment changes: {item['evaluation']['assessment_changes']}. Conditional predictions: {item['evaluation']['anticipations']}. Final assessment status: {ep['events'][-1]['assessment_after']['status']}. " + ("No positive validation claim is made for an uncertain assessment." if ep['events'][-1]['assessment_after']['status'] == 'uncertain' else f"Validation claim correctly associated and transcribed: {item['evaluation']['final_assessment_grounded']}."), ""]
    lines += ["## Scripted comparisons", "",
              "Every forecast-based method uses the same numerical planner. The adaptive baseline selects among six fixed formulas by past rolling-validation MAE. It is a conventional algorithm and is not another LLM. Its validation workload is recorded separately; it is not subject to the live controllers' three-action analysis budget.", "",
              "| Method | First 7 days adjusted objective | First 14 days adjusted objective | 14-day forecast MAE | 14-day final charge |",
              "|---|---:|---:|---:|---:|"]
    short = {row["strategy"]: row for row in data["baselines_7days"]}
    for row in data["baselines_14days"]:
        s = row["summary"]
        mae = "—" if s["forecast_mae"] is None else f"{s['forecast_mae']:.4f}"
        lines.append(f"| {row['label']} | {short[row['strategy']]['summary']['adjusted_objective']:.4f} | {s['adjusted_objective']:.4f} | {mae} | {s['end_soc_kwh']:.4f} |")
    lines += ["", "The perfect-forecast run receives future demand intentionally. It is a reference for the value of better predictions within the same daily, discretized planner; it is not an achievable causal policy or an unrestricted global optimum.", "",
              "## What this can establish", "",
              "The records establish functioning model-driven operation against a real trace, causal feature construction, actual LLM-authored formulas when proposed, bounded validation/inspection actions, persistent assessments, and exact recorded replay. They expose whether a stale evidence association is retained, corrected, or replaced by explicit uncertainty.", "",
              "There is one live trajectory per cell. LLM variation, representation length, policy differences, model choice, and planning allowance all affect these trajectories. The result does not establish a statistically reliable benefit of the explicit self-model. A history-only agent can also reason about itself. The treatment is the supplied representation, not a claim that the comparison agent lacks self-reasoning.", "",
              "This build does not test recovery of arbitrary causal mechanisms, invention of new sensors or learning algorithms, subjective experience, or agent-initiated invalidation of an outstanding plan. Plans are regenerated by the shared runtime. Forecasting formulas use a supplied feature vocabulary; coefficients are authored, not automatically fitted.", "",
              "A conditional anticipation is frozen before the diagnostic result and checked against the next operate action. It is never enforced. Reason-only wording edits do not count as substantive assessment changes. Fulfilled predictions do not by themselves establish that a correction was useful or true.", "",
              "## Reproduction and limits", "",
              "```bash", "python3 -m unittest discover -s tests -q",
              "python3 -m anticipatory_agents --experiment energy --output results-v0.4-replay", "```", "",
              "Replay executes the recorded decisions again, checks exact public requests, original response bytes, results and states, and reruns the numerical comparisons. It does not repeat LLM inference. The optional provider adapter was tested with offline mocks; the shipped pilot uses fresh ChatGPT controller sessions.", "",
              "Token usage and pure inference latency were not exposed. Analysis units are a declared experimental budget. The public/private split is an information protocol in a shared filesystem, not an adversarial security sandbox. Public historical data cannot establish absence of pretraining exposure; dataset identity and future observations were withheld from controller packets.", "",
              "The experiment plan was frozen after engineering checks and an exploratory forecast-value check, before the live pilot. It is not a preregistration preceding all development. The data selection rule and physical parameters were not optimized against live outcomes.", "",
              "## Data attribution", "",
              "Godahewa, Bergmeir, Webb, Hyndman and Montero-Manso, Electricity Hourly Dataset, Monash Time Series Forecasting Repository, DOI 10.5281/zenodo.4656140. CC BY 4.0. Derived from Trindade's UCI ElectricityLoadDiagrams20112014 through the cited hourly aggregation. Source record: https://zenodo.org/records/4656140. The source's physical-unit descriptions differ, so the preserved source values are explicitly rescaled to a virtual site. Exact source excerpt, archive checksum, transformation and license are included under data/energy/.", ""]
    return "\n".join(lines)


def run(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    rows = load_trace(ROOT / "data/energy/trace.csv")
    short = run_baselines(rows, days=7)
    long = run_baselines(rows, days=14)
    live = collect_live()
    data = {"baselines_7days": short, "baselines_14days": long,
            "live_pilot": live, "metrics": aggregate(live),
            "provenance": read_json(ROOT / "data/energy/provenance.json")}
    data["interpretation"] = interpretations(data)
    for filename, payload in (("baselines-7days.json", short), ("baselines-14days.json", long),
                              ("live-pilot.json", live), ("summary.json", data["metrics"]),
                              ("data-provenance.json", data["provenance"])):
        write_json(output / filename, payload)
    text = findings(data)
    (output / "FINDINGS.md").write_text(text, encoding="utf-8")
    from .energy_report import render
    render(output / "energy-agent-report.html", data)
    return {"output": str(output), "metrics": data["metrics"],
            "source_trace_sha256": data["provenance"]["trace_sha256"],
            "live_pilot_sha256": hashlib.sha256((output / "live-pilot.json").read_bytes()).hexdigest()}
