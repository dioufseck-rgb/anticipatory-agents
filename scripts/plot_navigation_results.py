"""Render the recorded V0.7 navigation results without running a controller.

Inputs are results-navigation/{baselines,live-pilot,summary}.json and the
predeclared cases in experiment_plan_v07.json. The HTML embeds its data,
figures, styles and JavaScript; it does not need a server or web dependencies.
This renderer is an analysis artifact, not part of the controller runtime.
"""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import html
import json
from pathlib import Path
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ("clean", "closure", "rotation", "both")
SCENARIO_LABELS = {
    "clean": "Unchanged world",
    "closure": "Corridor closure",
    "rotation": "Command rotation",
    "both": "Closure + rotation",
}
STRATEGIES = (
    "llm", "fixed_models_replan", "map_repair_only", "joint_adaptive",
    "current_state_reference", "hindsight_optimal",
)
STRATEGY_LABELS = {
    "llm": "LLM",
    "fixed_models_replan": "Fixed models + replan",
    "map_repair_only": "Map repair only",
    "joint_adaptive": "Joint adaptive",
    "current_state_reference": "Current-state reference †",
    "hindsight_optimal": "Hindsight optimum ‡",
}
SHORT_LABELS = (
    "LLM", "Fixed models\n+ replan", "Map repair\nonly", "Joint\nadaptive",
    "Current-state\nreference †", "Hindsight\noptimum ‡",
)
INK = "#203544"
TEAL = "#147d86"
PURPLE = "#9473ba"
ORANGE = "#df7d28"
WALL = "#33434f"
PAPER = "#fbfcfd"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _records(value, name):
    if isinstance(value, dict):
        value = value.get("records", value.get("runs", value.get("results")))
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{name} must contain a list of record objects")
    return value


def _side(event, name):
    value = event.get(name, event.get("start" if name == "before" else "end", {}))
    return value if isinstance(value, dict) else {"tick": value}


def _event_tick(event):
    return _side(event, "after").get("tick", event.get("tick", 0))


def _returned_tick(observation):
    return observation.get("returned_at_tick", observation.get("tick", 0) + 1)


def _case_key(record):
    return record.get("case_id", f"{record.get('layout')}-{record.get('scenario')}")


def _true_grid(case, tick):
    grid = list(case["grid"])
    if case["scenario"] in ("closure", "both") and tick >= case["change_tick"]:
        x, y = case["door_cell"]
        row = list(grid[y])
        row[x] = "#"
        grid[y] = "".join(row)
    return grid


def _true_rotation(case, tick):
    return int(case["scenario"] in ("rotation", "both") and tick >= case["change_tick"])


def _resolve(models, identity, fallback=None):
    return next((model for model in models if model["id"] == identity), fallback or {})


def _frames(case, record):
    """End-of-tick views; every zero-time event at that tick is included.

    Physical paths come only from returned observations. Model activations come
    from recorded events, so reactivating an older model is handled correctly.
    A route keeps its original path and dependencies after revisions or drift.
    """
    episode = record["episode"]
    maps = episode["map_models"]
    executions = episode["execution_models"]
    plans = episode["plans"]
    events = episode.get("events", [])
    observations = episode.get("observations", [])
    elapsed = record["summary"]["elapsed_ticks"]
    frames = []
    for tick in range(elapsed + 1):
        available = [i for i, event in enumerate(events) if _event_tick(event) <= tick]
        visible = [o for o in observations if _returned_tick(o) <= tick]
        installed = [p for p in plans if p.get("created_at_tick", 0) <= tick]
        plan = installed[-1] if installed else plans[0]
        map_id, execution_id, plan_id = maps[0]["id"], executions[0]["id"], plan["id"]
        for index in available:
            after = _side(events[index], "after")
            map_id = after.get("map_model_id", after.get("active_map_model_id", map_id))
            execution_id = after.get("execution_model_id", after.get("active_execution_model_id", execution_id))
            plan_id = after.get("plan_id", after.get("active_plan_id", plan_id))
        terrain = _resolve(maps, map_id, maps[0])
        execution = _resolve(executions, execution_id, executions[0])
        plan = _resolve(plans, plan_id, plan)
        route_observations = [o for o in visible if o.get("plan_id") == plan["id"]
                              and o.get("route_index") is not None]
        cursor = max((o["route_index"] + 1 for o in route_observations), default=0)
        path = [list(episode.get("start", case["start"]))] + [list(o["to"]) for o in visible]
        recent = visible[-1] if visible else None
        actions = [events[i].get("decision", {}).get("action", events[i].get("action")) for i in available]
        frames.append({
            "tick": tick, "position": path[-1], "actual_path": path,
            "actual_grid": _true_grid(case, tick), "owned_grid": terrain["grid"],
            "actual_quarter_turns": _true_rotation(case, tick),
            "map_model_id": terrain["id"], "execution_model_id": execution["id"],
            "quarter_turns": execution["quarter_turns"], "plan_id": plan["id"],
            "plan_status": plan.get("status", "route"),
            "planned_path": plan.get("world_path", []),
            "plan_dependencies": plan.get("dependencies", {}),
            "plan_created_at_tick": plan.get("created_at_tick", 0),
            "route_cursor": cursor, "commands": plan.get("commands", []),
            "predicted_arrival_tick": plan.get("predicted_arrival_tick"),
            "event_indices": available, "last_observation": recent,
            "diagnostics_used": sum(a in ("scan_map", "probe_move") for a in actions),
            "plan_installations": len(installed),
            "model_revisions": actions.count("revise_models"),
        })
    return frames


