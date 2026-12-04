"""Self-contained, accessible HTML research report; no runtime dependencies."""

from __future__ import annotations

import base64
from html import escape
import json
from pathlib import Path

from .decision_agent import digest


ROOT = Path(__file__).resolve().parents[1]


def e(value):
    return escape(str(value))


def f(value, digits=4):
    return "—" if value is None else f"{value:.{digits}f}"


def table(headers, rows, caption=None):
    head = "".join(f"<th scope='col'>{e(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    cap = f"<caption>{e(caption)}</caption>" if caption else ""
    return f"<div class='table-scroll'><table>{cap}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def _figure(baselines, live):
    asset = ROOT / "assets/v0.5/decision-evidence.png"
    metadata = asset.with_suffix(".json")
    if not asset.exists() or not metadata.exists():
        return ""
    expected = digest({"baselines": baselines, "live": live})
    if json.loads(metadata.read_text()).get("input_sha256") != expected:
        return ""
    payload = base64.b64encode(asset.read_bytes()).decode("ascii")
    return ("<figure><img alt='Operating objectives for all conventional and live controllers, and forecast accuracy versus operating cost on the same reserved week' "
            f"src='data:image/png;base64,{payload}'><figcaption>All scores use the same 168 observed hours. Colors distinguish evidence conditions and conventional controls; the perfect-forecast reference has privileged future information. Each live dot is one fresh controller context on the same environment.</figcaption></figure>")


def _episode(record):
    s = record["summary"]
    name = record["session"].split("/")[-1]
    days = record["episode"]["daily"]
    daily = table(["Day", "Formula", "MAE", "Gross cost", "End SoC", "Declared metric", "Assessment"], [
        [str(d["day_index"] + 1), f"<code>{e(d['expression'])}</code>", f(d["mae"]), f(d["outcome"]["total_cost"]),
         f(d["outcome"]["end_soc_kwh"], 3), e(d["criterion_used"]["selection_metric"]), e(d["assessment_used"]["status"])]
        for d in days])
    decisions = []
    for event in record["episode"]["events"]:
        decision = event["decision"]
        action = decision["action"]
        if action == "analyze":
            q = event["result"]["evaluation"]
            delta = q["comparison"]
            evidence = (f"<p>Compared <code>{e(q['candidate']['expression'])}</code> with "
                        f"<code>{e(q['incumbent']['expression'])}</code> on rows "
                        f"[{q['candidate']['origin_start']},{q['candidate']['validation_end_index_exclusive']}). "
                        f"MAE delta: <strong>{f(delta['mae_delta'],6)}</strong>. ")
            evidence += (f"Operating-objective delta: <strong>{f(delta['adjusted_objective_delta'],6)}</strong>." if "adjusted_objective_delta" in delta else
                         "Historical counterfactual costs were withheld from this controller.")
            evidence += "</p>"
        elif action == "operate":
            d = event["result"]["day"]
            evidence = f"<p>Deployed <code>{e(d['expression'])}</code>; observed day {d['day_index']+1} cost {f(d['outcome']['total_cost'])} and MAE {f(d['mae'])}.</p>"
        else:
            evidence = "<p>Inspected saved evidence and artifact associations without advancing world time.</p>"
        updates = ""
        if "criterion_update" in decision:
            c = decision["criterion_update"]
            updates += f"<p><strong>Declared evaluation criterion:</strong> {e(c['selection_metric'])} ({e(c['status'])}). {e(c['reason'])}</p>"
        if "assessment_update" in decision:
            a = decision["assessment_update"]
            updates += f"<p><strong>Model assessment:</strong> {e(a['status'])}. {e(a['reason'])}</p>"
        if "anticipation" in decision:
            updates += f"<p><strong>Prospective self-update prediction:</strong> <code>{e(json.dumps(decision['anticipation'],sort_keys=True))}</code></p>"
        decisions.append(f"<li><h4>Decision {event['decision_index']+1}: {e(action)}</h4><p>{e(decision['rationale'])}</p>{evidence}{updates}</li>")
    final_criterion = s["final_evaluation_criterion"]
    return (f"<details class='episode' id='{e(name)}'><summary>{e(name)} · {e(record['evidence_mode'])} evidence · objective {f(s['adjusted_objective'])}</summary>"
            f"<p>Gross cost {f(s['total_cost'])}; terminal credit {f(s['terminal_credit'])}; final stored energy {f(s['end_soc_kwh'],3)}kWh. "
            f"Historical validation plans: {s['validation_planner_calls']}; diagnostics: {s['analysis_operations']}; model changes: {s['model_changes']}.</p>"
            f"<p>Final declared procedure: <strong>{e(final_criterion['selection_metric'])}</strong>, {e(final_criterion['status'])}. {e(final_criterion['reason'])}</p>"
            f"{daily}<h3>Submitted decision trace</h3><ol class='trace'>{''.join(decisions)}</ol>"
            f"<p>Replay matched: {record['replay']['matched']}. Unsupported positive validation-citation days: {e(s['unsupported_assessment_days'])}. "
            f"Conditional prediction outcomes: <code>{e(json.dumps(s['anticipations'],sort_keys=True))}</code>.</p></details>")


def render(plan, baselines, live, summary):
    arms = summary["arms"]
    pct = summary["decision_mean_cost_reduction_percent"]
    comparison_word = "lower" if pct >= 0 else "higher"
    baseline_pct = summary["scripted_cost_reduction_percent"]
    baseline_word = "lower" if baseline_pct >= 0 else "higher"
    arm_table = table(["Live evidence condition", "Contexts", "Mean objective", "Median", "Range", "Mean forecast MAE", "Final cost criterion"], [
        ["Forecast error only", "3", f(arms["mae"]["mean_objective"],6), f(arms["mae"]["median_objective"],6), f"{f(arms['mae']['min_objective'])}–{f(arms['mae']['max_objective'])}", f(arms["mae"]["mean_forecast_mae"],6), str(arms["mae"]["final_cost_criterion_count"])],
        ["Forecast error + decision cost", "3", f(arms["decision"]["mean_objective"],6), f(arms["decision"]["median_objective"],6), f"{f(arms['decision']['min_objective'])}–{f(arms['decision']['max_objective'])}", f(arms["decision"]["mean_forecast_mae"],6), str(arms["decision"]["final_cost_criterion_count"])],
    ], "Descriptive live results; lower objective and MAE are better, and the final column counts declared criteria rather than proven reasoning mechanisms.")
    live_table = table(["Episode", "Evidence", "Gross cost", "Terminal credit", "Adjusted objective", "MAE", "End SoC"], [
        [f"<a href='#{e(r['session'].split('/')[-1])}'>{e(r['session'].split('/')[-1])}</a>", e(r["evidence_mode"]),
         f(r["summary"]["total_cost"],6), f(r["summary"]["terminal_credit"],6), f(r["summary"]["adjusted_objective"],6),
         f(r["summary"]["forecast_mae"],6), f(r["summary"]["end_soc_kwh"],3)] for r in live])
    base_table = table(["Conventional comparison", "Gross cost", "Adjusted objective", "Forecast MAE", "End SoC", "Historical plans"], [
        [e(r["label"]), f(r["summary"]["total_cost"],6), f(r["summary"]["adjusted_objective"],6), f(r["summary"]["forecast_mae"],6),
         f(r["summary"]["end_soc_kwh"],3), str(r["summary"]["historical_planner_calls"])] for r in baselines])
    conflict_rows = [
        [e(c["session"].split("/")[-1]), f"<code>{e(c['candidate'])}</code><br>vs <code>{e(c['incumbent'])}</code>",
         f"[{c['window'][0]},{c['window'][1]})", f(c["mae_delta"],6), f(c["adjusted_objective_delta"],6),
         f"<code>{e(c['next_selected_expression'])}</code>", "Yes" if c["cost_was_visible_to_controller"] else "No"]
        for c in summary["historical_ranking_conflicts"]]
    conflicts = table(["Episode", "Candidate / incumbent", "Historical rows", "MAE delta", "Cost delta", "Next model", "Cost visible"], conflict_rows) if conflict_rows else "<p>No material ranking conflicts occurred in the submitted candidate comparisons.</p>"
    hashes = table(["Frozen file", "SHA-256"], [[e(k), f"<code class='hash'>{e(v)}</code>"] for k, v in plan["source_sha256"].items()])
    figure = _figure(baselines, live)
    baseline_limit = (f"<p><strong>The fixed seven-day-mean forecast scores better than every live agent under the declared terminal adjustment.</strong> "
                      f"The best live score is {f(summary['best_live']['adjusted_objective'],6)}; the best causal conventional score is "
                      f"{f(summary['best_causal_baseline']['adjusted_objective'],6)} ({e(summary['best_causal_baseline']['strategy'])}). "
                      "Gross-cost rankings can differ because final stored energy differs; this is why both cost and inventory are shown.</p>"
                      if summary["all_live_objectives_above_fixed_mean7"] else "")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="V0.5 experiment: can an LLM agent revise its model evaluation procedure using historical battery operating cost?">
<title>V0.5 · Judging models by their decisions</title>
<style>
:root{{--ink:#172638;--muted:#506174;--blue:#215e9b;--teal:#087c75;--line:#d6dfe8;--paper:#fff;--bg:#f0f4f8}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);font:16px/1.6 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--ink)}}
main{{max-width:1200px;margin:auto;padding:48px 36px 80px;background:var(--paper)}}h1{{font-size:clamp(30px,4vw,48px);line-height:1.12;letter-spacing:-.025em;max-width:900px;margin:12px 0 20px}}
h2{{font-size:26px;margin:40px 0 12px;border-top:1px solid var(--line);padding-top:26px}}h3{{font-size:20px;margin:26px 0 10px}}h4{{font-size:17px;margin:12px 0 4px}}
p{{max-width:1000px;margin:12px 0}}a{{color:var(--blue)}}.eyebrow{{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--teal);font-weight:700}}
.lead{{font-size:21px;line-height:1.5;max-width:1000px}}.scope{{padding:16px 20px;border-left:4px solid var(--blue);background:#edf4fb;color:#213f5d}}
.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:26px 0}}.card{{padding:16px;border:1px solid var(--line);border-radius:8px}}.card strong{{display:block;font-size:29px;color:var(--blue)}}.card span{{font-size:13px;color:var(--muted)}}
.table-scroll{{overflow:auto;margin:20px 0}}table{{border-collapse:collapse;width:100%;font-size:14px;line-height:1.45}}caption{{text-align:left;color:var(--muted);font-size:13px;margin-bottom:10px}}th,td{{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}}th{{font-weight:650;background:#edf2f7;white-space:nowrap}}tbody tr:nth-child(even){{background:#f8fafc}}
code{{font:13px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;overflow-wrap:anywhere}}.hash{{font-size:11px}}.muted,figcaption{{color:var(--muted);font-size:14px}}
figure{{margin:28px 0}}figure img{{width:100%;height:auto;border:1px solid var(--line)}}figcaption{{margin-top:10px}}.episode{{border:1px solid var(--line);border-radius:8px;margin:16px 0;padding:14px 18px}}summary{{cursor:pointer;font-weight:650;font-size:17px}}
.trace{{padding-left:24px}}.trace>li{{padding:6px 0 16px;border-bottom:1px solid var(--line)}}.trace p{{font-size:14px}}.twocol{{display:grid;grid-template-columns:1fr 1fr;gap:28px}}
footer{{margin-top:50px;padding-top:20px;border-top:1px solid var(--line);font-size:13px;color:var(--muted)}}
@media(max-width:750px){{main{{padding:28px 16px}}.cards{{grid-template-columns:1fr 1fr}}.twocol{{grid-template-columns:1fr}}th,td{{padding:8px}}}}
@media print{{body{{background:white}}main{{max-width:none;padding:0}}.table-scroll{{overflow:visible}}details{{break-inside:avoid}}h2{{break-after:avoid}}a{{color:inherit}}}}
</style></head><body><main>
<header><div class="eyebrow">Anticipatory agents · V0.5 · Research pilot</div>
<h1>Judging models by the decisions they produce</h1>
<p class="lead">With historical operating-cost evidence, the live agents' mean objective was <strong>{abs(pct):.2f}% {comparison_word}</strong> than with forecast-error evidence alone. The physical task stayed fixed.</p>
<p class="scope">This is a descriptive comparison of three fresh LLM contexts per condition on one reserved week. The mean difference is small; the median and individual results qualify it. The experiment tests access to decision-relevant evidence and does not establish a general advantage, isolate the self-model architecture, or demonstrate subjective consciousness.</p>
<div class="cards"><div class="card"><strong>168</strong><span>distinct prospective hours</span></div><div class="card"><strong>6</strong><span>fresh live controller contexts</span></div><div class="card"><strong>{summary['accepted_decisions']}</strong><span>accepted sequential decisions</span></div><div class="card"><strong>{summary['selection_metric_changes']}</strong><span>declared metric changes</span></div></div></header>
<section id="results"><h2>1. Prospective results</h2>{arm_table}{live_table}
<p>Cost units are arbitrary simulation units. Forecast MAE uses normalized virtual-site kWh. Each episode begins with2 kWh; the accounting adjustment credits final inventory at 0.171 units per additional stored kWh. Gross cost, credit and final charge are shown separately because they can differ.</p>
{figure}</section>
<section id="baselines"><h2>2. Conventional selectors and controls</h2>{base_table}{baseline_limit}
<p>The six-candidate cost selector's objective was <strong>{abs(baseline_pct):.2f}% {baseline_word}</strong> than the otherwise matched MAE selector. Both assess the same six formulas on the same seven elapsed days, compute the same full policy replay, and differ only in the metric used to rank candidates. They each compute 294 historical daily plans plus 7 execution plans over the prospective week.</p>
<p>The live agents have a different search opportunity: they can author formulas, but have only three diagnostic units. Every analyze computes fourteen historical daily plans, including the matched incumbent; initial evidence costs fourteen more. Audit reveals previously computed artifacts. Counted validation plans exclude packet previews, execution plans and LLM inference. The conventional selectors therefore have a larger validation workload.</p>
<p class="muted">The perfect-forecast reference intentionally sees future demand. It uses the same 24-hour state-grid planner, so it is a retrospective reference rather than a global or continuous-control optimum.</p></section>
<section id="mechanism"><h2>3. What the agent can now revise</h2>
<div class="twocol"><div><h3>Environment model</h3><p>The LLM authors numerical forecasting formulas using causal same-hour lags, rolling means, a median, a recent-level trend and calendar features. A common numerical planner converts each forecast into a battery schedule. The world executes that schedule and records every hourly energy balance and cost.</p></div>
<div><h3>Evaluation procedure inside the self-model</h3><p>A persistent <code>evaluation_criterion</code> states whether the agent currently prioritizes forecast MAE or operating objective, its uncertainty, its cited evidence and its reason. The finite self-index identifies this procedure alongside the active environment model, memory and controller. The agent chooses updates; the runtime neither chooses a winner nor repairs its beliefs.</p></div></div>
<p>All six agents begin with the same provisional MAE criterion and consistent assessment of the same lag24 model. Every episode has the explicit self-index. The intervention is the availability of historical counterfactual operating cost, alongside the forecast metrics both conditions receive. Both conditions retain actual cost feedback from their own completed operating days.</p>
<p>A <code>supported</code> criterion is the controller's claim: the runtime checks that evidence identifiers exist, not that they justify the criterion. A changed label alone does not demonstrate a useful change in reasoning. The deployed formulas and actual outcomes below supply the behavioral evidence.</p>
<p>Observed activity: {summary['model_changes']} changes of the selected model; {summary['authored_model_records']} authored model records representing {len(summary['distinct_authored_expressions'])} distinct formula strings; {summary['criterion_changes']} substantive criterion-record changes; {summary['assessment_changes']} substantive forecast-assessment changes; {summary['invalid_decisions']} invalid decisions; {summary['unsupported_assessment_days']} operating days with unsupported positive forecast-validation citations.</p></section>
<section id="conflicts"><h2>4. Where forecast accuracy and decision cost disagree</h2>
<p>All material conflicts in submitted candidate comparisons are listed. Deltas are candidate minus incumbent. Negative means the candidate did better on that historical metric; opposite signs indicate different rankings, after a 1e-9 numerical tolerance. Historical costs shown for forecast-only episodes were unavailable to those controllers and are reported here as evaluator analysis.</p>{conflicts}
<p>The next model may follow other diagnostics as well; the JSON records retain those intervening steps. Each comparison starts both counterfactual policies at2 kWh and then carries each policy's own actual charge through the seven historical days. It scores the entire forecast-plus-planner policy on matched history.</p></section>
<section id="episodes"><h2>5. Inspect all six live trajectories</h2>
<p>These are actual sequential LLM submissions with their recorded rationales, model choices and cognitive-record updates. The source archive includes exact response bytes, requests, timestamps, individual validation artifacts and hourly receipts. Expand an episode to inspect its decisions.</p>
{''.join(_episode(r) for r in live)}
<p>Conditional self-update predictions resolved as <code>{e(json.dumps(summary['anticipations'],sort_keys=True))}</code>. Fulfillment means the subsequent submitted choice matched the stated conditional prediction. It does not mean the model predicted a future cost improvement. Unactivated branches are not successes.</p></section>
<section id="methods"><h2>6. Frozen design and interpretation limits</h2>
<p>The design was frozen at <code>{e(plan['frozen_at_utc'])}</code>, after synthetic implementation checks and an information-boundary audit, before computing outcomes on rows[840,1008). These are the seven days previously reserved from V0.4. The first retrospective score window is rows[672,840); it advances as operating days become observed.</p>
<p>The observed source-calendar interval is <code>{e(plan['source_calendar_window'][0])}</code> through <code>{e(plan['source_calendar_window'][1])}</code>. Timestamps follow the publisher's naive local-calendar convention; they are not asserted to be UTC. The normalization was fixed from the first 168 observations and precedes every retrospective forecast origin.</p>
<p>There is one 4 kWh battery with1 kW AC power,95% charge/discharge efficiencies, initial and daily planned minimum terminal charge of 2 kWh, no export, and an assumed soft grid-import limit of 1.2 kW. All demand is served. Tariffs, penalties, site scale and terminal valuation are explicit assumptions; the demand shape is observed data. The planner and physical model are unchanged from V0.4, and the planning margin is fixed at 0.</p>
<p>A formula can be authored after the agent observes its validation history. Forecast features at each historical origin remain causal, but retrospective selection scores are not unbiased historical out-of-sample estimates. The subsequent seven operating days provide the prospective check. Better retrospective decisions may fail to transfer to the next day.</p>
<p>Three contexts per condition are not three independent environment weeks. The generations are not coupled by a common random seed, and no day-level significance test is used. The public panel is larger in the decision condition; equal evaluator work does not mean equal token cost. Pure inference latency and token usage were not measured.</p>
<p>Controllers were instructed to read only their own public files, use only the allowed diagnostics and choose each action themselves. This shared-filesystem boundary is not a hardened security sandbox. Source identity and future observations were withheld, but pretraining exposure to public historical data is unknown.</p>
<p>Every stored response and state transition replays exactly. Recorded replay is not fresh inference. A source hash binds the runtime used to the design freeze; the report and figure can be regenerated from the complete archive.</p>
<details><summary>Inspect the twelve frozen source and protocol hashes</summary>{hashes}</details></section>
<section id="provenance"><h2>7. Data and reproducibility</h2>
<p>Data: <a href="https://zenodo.org/records/4656140">Monash Electricity Hourly Dataset, DOI 10.5281/zenodo.4656140</a>, CC BY 4.0, published by Rakshitha Godahewa, Christoph Bergmeir, Geoff Webb, Rob Hyndman and Pablo Montero-Manso. The fixed excerpt is the first 42 chronological days of the first named series,T1. Upstream hourly aggregation is documented by the <a href="https://github.com/laiguokun/multivariate-time-series-data">dataset authors</a>; original measurements are credited to Artur Trindade.</p>
<p>Source units are described inconsistently upstream. The implementation preserves published source numbers and declares its rescaling: demand equals source value divided by the mean of the first 168 source values, giving a virtual-site calibration mean of1 kWh per hour. No demand interpolation, smoothing or synthetic replacement is used.</p>
<p>Trace SHA-256: <code class="hash">{e(plan['trace_sha256'])}</code>. The archive includes the source excerpt, provenance, tests, frozen plan, all six live sessions, conventional baselines, this report, figure-generation code and previous releases. Run <code>python3 -m anticipatory_agents --experiment decision --output verification-v0.5</code> to reproduce the reported computation and exact recorded replay. Run <code>python3 scripts/validate_release.py</code> for release validation.</p></section>
<footer>Anticipatory agents V0.5 · One real demand sequence, one virtual battery, explicit fallible self-records. This report contains no external scripts or fetched assets.</footer>
</main></body></html>"""
