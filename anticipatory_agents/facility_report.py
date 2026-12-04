"""Standalone evidence report for the recorded V0.6 facility experiment."""

from __future__ import annotations

import base64
from html import escape
import json
from pathlib import Path

from .facility_bridge import read_json
from .experiment_facility import METRICS


ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ("clean", "demand", "delay")
NAMES = {"clean": "Unchanged facility", "demand": "Higher background demand", "delay": "Delayed command delivery"}
SHORT = {"fixed_model_4h": "Fixed model, replan every 4 h",
         "fixed_model_hourly": "Fixed model, replan every hour",
         "receipt_residual_rule": "Receipt + residual rule",
         "current_execution_state_reference": "Current execution state reference*",
         "hindsight_physical_relaxation": "Hindsight physical relaxation**"}


def number(value, places=4):
    value = 0.0 if abs(value) <= 1e-6 else value
    return f"{value:.{places}f}"


def image_data(path):
    return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode()


def table(headers, rows, *, numeric=False):
    return '<div class="table-wrap"><table><thead><tr>' + ''.join(
        f'<th scope="col">{escape(str(h))}</th>' for h in headers) + '</tr></thead><tbody>' + ''.join(
        '<tr>' + ''.join(f'<td>{escape(str(c))}</td>' for c in row) + '</tr>' for row in rows) + '</tbody></table></div>'


def score_rows(records):
    rows = []
    for record in records:
        s = record["summary"]
        label = record["label"] if "strategy" not in record else SHORT[record["strategy"]]
        rows.append([label, number(s["background_unserved_kwh"]), number(s["deadline_shortfall_kwh"]),
                     number(s["late_backlog_kwh_hours"]), number(s["end_backlog_kwh"]),
                     number(s["adjusted_objective"]), s["plan_installations"],
                     s["model_revision_operations"], s["diagnostics_used"]])
    return rows


def illustrative_cases(live):
    """Descriptive examples from registered replicate 1, not extra trials."""
    demand = next(r for r in live if r["scenario"] == "demand" and r["replicate"] == 1)
    delay = next(r for r in live if r["scenario"] == "delay" and r["replicate"] == 1)
    floor = next(b for b in demand["local_plan_branches"] if b["interval_start_hour"] == 19)
    timing = next(b for b in delay["local_plan_branches"] if b["interval_start_hour"] == 9)
    forecast = next(b for b in delay["local_plan_branches"] if b["interval_start_hour"] == 10)
    world_id = floor["branches"]["actual_replan"]["plan_dependencies"]["world_model_id"]
    expression = next(m["expression"] for m in demand["episode"]["world_models"] if m["id"] == world_id)
    difference = floor["comparisons"]["replan_with_prior_models"]["actual_minus_alternative"]
    later_difference = forecast["comparisons"]["replan_with_prior_models"]["actual_minus_alternative"]
    return {"demand_expression": expression,
            "avoided_deadline_shortfall_kwh": -difference["deadline_shortfall_kwh"],
            "additional_adjusted_cost": difference["adjusted_objective"],
            "delay_hour9_schedules_identical": timing["branches"]["actual_replan"]["issue_schedule_sha256"] == timing["branches"]["replan_with_prior_models"]["issue_schedule_sha256"],
            "delay_hour10_forecast_cost_reduction": -later_difference["adjusted_objective"],
            "delay_hour10_forecast_deadline_difference": later_difference["deadline_shortfall_kwh"]}


