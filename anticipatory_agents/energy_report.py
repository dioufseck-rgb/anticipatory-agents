"""Self-contained, script-free HTML evidence report for the energy pilot."""

import html
import json
import base64
import hashlib
from pathlib import Path


def esc(value):
    return html.escape(str(value))


def number(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}"


def table(headers, rows):
    head = "".join(f"<th scope='col'>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in row) + "</tr>" for row in rows)
    return f"<div class='table-wrap'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def code(value):
    return "<pre>" + esc(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)) + "</pre>"


def render(path, data):
    p = data["metrics"]
    chunks = ["""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>V0.4 · Real demand and reflective model management</title>
<style>
:root{--ink:#17313e;--muted:#536c77;--line:#d5e0e4;--teal:#086b67;--paper:#f4f7f8;--amber:#8a560b}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.65 system-ui,-apple-system,Segoe UI,sans-serif}main{max-width:1120px;margin:auto;padding:44px 28px 64px}h1{font-size:clamp(32px,4vw,50px);line-height:1.12;letter-spacing:-.03em;max-width:900px;margin:12px 0 20px}h2{font-size:26px;line-height:1.25;margin:0 0 16px}h3{font-size:19px;margin:24px 0 8px}.eyebrow{text-transform:uppercase;letter-spacing:.14em;font-weight:750;font-size:12px;color:var(--teal)}.lead{font-size:20px;color:var(--muted);max-width:920px}.section{margin-top:28px;background:#fff;border:1px solid var(--line);border-radius:10px;padding:28px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:26px}.stat{border:1px solid var(--line);border-radius:9px;padding:19px;background:white}.stat strong{font-size:33px;color:var(--teal);display:block;line-height:1.15}.stat span{font-size:14px}.columns{display:grid;grid-template-columns:1fr 1fr;gap:25px}.note{border-left:4px solid #b07b32;background:#fff8eb;padding:14px 18px;margin:20px 0}.small{font-size:13px;color:var(--muted)}.table-wrap{overflow-x:auto;margin:16px 0}table{border-collapse:collapse;width:100%;font-size:14px}th{text-align:left;background:#edf4f4;white-space:normal}th,td{padding:9px 11px;border-bottom:1px solid var(--line);vertical-align:top}pre{font:12px/1.55 ui-monospace,Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#f0f4f6;border-radius:7px;padding:16px}code{font:13px ui-monospace,Consolas,monospace;overflow-wrap:anywhere}details{border-top:1px solid var(--line);padding:12px 0}summary{cursor:pointer;font-weight:650}.pill{display:inline-block;background:#e8f2f1;color:#155b59;border-radius:20px;padding:4px 10px;font-size:13px;margin:0 6px 6px 0}.rationale{color:var(--muted);margin-top:8px}a{color:#076e72}ul{padding-left:22px}li{margin:8px 0}.footer{font-size:13px;color:var(--muted);margin-top:25px}@media(max-width:760px){main{padding:24px 14px}.section{padding:20px}.stats{grid-template-columns:1fr 1fr}.columns{grid-template-columns:1fr}}
</style></head><body><main>
<div class="eyebrow">Anticipatory agents · V0.4 · Recorded experiment</div>
<h1>Real demand. A small battery.<br>An agent managing its own models.</h1>
<p class="lead">The LLM chooses forecasting formulas, investigates their evidence, and directs a shared numerical planner. This report shows what happened when its retained validation assessment was correct or stale.</p>
<div class="note"><strong>Scope:</strong> an implemented experiment and four illustrative live trajectories. The self-reference structure is supplied. This is not evidence of subjective experience or a statistically established benefit of self-modeling.</div>
"""]
    chunks.append("<div class='stats'>" + "".join(
        f"<div class='stat'><strong>{esc(value)}</strong><span>{esc(label)}</span></div>"
        for value,label in ((p["episodes"],"live LLM episodes"),(p["accepted_decisions"],"accepted decisions"),
                            (p["distinct_trace_hours"],"distinct hours of real demand"),(p["authored_models"],"authored model records across runs"))) + "</div>")
    assets = Path(__file__).resolve().parents[1] / "assets/v0.4"
    if (assets / "energy-pilot.json").exists() and (assets / "energy-pilot.png").exists():
        metadata = json.loads((assets / "energy-pilot.json").read_text())
        fingerprint = hashlib.sha256(json.dumps({"baselines_7days":data["baselines_7days"],"live_pilot":data["live_pilot"]},sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
        if metadata["input_sha256"] == fingerprint:
            encoded = base64.b64encode((assets / "energy-pilot.png").read_bytes()).decode()
            chunks.append("<section class='section'><h2>Outcomes and an actual trajectory</h2><img style='display:block;width:100%;height:auto' alt='Seven-day operating objectives for all methods, followed by actual versus predicted demand and battery charge for the reflective stale-evidence episode.' src='data:image/png;base64,"+encoded+"'><p class='small'>Figure inputs are checked against the report records before embedding. The lower panels show the prespecified reflective/stale condition, not an average of the pilot.</p></section>")
    chunks.append("""<section class="section"><h2>What we kept small</h2><div class="columns">
<div><h3>The external input is real</h3><p>One fixed client series from the Monash Electricity Hourly Dataset supplies the observed demand pattern. The first seven days establish a fixed virtual-site scale. Every validation origin and evaluation day comes after that calibration period.</p><p>The agent starts with 21 days of observations and receives one further day only after committing its schedule.</p></div>
<div><h3>The controlled system is explicit</h3><p>One 4 kWh battery, a 1 kW charge/discharge limit, known efficiencies and a declared tariff. The grid serves all remaining demand. Imports above a soft limit cost more; there are no outages, exports, solar panels or equipment failures.</p><p>The physical simulator is independent of the agent's forecast.</p></div></div>
<p><strong>Flow:</strong> elapsed observations → chosen demand model → 24-hour numerical schedule → battery execution against newly revealed demand → recorded errors, costs and model assessment.</p>
<p class="small">Battery charge follows B(next) = B(now) + 0.95 × AC charge − AC discharge / 0.95. The shared executor clips infeasible requests and records both requested and executed actions.</p></section>""")
    assumptions = [("Battery", "4 kWh capacity; 1 kW power; 2 kWh initial charge"),
                   ("Terminal requirement", "At least 2 kWh at the end of each day; actual charge carries forward"),
                   ("Tariff", "0.10 per kWh at hours 0–5; 0.30 at 17–20; 0.18 otherwise"),
                   ("Soft import limit", "1.2 kW; extra 0.75 cost units per kWh above the limit"),
                   ("Throughput", "0.01 cost units per AC kWh charged or discharged"),
                   ("Terminal credit", "0.171 × (final stored energy − initial 2 kWh)"),
                   ("Cognitive budget", "Three audit/analyze actions per seven-day episode"),
                   ("Forecasting language", "Bounded formulas over supplied lag, mean, median, trend and calendar features")]
    chunks.append("<section class='section'><h2>Declared assumptions</h2>" + table(("Component","Assumption"),assumptions) +
                  "<p class='small'>All prices are experimental cost units. Terminal credit is an inventory valuation convention, not a sale receipt. Analysis units are a budget, not measured token cost. The source demand values are explicitly rescaled; these are not claimed to be the original site's physical kWh.</p></section>")
    chunks.append("<section class='section'><h2>The same seven days</h2><p>Lower adjusted objective is better. All methods see the same demand period and start with the same battery charge. The perfect-forecast row intentionally receives future demand and serves only as a reference.</p>")
    rows = []
    for row in data["baselines_7days"]:
        s = row["summary"]
        rows.append((row["label"],number(s["adjusted_objective"]),number(s["total_cost"]),number(s["forecast_mae"]),number(s["end_soc_kwh"])))
    for item in data["live_pilot"]:
        s = item["evaluation"]
        rows.append((f"LLM · {item['representation']} · {item['assessment_condition']}",number(s["adjusted_objective"]),number(s["total_cost"]),number(s["forecast_mae"]),number(s["end_soc_kwh"])))
    chunks.append(table(("Method","Adjusted objective","Gross cost","Forecast MAE","Final charge kWh"),rows))
    for paragraph in data.get("interpretation", []):
        chunks.append("<p>"+esc(paragraph)+"</p>")
    chunks.append("<p class='small'>The adaptive scripted baseline performs a six-formula rolling validation every day. Its analysis allowance is larger than the LLM pilot's three operations, so this is a performance reference, not a budget-matched causal comparison.</p></section>")
    chunks.append("""<section class="section"><h2>What the self-model adds to the interface</h2>
<p>Both LLM conditions receive the active formula, resources, fallible assessment and chronological records. The reflective condition additionally receives an explicit index linking the agent to its models, memory, controller, evidence claims, plan dependencies and itself. Removing that index makes the paired initial public packets identical apart from their identifiers.</p>
<p>The stale condition starts with the same active predictor and the same real validation artifacts, but its retained confidence record cites the validation of the previous predictor. Audit reveals the actual artifact identities. The runtime does not repair the claim automatically.</p>
<div class="note">Correct evidence association means the stated metric belongs to the stated model. It does not guarantee that the model will remain reliable. Also, every operating schedule is regenerated by the common planner; this build does not test whether the LLM notices that an old plan needs invalidating.</div></section>""")
    for item in data["live_pilot"]:
        ep = item["public_episode"]
        s = item["evaluation"]
        chunks.append(f"<section class='section' id='{esc(item['session'])}'><div class='eyebrow'>{esc(item['session'])}</div><h2>{esc(item['representation'].capitalize())} · {esc(item['assessment_condition'])} evidence association</h2>")
        pills = (f"Analysis {s['analysis_operations']}/3",f"Model changes {s['model_changes']}",f"Assessment changes {s['assessment_changes']}",
                 f"Invalid decisions {s['invalid_decisions']}",f"Exact replay {'yes' if item['replay']['matched'] else 'no'}")
        chunks.append("<div>"+"".join(f"<span class='pill'>{esc(x)}</span>" for x in pills)+"</div>")
        authored = [m for m in ep["models"] if m["author"] == "LLM proposal"]
        chunks.append("<h3>Formulas the LLM authored</h3>"+("<ul>"+"".join(f"<li><code>{esc(m['expression'])}</code> · {esc(m['id'])}</li>" for m in authored)+"</ul>" if authored else "<p>No new formula was authored in this episode.</p>"))
        final_status = ep["events"][-1]["assessment_after"]["status"]
        status_text = "Uncertain; no positive validation claim" if final_status == "uncertain" else f"Validated; artifact association correct: {s['final_assessment_grounded']}"
        chunks.append(f"<p>Days using an unsupported claim of validation: <strong>{esc(s['unsupported_assessment_days'])}</strong> (zero-based). Final assessment: <strong>{esc(status_text)}</strong>. An explicitly uncertain assessment is not an unsupported confidence claim.</p>")
        chunks.append(table(("Day","Expression","Planning margin","Forecast MAE","Actual cost","Final charge"),
            [(d["day_index"]+1,d["expression"],number(d["planning_margin"]),number(d["mae"]),number(d["outcome"]["total_cost"]),number(d["outcome"]["end_soc_kwh"])) for d in ep["daily"]]))
        chunks.append("<h3>Inspect the actual decisions</h3>")
        for event in ep["events"]:
            decision = event["decision"]
            chunks.append(f"<details><summary>Decision {event['decision_index']+1} · {esc(decision['action'])} · {esc(event['model_before'])} → {esc(event['model_after'])}</summary><p class='rationale'>{esc(decision['rationale'])}</p>")
            chunks.append("<p><strong>Assessment before and after</strong></p>"+code({"before":event["assessment_before"],"after":event["assessment_after"]}))
            if decision["action"] == "operate":
                day = event["result"]["day"]
                hourly = day["outcome"]["hourly"]
                chunks.append(table(("Hour","Forecast kWh","Actual kWh","Grid kWh","Battery kWh","Step cost"),
                    [(r["hour"],number(day["forecast_kwh"][i]),number(r["load_kwh"]),number(r["grid_import_kwh"]),number(r["soc_after"]),number(r["total_cost"])) for i,r in enumerate(hourly)]))
            else:
                chunks.append("<p><strong>Returned evidence</strong></p>"+code(event["result"]))
            chunks.append("<details><summary>Complete decision JSON</summary>"+code(decision)+"</details></details>")
        chunks.append("<h3>Prospective predictions about its own update</h3>"+(code(ep["anticipations"]) if ep["anticipations"] else "<p>No structured conditional prediction was recorded.</p>"))
        chunks.append("</section>")
    chunks.append("<section class='section'><h2>Fourteen-day numerical comparison</h2><p>This window includes the seven-day live pilot period. These are deterministic comparisons on a longer stretch of the same trace, not additional independent live episodes.</p>")
    chunks.append(table(("Method","Adjusted objective","Gross cost","Forecast MAE","Final charge kWh"),
        [(r["label"],number(r["summary"]["adjusted_objective"]),number(r["summary"]["total_cost"]),number(r["summary"]["forecast_mae"]),number(r["summary"]["end_soc_kwh"])) for r in data["baselines_14days"]]))
    chunks.append("</section>")
    chunks.append("""<section class="section"><h2>Limits and reproduction</h2><ul>
<li>One live trajectory per condition cannot establish a reliable average benefit of an explicit self-model. History-only controllers can also reason about their own models.</li>
<li>The LLM authors formulas over a supplied vocabulary. It does not invent arbitrary sensors or rewrite its learning algorithm.</li>
<li>The perfect-forecast run uses the same daily, discretized planner. It is not a global optimum over all policies or horizons.</li>
<li>Exact replay checks the recorded requests, original response bytes, decisions and resulting states. It does not repeat fresh LLM inference.</li>
<li>Token usage and pure inference latency were not exposed. The optional provider adapter was tested with offline mocks.</li>
<li>Public/private separation is a protocol in a shared filesystem. Public historical data cannot establish absence of pretraining exposure.</li>
<li>The runtime was frozen after engineering and exploratory numerical checks, before the live pilot. This was not a preregistration preceding all development.</li></ul>
<pre>python3 -m unittest discover -s tests -q
python3 -m anticipatory_agents --experiment energy --output results-v0.4-replay</pre>
<p>The source archive includes all live requests, raw responses, validation artifacts, evaluator records, exact replay inputs, data provenance and prior releases.</p></section>
<section class="section"><h2>Source and attribution</h2><p>Godahewa, Bergmeir, Webb, Hyndman and Montero-Manso, <a href="https://zenodo.org/records/4656140">Electricity Hourly Dataset</a>, Monash Time Series Forecasting Repository, DOI 10.5281/zenodo.4656140. CC BY 4.0. Derived from Trindade's UCI electricity dataset through the cited hourly aggregation.</p><p>The original numerical values and exact source excerpt are retained. The experiment declares its normalization to a virtual site rather than asserting uncertain physical units for the publisher's aggregated values.</p></section>
<p class="footer">Anticipatory agents · V0.4 · Self-contained HTML; no scripts, network requests or external assets. Links open only when selected.</p>
</main></body></html>""")
    Path(path).write_text("\n".join(chunks), encoding="utf-8")