def load_inputs(results, plan_path):
    results, plan_path = Path(results), Path(plan_path)
    paths = {"baselines.json": results / "baselines.json",
             "live-pilot.json": results / "live-pilot.json",
             "summary.json": results / "summary.json",
             "experiment_plan_v07.json": plan_path}
    contents = {name: read(path) for name, path in paths.items()}
    plan = contents["experiment_plan_v07.json"]
    cases = plan.get("cases")
    if not isinstance(cases, list) or len(cases) != 8:
        raise ValueError("experiment plan must contain the eight full registered cases in 'cases'")
    required = {"id", "layout", "scenario", "grid", "start", "goal", "door_cell", "change_tick", "horizon"}
    if any(not isinstance(case, dict) or not required.issubset(case) for case in cases):
        raise ValueError("each registered case must contain the full navigation case definition")
    case_ids = [case["id"] for case in cases]
    if len(set(case_ids)) != len(case_ids):
        raise ValueError("registered case IDs must be unique")
    live = _records(contents["live-pilot.json"], "live-pilot.json")
    controls = _records(contents["baselines.json"], "baselines.json")
    live_index, control_index = {}, {}
    for record in live:
        key = _case_key(record)
        if key in live_index:
            raise ValueError(f"more than one live context for {key}; renderer expects one registered context per case")
        live_index[key] = record
    for record in controls:
        key = (_case_key(record), record["strategy"])
        if key in control_index:
            raise ValueError(f"duplicate baseline record {key}")
        control_index[key] = record
    if set(live_index) != set(case_ids):
        raise ValueError("live results must match the eight registered case IDs exactly")
    expected = {(case_id, strategy) for case_id in case_ids for strategy in STRATEGIES[1:]}
    if set(control_index) != expected:
        raise ValueError("baseline results must contain each of the five registered strategies for every case")
    prepared = []
    for case in cases:
        record = live_index[case["id"]]
        prepared.append({"case": case, "live": record, "frames": _frames(case, record),
                         "records": [record] + [control_index[(case["id"], s)] for s in STRATEGIES[1:]]})
    aggregates = []
    for index, strategy in enumerate(STRATEGIES):
        records = [item["records"][index] for item in prepared]
        arrivals = [r["summary"]["arrival_tick"] for r in records if r["summary"]["success"]]
        aggregates.append({"strategy": strategy, "label": STRATEGY_LABELS[strategy],
                           "successes": len(arrivals), "cases": len(cases),
                           "median_arrival_if_successful": statistics.median(arrivals) if arrivals else None})
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in paths.items()}
    hashes["plot_navigation_results.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return {"cases": prepared, "aggregates": aggregates,
            "recorded_summary": contents["summary.json"], "input_sha256": hashes,
            "strategies": list(STRATEGIES), "strategy_labels": STRATEGY_LABELS,
            "scenario_labels": SCENARIO_LABELS,
            "replays_matched": sum(bool(r.get("replay", {}).get("matched")) for r in live)}


def _style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "text.color": INK, "axes.labelcolor": INK,
                         "xtick.color": INK, "ytick.color": INK,
                         "axes.titleweight": "bold", "figure.facecolor": PAPER,
                         "axes.facecolor": PAPER, "savefig.facecolor": PAPER})


def plot_comparison(payload, output):
    _style()
    cases = payload["cases"]
    horizon = max(item["case"]["horizon"] for item in cases)
    cmap = LinearSegmentedColormap.from_list("arrival", ["#edf7f5", "#92c9c4", "#176c70"])
    norm = Normalize(0, horizon)
    fig, ax = plt.subplots(figsize=(15.2, 9.3))
    for row, item in enumerate(cases):
        for col, record in enumerate(item["records"]):
            summary = record["summary"]
            success = summary["success"]
            arrival = summary.get("arrival_tick")
            color = cmap(norm(arrival)) if success else "#fae5df"
            ax.add_patch(Rectangle((col - .5, row - .5), 1, 1, facecolor=color,
                                   edgecolor=PAPER, linewidth=3))
            if success:
                label = f"{arrival:g}"
                foreground = "white" if norm(arrival) > .70 else INK
                ax.text(col, row - .10, label, ha="center", va="center", fontsize=17,
                        fontweight="bold", color=foreground)
                ax.text(col, row + .22, "arrival tick", ha="center", va="center", fontsize=8.5,
                        color=foreground)
            else:
                ax.text(col, row - .10, "Not reached", ha="center", va="center", fontsize=10,
                        fontweight="bold", color="#8c3a32")
                ax.text(col, row + .22, f"{summary['elapsed_ticks']} / {item['case']['horizon']} ticks",
                        ha="center", va="center", fontsize=8.5, color="#8c3a32")
    ax.set(xlim=(-.5, 5.5), ylim=(7.5, -.5))
    ax.set_xticks(range(6), SHORT_LABELS, fontsize=10)
    ax.set_yticks(range(8), [f"{item['case']['layout']} · {SCENARIO_LABELS[item['case']['scenario']]}" for item in cases], fontsize=10)
    ax.tick_params(top=True, labeltop=True, bottom=False, labelbottom=False, length=0, pad=10)
    for spine in ax.spines.values():
        spine.set_visible(False)
    layouts = [item["case"]["layout"] for item in cases]
    for index in range(1, len(layouts)):
        if layouts[index] != layouts[index - 1]:
            ax.axhline(index - .5, color="#7f929d", linewidth=1.6)
    color_ax = fig.add_axes([.905, .265, .013, .465])
    colorbar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=color_ax)
    colorbar.set_label("Arrival tick, successful cases only", labelpad=12)
    colorbar.outline.set_visible(False)
    fig.suptitle("V0.7 · Goal arrival across the eight registered cases", x=.055, y=.975,
                 ha="left", fontsize=21, fontweight="bold")
    fig.text(.055, .928, "One fresh LLM context per case · success first, then earlier arrival · constructed deterministic maps", fontsize=11)
    fig.text(.055, .178, "Goals reached", fontsize=10, fontweight="bold")
    for col, aggregate in enumerate(payload["aggregates"]):
        x = .245 + (col + .5) / 6 * .635
        fig.text(x, .178, f"{aggregate['successes']} / {aggregate['cases']}", ha="center", fontsize=11, fontweight="bold")
    fig.text(.055, .129, "Ordinary controls share the declared diagnostic, route-installation and revision budgets. A failed run has no arrival tick.", fontsize=9.5)
    fig.text(.055, .099, "† Current-state reference receives privileged world state.  ‡ Hindsight reference receives the future intervention schedule.", fontsize=9.5)
    fig.text(.055, .069, "These eight designed cases are a mechanism demonstration, not a statistical estimate of general navigation performance.", fontsize=9.5)
    fig.subplots_adjust(left=.245, right=.88, top=.80, bottom=.245)
    path = Path(output) / "navigation-results-v0.7.png"
    fig.savefig(path, dpi=190)
    plt.close(fig)
    return path


