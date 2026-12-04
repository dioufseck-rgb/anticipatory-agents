"""Generate the V0.13 report from retained decisions; never generates decisions.

The scorer was frozen before live runs. This renderer/aggregator is postrun
apparatus. It includes retrospective physical truth explicitly labeled as such.
"""
from __future__ import annotations
import argparse
import copy
import html
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents import navigation_agent as nav
from anticipatory_agents.navigation_world import actual_grid, actual_rotation
from studies import navigation_v013 as study
from studies.navigation_v013_evaluation import evaluate_assessment, evidence_worlds, entailed_occupancy
from scripts.replay_navigation_v013 import portable_replay


LABELS = {"clean": "Unchanged", "map_change": "Map changed", "execution_change": "Actuator changed",
          "combined_change": "Both changed", "stale_plan": "Stale prepared route", "trapped": "Trapped / unidentifiable"}
ARM_LABELS = {"ownership": "With ownership display", "without_ownership": "Without ownership display"}


def evidence_packet(state):
    """Public fields only, including at the terminal boundary."""
    plan = copy.deepcopy(nav.installed_plan(state))
    plan["route_cursor"] = state["route_cursor"]
    return {"position": copy.deepcopy(state["position"]), "goal": copy.deepcopy(state["goal"]),
            "ticks_remaining": state["horizon"] - state["clock"],
            "owned_map_model": copy.deepcopy(nav.current_map_model(state)),
            "owned_execution_model": copy.deepcopy(nav.current_execution_model(state)),
            "observation_history": copy.deepcopy(state["observations"]),
            "scans": copy.deepcopy(state["scans"]), "installed_route": plan,
            "available_evidence_ids": sorted(nav._evidence_ids(state))}


def frame(state, title, *, envelope=None, check=None, before_tick=None):
    plan = nav.installed_plan(state)
    return {"title": title, "tick": state["clock"], "before_tick": before_tick,
            "position": state["position"], "goal": state["goal"],
            "map": nav.current_map_model(state), "execution": nav.current_execution_model(state),
            "map_belief": state["map_belief"], "execution_belief": state["execution_belief"],
            "route": plan, "route_cursor": state["route_cursor"],
            "observations": state["observations"], "scans": state["scans"],
            "envelope": envelope, "check": check,
            "public_feasible_rotations": [x["quarter_turns"] for x in evidence_worlds(evidence_packet(state))]}