def episode_panel(record):
    ep, s = record["episode"], record["summary"]
    world = {m["id"]: m for m in ep["world_models"]}
    execution = {m["id"]: m for m in ep["execution_models"]}
    timeline = []
    for event in ep["events"]:
        after = event["after"]
        timeline.append([f"{event['before']['hour']} → {after['hour']}", event["decision"]["action"],
                         world[after["world_model_id"]]["expression"],
                         execution[after["execution_model_id"]]["delay_hours"], after["plan_id"],
                         event["decision"]["rationale"]])
    final_world = world[s["final_world_belief"]["model_id"]]["expression"]
    final_delay = execution[s["final_execution_belief"]["model_id"]]["delay_hours"]
    content = f'<p><b>Final world model:</b> <code>{escape(final_world)}</code><br><b>Final execution belief:</b> {final_delay} hour(s) of delay. '
    content += f'<b>Plans:</b> {s["plan_installations"]}. <b>Diagnostics:</b> {s["diagnostics_used"]}. '
    content += f'<b>Recorded replay:</b> {"matched" if record["replay"]["matched"] else "FAILED"}.</p>'
    content += table(["Job", "Release", "Deadline", "Completed at", "Deadline shortfall (kWh)", "Remaining (kWh)"],
                     [[j["id"], j["release_hour"], j["deadline_hour"], j["completed_at"],
                       number(j["deadline_shortfall_kwh"] or 0), number(j["remaining_kwh"])] for j in s["jobs"]])
    if ep["inspections"]:
        inspections = []
        for item in ep["inspections"]:
            lags = sorted({r["delivered_at"] - r["accepted_at"] for r in item["receipts"]})
            inspections.append([item["id"], item["observed_at_hour"], ", ".join(map(str, lags)) or "no completed receipt",
                                ", ".join(r["command_id"] for r in item["pending"]) or "none"])
        content += '<h4>Paid execution evidence</h4>' + table(
            ["Inspection", "Available at hour", "Observed delivery lags (h)", "Pending acceptances"], inspections)
    content += '<details><summary>All controller decisions and rationales</summary>' + table(
        ["Hour", "Decision", "Active world model", "Delay belief", "Installed plan", "Rationale"], timeline) + '</details>'
    if s["outcome_predictions"]:
        predictions = []
        for p in s["outcome_predictions"]:
            for check in p["checks"]:
                if check["kind"] == "command_delay":
                    forecast = f"Next pulse delivered after {check['predicted']} h"
                    actual = "Not delivered before episode end" if check["actual"] is None else f"{check['actual']} h"
                else:
                    forecast = f"{check['job_id']} complete by {check['predicted_by_hour']}"
                    actual = f"Completed at {check['actual_completed_at']}"
                predictions.append([p["created_at_hour"], forecast, actual, check["status"]])
        content += '<details><summary>Predictions recorded before action</summary>' + table(
            ["Prediction hour", "Prediction", "Observed outcome", "Evaluator status"], predictions) + '</details>'
    if record["local_plan_branches"]:
        content += '<details><summary>Local plan counterfactuals</summary><p>These branches keep the physical start, accepted queue, public evidence and future physical inputs fixed. They end at the next factual replan or the end of the episode. Later LLM decisions are not regenerated.</p>'
        for b in record["local_plan_branches"]:
            content += f'<h4>Hours {b["interval_start_hour"]}–{b["interval_end_hour"]} · decision {b["decision_index"]}</h4>'
            content += '<p>Changed dependencies: ' + escape(", ".join(b["changed_plan_dependencies"])) + '.</p>'
            rows = []
            for name, branch in b["branches"].items():
                score = branch["metrics_at_interval_end"]
                rows.append([name.replace("_", " ")] + [number(score[m]) for m in METRICS])
            content += table(["Branch", "Background shortfall", "Deadline shortfall", "Late backlog", "Final backlog", "Adjusted cost"], rows)
        content += '</details>'
    return f'<details class="episode" data-scenario="{record["scenario"]}"><summary>{escape(NAMES[record["scenario"]])} · {escape(record["label"])} <span>deadline shortfall {number(s["deadline_shortfall_kwh"])} kWh</span></summary>{content}</details>'