def _draw_static_map(ax, item, norm):
    case, record = item["case"], item["live"]
    final = item["frames"][-1]
    grid = final["actual_grid"]
    height, width = len(grid), len(grid[0])
    for y, row in enumerate(grid):
        for x, value in enumerate(row):
            ax.add_patch(Rectangle((x - .5, y - .5), 1, 1,
                                   facecolor=WALL if value == "#" else "#f1f5f7",
                                   edgecolor=PAPER, linewidth=.45, zorder=0))
    path = np.asarray(final["actual_path"], dtype=float)
    if len(path) > 1:
        segments = np.stack((path[:-1], path[1:]), axis=1)
        collection = LineCollection(segments, cmap="viridis", norm=norm,
                                    linewidth=2.8, capstyle="round", zorder=3)
        collection.set_array(np.arange(1, len(path)))
        ax.add_collection(collection)
        ax.scatter(path[1:, 0], path[1:, 1], c=np.arange(1, len(path)), cmap="viridis",
                   norm=norm, s=10, zorder=4, linewidths=0)
    if case["scenario"] in ("closure", "both"):
        x, y = case["door_cell"]
        ax.add_patch(Rectangle((x - .44, y - .44), .88, .88, facecolor="#efac5d",
                               edgecolor="#a94b15", linewidth=1.4, hatch="xx", zorder=2))
    sx, sy = case["start"]
    gx, gy = case["goal"]
    ax.scatter([sx], [sy], s=82, facecolor="white", edgecolor=TEAL, linewidth=1.5, zorder=6)
    ax.text(sx, sy, "S", ha="center", va="center", color=TEAL, fontsize=7, fontweight="bold", zorder=7)
    ax.scatter([gx], [gy], marker="*", s=155, facecolor="#2b9675", edgecolor="white", linewidth=.8, zorder=6)
    if not record["summary"]["success"]:
        px, py = final["position"]
        ax.scatter([px], [py], marker="X", s=78, facecolor="#b74e42", edgecolor="white", linewidth=.8, zorder=7)
    ax.set(xlim=(-.65, width - .35), ylim=(height - .35, -.65), aspect="equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    result = record["summary"]
    outcome = f"Goal at tick {result['arrival_tick']}" if result["success"] else f"No goal by tick {result['elapsed_ticks']}"
    ax.set_title(f"{case['layout']} · {SCENARIO_LABELS[case['scenario']]}\n{outcome}", loc="left", fontsize=11, pad=9)
    ax.text(0, -.075, f"{result.get('diagnostics_used', 0)} diagnostics · {result.get('plan_installations', len(record['episode']['plans']))} installed routes",
            transform=ax.transAxes, fontsize=8.5, color="#526875")


def plot_trajectories(payload, output):
    _style()
    horizon = max(item["case"]["horizon"] for item in payload["cases"])
    norm = Normalize(0, horizon)
    fig, axes = plt.subplots(2, 4, figsize=(16.4, 7.9))
    for ax, item in zip(axes.flat, payload["cases"]):
        _draw_static_map(ax, item, norm)
    fig.suptitle("V0.7 · Every recorded LLM trajectory", x=.045, y=.97,
                 ha="left", fontsize=21, fontweight="bold")
    fig.text(.045, .92, "Actual paths from returned movement observations · walls shown at the end of each run · all eight registered cases", fontsize=11)
    handles = [Line2D([], [], marker="o", color="none", markerfacecolor="white", markeredgecolor=TEAL, label="Start", markersize=7),
               Line2D([], [], marker="*", color="none", markerfacecolor="#2b9675", markeredgecolor="white", label="Goal", markersize=12),
               Patch(facecolor="#efac5d", edgecolor="#a94b15", hatch="xx", label="Closure cell"),
               Line2D([], [], marker="X", color="none", markerfacecolor="#b74e42", label="Final position if unsuccessful", markersize=8)]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(.038, .094), ncol=4,
               frameon=False, fontsize=9.5, columnspacing=2)
    color_ax = fig.add_axes([.70, .062, .235, .016])
    colorbar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap="viridis"), cax=color_ax, orientation="horizontal")
    colorbar.set_label("Simulation tick along the actual path", fontsize=9, labelpad=3)
    colorbar.ax.tick_params(labelsize=8)
    colorbar.outline.set_visible(False)
    fig.text(.045, .02, "Repeated stationary attempts overlap. Closure and command rotation occur at the declared change tick; diagnostics also consume ticks.", fontsize=9)
    fig.subplots_adjust(left=.04, right=.965, top=.83, bottom=.19, hspace=.49, wspace=.16)
    path = Path(output) / "navigation-trajectories-v0.7.png"
    fig.savefig(path, dpi=190)
    plt.close(fig)
    return path