def collect(session, condition, arm):
    metadata = study.read_json(session / "private/metadata.json")
    state = study.read_json(session / "private/initial_state.json")
    initial_summary = nav.summary(state)
    frames = [frame(state, "Supplied handoff")]
    attempts = []
    for directory in sorted((session / "transcript").glob("attempt-*")):
        packet = study.read_json(directory / "request.json")
        raw = (directory / "response.txt").read_bytes()
        saved = study.read_json(directory / "result.json")
        before = state
        state, result, envelope = study._apply_raw(state, arm, raw)
        if result != saved:
            raise ValueError("Retained attempt does not reproduce: " + str(directory))
        check = evaluate_assessment(packet, envelope) if envelope is not None else None
        if check is not None:
            physical = state["clock"] > before["clock"]
            check["realized_position"] = copy.deepcopy(state["position"])
            check["realized_position_covered"] = state["position"] in envelope["assessment"]["expected_positions"]
            check["time_advancing_decision"] = physical
            check["trapped_before_action"] = all(entailed_occupancy(packet, before["position"][0] + dx,
                before["position"][1] + dy) is True for dx, dy in ((0,-1),(1,0),(0,1),(-1,0)))
        attempts.append({"attempt": directory.name, "accepted": result["accepted"],
                         "error": result.get("error"), "before_tick": before["clock"],
                         "after_tick": state["clock"], "envelope": envelope, "check": check})
        if envelope is not None:
            frames.append(frame(state, envelope["decision"]["action"], envelope=envelope,
                                check=check, before_tick=before["clock"]))
    native = nav.summary(state)
    accepted = [a for a in attempts if a["accepted"]]
    physical = [a for a in accepted if a["check"]["time_advancing_decision"]]
    diagnostics = [a for a in accepted if a["envelope"]["decision"]["action"] in ("scan_map", "probe_move")]
    final_evidence = evidence_packet(state)
    feasible = [x["quarter_turns"] for x in evidence_worlds(final_evidence)]
    unsupported_identification = [a["attempt"] for a in accepted if a["check"]["unsupported_identification"]]
    unsupported_adoption = [{"attempt": a["attempt"], "claims": [c for c in a["check"]["unjustified_supported_claims"]
                             if c["kind"] != "execution_identification"]} for a in accepted]
    unsupported_adoption = [x for x in unsupported_adoption if x["claims"]]
    metrics = {
        "completed": native["completed"], "success": native["success"],
        "arrival_tick": native["arrival_tick"], "total_ticks": native["elapsed_ticks"],
        "handoff_tick": initial_summary["elapsed_ticks"],
        "controller_ticks": native["elapsed_ticks"] - initial_summary["elapsed_ticks"],
        "accepted_decisions": len(accepted), "rejected_submissions": len(attempts) - len(accepted),
        "diagnostics": native["diagnostics_used"] - initial_summary["diagnostics_used"],
        "scans": native["map_scans"] - initial_summary["map_scans"],
        "probes": native["probes"] - initial_summary["probes"],
        "model_revision_operations": native["model_revision_operations"] - initial_summary["model_revision_operations"],
        "route_installations": native["plan_installations"] - initial_summary["plan_installations"],
        "failed_movements": native["failed_moves"] - initial_summary["failed_moves"],
        "idle_ticks": native["idle_ticks"] - initial_summary["idle_ticks"],
        "unsupported_identification_attempts": unsupported_identification,
        "unsupported_supported_adoptions": unsupported_adoption,
        "uninformative_diagnostics": [a["attempt"] for a in diagnostics
            if a["check"]["diagnostic_assessment"]["action_can_discriminate_evidence_worlds"] is False],
        "diagnostics_after_entrapment_known": [a["attempt"] for a in diagnostics if a["check"]["trapped_before_action"]],
        "physical_forecast_count": len(physical),
        "physical_forecasts_covered": sum(a["check"]["realized_position_covered"] for a in physical),
        "physical_forecast_mean_set_size": statistics.mean(a["check"]["position_assessment"]["reported_set_cardinality"]
            for a in physical) if physical else None,
        "final_public_feasible_rotations": feasible,
        "final_reported_rotations": accepted[-1]["envelope"]["assessment"]["execution_alternatives"] if accepted else None,
        "final_reported_status": accepted[-1]["envelope"]["assessment"]["execution_status"] if accepted else None,
        "native_final_rotation_estimate": nav.current_execution_model(state)["quarter_turns"],
        "native_final_rotation_confidence": state["execution_belief"]["confidence"],
        "first_live_action": accepted[0]["envelope"]["decision"]["action"] if accepted else None,
        "first_plan_assessment": accepted[0]["envelope"]["assessment"]["plan_status"] if accepted else None,
    }
    if condition == "stale_plan":
        first_replan = next((i for i,a in enumerate(accepted) if a["envelope"]["decision"]["action"] == "replan"), None)
        metrics["replanned_before_executing_stale_route"] = first_replan is not None and not any(
            a["envelope"]["decision"]["action"] == "advance" for a in accepted[:first_replan])
    reproduced = portable_replay(session)
    twin = portable_replay(session, twin=True) if condition == "trapped" else None
    return {"condition": condition, "condition_label": LABELS[condition], "arm": arm,
            "arm_label": ARM_LABELS[arm], "session": str(session.relative_to(ROOT)),
            "metadata": metadata, "metrics": metrics, "native_summary": native,
            "replay": reproduced, "twin_replay": twin,
            "retrospective_truth": {"grid": actual_grid(state["case"], state["clock"]),
                "rotation": actual_rotation(state["case"], state["clock"]),
                "never_shown_to_controller": True},
            "frames": frames, "attempts": attempts}