def findings(baselines, live, combined):
    examples = illustrative_cases(live)
    all_service = sum(r["summary"]["deadline_shortfall_kwh"] <= 1e-6 and r["summary"]["background_unserved_kwh"] <= 1e-6 for r in live)
    lines = ["# V0.6 — Facility models, persistent plans and correction", "",
        f"Completed six fresh LLM controller episodes on one new 24-hour source day. {all_service}/6 supplied all background energy and met every job deadline within the declared numerical tolerance. All six recorded decision streams replay exactly.", "",
        "## What was built", "",
        "The self-representation owns a world predictor, an execution-delay model, an installed plan, memory, the controller, and its command adapter. An explicit self-reference points to that same agent. Models and plan dependencies are inspectable. Changing a model does not replace the installed plan or cancel an accepted pulse.", "",
        "Three jobs require 18 kWh on a shared 1 kW resource, with releases at 0/4/10 and deadlines at 8/14/22. A 4 kWh battery and a hard 1.8 kW feeder couple service scheduling to background energy demand. A paid diagnostic advances an hour while the current plan continues. Late service cannot erase a deadline miss.", "",
        "## Measured outcomes", "",
        "The score order is background shortfall, deadline shortfall, late-backlog area, final backlog, then energy cost adjusted for final battery inventory. Costs are arbitrary simulation units. Values within 1e-6 of zero are displayed as zero; raw values are preserved in JSON.", ""]
    for scenario in SCENARIOS:
        lines += [f"### {NAMES[scenario]}", "", "| Controller | Background shortfall kWh | Deadline shortfall kWh | Late backlog kWh·h | End backlog kWh | Adjusted cost | Plans | Revisions | Diagnostics |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        records = sorted([r for r in live if r["scenario"] == scenario], key=lambda r: r["replicate"])
        records += [r for r in baselines if r["scenario"] == scenario]
        lines += ["| " + " | ".join(map(str, row)) + " |" for row in score_rows(records)]
        lines += [""]
    lines += ["*The current-execution reference receives the current true delay and queue without diagnostic cost. **The hindsight physical relaxation knows future demand and all job releases and removes delivery delay. It is neither causal nor an exact optimum for the delayed system.", "",
              "The conventional controls permit 32 plan installations and 64 revisions, versus 8/8 for each LLM. The hourly rules also compute extra causal residual forecasts. These are comparisons of complete operating procedures, not equal-computation tests.", "",
              "## Model and plan changes", "",
              f"The six LLMs submitted {combined['accepted_decisions']} accepted decisions and {combined['invalid_decisions']} rejected decisions. There were {combined['world_model_changes']} changes of active world-model identity and {combined['execution_model_changes']} changes of execution-model identity. These counts describe submitted changes, not verified improvements.", "",
              "| Situation | Controller | Final world expression | Final delay belief | World changes | Execution changes |",
              "|---|---|---|---:|---:|---:|"]
    for record in sorted(live, key=lambda r: (SCENARIOS.index(r["scenario"]), r["replicate"])):
        ep, s = record["episode"], record["summary"]
        world = next(m for m in ep["world_models"] if m["id"] == s["final_world_belief"]["model_id"])
        delay = next(m for m in ep["execution_models"] if m["id"] == s["final_execution_belief"]["model_id"])
        lines.append(f"| {NAMES[record['scenario']]} | {record['label']} | `{world['expression']}` | {delay['delay_hours']} | {s['world_model_changes']} | {s['execution_model_changes']} |")
    lines += ["", "## Did the replacements help?", "",
              f"There were {combined['nonempty_local_plan_branches']} nonempty local intervals whose replans used changed model identities. Each compares the actual replacement, keeping the installed plan, and replanning with the installed plan's prior models at the same observed state.", "",
              "| Alternative | Actual replacement better | Tie | Actual replacement worse |", "|---|---:|---:|---:|"]
    for name, counts in combined["local_branch_comparisons"].items():
        lines.append(f"| {name.replace('_', ' ')} | {counts['actual_better']} | {counts['tie']} | {counts['actual_worse']} |")
    lines += ["", "Comparisons use the declared lexicographic score at the interval endpoint. At a cutoff before episode end, backlog includes work not yet due: a lower endpoint score can mean earlier service without demonstrating a later deadline benefit. Keeping an old plan can also omit newly released jobs; the prior-model replan comparator incorporates the same currently released jobs and evidence. Branches stop at the next factual replan or episode end and do not regenerate LLM choices. Their numbers are local plan effects, not whole-policy gains or independent experiments. Simultaneous world/execution changes are not separately isolated.", "",
              "A public inspection can reveal a pending pulse. FIFO then forces a one-hour pipeline even if the delay declaration remains zero. The prior-model branch retains that evidence; equality between branches must not be described as proof that the revised delay number caused an improvement.", "",
              "## Two informative recorded corrections", "",
              f"**Demand case, LLM 1, hour 19.** With the battery empty and the final deadline approaching, the controller authored `{examples['demand_expression']}` and explicitly replanned. The evening floor is a conservative control allowance, not a newly validated mean forecast. Compared with rebuilding at the same state from its prior model, the new formula prevented {examples['avoided_deadline_shortfall_kwh']:.9f} kWh of final deadline shortfall, at {examples['additional_adjusted_cost']:.9f} additional adjusted cost. This branch ends at hour 24, so its benefit is a final deadline result, not only earlier service at an intermediate cutoff.", "",
              f"**Delay case, LLM 1, hours 9–10.** The controller used receipts to change its delay belief to one hour and explicitly replan. At hour 9 the actual and prior-model rebuilt schedules were identical: {examples['delay_hour9_schedules_identical']}. Public pending-command evidence plus FIFO already imposed that pipeline. At hour 10, a world-model change to lag24 lowered adjusted cost by {examples['delay_hour10_forecast_cost_reduction']:.9f} over the remaining episode compared with a prior-model replan; both met the deadlines. Keeping the previous plan would omit newly released job C, so that comparison cannot attribute the resulting seven-kWh service difference to the world-model change.", "",
              "These are descriptive examples from the recorded first replicates. They demonstrate a useful conservative correction and an instance where the changed delay declaration is locally redundant; they do not establish population-level treatment effects.", "",
              "## Prospective predictions", "", f"Evaluator checks: `{json.dumps(combined['predictions'], sort_keys=True)}`. Each prediction was submitted before its command/job outcome. Checks include repeated or related events, so they are not independent observations or a calibrated accuracy estimate. An undelivered final pulse remains unresolved.", "",
              "## Evidence and limits", "",
              "The new period is source rows [1008,1032), with [0,1008) available history at the start. The demand baseline is real historical data; the facility, jobs, tariffs, feeder limits and interventions are simulated. Higher-demand episodes add 0.6 kWh each hour from hour 6; delay episodes change command readiness from zero to one hour at that boundary. These labels and change times were hidden from controllers.", "",
              "Two fresh contexts per situation share one underlying demand day. Generation randomness is uncontrolled, the underlying model version is not independently verified, and token use and pure inference latency are unmeasured. The shared-filesystem access boundary is instructional rather than a hardened security sandbox. Public data may have appeared in model training.", "",
              "The runtime, design, scoring, controller assignments, controls and local-branch rules were frozen before prospective operation. The independent audit found and helped resolve a formula-recovery blocker and a misleading repair-attribution risk before freeze. All 331 pre-live tests passed. The source archive includes the exact prior V0.5 release, public/raw/private evidence, data provenance, and a release validator.", "",
              "This experiment gives the LLM bounded choices of formulas, execution beliefs, investigations and plan installation. The common numerical scheduler solves the physical schedule. It does not test unconstrained program synthesis, isolate the value of the self-reference pointer, establish conscious experience, or demonstrate general superiority over conventional control.", "",
              "Dataset publisher: https://zenodo.org/records/4656140. Source and normalization identity: `data/facility/provenance.json`. Full mechanics: `docs/V06_METHOD.md`. Pre-live audit: `docs/V06_PRELIVE_AUDIT.md`.", ""]
    return "\n".join(lines)


def render(output):
    output = Path(output)
    baselines = read_json(output / "baselines.json")
    live = read_json(output / "live-pilot.json")
    combined = read_json(output / "summary.json")
    examples = illustrative_cases(live)
    no_misses = sum(r["summary"]["deadline_shortfall_kwh"] <= 1e-6 and r["summary"]["background_unserved_kwh"] <= 1e-6 for r in live)
    result_tables = ''
    for scenario in SCENARIOS:
        records = sorted([r for r in live if r["scenario"] == scenario], key=lambda r: r["replicate"])
        records += [r for r in baselines if r["scenario"] == scenario]
        result_tables += f'<section class="scenario" data-scenario="{scenario}"><h3>{NAMES[scenario]}</h3>' + table(
            ["Controller", "Background shortfall kWh", "Deadline shortfall kWh", "Late backlog kWh·h", "End backlog kWh", "Adjusted cost", "Plans", "Revisions", "Diagnostics"], score_rows(records)) + '</section>'
    branch_rows = [[name.replace('_', ' '), value['actual_better'], value['tie'], value['actual_worse']]
                   for name, value in combined['local_branch_comparisons'].items()]
    panels = ''.join(episode_panel(r) for r in sorted(live, key=lambda r: (SCENARIOS.index(r['scenario']), r['replicate'])))
    html = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>V0.6 · Models, commitments and correction</title><style>
:root{--ink:#193444;--muted:#556874;--teal:#147d92;--line:#d9e2e7;--paper:#f7fafb}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}main{max-width:1280px;margin:auto;padding:46px 28px 70px}header{border-top:6px solid var(--teal);padding-top:25px}h1{font-size:clamp(31px,4.6vw,58px);line-height:1.08;letter-spacing:-1.7px;max-width:980px;margin:10px 0 20px}h2{font-size:28px;line-height:1.25;margin-top:48px}h3{font-size:21px}h4{font-size:17px}.eyebrow{font-size:13px;letter-spacing:2px;text-transform:uppercase;color:var(--teal);font-weight:750}.lede{font-size:21px;max-width:970px;color:var(--muted)}p{max-width:1050px}a{color:#00667f}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:30px 0}.stat{background:#e8f1f4;border:1px solid #d7e6eb;border-radius:12px;padding:19px}.stat strong{display:block;font-size:32px;line-height:1.15}.stat span{font-size:13px;color:var(--muted)}figure{margin:28px 0;padding:8px;background:white;border:1px solid var(--line);border-radius:12px}figure img{width:100%;height:auto;display:block}figcaption{padding:8px 15px 14px;color:var(--muted);font-size:14px}.table-wrap{overflow:auto;border:1px solid var(--line);border-radius:9px;background:white;margin:15px 0 25px}table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:12px 13px;border-bottom:1px solid #e6ecef;vertical-align:top}th{background:#eaf1f4;color:#274c5e;font-size:12px}tr:last-child td{border-bottom:0}td:first-child{min-width:140px;font-weight:600}tr:hover td{background:#f5fafc}.notice{padding:18px 23px;background:#fff6e6;border-left:4px solid #b57a27;border-radius:0 8px 8px 0}.subtle{color:var(--muted);font-size:14px}details{border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:13px 0;background:white}summary{cursor:pointer;font-weight:700}summary span{font-size:13px;color:var(--muted);font-weight:450;margin-left:12px}.episode>summary{font-size:18px}.episode .table-wrap{max-height:640px}.episode code{overflow-wrap:anywhere}code,pre{font:13px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace}code{background:#eef3f6;padding:2px 5px;border-radius:4px}pre{background:#143344;color:#f1f7fb;padding:20px;border-radius:10px;overflow:auto}.filter{display:flex;gap:12px;align-items:center;margin:22px 0}.filter select{font:inherit;border:1px solid #9bb7c4;border-radius:6px;padding:8px 12px;background:white;color:var(--ink)}footer{border-top:1px solid var(--line);margin-top:45px;padding-top:18px;font-size:13px;color:var(--muted)}[hidden]{display:none!important}@media(max-width:700px){main{padding:24px 16px 45px}.stats{grid-template-columns:1fr 1fr;gap:9px}.stat{padding:13px}.stat strong{font-size:27px}.lede{font-size:18px}h2{font-size:24px}summary span{display:block;margin:3px 0}th,td{padding:9px}figure{margin-left:-6px;margin-right:-6px}}@media print{main{max-width:none;padding:0}.filter{display:none}details{break-inside:avoid}.table-wrap{overflow:visible;max-height:none!important}figure{break-inside:avoid}}
</style></head><body><main><header><div class="eyebrow">Anticipatory agents · V0.6 · Recorded pilot</div><h1>The agent has to carry out its own plans.</h1><p class="lede">A real historical demand series, mandatory jobs, overlapping deadlines and a command queue make it possible to distinguish a bad world model, a bad model of execution, and a plan that has not been repaired.</p></header>'''
    html += f'<div class="stats"><div class="stat"><strong>6</strong><span>fresh controller contexts</span></div><div class="stat"><strong>24 h</strong><span>one common source day</span></div><div class="stat"><strong>{no_misses}/6</strong><span>LLM episodes with all deadlines met and background served</span></div><div class="stat"><strong>331</strong><span>pre-live tests passed</span></div></div>'
    html += '<p>The LLM can author a forecast, investigate delivery receipts, revise its execution belief, and explicitly install a new schedule. The installed plan and already accepted commands persist until their own rules permit change. Every controller decision is retained and replays exactly.</p>'
    html += '<figure><img alt="Deadline shortfall for two LLM controllers and five conventional or privileged references in each of three situations" src="' + image_data(output / 'facility-results.png') + '"><figcaption>Deadline performance is shown separately from cost. A lower bill caused by unfinished work is not a success. The complete priority vector appears below.</figcaption></figure>'
    html += '<h2>Outcomes, with service first</h2><p>Compare background energy unserved, then work unfinished at deadlines, then late-backlog area, then end backlog. Adjusted energy cost decides only after those service measures. Values within 1e-6 of zero display as zero; the source preserves full precision.</p><div class="filter"><label for="scenario">Inspect a situation</label><select id="scenario"><option value="all">All situations</option><option value="clean">Unchanged facility</option><option value="demand">Higher background demand</option><option value="delay">Delayed command delivery</option></select></div>'
    html += result_tables
    html += '<div class="notice"><b>Comparison scope.</b> Ordinary controls permit 32 plan installations and 64 revisions; LLMs permit 8 and 8. The current-state reference (*) receives the true current delay and queue without inspection cost. Hindsight (**) receives future demand and all job releases, and removes delivery delay. It is an optimistic physical relaxation, not an exact optimum for the delayed system.</div>'
    html += '<h2>What changed, and did the replacement help?</h2>'
    html += f'<p>The LLMs made <b>{combined["world_model_changes"]} world-model changes</b> and <b>{combined["execution_model_changes"]} execution-model changes</b> across {combined["accepted_decisions"]} accepted and {combined["invalid_decisions"]} rejected decisions. A changed belief alone is not a repaired plan, and a new plan is not automatically a better one.</p>'
    html += f'<p>For {combined["nonempty_local_plan_branches"]} nonempty local intervals, the evaluator compared the actual model-dependent replan with retaining the installed plan and rebuilding from its prior models. These counts use the complete service-first score.</p>'
    html += table(["Alternative to actual replacement", "Actual better", "Tie", "Actual worse"], branch_rows)
    html += '<p class="subtle">These are fixed-interval endpoint comparisons ending at the next factual replan or episode end. At an early cutoff, backlog includes work not yet due; a lower endpoint score can indicate earlier service without proving a later deadline benefit. Retaining an old plan can also omit newly released jobs, while the prior-model replan includes the same currently released jobs. The same physical start, accepted queue, inspection evidence and future inputs are retained. Later LLM choices are not regenerated. A public pending pulse plus FIFO can induce the same pipeline under delay beliefs 0 and 1, so the delay declaration itself can be redundant for a particular plan.</p>'
    html += '<h3>A correction with a final task consequence</h3><p>In the first higher-demand run, the controller reached hour 19 with an empty battery and limited time before the last job deadline. It added a conservative evening allowance and explicitly rebuilt the schedule:</p><pre>' + escape(examples['demand_expression']) + '</pre>'
    html += f'<p>Against a replan using its previous model at the same physical state, this avoided <b>{examples["avoided_deadline_shortfall_kwh"]:.6f} kWh</b> of final deadline shortfall for <b>{examples["additional_adjusted_cost"]:.6f}</b> additional adjusted cost. This comparison runs to hour 24. The new floor is a control allowance, not a newly validated estimate of mean demand.</p>'
    html += '<h3>A belief change whose immediate effect was redundant</h3><p>In the first delayed-command run, receipts showed that commands accepted at hours 6 and 7 arrived at 7 and 8, with another pulse pending. The controller changed its execution belief and replanned at hour 9. Yet the prior-model replan, given the same pending evidence, produced an identical schedule. Inspection and FIFO already supplied that timing constraint.</p>'
    html += f'<p>At hour 10 it adopted a different world forecast and added the newly released job to a replacement plan. Compared with replanning using the prior forecast while retaining the same released jobs and execution model, the new forecast reduced adjusted cost by <b>{examples["delay_hour10_forecast_cost_reduction"]:.6f}</b> over the remaining episode, with deadlines met in both branches. Retaining the old plan would omit the new job entirely; that seven-kWh service difference is not an isolated forecast-model effect.</p><p class="subtle">These are descriptive examples from the first registered replicates, not additional independent experiments.</p>'
    html += '<figure><img alt="Observed demand and installed-plan forecasts beside job progress for the first registered LLM replicate in each situation" src="' + image_data(output / 'facility-trajectories.png') + '"><figcaption>The first registered replicate in each situation was chosen for these traces before outcomes. Forecasts are the original predictions of the installed plan. Later model revisions are not substituted into the past.</figcaption></figure>'
    html += '<h2>Inspect the six decision histories</h2><p>Each episode includes actual job outcomes, receipt evidence, submitted rationales, predictions made before action, and local plan branches. The situation selector also filters these panels.</p>' + panels
    html += '<h2>What “self” means in this implementation</h2><p>The agent owns its world model, execution model, memory, numerical planner, installed plan and command adapter. Its self-representation identifies that same agent and references the models and plan it contains. The physical facility and arriving jobs form the environment. This makes the self-reference finite: it is a graph of owned representations, including a reference to itself.</p><p>The execution model is fallible. Ordinary telemetry shows issued commands and physical results; a paid inspection exposes recent delivery receipts and pending acceptances. The planner uses the agent’s inferred pipeline, not the private true queue. Revising a model never silently changes a plan. A formula that becomes computationally invalid remains observable and can be corrected explicitly.</p>'
    html += '<h2>Task and experimental limits</h2>'
    html += table(["Job", "Release", "Deadline", "Work", "Shared resource"], [["A", 0, 8, "5 kWh", "1 kW across all jobs"], ["B", 4, 14, "6 kWh", "1 kW across all jobs"], ["C", 10, 22, "7 kWh", "1 kW across all jobs"]])
    html += '<p>The battery holds 4 kWh and starts at 2 kWh, with 1 kW power and 95% efficiency each way. Hard grid capacity is 1.8 kW. Background demand has priority over jobs and charging. Deadline deficits remain recorded after late completion. The economic score subtracts 0.171 × (final battery charge − initial charge) from gross cost; there is no hard final-charge target.</p><p>The baseline demand is historical data from the first named series of the <a href="https://zenodo.org/records/4656140">Electricity Hourly Dataset</a>. The new period uses source rows [1008,1032), following the elapsed prefix [0,1008). Scale comes only from the first 168 source observations. Jobs, prices, limits and interventions are simulated. Demand intervention adds 0.6 kWh each hour from hour 6; execution intervention changes newly accepted pulses from immediate to one-hour readiness at hour 6. Those facts were hidden from controllers.</p><p>There is one exogenous day and two fresh reasoning trajectories per situation. Generation seeds are uncontrolled; underlying model version, token usage and pure inference latency were not independently measured. The shared-filesystem boundary is a protocol rule, not a hardened sandbox. Conventional controls have larger computation budgets. The experiment does not isolate the self-reference pointer, establish consciousness, or demonstrate general superiority of LLM control.</p>'
    html += '<h2>Reproduce and inspect</h2><p>The source archive contains the frozen design, source/data hashes, raw decisions, public packets, private evaluator records, all conventional runs, both figures, tests and the exact preceding V0.5 release. Replay verifies the recorded choices; it does not repeat fresh LLM inference.</p><pre>python3 -m pip install -r requirements-facility.txt\npython3 -m anticipatory_agents.experiment_facility --output reproduced-facility\npython3 scripts/plot_facility_results.py --output reproduced-facility\npython3 -m anticipatory_agents.facility_report --output reproduced-facility\npython3 scripts/validate_facility_release.py</pre><p class="subtle">Use the pinned numerical dependencies for exact replay. Full mechanics: docs/V06_METHOD.md. Pre-live audit: docs/V06_PRELIVE_AUDIT.md. The audit found and verified fixes for a recoverability blocker and revision-attribution error before the runtime freeze.</p>'
    html += '<footer>V0.6 · Recorded facility experiment · One demand day, six fresh LLM contexts, fifteen control/reference runs. Standalone report: images and presentation are embedded; the source archive holds complete machine-readable evidence.</footer></main><script>document.getElementById("scenario").addEventListener("change",function(){const selected=this.value;document.querySelectorAll("[data-scenario]").forEach(function(panel){panel.hidden=selected!=="all"&&panel.dataset.scenario!==selected;});});</script></body></html>'
    path = output / "facility-models-report.html"
    path.write_text(html, encoding="utf-8")
    (output / "FINDINGS.md").write_text(findings(baselines, live, combined), encoding="utf-8")
    return {"report": str(path), "findings": str(output / "FINDINGS.md")}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results-facility")
    args = parser.parse_args()
    print(json.dumps(render(args.output), indent=2))