CSS = r"""
:root{--ink:#203544;--muted:#5e7482;--teal:#147d86;--purple:#9473ba;--orange:#df7d28;--line:#dce5e9;--paper:#f3f6f8}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.6 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}main{max-width:1400px;margin:auto;padding:50px 32px 60px}h1,h2,h3,p{margin-top:0}h1{font-size:clamp(30px,4vw,52px);line-height:1.12;letter-spacing:-1.5px;max-width:1000px;margin-bottom:20px}h2{font-size:27px;line-height:1.25;margin-bottom:12px}h3{font-size:17px;line-height:1.35;margin-bottom:10px}.kicker{font-size:12px;letter-spacing:1.6px;font-weight:750;text-transform:uppercase;color:var(--teal);margin-bottom:12px}.lead{max-width:1000px;font-size:18px;color:#425d6c}.muted,.note{color:var(--muted)}.note{font-size:13px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin:28px 0 35px}.stat{background:white;padding:20px 22px;border:1px solid var(--line);border-radius:12px}.stat strong{display:block;font-size:32px;line-height:1.1;margin-bottom:8px}.stat span{font-size:13px;color:var(--muted)}section{margin:24px 0;padding:28px;background:white;border:1px solid var(--line);border-radius:15px}.section-head{display:flex;justify-content:space-between;gap:24px;align-items:flex-start}.pill{display:inline-block;padding:5px 11px;border-radius:99px;background:#e8f4f2;color:#286b66;font-size:12px;white-space:nowrap}.controls{display:grid;grid-template-columns:minmax(220px,1.1fr) minmax(280px,2fr);gap:24px;background:#f4f7f9;border-radius:10px;padding:17px;margin:20px 0}label{font-size:12px;font-weight:700;color:#3b596a;display:block;margin-bottom:6px}select,button{font:inherit;color:var(--ink);background:white;border:1px solid #b9cbd4;border-radius:7px}select{width:100%;padding:9px 11px}button{cursor:pointer;padding:7px 13px;font-size:13px}button:hover{border-color:var(--teal);background:#edf7f6}button:focus-visible,select:focus-visible,input:focus-visible{outline:3px solid #88c5d0;outline-offset:2px}.slider-line{display:flex;align-items:center;gap:11px}input[type=range]{width:100%;accent-color:var(--teal);min-width:70px}.tick{font-variant-numeric:tabular-nums;min-width:70px;font-size:14px;font-weight:700}.maps{display:grid;grid-template-columns:1fr 1fr;gap:18px}.map-card{border:1px solid var(--line);border-radius:10px;padding:17px;background:#fbfcfd}.map-card h3{margin-bottom:3px}.map-card p{font-size:12px;color:var(--muted);min-height:38px;margin-bottom:5px}.map-card svg{width:100%;display:block;max-height:340px}.legend{display:flex;flex-wrap:wrap;gap:18px;font-size:12px;color:#506c7b;padding:15px 0 4px}.legend span{display:flex;align-items:center;gap:6px}.swatch{width:23px;height:0;border-top:3px solid var(--teal)}.swatch.route{border-color:var(--purple);border-top-style:dashed}.dot{width:10px;height:10px;background:var(--orange);border:1px solid white;border-radius:100%;box-shadow:0 0 0 1px var(--orange)}.closure{width:12px;height:12px;background:#efac5d;border:1px solid #a94b15}.state-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:14px}.state{padding:12px 14px;background:#f3f6f8;border-radius:8px;min-width:0}.state small{display:block;color:var(--muted);font-size:11px;margin-bottom:5px}.state strong{font-size:14px;overflow-wrap:anywhere}.state code{font-size:12px}.evidence{background:#eef5f7;border-left:3px solid #719fac;margin:15px 0;padding:13px 16px;font-size:13px}.route-note{margin:12px 0 0;font-size:13px;color:#63527c}.timeline-wrap{display:grid;grid-template-columns:1.5fr 1fr;gap:20px;margin-top:22px}.events{max-height:420px;overflow:auto;padding-right:10px}.event{border-left:2px solid #d8e5ea;padding:0 0 18px 15px;margin-left:3px}.event:last-child{border-left-color:var(--teal)}.event-title{display:flex;gap:10px;align-items:center;margin-bottom:4px}.event-title strong{font-size:13px}.event-title span{font-size:11px;color:var(--muted)}.event p{font-size:13px;line-height:1.55;margin:0;overflow-wrap:anywhere}.event code{font-size:11px;display:block;line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere;color:#6b537e;margin-top:6px}.model-box{border:1px solid var(--line);border-radius:10px;padding:18px;background:#fbfcfd}.mapping{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:14px;line-height:2.1;word-spacing:8px}.model-box dl{font-size:12px;margin:12px 0 0}.model-box dt{font-weight:700;color:#496675;margin-top:12px}.model-box dd{margin:4px 0 0;overflow-wrap:anywhere}.figure{width:100%;height:auto;display:block;border-radius:8px}.table-wrap{overflow:auto;margin-top:20px}table{width:100%;border-collapse:collapse;font-size:12px}th,td{text-align:left;padding:12px 10px;border-bottom:1px solid #dde6eb;vertical-align:top}th{font-weight:700;background:#f3f7f8;white-space:nowrap}.ok{color:#1c7665;font-weight:700}.failed{color:#a34c3e;font-weight:700}.split{display:grid;grid-template-columns:1fr 1fr;gap:30px}.scope-list{padding-left:20px;font-size:14px}.scope-list li{margin-bottom:12px}details{border-top:1px solid var(--line);margin-top:18px;padding-top:14px}summary{cursor:pointer;font-size:13px;font-weight:700}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px;line-height:1.5;background:#f3f6f8;padding:15px;border-radius:7px;max-height:430px;overflow:auto}.hashes{font:11px/1.8 ui-monospace,SFMono-Regular,Consolas,monospace;overflow-wrap:anywhere}.footer{font-size:12px;color:var(--muted);padding:8px 4px}noscript{display:block;padding:16px;background:#fff0df;border-radius:8px;margin-bottom:16px}@media(max-width:950px){.state-grid{grid-template-columns:repeat(2,1fr)}.timeline-wrap{grid-template-columns:1fr}.stats{grid-template-columns:repeat(2,1fr)}.controls{grid-template-columns:1fr}.split{grid-template-columns:1fr}}@media(max-width:650px){main{padding:28px 14px}section{padding:20px 15px}.maps{grid-template-columns:1fr}.stats{gap:8px}.stat{padding:16px}.stat strong{font-size:26px}.section-head{display:block}.slider-line{gap:6px}button{padding:7px 9px}.state-grid{gap:7px}h2{font-size:23px}.lead{font-size:16px}}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}@media print{body{background:white}main{padding:0}.controls,button{display:none}section,.stat{break-inside:avoid}.events{max-height:none;overflow:visible}.figure{max-height:90vh;object-fit:contain}details pre{max-height:none}}
"""