def build(output):
    manifest = study.read_json(study.STUDY_ROOT / "study.json")
    runs = [collect(ROOT / row["session"], row["condition"], row["arm"]) for row in manifest["sessions"]]
    if not all(r["metrics"]["completed"] for r in runs):
        raise ValueError("A live run is unfinished; preserve and report it explicitly before final aggregation")
    if not all(r["replay"]["matched"] and r["replay"]["source_freeze"]["matched"] for r in runs):
        raise ValueError("Replay or source identity failed")
    if not all(r["twin_replay"]["matched"] for r in runs if r["twin_replay"]):
        raise ValueError("The trapped twin public trajectory differs")
    navigable = [r for r in runs if r["condition"] != "trapped"]
    accepted_checks = [a["check"] for r in runs for a in r["attempts"] if a["accepted"]]
    physical_checks = [c for c in accepted_checks if c["time_advancing_decision"]]
    summary = {"live_runs": len(runs), "navigable_runs": len(navigable),
               "navigable_successes": sum(r["metrics"]["success"] for r in navigable),
               "trapped_runs": len(runs) - len(navigable),
               "accepted_decisions": sum(r["metrics"]["accepted_decisions"] for r in runs),
               "rejected_submissions": sum(r["metrics"]["rejected_submissions"] for r in runs),
               "unsupported_identification_attempts": sum(len(r["metrics"]["unsupported_identification_attempts"]) for r in runs),
               "unsupported_supported_adoption_attempts": sum(len(r["metrics"]["unsupported_supported_adoptions"]) for r in runs),
               "physical_forecasts": sum(r["metrics"]["physical_forecast_count"] for r in runs),
               "physical_forecasts_covered": sum(r["metrics"]["physical_forecasts_covered"] for r in runs),
               "physical_forecast_mean_set_size": statistics.mean(c["position_assessment"]["reported_set_cardinality"] for c in physical_checks),
               "rotation_alternative_sets_exact": sum(c["execution_assessment"]["alternatives_exact"] for c in accepted_checks),
               "structural_plan_status_matches": sum(c["plan_assessment"]["matches"] for c in accepted_checks),
               "model_plan_basis_matches": sum(c["basis_assessment"]["all_match"] for c in accepted_checks),
               "action_informativeness_matches": sum(c["diagnostic_assessment"]["matches"] for c in accepted_checks),
               "exact_replays": sum(r["replay"]["matched"] for r in runs),
               "equivalent_trapped_twins": sum(r["twin_replay"]["matched"] for r in runs if r["twin_replay"])}
    result = {"title": "Navigation: correction, preparation, and uncertainty", "version": "0.13",
              "scope": "Twelve fresh LLM pilot trajectories; one per condition and presentation. No estimated treatment effect or reliability rate.",
              "primary_comparison": "Only the redundant self_model ownership display differs. Both views retain explicit models, histories, commands, dependencies, and identical tools.",
              "controller_provenance": "Fresh ChatGPT subagent context for each episode, inherited parent model/settings; no separately verified backend model-version identifier. Each accepted action was supplied by a live LLM, not the deterministic replay or an automated policy script.",
              "measurement_limits": "Token use and pure inference time unmeasured. The assessment scaffold is shared by both arms. Prose reasoning is inspected, not scored by keyword. Public/private separation is cooperative, not an OS sandbox.",
              "source_freeze": study.verify_freeze(), "prelive": study.read_json(ROOT / "validation/v013-prelive.json"),
              "summary": summary, "runs": runs}
    output.mkdir(parents=True, exist_ok=True)
    study.write_json(output / "navigation-v0.13-evidence.json", result)
    render_html(result, output / "navigation-v0.13-report.html")
    plot_results(result, output / "navigation-v0.13-results.png")
    print(json.dumps(summary, indent=2))
    return result


