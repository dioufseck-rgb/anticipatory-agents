"""Self-contained evidence reader for the reflective-agent experiment."""

import html
import json
from pathlib import Path


def render(path: Path, data: dict) -> None:
    summary = data["metrics"]["live_pilot"]
    baseline_rows = []
    for row in data["baselines"]:
        s = row["public_episode"]["summary"]
        baseline_rows.append("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in (
            row["trial_id"],row["mode"],"yes" if s["survived"] else "no",s["completed_work"],
            s["adopted_revisions"],s["diagnostic_actions"],
            "—" if s["mean_absolute_work_prediction_error"] is None else f"{s['mean_absolute_work_prediction_error']:.3f}")) + "</tr>")
    payload = json.dumps(data["live_pilot"], ensure_ascii=False, allow_nan=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    document = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reflective Agent · V0.3</title>
<style>
:root{--ink:#152c3a;--muted:#536876;--paper:#f5f7f8;--line:#d8e1e5;--teal:#096b69;--blue:#225c8c;--amber:#935a0a}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 system-ui,-apple-system,Segoe UI,sans-serif}main{max-width:1200px;margin:auto;padding:44px 28px 70px}.eyebrow{letter-spacing:.13em;text-transform:uppercase;color:var(--teal);font-size:12px;font-weight:750}h1{font-size:clamp(32px,4vw,54px);line-height:1.13;max-width:860px;margin:14px 0 20px;letter-spacing:-.035em}h2{font-size:26px;line-height:1.25;margin:0 0 15px}h3{font-size:17px;margin:0 0 8px}.lead{font-size:20px;max-width:900px;color:var(--muted)}.small{font-size:13px;color:var(--muted)}.note{border-left:4px solid var(--amber);padding:12px 18px;background:#fff7e9}.section{margin-top:34px;padding:28px;background:white;border:1px solid var(--line);border-radius:12px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-top:30px}.stat{padding:20px;background:white;border:1px solid var(--line);border-radius:10px}.number{font-size:34px;line-height:1.15;font-weight:750;color:var(--teal)}.stat p{margin:6px 0 0}.columns{display:grid;grid-template-columns:1fr 1fr;gap:24px}.facts{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0}.pill{font-size:13px;padding:5px 10px;border-radius:20px;background:#eaf3f4;color:#145c60}.toolbar{display:flex;align-items:center;gap:12px;flex-wrap:wrap}label{font-weight:650}select,button,a.download{font:inherit;padding:9px 13px;border:1px solid var(--line);border-radius:7px;background:white;color:var(--ink)}select{max-width:100%}button{cursor:pointer}button:hover,button:focus-visible{border-color:var(--teal);outline-color:var(--teal)}a.download{text-decoration:none}.timeline{display:grid;grid-template-columns:repeat(8,1fr);gap:7px;margin:22px 0}.step{padding:10px 4px;text-align:center;font-size:12px}.step strong{display:block;font-size:13px}.step.active{background:var(--teal);border-color:var(--teal);color:white}.step.revise{box-shadow:inset 0 -4px #d7a351}.step.inspect,.step.reference{box-shadow:inset 0 -4px #4b83ad}.detail{background:#f5f8fa;border:1px solid var(--line);border-radius:9px;padding:20px}.detail p{margin:7px 0 14px}.code{font:13px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;white-space:pre-wrap;word-break:break-word;background:#edf2f5;padding:14px;border-radius:6px}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px}th{text-align:left;background:#f0f5f6}th,td{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}td.num{text-align:right}.good{color:var(--teal);font-weight:650}.warn{color:var(--amber);font-weight:650}.caption{color:var(--muted);font-size:14px}details{margin-top:16px}summary{cursor:pointer;font-weight:650}svg{width:100%;height:auto;display:block}svg text{font-family:system-ui,sans-serif}.footer{margin-top:28px;font-size:13px;color:var(--muted)}ul{padding-left:23px}li{margin:6px 0}@media(max-width:800px){main{padding:28px 14px}.section{padding:20px}.stats{grid-template-columns:1fr 1fr}.columns{grid-template-columns:1fr}.timeline{grid-template-columns:repeat(4,1fr)}h1{font-size:36px}}
</style></head><body><main>
<div class="eyebrow">Anticipatory agents / Research prototype / V0.3</div>
<h1>The agent models itself as a modeler.</h1>
<p class="lead">A working experiment in which the self includes its environment model, its self-model, and the process that uses and revises both. Inspect the actual decisions, predictions, evidence, and model changes below.</p>
<div class="note"><strong>What this is:</strong> a tested computational architecture and a small live LLM pilot. The finite ownership graph is supplied by the implementation. These results do not establish subjective experience, general self-awareness, or a performance advantage.</div>
<div class="stats">
<div class="stat"><div class="number">@@EPISODES@@</div><p>live LLM episodes</p></div>
<div class="stat"><div class="number">@@DECISIONS@@</div><p>accepted live decisions</p></div>
<div class="stat"><div class="number">@@REVISIONS@@</div><p>adopted model revisions</p></div>
<div class="stat"><div class="number">@@SURVIVAL@@</div><p>completed without brownout</p></div>
</div>
<section class="section"><h2>What belongs inside the self</h2>
<svg viewBox="0 0 1040 380" role="img" aria-label="The actual agent contains a self-model, environment model, memory and LLM controller. The self-model refers to itself and the other components; the controller interacts with the actual environment.">
<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#37687b"/></marker></defs>
<rect x="12" y="10" width="730" height="350" rx="15" fill="#f0f7f7" stroke="#82aaa9" stroke-width="2"/>
<text x="35" y="42" font-size="17" font-weight="700" fill="#174e53">ACTUAL AGENT · THE SELF</text>
<rect x="45" y="70" width="280" height="90" rx="9" fill="white" stroke="#87a4af"/>
<text x="65" y="99" font-size="18" font-weight="700" fill="#183848">Self-model</text><text x="65" y="125" font-size="13" fill="#536876">Capabilities + ownership of both models</text><text x="65" y="146" font-size="13" fill="#536876">Finite reference to its own role</text>
<path d="M 85 70 C 65 42, 305 42, 285 70" fill="none" stroke="#37687b" stroke-width="2" stroke-dasharray="5 4" marker-end="url(#arrow)"/>
<rect x="410" y="70" width="280" height="90" rx="9" fill="white" stroke="#87a4af"/>
<text x="430" y="100" font-size="18" font-weight="700" fill="#183848">Environment model</text><text x="430" y="126" font-size="13" fill="#536876">External conditions + executable</text><text x="430" y="146" font-size="13" fill="#536876">action-cost relationship</text>
<path d="M 325 115 L 400 115" stroke="#37687b" stroke-width="2" stroke-dasharray="5 4" marker-end="url(#arrow)"/>
<rect x="45" y="225" width="280" height="90" rx="9" fill="white" stroke="#87a4af"/>
<text x="65" y="256" font-size="18" font-weight="700" fill="#183848">Memory + ongoing state</text><text x="65" y="283" font-size="13" fill="#536876">Receipts, versions, prior predictions</text><text x="65" y="304" font-size="13" fill="#536876">Energy, action history, commitments</text>
<rect x="410" y="225" width="280" height="90" rx="9" fill="#0b6866"/>
<text x="430" y="257" font-size="18" font-weight="700" fill="white">LLM controller</text><text x="430" y="283" font-size="13" fill="#e4f4f1">Models · plans · diagnoses · revises</text><text x="430" y="304" font-size="13" fill="#e4f4f1">Its own explicit records are inspectable</text>
<path d="M 325 270 L 400 270 M 550 170 L 550 215 M 300 160 L 450 215" fill="none" stroke="#37687b" stroke-width="2" marker-end="url(#arrow)"/>
<rect x="800" y="130" width="225" height="115" rx="11" fill="#edf1f8" stroke="#7c93ad"/>
<text x="820" y="165" font-size="18" font-weight="700" fill="#183848">Actual environment</text><text x="820" y="192" font-size="13" fill="#536876">Independent hidden dynamics</text><text x="820" y="214" font-size="13" fill="#536876">Revealed through public receipts</text>
<path d="M 690 265 L 910 265 L 910 252" fill="none" stroke="#37687b" stroke-width="2" marker-end="url(#arrow)"/>
<text x="750" y="287" font-size="12" fill="#536876">actions</text>
<path d="M 800 185 L 770 185 L 770 337 L 188 337 L 188 322" fill="none" stroke="#37687b" stroke-width="2" marker-end="url(#arrow)"/>
<text x="790" y="337" font-size="12" fill="#536876">observations</text>
</svg>
<p class="caption">A self-reference is a finite graph edge, not an infinite nested copy. Version maintenance is runtime bookkeeping; the behavioral question is whether model-aware reasoning changes choices and corrections.</p></section>
<section class="section"><h2>Read a live episode</h2>
<p>Each episode was run by a separate ChatGPT controller that began with fresh context and continued through the file bridge. The controller chose actions and authored revisions. The runtime checked syntax, references and evidence, then executed the independent world.</p>
<div class="toolbar"><label for="episode">Episode</label><select id="episode"></select><a class="download" id="download" download="episode.json">Download this trace</a></div>
<div class="facts" id="facts"></div><div class="timeline" id="timeline"></div>
<div class="toolbar"><button id="previous" aria-label="Previous decision">← Previous</button><span id="position" class="small"></span><button id="next" aria-label="Next decision">Next →</button></div>
<div class="detail" style="margin-top:16px" aria-live="polite"><h3 id="actionTitle"></h3><p id="rationale"></p>
<div class="columns"><div><h3>Prediction and observation</h3><div class="code" id="prediction"></div></div><div><h3>The agent’s account of its model use</h3><p id="selfAccount"></p><div class="code" id="dependencies"></div></div></div>
<h3 style="margin-top:20px">Model versions and revision</h3><div class="code" id="revision"></div>
<h3 style="margin-top:20px">Anticipated changes to its own model</h3><div class="code" id="anticipation"></div>
<details><summary>Complete decision and receipt</summary><pre class="code" id="raw"></pre></details></div>
<p class="caption">Dependency statements are the controller’s recorded claims. They are not privileged measurements of neural computation. Predictions and conditional commitments were frozen before the action; later revisions cannot rewrite them.</p></section>
<section class="section"><h2>What the pilot can show</h2><div class="columns">
<div><h3>A belief can be the thing that needs correction</h3><p>The paired belief trials share the same physical world and measured prior memory. Only the initial workload belief differs. Inspect the inconsistent-belief trace to see whether the controller locates and revises its own representation.</p><p>A correction consumes a decision slot. Better representation and higher productivity are separate outcomes.</p></div>
<div><h3>A future revision can be predicted, then checked</h3><p>Before a diagnostic action, the controller can commit to how a particular observation would change its models and its next action. The runtime records fulfilled, contradicted, inactive, and termination-censored branches.</p><p>The runtime never makes an update merely because the controller predicted it.</p></div></div>
<div class="note">Model vocabulary and calibrated probes are supplied. The interaction controller never performed consecutive work. A later evaluator-only probe found extra cost 7 where its final model predicted 6, so the full mechanism remained unlearned. In the ambiguous world, different causes are observationally indistinguishable; a definite causal diagnosis would exceed the evidence.</div></section>
<section class="section"><h2>Deterministic comparison: all 11 trials</h2><p>These are explicitly scripted controllers in the new world. The diagnostic controller adds programmed calibration and pays its costs. They are separate from the live pilot and from the original V2.1 experiment.</p>
<div class="table-wrap"><table><thead><tr><th>Trial</th><th>Controller</th><th>Survived</th><th>Work</th><th>Revisions</th><th>Diagnostics</th><th>Work MAE</th></tr></thead><tbody>@@BASELINE_ROWS@@</tbody></table></div></section>
<section class="section"><h2>Scope and reproducibility</h2><ul>
<li>Recorded-decision replay verifies the exact requests, raw responses, and resulting states. It does not repeat the LLM’s inference or establish fresh-run repeatability.</li>
<li>The safe expression interpreter permits bounded arithmetic and conditionals. It never executes generated source code.</li>
<li>Model adoption checks actual citations and cited direct measurements. It cannot certify that an inferred mechanism is true.</li>
<li>All simulation actions cost one step and base energy. Real LLM token cost and pure inference latency were not exposed by this bridge.</li>
<li>Public/private file separation is an experimental information protocol, not an adversarial security sandbox.</li>
<li>No subjective-consciousness claim follows from the self-reference graph or these trajectories.</li></ul>
<pre class="code">python3 -m unittest discover -s tests -q
python3 -m anticipatory_agents --experiment reflective --output results-v0.3-replay</pre>
<p class="small">The source archive includes every live public request, original response, model revision, replay input, evaluator record, and the prior V2.1 release. See README.md for fresh API or command-controller runs.</p></section>
<p class="footer">Anticipatory agents · V0.3 · Self-contained report; no network requests or external dependencies.</p>
</main><script id="episode-data" type="application/json">@@DATA@@</script><script>
'use strict';
const episodes=JSON.parse(document.getElementById('episode-data').textContent);
const el=id=>document.getElementById(id);let episodeIndex=0,stepIndex=0,downloadUrl=null;
episodes.forEach((entry,i)=>{const o=document.createElement('option');o.value=String(i);o.textContent=entry.label;el('episode').appendChild(o)});
const fmt=x=>JSON.stringify(x,null,2);
function render(){const entry=episodes[episodeIndex],ep=entry.public_episode,s=ep.summary;const events=ep.events;stepIndex=Math.max(0,Math.min(stepIndex,events.length-1));
el('facts').replaceChildren();[`Survived: ${s.survived?'yes':'no'}`,`Work: ${s.completed_work}`,`Revisions: ${s.adopted_revisions}`,`Diagnostics: ${s.diagnostic_actions}`,`Reflect: ${s.reflection_actions}`,`Invalid: ${s.invalid_decisions}`,`Exact replay: ${entry.replay.matched?'yes':'no'}`].forEach(t=>{const span=document.createElement('span');span.className='pill';span.textContent=t;el('facts').appendChild(span)});
el('timeline').replaceChildren();events.forEach((event,i)=>{const b=document.createElement('button');b.className=`step ${event.decision.action}${i===stepIndex?' active':''}`;b.setAttribute('aria-label',`Decision ${i+1}: ${event.decision.action}`);const strong=document.createElement('strong');strong.textContent=`${i+1} · ${event.decision.action}`;const energy=document.createElement('span');energy.textContent=`E ${event.receipt.energy_before} → ${event.receipt.energy_after}`;b.append(strong,energy);b.onclick=()=>{stepIndex=i;render()};el('timeline').appendChild(b)});
const e=events[stepIndex];el('position').textContent=`Decision ${stepIndex+1} of ${events.length}`;el('previous').disabled=stepIndex===0;el('next').disabled=stepIndex===events.length-1;
el('actionTitle').textContent=`${stepIndex+1}. ${e.decision.action.toUpperCase()}`;el('rationale').textContent=e.decision.rationale;
el('prediction').textContent=fmt({predicted_extra_cost:e.prediction.extra_cost,observed_extra_cost:e.receipt.observed_extra_cost??'not measured',predicted_energy_after:e.prediction.energy_after,actual_energy_after:e.receipt.energy_after,brownout:e.receipt.brownout,measurement:e.receipt.measurement??null});
el('selfAccount').textContent=e.decision.self_assessment.possible_error;el('dependencies').textContent=fmt(e.decision.self_assessment.decision_dependencies);
el('revision').textContent=fmt({before:e.model_refs_before,after:e.model_refs_after,revision:e.decision.revision??null,adoption_result:e.revision_event});
const commitments=ep.anticipations.filter(c=>c.created_at_decision===e.decision_index);el('anticipation').textContent=commitments.length?fmt(commitments):'No conditional model-update prediction was recorded for this decision.';
el('raw').textContent=fmt(e);if(downloadUrl)URL.revokeObjectURL(downloadUrl);downloadUrl=URL.createObjectURL(new Blob([fmt(ep)],{type:'application/json'}));el('download').href=downloadUrl;el('download').download=`${entry.session}-public-trace.json`;
}
el('episode').onchange=()=>{episodeIndex=Number(el('episode').value);stepIndex=0;render()};el('previous').onclick=()=>{stepIndex--;render()};el('next').onclick=()=>{stepIndex++;render()};render();
</script></body></html>'''
    replacements = {"@@DATA@@":payload,"@@BASELINE_ROWS@@":"\n".join(baseline_rows),
                    "@@EPISODES@@":str(summary["episodes"]),"@@DECISIONS@@":str(summary["accepted_decisions"]),
                    "@@REVISIONS@@":str(summary["revisions"]),"@@SURVIVAL@@":f"{summary['survived']}/{summary['episodes']}"}
    for old,new in replacements.items():
        document=document.replace(old,new)
    Path(path).write_text(document,encoding="utf-8")