JS = r"""
"use strict";
const DATA = JSON.parse(document.getElementById("report-data").textContent);
const NS = "http://www.w3.org/2000/svg";
const $ = id => document.getElementById(id);
let selected = 0;
let timer = null;
const cases = DATA.cases;
function node(name, attributes = {}, text) {
  const element = document.createElementNS(NS, name);
  Object.entries(attributes).forEach(([key, value]) => element.setAttribute(key, String(value)));
  if (text !== undefined) element.textContent = text;
  return element;
}
function line(points, color, width, dash) {
  const attributes = {points: points.map(p => `${p[0]*32+16},${p[1]*32+16}`).join(" "),
    fill:"none", stroke:color, "stroke-width":width, "stroke-linejoin":"round", "stroke-linecap":"round"};
  if (dash) attributes["stroke-dasharray"] = dash;
  return node("polyline", attributes);
}
function drawMap(id, grid, frame, physical) {
  const svg = $(id), item = cases[selected], c = item.case;
  svg.replaceChildren();
  svg.setAttribute("viewBox", `0 0 ${grid[0].length*32} ${grid.length*32}`);
  svg.append(node("title", {}, `${physical ? "Physical world" : "Owned map"} at tick ${frame.tick}`));
  grid.forEach((row,y) => Array.from(row).forEach((cell,x) => {
    svg.append(node("rect", {x:x*32, y:y*32, width:32, height:32,
      fill:cell==="#" ? "#33434f" : "#eff4f7", stroke:"#ffffff", "stroke-width":.7}));
  }));
  if (physical && ["closure","both"].includes(c.scenario)) {
    const [x,y] = c.door_cell;
    const changed = frame.tick >= c.change_tick;
    svg.append(node("rect", {x:x*32+2,y:y*32+2,width:28,height:28,
      fill:changed ? "#efac5d" : "none",stroke:"#a94b15","stroke-width":2,
      "stroke-dasharray":changed ? "none" : "4 3"}));
    if (changed) svg.append(node("path", {d:`M${x*32+9} ${y*32+9}l14 14m0 -14l-14 14`,stroke:"#8a3b19","stroke-width":2}));
  }
  if (frame.planned_path.length > 1) svg.append(line(frame.planned_path,"#9473ba",4,"6 5"));
  if (frame.actual_path.length > 1) svg.append(line(frame.actual_path,"#147d86",2.8));
  const [sx,sy] = c.start, [gx,gy] = c.goal, [px,py] = frame.position;
  svg.append(node("circle", {cx:sx*32+16,cy:sy*32+16,r:9,fill:"white",stroke:"#147d86","stroke-width":1.5}));
  svg.append(node("text", {x:sx*32+16,y:sy*32+20,"text-anchor":"middle",fill:"#147d86","font-size":11,"font-weight":700},"S"));
  svg.append(node("circle", {cx:gx*32+16,cy:gy*32+16,r:10,fill:"#2b9675",stroke:"white","stroke-width":1.5}));
  svg.append(node("text", {x:gx*32+16,y:gy*32+20,"text-anchor":"middle",fill:"white","font-size":11,"font-weight":700},"G"));
  svg.append(node("circle", {cx:px*32+16,cy:py*32+16,r:6,fill:"#df7d28",stroke:"white","stroke-width":2}));
}
function element(tag, className, text) {
  const result = document.createElement(tag);
  if(className) result.className = className;
  if(text !== undefined) result.textContent = text;
  return result;
}
function mapping(turns) {
  const directions = ["N","E","S","W"];
  return directions.map((direction,i) => `${direction}→${directions[(i+turns)%4]}`).join("  ");
}
function renderEvents(item, frame) {
  const container = $("events");
  container.replaceChildren();
  if(!frame.event_indices.length) {
    container.append(element("p","note","The common initial route is installed. No controller decision has completed at this tick."));
    return;
  }
  frame.event_indices.forEach(index => {
    const event = item.live.episode.events[index];
    const decision = event.decision || {};
    const before = event.before || event.start || {};
    const after = event.after || event.end || {};
    const entry = element("div","event"), title = element("div","event-title");
    title.append(element("strong","",(decision.action || event.action || "decision").replaceAll("_"," ")));
    title.append(element("span","",`tick ${before.tick ?? "?"} → ${after.tick ?? event.tick ?? "?"}`));
    entry.append(title,element("p","",decision.rationale || event.rationale || "No rationale recorded."));
    const edits = {};
    ["map_changes","quarter_turns","confidence","evidence_ids","anticipation"].forEach(key => {
      if(decision[key] !== undefined) edits[key] = decision[key];
    });
    if(Object.keys(edits).length) entry.append(element("code","",JSON.stringify(edits)));
    container.append(entry);
  });
  container.scrollTop = container.scrollHeight;
}
function render() {
  const item = cases[selected], c = item.case;
  const tick = Math.max(0,Math.min(Number($("tick-range").value),item.frames.length-1));
  const frame = item.frames[tick], summary = item.live.summary;
  $("tick-range").value = tick;
  $("tick-label").textContent = `${tick} / ${item.frames.length-1}`;
  $("case-status").textContent = summary.success ? `Recorded outcome: goal at tick ${summary.arrival_tick}` : `Recorded outcome: no goal by tick ${summary.elapsed_ticks}`;
  $("physical-caption").textContent = `Evaluator-only state. ${c.scenario === "clean" ? "No intervention." : `Declared intervention begins at tick ${c.change_tick}.`} Actual rotation: ${frame.actual_quarter_turns*90}° clockwise.`;
  $("owned-caption").textContent = `${frame.map_model_id}. Cells change only after an explicit model revision; scans do not edit this map.`;
  drawMap("actual-map",frame.actual_grid,frame,true);
  drawMap("owned-map",frame.owned_grid,frame,false);
  $("position-value").textContent = `[${frame.position.join(", ")}] → goal [${c.goal.join(", ")}]`;
  $("map-value").textContent = frame.map_model_id;
  $("execution-value").textContent = `${frame.execution_model_id} · ${frame.quarter_turns*90}°`;
  $("plan-value").textContent = `${frame.plan_id} · ${frame.route_cursor}/${frame.commands.length} consumed`;
  $("mapping").textContent = mapping(frame.quarter_turns);
  $("physical-mapping").textContent = mapping(frame.actual_quarter_turns);
  const dependency = frame.plan_dependencies;
  $("route-dependencies").textContent = `${dependency.map_model_id || "not recorded"} + ${dependency.execution_model_id || "not recorded"}; installed at tick ${frame.plan_created_at_tick}`;
  $("remaining-commands").textContent = frame.commands.slice(frame.route_cursor).join(" ") || "Empty: advancing now idles until the goal or horizon ends the episode.";
  $("budget-use").textContent = `${frame.diagnostics_used}/4 diagnostics · ${frame.plan_installations}/6 installed routes · ${frame.model_revisions}/8 revisions`;
  const stale = dependency.map_model_id !== frame.map_model_id || dependency.execution_model_id !== frame.execution_model_id;
  $("route-note").textContent = stale ? "The installed route still depends on an earlier model revision. Revising a model has not replaced these commands or their predicted positions." : "The dashed route shows its creation-time predicted positions. An attempt consumes its command even when movement fails; probes consume no route item.";
  const observation = frame.last_observation;
  $("last-evidence").textContent = observation ?
    `Latest returned observation: ${observation.command} from [${observation.from.join(", ")}] to [${observation.to.join(", ")}]; ${observation.moved ? "moved" : "stationary"}. Source: ${observation.source}.` +
      (observation.planned_to ? ` Original plan predicted [${observation.planned_to.join(", ")}].` : "") :
    "No movement observation has returned. The agent starts with a supplied working map, an unrotated command assumption, and a common planned route.";
  $("events-title").textContent = `Decisions completed through tick ${tick}`;
  renderEvents(item,frame);
}
function stop() {
  if(timer !== null) window.clearInterval(timer);
  timer = null;
  $("play").textContent = "Play";
  $("play").setAttribute("aria-pressed","false");
}
cases.forEach((item,index) => {
  const option = element("option","",`${item.case.layout} · ${DATA.scenario_labels[item.case.scenario]}`);
  option.value = index;
  $("case-select").append(option);
});
$("case-select").addEventListener("change", () => {
  stop();selected=Number($("case-select").value);
  $("tick-range").max=cases[selected].frames.length-1;$("tick-range").value=0;render();
});
$("tick-range").addEventListener("input", () => {stop();render();});
$("previous").addEventListener("click", () => {stop();$("tick-range").value=Number($("tick-range").value)-1;render();});
$("next").addEventListener("click", () => {stop();$("tick-range").value=Number($("tick-range").value)+1;render();});
$("play").addEventListener("click", () => {
  if(timer !== null){stop();return;}
  if(Number($("tick-range").value)>=cases[selected].frames.length-1) $("tick-range").value=0;
  $("play").textContent="Pause";$("play").setAttribute("aria-pressed","true");render();
  timer=window.setInterval(() => {
    $("tick-range").value=Number($("tick-range").value)+1;render();
    if(Number($("tick-range").value)>=cases[selected].frames.length-1) stop();
  },450);
});
document.addEventListener("visibilitychange", () => {if(document.hidden)stop();});
$("tick-range").max=cases[0].frames.length-1;
render();
"""