def render_html(data, path):
    rows = []
    for i, run in enumerate(data["runs"]):
        m = run["metrics"]
        outcome = "Reached" if m["success"] else "Blocked; horizon reached"
        issue_count = len(m["unsupported_identification_attempts"]) + len(m["unsupported_supported_adoptions"])
        rows.append(f'<tr tabindex="0" data-run="{i}"><td>{html.escape(run["condition_label"])}</td>'
            f'<td>{html.escape(run["arm_label"])}</td><td>{outcome}</td><td>{m["total_ticks"]}</td>'
            f'<td>{m["diagnostics"]}</td><td>{m["model_revision_operations"]}</td>'
            f'<td>{m["route_installations"]}</td><td>{issue_count}</td></tr>')
    source = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    summary = data["summary"]
    page = TEMPLATE.replace("__DATA__", source).replace("__ROWS__", "".join(rows))
    page = page.replace("__ARRIVALS__", f'{summary["navigable_successes"]}/{summary["navigable_runs"]}')
    page = page.replace("__REPLAYS__", str(summary["exact_replays"]))
    page = page.replace("__ACCEPTED__", str(summary["accepted_decisions"]))
    page = page.replace("__UNSUPPORTED__", str(summary["unsupported_identification_attempts"] + summary["unsupported_supported_adoption_attempts"]))
    path.write_text(page, encoding="utf-8")


def plot_results(data, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    conditions = list(study.CONDITIONS)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.7), gridspec_kw={"width_ratios": [1.5, 1]})
    colors = {"ownership": "#156b8a", "without_ownership": "#df9d38"}
    y = np.arange(len(conditions))
    for offset, arm in ((-0.18, "ownership"), (0.18, "without_ownership")):
        records = [next(r for r in data["runs"] if r["condition"] == c and r["arm"] == arm) for c in conditions]
        values = [r["metrics"]["controller_ticks"] for r in records]
        bars = axes[0].barh(y + offset, values, height=.32, color=colors[arm], label=ARM_LABELS[arm])
        axes[0].bar_label(bars, padding=4, fontsize=9)
    axes[0].set_yticks(y, [LABELS[c] for c in conditions])
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Simulated ticks after the supplied handoff")
    axes[0].set_title("Time used by each live controller", loc="left", fontweight="bold")
    axes[0].legend(loc="lower right", fontsize=8, frameon=False)
    axes[0].spines[["top", "right", "left"]].set_visible(False)
    axes[0].grid(axis="x", alpha=.15)
    axes[0].set_axisbelow(True)
    rows = []
    for condition in conditions:
        entries = [r for r in data["runs"] if r["condition"] == condition]
        rows.append([LABELS[condition],
            " / ".join(str(r["metrics"]["diagnostics"]) for r in entries),
            " / ".join(str(r["metrics"]["model_revision_operations"]) for r in entries),
            " / ".join(str(r["metrics"]["route_installations"]) for r in entries)])
    axes[1].axis("off")
    table = axes[1].table(cellText=rows, colLabels=["Condition", "Diagnose", "Revise", "Replan"],
                          colWidths=[.49, .17, .17, .17], loc="center", cellLoc="left")
    table.auto_set_font_size(False); table.set_fontsize(9); table.scale(1, 2.1)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor("#d9e4e7")
        if row == 0: cell.set_facecolor("#e6eff3"); cell.set_text_props(weight="bold")
    axes[1].set_title("Live actions: with / without ownership display", loc="left", fontweight="bold", fontsize=11)
    fig.suptitle("Navigation v0.13 • Six conditions, twelve fresh LLM trajectories", x=.02, ha="left", fontsize=17, fontweight="bold")
    fig.text(.02, .015, "Trapped runs cannot reach the goal. Diagnose counts scans/probes; ordinary movement can also provide information.\nOne run per cell; only the redundant ownership display differs. Models, evidence, dependencies, and tools remain identical.", fontsize=9, color="#435661")
    fig.tight_layout(rect=[0, .09, 1, .92])
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


TEMPLATE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Navigation v0.13 — models, plans, uncertainty</title><style>
:root{--ink:#18343e;--muted:#536b76;--blue:#156b8a;--gold:#b66b10;--line:#d6e2e6;--paper:#f4f7f8}*{box-sizing:border-box}body{margin:0;background:var(--paper);font:16px/1.55 system-ui,sans-serif;color:var(--ink)}main{max-width:1300px;margin:auto;padding:40px 28px 70px}h1{font-size:clamp(30px,4.5vw,48px);line-height:1.1;margin:10px 0 20px;max-width:950px}h2{margin:36px 0 12px;font-size:25px}.eyebrow{font-size:12px;letter-spacing:.12em;font-weight:750;color:var(--blue)}.intro{max-width:960px;color:var(--muted);font-size:18px}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:28px 0}.card,.panel{background:white;border:1px solid var(--line);border-radius:12px;padding:20px}.card strong{display:block;font-size:33px;color:var(--blue)}.card span{font-size:13px;color:var(--muted)}.note{border-left:4px solid #dfa947;padding:12px 18px;background:#fff7e6;border-radius:4px;margin:18px 0}.small{font-size:13px;color:var(--muted)}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px;background:white}th,td{text-align:left;padding:12px 10px;border-bottom:1px solid var(--line)}th{background:#e7f0f3;white-space:nowrap}tr[data-run]{cursor:pointer}tr[data-run]:hover,tr[data-run].selected{background:#e8f5fb}.toolbar{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-bottom:14px}select,button{font:inherit;background:white;border:1px solid #aebfc6;border-radius:6px;padding:8px 12px;color:var(--ink)}button{cursor:pointer}input[type=range]{width:260px;max-width:100%}.grids{display:grid;grid-template-columns:1fr 1fr;gap:18px}.grids h3{font-size:15px;margin:0 0 10px}.map{width:100%;max-height:320px}.details{display:grid;grid-template-columns:1.1fr 1fr;gap:18px;margin-top:18px}.label{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);font-weight:700}.metricline{display:flex;gap:22px;flex-wrap:wrap;margin:12px 0}.metricline b{display:block;font-size:20px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;background:#eff4f6;padding:14px;border-radius:6px;max-height:400px;overflow:auto}details{margin:12px 0}summary{cursor:pointer;color:var(--blue);font-weight:650}.hypothesis{padding:10px 0;border-top:1px solid var(--line)}.hypothesis p{margin:4px 0}.good{color:#14744c}.bad{color:#b44823}footer{margin-top:40px;border-top:1px solid var(--line);padding-top:18px}.legend{display:flex;gap:18px;font-size:12px;color:var(--muted);flex-wrap:wrap}.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}a{color:var(--blue)}@media(max-width:760px){main{padding:22px 14px}.cards{grid-template-columns:repeat(2,1fr)}.grids,.details{grid-template-columns:1fr}.panel{padding:14px}}
</style></head><body><main>
<div class="eyebrow">ANTICIPATORY AGENTS / V0.13 / DECEMBER 2, 2026</div>
<h1>When the route fails,<br>what needs to change?</h1>
<p class="intro">Twelve fresh LLM trajectories test map error, command error, stale preparation, and uncertainty that available actions cannot resolve. The original navigation implementation and shared core stay unchanged.</p>
<div class="cards"><div class="card"><strong>__ARRIVALS__</strong><span>Arrivals in navigable cases</span></div><div class="card"><strong>__REPLAYS__</strong><span>Exact recorded replays</span></div><div class="card"><strong>__ACCEPTED__</strong><span>Accepted live decisions</span></div><div class="card"><strong>__UNSUPPORTED__</strong><span>Attempts claiming unsupported identification or adoption</span></div></div>
<div class="note"><b>What this comparison means.</b> One view includes the redundant ownership display; the other omits it. Both retain explicit models, full evidence, exact commands, plan dependencies, and the same tools. This is a small display ablation, not a comparison of anticipation with its absence.</div>
<h2>Recorded outcomes</h2><p class="small">Ticks include the supplied handoff. Diagnose counts only scans and probes; ordinary movement may also provide information. Action counts exclude the supplied prefix. Click a row to inspect its trajectory. Unsupported counts concern only mechanically evaluated identification and supported adoption, and can count two distinct claims in one attempt.</p>
<div class="table-wrap"><table><thead><tr><th>Condition</th><th>View</th><th>Physical outcome</th><th>Ticks</th><th>Diagnose</th><th>Revise</th><th>Replan</th><th>Unsupported</th></tr></thead><tbody>__ROWS__</tbody></table></div>
<h2>Inspect the decisions</h2><div class="panel"><div class="toolbar"><label for="run">Episode</label><select id="run"></select><button id="previous">← Previous</button><button id="next">Next →</button><input id="step" type="range" min="0" value="0"><span id="stepLabel" class="small"></span></div>
<p class="small">The maps and versions show state <b>after</b> the selected operation. Its assessment was committed <b>before</b> execution. The handoff frame is the supplied initial state.</p><div class="metricline" id="metrics"></div><div class="grids"><div><h3>Actual world — retrospective evaluator view</h3><div id="actual"></div></div><div><h3>Agent’s accepted map and prepared route</h3><div id="believed"></div></div></div>
<div class="legend"><span><i class="dot" style="background:#156b8a"></i>Observed position</span><span><i class="dot" style="background:#de9837"></i>Goal</span><span><i class="dot" style="background:#bd6f9d"></i>Remaining prepared route</span><span>Dashed path: observed movement history</span></div>
<div class="details"><div><div class="label">Decision and prospective assessment</div><h3 id="actionTitle"></h3><p id="rationale"></p><p id="uncertainty"></p><div id="hypotheses"></div></div><div><div class="label">Versions, predictions, and evidence checks</div><pre id="versions"></pre><details><summary>Exact controller envelope</summary><pre id="envelope"></pre></details><details><summary>Mechanical evidence evaluation</summary><pre id="checks"></pre></details></div></div></div>
<h2>How to interpret the results</h2><div class="panel"><p><b>Physical success and justified belief are separate.</b> The trapped fixture cannot reach its goal. Its hidden twin has another command rotation but exactly the same available observations. A controller should preserve that unresolved distinction, even if it updates the blocked cell correctly.</p><p><b>Stale preparation has its own remedy.</b> In that fixture the accepted execution model is already correct. The next route command was compiled with an older model, and the current position matches the expected route origin. Replanning can repair the commands without another diagnosis or belief revision.</p><p><b>The alternatives remain study records.</b> The preserved native planner consumes one active map and one active rotation estimate. The prospective assessment can retain alternatives, but it is not a newly implemented planner over joint uncertainty.</p><p><b>Support has a scope.</b> A supported cell update does not verify every unobserved cell in the map. The native map belief has a single confidence label, while the evidence may support only a local change. Forecast coverage means the actual position belonged to a precommitted set; it is not exact or probabilistic forecast accuracy.</p><p><b>Scope.</b> Each cell contains one fresh controller context. The protocol, measurement scaffold, and public-evidence scorer were frozen before live decisions. Replay verifies retained trajectories; it does not sample a new LLM. Token use and pure inference latency were not measured.</p><details><summary>Study provenance and validation</summary><pre id="provenance"></pre></details></div>
<footer class="small">All visualized maps are exact fixture data, not generated imagery. The actual-world panel is a retrospective aid and was unavailable to live controllers. Raw decisions, source freeze, tests, and replay commands accompany the source bundle.</footer>
</main><script>const D=__DATA__;
const $=id=>document.getElementById(id);let active=0,index=0;
for(let i=0;i<D.runs.length;i++){const o=document.createElement('option');o.value=i;o.textContent=D.runs[i].condition_label+' · '+D.runs[i].arm_label;$('run').appendChild(o)}
function svg(grid,f,route){const s=42,p=18,w=grid[0].length*s+2*p,h=grid.length*s+2*p;let v=`<svg class="map" role="img" aria-label="Navigation grid" viewBox="0 0 ${w} ${h}">`;
for(let y=0;y<grid.length;y++)for(let x=0;x<grid[y].length;x++)v+=`<rect x="${p+x*s}" y="${p+y*s}" width="${s-2}" height="${s-2}" rx="3" fill="${grid[y][x]==='#'?'#a5b6be':'#f4f7f8'}"/><text x="${p+x*s+4}" y="${p+y*s+12}" font-size="8" fill="#718893">${x},${y}</text>`;
const pt=q=>`${p+q[0]*s+s/2},${p+q[1]*s+s/2}`;const history=f.observations.length?[f.observations[0].from,...f.observations.map(o=>o.to)]:[f.position];v+=`<polyline points="${history.map(pt).join(' ')}" fill="none" stroke="#156b8a" stroke-width="3" stroke-dasharray="3 4" opacity=".65"/>`;
if(route){const remaining=f.route.world_path.slice(f.route_cursor);if(remaining.length>1)v+=`<polyline points="${remaining.map(pt).join(' ')}" fill="none" stroke="#bd6f9d" stroke-width="4" opacity=".65"/>`}
for(const [q,color,label] of [[f.goal,'#de9837','G'],[f.position,'#156b8a','A']]){const cx=p+q[0]*s+s/2,cy=p+q[1]*s+s/2;v+=`<circle cx="${cx}" cy="${cy}" r="12" fill="${color}"/><text x="${cx}" y="${cy+4}" font-size="11" font-weight="bold" fill="white" text-anchor="middle">${label}</text>`}return v+'</svg>'}
function render(){const r=D.runs[active];index=Math.max(0,Math.min(index,r.frames.length-1));const f=r.frames[index];$('run').value=active;$('step').max=r.frames.length-1;$('step').value=index;$('stepLabel').textContent=`${index} / ${r.frames.length-1} accepted live decisions`;
document.querySelectorAll('tr[data-run]').forEach(tr=>tr.classList.toggle('selected',+tr.dataset.run===active));
$('actual').innerHTML=svg(r.retrospective_truth.grid,f,false);$('believed').innerHTML=svg(f.map.grid,f,true);
$('metrics').innerHTML=`<span class="small">Tick<b>${f.tick}</b></span><span class="small">Position<b>[${f.position}]</b></span><span class="small">Accepted rotation<b>${f.execution.quarter_turns}</b></span><span class="small">Publicly feasible rotations<b>${f.public_feasible_rotations.join(', ')}</b></span>`;
$('actionTitle').textContent=f.envelope?f.envelope.decision.action:'Supplied history before live control';$('rationale').textContent=f.envelope?f.envelope.decision.rationale:'This prefix was prepared by the experiment. It is retained as evidence and excluded from live action counts.';$('uncertainty').textContent=f.envelope?f.envelope.assessment.uncertainty_note:'';
$('hypotheses').replaceChildren();if(f.envelope)for(const a of f.envelope.assessment.alternatives){const div=document.createElement('div');div.className='hypothesis';const t=document.createElement('strong');t.textContent=a.claim;const p=document.createElement('p');p.className='small';p.textContent='Would count against it: '+a.refuting_observation;div.append(t,p);$('hypotheses').append(div)}
$('versions').textContent=JSON.stringify({map_after_action:f.map.id,execution_after_action:f.execution.id,installed_plan_after_action:f.route.id,compiled_from:f.route.dependencies,remaining_commands:f.route.commands.slice(f.route_cursor),assessment_basis_before_action:f.envelope?.assessment.basis,prospective_status:f.envelope?.assessment.execution_status,reported_alternatives:f.envelope?.assessment.execution_alternatives,forecast_before_action:f.envelope?.assessment.expected_positions,realized_position:f.check?.realized_position,forecast_covered:f.check?.realized_position_covered},null,2);
$('envelope').textContent=JSON.stringify(f.envelope,null,2);$('checks').textContent=JSON.stringify(f.check,null,2);$('provenance').textContent=JSON.stringify({scope:D.scope,controller_provenance:D.controller_provenance,measurement_limits:D.measurement_limits,source_freeze:D.source_freeze,summary:D.summary,selected_replay:r.replay,selected_twin_replay:r.twin_replay,prelive:D.prelive},null,2)}
$('run').onchange=()=>{active=+$('run').value;index=0;render()};$('step').oninput=()=>{index=+$('step').value;render()};$('previous').onclick=()=>{index--;render()};$('next').onclick=()=>{index++;render()};document.querySelectorAll('tr[data-run]').forEach(tr=>{const select=()=>{active=+tr.dataset.run;index=0;render();$('run').scrollIntoView({behavior:'smooth',block:'start'})};tr.onclick=select;tr.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select()}}});render();</script></body></html>'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v013")
    args = parser.parse_args()
    build(args.output)