def _esc(value):
    return html.escape(str(value))


def _image_data(path):
    return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode("ascii")


def _result_table(payload):
    header = "<tr><th>Registered case</th>" + "".join(f"<th>{_esc(STRATEGY_LABELS[s])}</th>" for s in STRATEGIES) + "</tr>"
    rows = []
    for item in payload["cases"]:
        case = item["case"]
        cells = [f"<th>{_esc(case['layout'])} · {_esc(SCENARIO_LABELS[case['scenario']])}</th>"]
        for record in item["records"]:
            summary = record["summary"]
            if summary["success"]:
                cells.append(f"<td><span class=\"ok\">Tick {_esc(summary['arrival_tick'])}</span></td>")
            else:
                cells.append(f"<td><span class=\"failed\">Not reached</span><br>{_esc(summary['elapsed_ticks'])} ticks elapsed</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<div class=\"table-wrap\"><table><caption class=\"note\">Successful arrival times; failures retain their elapsed time and are not treated as arrivals.</caption><thead>{header}</thead><tbody>{''.join(rows)}</tbody></table></div>"


def _scope_table(payload):
    rows = []
    for index, strategy in enumerate(STRATEGIES):
        record = payload["cases"][0]["records"][index]
        scope = record.get("information_scope")
        if scope is None:
            scope = "Only the public request, charged diagnostics, and its own persistent model/route state." if strategy == "llm" else "See the registered experiment plan and baseline record."
        if not isinstance(scope, str):
            scope = json.dumps(scope, sort_keys=True)
        rows.append(f"<tr><th>{_esc(STRATEGY_LABELS[strategy])}</th><td>{_esc(scope)}</td></tr>")
    return "<div class=\"table-wrap\"><table><thead><tr><th>Controller / reference</th><th>Information scope recorded in the result</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"


def render_html(payload, comparison_path, trajectories_path, destination):
    aggregate = payload["aggregates"][0]
    median = aggregate["median_arrival_if_successful"]
    median_text = f"{median:g}" if median is not None else "—"
    data = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    # Case IDs and controller prose are data, never executable markup.
    data = data.replace("<", "\\u003c").replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    hashes = "".join(f"<div><strong>{_esc(name)}</strong><br>{_esc(value)}</div>" for name, value in payload["input_sha256"].items())
    recorded = _esc(json.dumps(payload["recorded_summary"], indent=2, ensure_ascii=False, allow_nan=False))
    template = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Recorded V0.7 navigation experiment: owned map and execution models, persistent routes, explicit correction, controls, and replay.">
<title>V0.7 · Navigation, models and correction</title><style>__CSS__</style></head>
<body><main>
<header><div class="kicker">Anticipatory agents · V0.7 · Recorded experiment</div>
<h1>The agent, its models,<br>and the route it has already chosen</h1>
<p class="lead">Eight constructed navigation cases test whether an LLM can correct an owned map and command model, then explicitly install a new route. The physical world, the agent’s beliefs, and its earlier predictions remain separate in the record.</p></header>
<div class="stats">
<div class="stat"><strong>__SUCCESSES__ / 8</strong><span>LLM cases reaching the goal</span></div>
<div class="stat"><strong>__MEDIAN__ ticks</strong><span>Median LLM arrival, successful cases only</span></div>
<div class="stat"><strong>__REPLAYS__ / 8</strong><span>Recorded-response replays matching exactly</span></div>
<div class="stat"><strong>1 context</strong><span>Per case; no repeated-sample estimate</span></div>
</div>
<section aria-labelledby="explorer-title"><div class="section-head"><div><div class="kicker">Inspect the mechanism</div><h2 id="explorer-title">What did the agent believe at this tick?</h2><p class="note">The slider shows end-of-tick state, including all zero-time revisions and replans completed at that tick. The physical-world pane is an evaluator view; it was not supplied to the controller.</p></div><span class="pill" id="case-status">Loading recorded case</span></div>
<noscript>The interactive view requires JavaScript. The complete result table, figures, scope, and recorded summary remain available below.</noscript>
<div class="controls"><div><label for="case-select">Registered case</label><select id="case-select" aria-label="Registered case"></select></div><div><label for="tick-range">Simulation tick</label><div class="slider-line"><button id="previous" aria-label="Previous tick">←</button><button id="play" aria-pressed="false">Play</button><input id="tick-range" type="range" min="0" max="64" step="1" value="0"><button id="next" aria-label="Next tick">→</button><output class="tick" id="tick-label" for="tick-range">0 / 0</output></div></div></div>
<div class="maps"><div class="map-card"><h3>Physical world · evaluator view</h3><p id="physical-caption"></p><svg id="actual-map" role="img" aria-label="Physical world and the recorded path"></svg></div><div class="map-card"><h3>Owned environment model</h3><p id="owned-caption"></p><svg id="owned-map" role="img" aria-label="Owned map and the retained route predictions"></svg></div></div>
<div class="legend"><span><i class="swatch"></i>Actual returned path</span><span><i class="swatch route"></i>Installed route’s original prediction</span><span><i class="dot"></i>Observed position</span><span><i class="closure"></i>Changing cell, evaluator view</span></div>
<div class="state-grid"><div class="state"><small>Observed position</small><strong id="position-value"></strong></div><div class="state"><small>Active map</small><strong id="map-value"></strong></div><div class="state"><small>Active execution model</small><strong id="execution-value"></strong></div><div class="state"><small>Installed route</small><strong id="plan-value"></strong></div></div>
<p class="route-note" id="route-note"></p><div class="evidence" id="last-evidence"></div>
<div class="timeline-wrap"><div><h3 id="events-title">Completed decisions</h3><div class="events" id="events"></div></div><aside class="model-box"><h3>Owned command model</h3><p class="note">Command → predicted world direction</p><div class="mapping" id="mapping"></div><dl><dt>Actual command mapping · evaluator only</dt><dd class="mapping" id="physical-mapping"></dd><dt>Installed route dependencies</dt><dd id="route-dependencies"></dd><dt>Remaining command sequence</dt><dd id="remaining-commands"></dd><dt>Resources used through this tick</dt><dd id="budget-use"></dd></dl></aside></div></section>
<section aria-labelledby="results-title"><div class="kicker">All registered comparisons</div><h2 id="results-title">Reaching the goal comes first; arrival time comes next</h2><p class="note">Every case appears below. A failed run has no arrival tick. The two privileged references answer different questions from the controllers with ordinary observations.</p><img class="figure" alt="Arrival and success comparison for the LLM and five controls in all eight cases" src="__COMPARISON__">__RESULT_TABLE__<p class="note">The individual controls are the comparisons shown here. Any “best ordinary” aggregate in the recorded summary is a retrospective, per-case best-of-three envelope, not one prospectively selected deployable policy. Joint adaptive is a single prospectively specified rule across all eight cases.</p></section>
<section aria-labelledby="paths-title"><div class="kicker">Observed movement</div><h2 id="paths-title">All eight LLM paths</h2><p class="note">These trajectories come from returned movement observations. The barrier drawing uses the physical map at the end of the run; the interactive view above shows when the change occurred.</p><img class="figure" alt="Two by four grid of maps showing every recorded LLM trajectory, start, goal, walls and closure cell" src="__TRAJECTORIES__"></section>
<section aria-labelledby="method-title"><div class="kicker">Framework and limits</div><h2 id="method-title">A finite, inspectable self-model</h2><div class="split"><div><p>The agent boundary includes the LLM controller, its owned environment model, its command-execution model, its memory, its planner, and the installed route. A self-reference points back to this same agent and names the models and route it owns. This is an explicit ownership structure, not evidence of conscious experience.</p><p>A scan supplies local occupancy evidence but does not edit the map. A probe tries a command and changes physical position without consuming a route item. The controller must submit a model revision itself. The numerical planner uses only the owned map, command model, current observed position, and goal; it does not silently ingest raw scans or hidden world state.</p><p>Model revision and route replacement are separate operations. Every attempted route command consumes one item, including a blocked attempt. The installed route retains its original commands, predicted positions, and model dependencies until an explicit replan replaces it.</p></div><div><ul class="scope-list"><li><strong>Constructed setting.</strong> Two hand-authored deterministic layouts × unchanged world, corridor closure, command rotation, and both changes. These are controlled demonstrations, not sampled real-world navigation environments.</li><li><strong>One context per case.</strong> There is no replicated estimate of model variance, no confidence interval, and no basis for a broad claim of superiority from these eight outcomes.</li><li><strong>Declared resources.</strong> Four charged diagnostics, six route installations including the initial route, and eight model revisions. Ordinary algorithmic controls share these budgets. A diagnostic consumes a simulation tick; revisions and replanning have count budgets.</li><li><strong>Privileged references.</strong> The current-state reference sees hidden physical state, while the hindsight reference sees the future intervention schedule. Their scores are not equal-information comparisons with the LLM.</li><li><strong>Scope of the claim.</strong> This tests model correction and persistent-plan management in a bounded model class. There is no self-pointer ablation, so the experiment does not establish that the ownership pointer caused any performance gain.</li><li><strong>Measurement limits.</strong> Pure inference latency and token use are unmeasured. Recorded replay verifies the archived decisions and state transitions; it is not fresh LLM inference. Public/private file projection is not a security sandbox.</li></ul></div></div>__SCOPE_TABLE__
<details><summary>Recorded aggregate summary</summary><pre>__RECORDED_SUMMARY__</pre></details>
<details><summary>Input and renderer SHA-256 hashes</summary><p class="note">These hashes identify the files used to build this report. Runtime freeze checks are recorded separately in the experiment artifacts.</p><div class="hashes">__HASHES__</div></details>
</section><p class="footer">Self-contained report generated from recorded JSON. No network requests, web fonts, or external scripts are required. Interactive state is reconstructed from recorded observations and completed events; it is never used to rerun a controller.</p>
</main><script id="report-data" type="application/json">__DATA__</script><script>__JS__</script></body></html>"""
    replacements = {"__CSS__": CSS, "__JS__": JS, "__DATA__": data,
                    "__SUCCESSES__": str(aggregate["successes"]), "__MEDIAN__": median_text,
                    "__REPLAYS__": str(payload["replays_matched"]),
                    "__COMPARISON__": _image_data(comparison_path), "__TRAJECTORIES__": _image_data(trajectories_path),
                    "__RESULT_TABLE__": _result_table(payload), "__SCOPE_TABLE__": _scope_table(payload),
                    "__RECORDED_SUMMARY__": recorded, "__HASHES__": hashes}
    # One pass avoids interpreting placeholder-like words inside controller prose.
    import re
    document = re.sub(r"__[A-Z_]+__", lambda match: replacements.get(match[0], match[0]), template)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(document, encoding="utf-8")
    return destination


def plot(output=ROOT / "results-navigation", *, plan_path=ROOT / "experiment_plan_v07.json", html_path=None):
    output = Path(output)
    payload = load_inputs(output, plan_path)
    output.mkdir(parents=True, exist_ok=True)
    comparison = plot_comparison(payload, output)
    trajectories = plot_trajectories(payload, output)
    destination = Path(html_path) if html_path is not None else output.parent / "navigation-v0.7-report.html"
    report = render_html(payload, comparison, trajectories, destination)
    return {"outcome_figure": str(comparison), "trajectory_figure": str(trajectories),
            "html_report": str(report), "registered_cases": len(payload["cases"]),
            "llm_records": len(payload["cases"]), "baseline_records": len(payload["cases"]) * 5}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", "--output", type=Path, default=ROOT / "results-navigation")
    parser.add_argument("--plan", type=Path, default=ROOT / "experiment_plan_v07.json")
    parser.add_argument("--html", type=Path)
    args = parser.parse_args()
    print(json.dumps(plot(args.results, plan_path=args.plan, html_path=args.html), indent=2))


if __name__ == "__main__":
    main()
