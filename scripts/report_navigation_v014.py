"""Postrun navigation V0.14 views; this script never selects controller actions.

Final aggregation requires all four frozen-study sessions to be complete, their
exact common-bridge replays to match, and the private evaluator's invariant
audits to pass. The frame builder contains public representations only. Hidden
geometry and all-target scoring appear in explicitly retrospective run fields.
"""
from __future__ import annotations

import argparse
import copy
import html
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies import navigation_v014 as study
from anticipatory_agents import bridge
from anticipatory_agents import navigation_learning_agent as agent
from anticipatory_agents.navigation_learning_cases import SCENARIOS
from anticipatory_agents.navigation_learning_planner import grid_views
from anticipatory_agents.serialization import digest, read_json, write_json


LABELS = {
    "regular_upper": "Regular / upper openings",
    "regular_lower": "Regular / lower openings",
    "exception_upper": "Exception / upper pattern",
    "exception_lower": "Exception / lower pattern",
}
SHORT_LABELS = {
    "regular_upper": "Regular, upper", "regular_lower": "Regular, lower",
    "exception_upper": "Exception, upper", "exception_lower": "Exception, lower",
}


def _ratio(correct, total):
    return correct / total if total else None


def _grid_from_cells(cells, width, height):
    return ["".join("?" if f"{x},{y}" not in cells else
                    "#" if cells[f"{x},{y}"]["blocked"] else "."
                    for x in range(width)) for y in range(height)]


def _forecast_progress(state):
    """Only immutable forecast records and publicly returned resolutions."""
    resolutions = {r["forecast_id"]: r for r in state["forecast_resolutions"]}
    first_by_cell = {}
    for forecast in state["forecasts"]:
        first_by_cell.setdefault((forecast["x"], forecast["y"]), forecast)
    first_tested = [resolutions[f["id"]] for f in first_by_cell.values() if f["id"] in resolutions]
    return {
        "instances": len(state["forecasts"]), "resolved_instances": len(resolutions),
        "correct_instances": sum(r["correct"] for r in resolutions.values()),
        "incorrect_instances": sum(not r["correct"] for r in resolutions.values()),
        "unresolved_instances": len(state["forecasts"]) - len(resolutions),
        "first_unique_targets": len(first_by_cell),
        "first_unique_tested": len(first_tested),
        "first_unique_correct": sum(r["correct"] for r in first_tested),
        "first_unique_incorrect": sum(not r["correct"] for r in first_tested),
        "first_unique_unresolved": len(first_by_cell) - len(first_tested),
    }


def _stage(decision):
    if decision is None:
        return "Initial local observation"
    action = decision["action"]
    if action == "revise_models":
        return {"integrate": "Integrate observed cells", "capture_patch": "Capture an observed patch",
                "project": "Project a spatial hypothesis", "withdraw": "Withdraw a projection"}.get(
                    decision["operation"]["kind"], "Revise the model")
    if action == "replan":
        return "Prepare a route"
    if action == "probe_move":
        return "Probe " + decision["command"]
    return "Execute prepared commands"


def frame(state, *, decision=None, before=None, attempt=None):
    """One compact post-action state, with its pre-action decision unchanged."""
    public = agent.packet(state)
    model, route = public["owned_map_model"], public["installed_route"]
    disclosed = agent.raw_evidence(state)
    prior_disclosed = agent.raw_evidence(before) if before is not None else {}
    prior_observed = agent.current_map_model(before)["observed"] if before is not None else {}
    pending = {}
    for receipt in public["pending_observations"]:
        for cell in receipt["cells"]:
            key = f"{cell['x']},{cell['y']}"
            if key not in model["observed"]:
                item = pending.setdefault(key, {"x": cell["x"], "y": cell["y"],
                    "blocked": cell["blocked"], "evidence_ids": []})
                item["evidence_ids"].append(receipt["id"])
    trail = []
    for receipt in state["observations"]:
        for point in (receipt["from"], receipt["to"]):
            if not trail or trail[-1] != point:
                trail.append(copy.deepcopy(point))
    patterns = [{"id": p["id"], "name": p["name"], "source_bounds": p["source_bounds"],
                 "source_map_model_id": p["source_map_model_id"], "captured_cells": len(p["cells"]),
                 "created_at_tick": p["created_at_tick"],
                 "created_at_decision": p["created_at_decision"]} for p in model["patterns"]]
    audits = {a["projection_id"]: a for a in public["projection_audit"]}
    projections = []
    for p in model["projections"]:
        audit = audits[p["id"]]
        projections.append({"id": p["id"], "pattern_id": p["pattern_id"], "active": p["active"],
            "target_anchor": p["target_anchor"], "quarter_turns": p["quarter_turns"],
            "cell_count": len(p["cells"]), "fresh_forecasts": sum("forecast_id" in c for c in p["cells"]),
            "created_at_tick": p["created_at_tick"], "created_at_decision": p["created_at_decision"],
            "refuting_observation": p["refuting_observation"],
            "matching_disclosed_cells": audit["matching_disclosed_cells"],
            "contradictions": audit["contradictions"],
            "withdrawn_at_decision": p.get("withdrawn_at_decision"),
            "withdrawal_reason": p.get("withdrawal_reason")})
    progress = _forecast_progress(state)
    previous_progress = _forecast_progress(before) if before is not None else {
        "instances": 0, "resolved_instances": 0, "incorrect_instances": 0}
    return {
        "accepted_stage": len(state["events"]), "next_decision_index": state["decision_index"],
        "stage": _stage(decision), "attempt": attempt, "tick": state["clock"],
        "before_tick": before["clock"] if before is not None else None,
        "done": public["done"], "success": state["success"],
        "position": copy.deepcopy(state["position"]), "goal": copy.deepcopy(state["goal"]),
        "map_model_id": model["id"], "execution_model_id": public["owned_execution_model"]["id"],
        "map_views": copy.deepcopy(public["map_views"]),
        "public_disclosed": {"count": len(disclosed),
            "grid": _grid_from_cells(disclosed, model["width"], model["height"])},
        "pending_observation_ids": [o["id"] for o in public["pending_observations"]],
        "pending_cell_overlay": sorted(pending.values(), key=lambda c: (c["y"], c["x"])),
        "newly_disclosed_cells": [[int(v) for v in key.split(",")] for key in sorted(set(disclosed) - set(prior_disclosed))],
        "newly_integrated_cells": [[int(v) for v in key.split(",")] for key in sorted(set(model["observed"]) - set(prior_observed))],
        "route": {"id": route["id"], "mode": route["mode"], "target": route["target"],
            "cursor": route["route_cursor"], "status": route["status"],
            "remaining_path": route["world_path"][route["route_cursor"]:],
            "remaining_commands": route["remaining_commands"], "dependencies": route["dependencies"],
            "planning_cost": route["planning_cost"], "route_length": route["route_length"],
            "shadow": route["shadow"], "shadow_path_differs": route["shadow_path_differs"],
            "shadow_reachability_differs": route["shadow_reachability_differs"]},
        "route_validity": copy.deepcopy(public["route_validity"]),
        "patterns": patterns, "projections": projections, "trail": trail,
        "forecast_progress": progress,
        "new_forecast_instances": progress["instances"] - previous_progress["instances"],
        "newly_resolved_forecasts": progress["resolved_instances"] - previous_progress["resolved_instances"],
        "newly_contradicted_forecasts": progress["incorrect_instances"] - previous_progress["incorrect_instances"],
        "decision": copy.deepcopy(decision), "budgets": copy.deepcopy(public["budgets"]),
    }


def _milestones(frames):
    points = [{"index": 0, "label": "Start"}]
    conditions = [
        ("First integration", lambda f: (f["decision"] or {}).get("operation", {}).get("kind") == "integrate"),
        ("First patch", lambda f: (f["decision"] or {}).get("operation", {}).get("kind") == "capture_patch"),
        ("First projection", lambda f: (f["decision"] or {}).get("operation", {}).get("kind") == "project"),
        ("First changed route", lambda f: (f["decision"] or {}).get("action") == "replan" and f["route"]["shadow_path_differs"]),
        ("First contradiction", lambda f: f["newly_contradicted_forecasts"] > 0),
        ("First withdrawal", lambda f: (f["decision"] or {}).get("operation", {}).get("kind") == "withdraw"),
    ]
    for label, condition in conditions:
        index = next((i for i, f in enumerate(frames) if condition(f)), None)
        if index is not None:
            points.append({"index": index, "label": label})
    points.append({"index": len(frames) - 1, "label": "Final state"})
    return sorted(points, key=lambda p: p["index"])


def collect(session, condition):
    """Reconstruct a completed session from exact retained response bytes."""
    session = Path(session).resolve()
    replay = study.replay(session)
    if not replay["matched"]:
        raise ValueError("Replay failed for " + session.name + ": " + json.dumps(replay))
    runtime, metadata = bridge._load_runtime(session)
    study_metadata = read_json(session / "private/study_metadata.json")
    if study_metadata["condition"] != condition:
        raise ValueError("Manifest condition differs from retained study metadata")
    state = read_json(session / "private/initial_state.json")
    frames = [frame(state)]
    attempts = []
    for directory in bridge._attempts(session):
        request = runtime.packet(state)
        if request != read_json(directory / "request.json"):
            raise ValueError("Request differs during collection: " + str(directory))
        before = state
        raw = (directory / "response.txt").read_bytes()
        state, result, decision = bridge._apply_raw(runtime, state, raw)
        if result != read_json(directory / "result.json"):
            raise ValueError("Result differs during collection: " + str(directory))
        entry = {"attempt": directory.name, "accepted": result["accepted"],
                 "error": result.get("error"), "before_tick": before["clock"], "after_tick": state["clock"],
                 "request_packet_id": request.get("packet_id"), "decision": copy.deepcopy(decision),
                 "raw_response_path": str((directory / "response.txt").relative_to(ROOT))}
        if result["accepted"]:
            frames.append(frame(state, decision=decision, before=before, attempt=directory.name))
            entry["frame_index"] = len(frames) - 1
        attempts.append(entry)
    if state != read_json(session / "private/state.json"):
        raise ValueError("Final state differs during collection")
    native = runtime.summary(state)
    if not native["completed"]:
        raise ValueError("Session remains unfinished: " + session.name)
    private = runtime.summary(state, evaluator=True)
    if private != read_json(session / "private/evaluation.json"):
        raise ValueError("Retained evaluator output differs")
    evaluation = private["evaluation"]
    if not evaluation["invariant_audit"]["passed"]:
        raise ValueError("Evaluation invariant failure: " + json.dumps(evaluation["invariant_audit"]))
    tested = evaluation["observed_testing"]["first_eligible_forecast_per_cell"]
    retrospective = evaluation["retrospective_private_scoring"]["first_eligible_forecast_per_cell"]
    influence = evaluation["planning_influence"]
    repairs = evaluation["contradiction_repairs"]
    population = evaluation["forecast_population"]
    model = agent.current_map_model(state)
    metrics = {
        **copy.deepcopy(native),
        "shortest_true_path_retrospective": private["shortest_true_path"],
        "excess_ticks_over_full_knowledge_shortest_path":
            native["elapsed_ticks"] - private["shortest_true_path"]
            if native["success"] and private["shortest_true_path"] is not None else None,
        "unique_forecast_targets": population["eligible_unique_target_cells"],
        "unique_targets_unresolved_by_observation": population["unique_targets_unresolved_by_observation"],
        "tested_unique_correct": tested["correct"], "tested_unique_total": tested["scorable"],
        "tested_unique_accuracy": tested["accuracy"],
        "retrospective_unique_correct": retrospective["correct"],
        "retrospective_unique_total": retrospective["scorable"],
        "retrospective_unique_accuracy": retrospective["accuracy"],
        "plans_using_predicted_cells": influence["plans_using_predicted_cells"],
        "plans_differing_from_shadow": influence["plans_differing_from_shadow"],
        "plans_with_changed_reachability": influence["plans_with_changed_reachability"],
        "plans_with_changed_estimated_cost": influence["plans_with_changed_estimated_cost"],
        "contradicted_forecast_instances": repairs["contradicted_eligible_forecast_instances"],
        "contradicted_unique_cells": len({tuple(r["position"]) for r in repairs["details"]}),
        "withdrawn_projections": sum(not p["active"] for p in model["projections"]),
    }
    if len(frames) != native["accepted_decisions"] + 1:
        raise ValueError("Accepted-frame count does not match native summary")
    return {
        "condition": condition, "condition_label": LABELS.get(condition, condition),
        "session": str(session.relative_to(ROOT)), "metadata": metadata,
        "study_metadata": study_metadata, "metrics": metrics, "native_summary": native,
        "evaluation": evaluation, "replay": replay, "frames": frames,
        "milestones": _milestones(frames), "attempts": attempts,
        "observations": copy.deepcopy(state["observations"]),
        "forecast_history": copy.deepcopy(state["forecasts"]),
        "forecast_resolutions": copy.deepcopy(state["forecast_resolutions"]),
        "pattern_artifacts": copy.deepcopy(model["patterns"]),
        "projection_artifacts": copy.deepcopy(model["projections"]),
        "retrospective_truth": {"grid": copy.deepcopy(state["case"]["grid"]),
            "width": model["width"], "height": model["height"],
            "free_cells": sum(row.count(".") for row in state["case"]["grid"]),
            "shortest_path": private["shortest_true_path"], "never_shown_to_controller": True},
    }


def build(output):
    """Write final report artifacts only after every completion/validation gate."""
    frozen = study.verify_freeze()
    if not frozen["matched"]:
        raise ValueError("Frozen sources changed: " + json.dumps(frozen))
    manifest = read_json(study.STUDY_ROOT / "study.json")
    rows = manifest["sessions"]
    if (len(rows) != 4 or {r["condition"] for r in rows} != set(SCENARIOS)
            or len({r["session"] for r in rows}) != 4):
        raise ValueError("Final report requires exactly the four declared conditions and distinct sessions")
    if manifest["source_freeze_sha256"] != frozen["freeze_sha256"]:
        raise ValueError("Study manifest refers to a different source freeze")
    unfinished = []
    for row in rows:
        state = read_json(ROOT / row["session"] / "private/state.json")
        if not agent.summary(state)["completed"]:
            unfinished.append(row["session"])
    if unfinished:
        raise ValueError("No final aggregation while sessions are unfinished: " + ", ".join(unfinished))
    runs = [collect(ROOT / row["session"], row["condition"]) for row in rows]
    summary = {
        "live_runs": len(runs), "completed_runs": sum(r["metrics"]["completed"] for r in runs),
        "goals_reached": sum(r["metrics"]["success"] for r in runs),
        "accepted_decisions": sum(r["metrics"]["accepted_decisions"] for r in runs),
        "rejected_submissions": sum(r["metrics"]["rejected_submissions"] for r in runs),
        "exact_replays": sum(r["replay"]["matched"] for r in runs),
        "invariant_audits_passed": sum(r["evaluation"]["invariant_audit"]["passed"] for r in runs),
        "forecast_instances": sum(r["metrics"]["forecast_instances"] for r in runs),
        "unique_episode_cell_targets": sum(r["metrics"]["unique_forecast_targets"] for r in runs),
        "tested_unique_correct": sum(r["metrics"]["tested_unique_correct"] for r in runs),
        "tested_unique_total": sum(r["metrics"]["tested_unique_total"] for r in runs),
        "retrospective_unique_correct": sum(r["metrics"]["retrospective_unique_correct"] for r in runs),
        "retrospective_unique_total": sum(r["metrics"]["retrospective_unique_total"] for r in runs),
        "plans_using_predicted_cells": sum(r["metrics"]["plans_using_predicted_cells"] for r in runs),
        "plans_differing_from_shadow": sum(r["metrics"]["plans_differing_from_shadow"] for r in runs),
        "contradicted_forecast_instances": sum(r["metrics"]["contradicted_forecast_instances"] for r in runs),
        "counting_scope": "Cell targets are unique within an episode. Cells, forecasts, and plans are not independent trials.",
    }
    summary["tested_unique_accuracy"] = _ratio(summary["tested_unique_correct"], summary["tested_unique_total"])
    summary["retrospective_unique_accuracy"] = _ratio(summary["retrospective_unique_correct"], summary["retrospective_unique_total"])
    data = {
        "version": "0.14", "title": "Constructing a map through experience and spatial analogy",
        "scope": manifest["scope"], "study_manifest": manifest, "source_freeze": frozen,
        "prelive": read_json(ROOT / "validation/v014-prelive.json"), "summary": summary, "runs": runs,
        "controller_provenance": "One fresh LLM context per episode. Recorded replay creates no fresh inference. Model backend version, pure inference latency, and token usage are not separately verified here.",
        "interpretation": {
            "construction": "Only the occupied starting cell is initially accepted as free. Passive local observations enter the owned map through explicit integration. The LLM chooses patches, projection transforms, withdrawal, targets, and planning modes.",
            "primary_prediction_measure": "Earliest eligible prediction per target cell. Tested-subset accuracy uses the first later raw observation; all-target retrospective accuracy uses private fixed truth. Unobserved targets remain untested by the controller even when scored retrospectively.",
            "influence": "Shadow plans remove projections from the same accepted state and planning mode. Changed paths demonstrate influence under this scaffold, not causal navigation benefit.",
            "historical_dependencies": "Plans using predicted cells are counted at installation. The repair fields installed_plan_depended_on_projection and installed_plan_depended_on_cell inspect original plan assumptions, not current remaining dependence after compatible observations. A first_replan is the first later replan in time; the field alone does not establish why it occurred.",
            "scaffold": "Fixed geometry; exact localization; calibrated cardinal commands; passive unoccluded Manhattan-radius-2 sensor after each movement attempt. Deterministic weighted A* uses cost 1 for observed/predicted-free cells and 3 for unknown/conflict cells in explore mode. Physical moves each cost one tick.",
            "limits": "Four small descriptive trajectories, same-scale translated/rotated patch hypotheses, no reliability estimate or unscaffolded-discovery claim. Projections can repeat targets; counts are not independent samples. The native stored model is external state, not access to neural internals.",
        },
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "navigation-v0.14-evidence.json", data)
    render_html(data, output / "navigation-v0.14-report.html")
    plot_results(data, output / "navigation-v0.14-results.png")
    print(json.dumps(summary, indent=2, allow_nan=False))
    return data


def _fraction(correct, total):
    return f"{correct}/{total}" if total else "—"


def render_html(data, path):
    rows = []
    for index, run in enumerate(data["runs"]):
        m = run["metrics"]
        outcome = "Goal reached" if m["success"] else "Horizon reached"
        rows.append(f'<tr data-run="{index}"><td>{html.escape(run["condition_label"])}</td>'
            f'<td>{outcome}</td><td>{m["elapsed_ticks"]}</td>'
            f'<td>{m["captured_patterns"]} / {m["projected_instances"]}</td>'
            f'<td>{_fraction(m["tested_unique_correct"], m["tested_unique_total"])}</td>'
            f'<td>{_fraction(m["retrospective_unique_correct"], m["retrospective_unique_total"])}</td>'
            f'<td>{m["unique_targets_unresolved_by_observation"]}</td>'
            f'<td>{m["plans_differing_from_shadow"]}</td></tr>')
    source = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    summary = data["summary"]
    page = TEMPLATE.replace("__DATA__", source).replace("__ROWS__", "".join(rows))
    page = page.replace("__GOALS__", f'{summary["goals_reached"]}/{summary["live_runs"]}')
    page = page.replace("__DECISIONS__", str(summary["accepted_decisions"]))
    page = page.replace("__REPLAYS__", str(summary["exact_replays"]))
    Path(path).write_text(page, encoding="utf-8")


def plot_results(data, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    runs = data["runs"]
    y = np.arange(len(runs))
    fig, axes = plt.subplots(1, 3, figsize=(16.2, 6.1), gridspec_kw={"width_ratios": [1.1, 1.3, 1.2]})
    blue, gold, gray = "#176f91", "#c9872c", "#8999a0"
    ticks = [r["metrics"]["elapsed_ticks"] for r in runs]
    bars = axes[0].barh(y, ticks, color=[blue if r["metrics"]["success"] else gray for r in runs], height=.56)
    axes[0].bar_label(bars, labels=[str(t) + (" ✓" if r["metrics"]["success"] else " (failed)") for t, r in zip(ticks, runs)], padding=4, fontsize=10)
    for i, run in enumerate(runs):
        shortest = run["metrics"]["shortest_true_path_retrospective"]
        if shortest is not None:
            axes[0].plot([shortest, shortest], [i - .34, i + .34], color="#243e48", linewidth=2)
    axes[0].set_yticks(y, [SHORT_LABELS.get(r["condition"], r["condition"]) for r in runs])
    axes[0].set_xlim(0, max(ticks + [1]) * 1.25)
    axes[0].set_title("Navigation", loc="left", fontweight="bold")
    axes[0].set_xlabel("Movement ticks; tick mark = full-map shortest path")
    for offset, prefix, color, label in ((-.17, "tested", blue, "Later observed subset"),
                                         (.17, "retrospective", gold, "All targets, private truth")):
        values = [100 * r["metrics"][prefix + "_unique_accuracy"]
                  if r["metrics"][prefix + "_unique_accuracy"] is not None else 0 for r in runs]
        bars = axes[1].barh(y + offset, values, height=.29, color=color, label=label)
        axes[1].bar_label(bars, labels=[_fraction(r["metrics"][prefix + "_unique_correct"], r["metrics"][prefix + "_unique_total"]) for r in runs], padding=4, fontsize=9)
    axes[1].set_xlim(0, 135); axes[1].set_xticks([0, 25, 50, 75, 100]); axes[1].set_yticks(y, [])
    axes[1].set_title("First prediction per target cell", loc="left", fontweight="bold")
    axes[1].set_xlabel("Correct (%) · labels show correct / scored")
    axes[1].legend(loc="upper center", bbox_to_anchor=(.5, -.18), fontsize=9, frameon=False)
    for offset, key, color, label in ((-.17, "plans_using_predicted_cells", blue, "Predicted cells at installation"),
                                    (.17, "plans_differing_from_shadow", gold, "Path differs without projections")):
        values = [r["metrics"][key] for r in runs]
        bars = axes[2].barh(y + offset, values, height=.29, color=color, label=label)
        axes[2].bar_label(bars, padding=4, fontsize=10)
    largest = max([r["metrics"][k] for r in runs for k in ("plans_using_predicted_cells", "plans_differing_from_shadow")] + [1])
    axes[2].set_xlim(0, largest * 1.28 + .5); axes[2].set_yticks(y, [])
    axes[2].set_title("Influence on prepared routes", loc="left", fontweight="bold")
    axes[2].set_xlabel("Plan count · influence is not navigation benefit")
    axes[2].legend(loc="upper center", bbox_to_anchor=(.5, -.18), fontsize=9, frameon=False)
    for ax in axes:
        ax.invert_yaxis(); ax.spines[["top", "right", "left"]].set_visible(False)
        ax.grid(axis="x", alpha=.15); ax.set_axisbelow(True); ax.tick_params(labelsize=10)
    fig.suptitle("Navigation v0.14 · constructing a map through experience", x=.02, ha="left", fontsize=18, fontweight="bold")
    fig.text(.02, .035, "Four fresh LLM trajectories. Unique means within an episode; cells and plans are not independent trials.\nPredicted-free costs 1; unknown/conflict costs 3. Exact local sensing, reliable commands, and deterministic A* are supplied.", fontsize=10, color="#435a64")
    fig.tight_layout(rect=[0, .1, 1, .92])
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


TEMPLATE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Navigation v0.14 — constructing a map through experience</title>
<style>
:root{--ink:#193641;--muted:#536e79;--blue:#176f91;--gold:#bd7c24;--purple:#9360a6;--line:#d7e2e7;--paper:#f4f7f8}*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 system-ui,sans-serif}main{max-width:1320px;margin:auto;padding:38px 28px 60px}h1{font-size:clamp(29px,4.2vw,48px);line-height:1.12;max-width:1000px;margin:12px 0 18px}h2{font-size:25px;margin:34px 0 12px}h3{font-size:17px;margin:0 0 8px}.eyebrow{color:var(--blue);font-size:12px;letter-spacing:.12em;font-weight:750}.intro{font-size:18px;max-width:1000px;color:var(--muted)}.small{font-size:13px;color:var(--muted)}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:15px;margin:24px 0}.card,.panel{background:white;border:1px solid var(--line);border-radius:10px;padding:20px}.card strong{display:block;font-size:32px;color:var(--blue)}.card span{font-size:13px;color:var(--muted)}.note{background:#fff6e5;border-left:4px solid #d9a64b;padding:14px 18px;margin:20px 0}.table-wrap{overflow:auto}table{width:100%;border-collapse:collapse;background:white;font-size:13px}th,td{text-align:left;padding:10px;border-bottom:1px solid var(--line);vertical-align:top}th{background:#e8f0f3}tr[data-run]{cursor:pointer}tr[data-run]:hover,tr[data-run].selected{background:#e9f5fa}.toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center}select,button{font:inherit;color:var(--ink);border:1px solid #acc0ca;background:white;border-radius:5px;padding:7px 10px;max-width:100%}button{cursor:pointer}button:disabled{opacity:.45;cursor:default}input[type=range]{width:290px;max-width:100%}.milestones{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}.milestones button{font-size:12px;padding:5px 8px}.metrics{display:flex;flex-wrap:wrap;gap:18px;margin:16px 0}.metrics span{font-size:12px;color:var(--muted)}.metrics b{display:block;font-size:21px;color:var(--ink)}.mapbox{overflow:hidden;background:#fbfdfe;border:1px solid var(--line);margin:8px 0 12px;min-width:0;width:100%}.mapbox svg{display:block;width:100%;height:auto}.maphead{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-top:18px}.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--muted);margin:12px 0}.swatch{display:inline-block;width:13px;height:13px;vertical-align:-2px;margin-right:4px;border:1px solid #a9bac3}.detail-grid{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:20px}.label{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);font-weight:700}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.45 ui-monospace,monospace;background:#edf3f5;border-radius:6px;padding:12px;max-height:400px;overflow:auto}details{margin:14px 0}summary{cursor:pointer;color:var(--blue);font-weight:650}.sentence{margin:6px 0}.patterns td{font-size:12px}code{overflow-wrap:anywhere}.forecast-row{display:flex;flex-wrap:wrap;gap:20px;font-size:14px;margin:12px 0}.footer{margin-top:35px;border-top:1px solid var(--line);padding-top:16px}@media(max-width:760px){main{padding:22px 14px}.detail-grid{grid-template-columns:1fr}.panel{padding:13px}.cards{gap:8px}.card{padding:13px}.card strong{font-size:26px}}
</style></head><body><main>
<div class="eyebrow">ANTICIPATORY AGENTS / NAVIGATION V0.14</div>
<h1>Constructing a map through experience—and testing a spatial analogy</h1>
<p class="intro">The controller begins with one accepted free cell and a local observation. It can integrate evidence, capture a partial observed patch, project that structure elsewhere, and prepare a route using explicitly labeled assumptions. These are the retained live choices and their consequences.</p>
<div class="cards"><div class="card"><strong>__GOALS__</strong><span>Recorded goal arrivals</span></div><div class="card"><strong>__DECISIONS__</strong><span>Accepted live decisions</span></div><div class="card"><strong>__REPLAYS__</strong><span>Exact recorded replays</span></div></div>
<div class="note"><b>Four descriptive trajectories.</b> No success or pattern discovery is assumed. Tested prediction accuracy uses later observations. Retrospective accuracy also scores targets the controller never visited, using the private fixed territory. The first eligible prediction for each cell is primary; forecasts, cells, and plans are not independent trials.</div>
<h2>Recorded outcomes</h2><p class="small">Prediction fractions are correct / scored, using the earliest eligible forecast per target cell within each episode. “Untested” means the target was never subsequently disclosed to the controller. Shadow-path differences show influence under the declared planner; they do not measure a causal navigation benefit. Click a row to inspect its recording.</p>
<div class="table-wrap"><table><thead><tr><th>Condition</th><th>Outcome</th><th>Ticks</th><th>Patches / projections</th><th>Later tested</th><th>All targets, retrospective</th><th>Untested targets</th><th>Changed shadow paths</th></tr></thead><tbody>__ROWS__</tbody></table></div>
<h2>Watch the owned map develop</h2><div class="panel"><div class="toolbar"><label for="run">Episode</label><select id="run"></select><button id="previous">← Previous</button><button id="next">Next →</button><input id="step" aria-label="Recorded decision stage" type="range" min="0" value="0"><span id="stepLabel" class="small"></span></div>
<div class="milestones" id="milestones"></div><p class="small">Maps, versions, and forecast counters show state <b>after</b> the selected accepted decision. Its anticipation was committed <b>before</b> execution. Integration, projection, and replanning use no physical ticks, so several stages may share a tick. A movement batch can return several observations together.</p>
<div class="metrics" id="metrics"></div>
<div class="maphead"><h3>Accepted spatial model and remaining prepared route</h3><label class="small">Layer <select id="layer"><option value="effective">Accepted map: observations + predictions</option><option value="observed">Accepted observed cells only</option><option value="disclosed">All publicly sensed cells</option></select></label></div>
<div id="modelMap" class="mapbox"></div>
<div class="legend"><span><i class="swatch" style="background:#eef3f5"></i>Observed free</span><span><i class="swatch" style="background:#71858e"></i>Observed wall</span><span><i class="swatch" style="background:repeating-linear-gradient(45deg,#d7edf7,#d7edf7 3px,#a6cfdf 3px,#a6cfdf 4px)"></i>Predicted free</span><span><i class="swatch" style="background:repeating-linear-gradient(45deg,#39718a,#39718a 3px,#83b3c9 3px,#83b3c9 4px)"></i>Predicted wall</span><span><i class="swatch" style="background:#fff1d5"></i>Conflict (!)</span><span><i class="swatch" style="background:#fff"></i>Unknown (?)</span><span>Amber corner: sensed, not integrated</span><span>Purple route · dashed if invalid</span><span>A = position · G = goal</span></div>
<div class="maphead"><h3>Actual territory — retrospective evaluator view</h3><span class="small">Hidden from live controllers</span></div><div id="actualMap" class="mapbox"></div>
<div class="forecast-row" id="forecastProgress"></div>
<div class="detail-grid"><div><div class="label">Chosen action and pre-action anticipation</div><h3 id="stageTitle"></h3><p class="sentence" id="rationale"></p><p class="sentence" id="expected"></p><p class="sentence small" id="refute"></p><details><summary>Exact submitted decision</summary><pre id="decision"></pre></details></div><div><div class="label">Preparation and version dependencies</div><pre id="versions"></pre><details><summary>Pending observations and native map counts</summary><pre id="pending"></pre></details></div></div>
<details open><summary>Captured patches and projected instances at this stage</summary><div class="table-wrap"><table class="patterns"><thead><tr><th>Patch</th><th>Source rectangle</th><th>Observed source cells</th></tr></thead><tbody id="patterns"></tbody></table></div><div class="table-wrap"><table class="patterns"><thead><tr><th>Projection</th><th>Source patch</th><th>Target / rotation</th><th>Status</th><th>Fresh predictions</th><th>Disclosed contradictions</th></tr></thead><tbody id="projections"></tbody></table></div></details>
<details><summary>Prediction scores, repairs, and replay for this episode</summary><p class="small">Plans using predicted cells are counted <b>when installed</b>. The repair fields <code>installed_plan_depended_on_projection</code> and <code>installed_plan_depended_on_cell</code> describe the original preparation; compatible observations may remove the remaining route’s need for a projection. <code>first_replan</code> means the first later replan in time. Its presence alone does not establish a response to that particular contradiction.</p><pre id="evaluation"></pre></details></div>
<h2>What this demonstration can establish</h2><div class="panel"><p><b>Construction and prediction are separate operations.</b> Observations enter the owned map through explicit integration. A captured patch contains only integrated source observations. A transformed projection remains a hypothesis, including when it influences a prepared route. New observations can contradict that projection and override individual target cells; historical forecasts remain available for scoring after withdrawal.</p><p><b>The controller selects analogies; the machinery carries them out.</b> The LLM chooses the source rectangle, target anchor, rotation, planning mode, and when to revise or withdraw. Exact copying and coordinate transforms are supplied operations. This is same-scale structural recurrence, not evidence that the agent has learned a fractal law or a general spatial grammar.</p><p><b>Shadow plans expose influence.</b> A shadow plan uses the same accepted state, target, and planning mode with projections made inactive. The difference can show that the hypothesis affects preparation. There is no separate live no-projection controller trajectory, so this comparison cannot estimate navigation benefit.</p><p><b>The scaffold matters.</b> Localization and the cardinal command mapping are correct. A passive exact sensor reports a Manhattan-radius-2 neighborhood after movement and sees through walls. Weighted A* is deterministic: observed/predicted-free cells cost 1, while unknown/conflicted cells cost 3 in explore mode. These are planning preferences; each physical movement attempt costs one tick. Meta operations have count budgets but no simulated time cost.</p><p><b>Scope.</b> Four fresh contexts, frozen deterministic territories, one trajectory per condition. Prediction targets may be dependent and selected by the controller. No reliability rate, causal treatment effect, token-efficiency result, or neural-internal-state claim follows from these records.</p><details><summary>Full provenance and validation</summary><pre id="provenance"></pre></details></div>
<div class="footer small">This offline report contains its own data and makes no network requests. Exact source, raw public packets and response bytes, tests, the prospective freeze, and replay commands accompany the source bundle. Actual maps and private all-target scores are labeled retrospective throughout.</div>
</main><script>const D=__DATA__;
const $=id=>document.getElementById(id);let active=0,index=0;const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
for(let i=0;i<D.runs.length;i++){const o=document.createElement('option');o.value=i;o.textContent=D.runs[i].condition_label;$('run').appendChild(o)}
function grid(rows,status,f,actual){
const box=$(actual?'actualMap':'modelMap'),w=box.clientWidth||600,p=25,right=8,top=26,s=(w-p-right)/rows[0].length,h=top+rows.length*s+9,id=actual?'truth':'owned';
const xStep=s>=28?1:s>=16?2:s>=8?5:10,yStep=s>=18?1:s>=9?2:3,cellText=s>=20;
let out=`<svg role="img" aria-label="${actual?'Retrospective actual territory':'Agent spatial representation'} at tick ${f.tick}" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><defs><pattern id="${id}pred" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#d8edf6"/><path d="M-1 1 L1 -1 M0 6 L6 0 M5 7 L7 5" stroke="#9bc6da" stroke-width="1"/></pattern><pattern id="${id}predwall" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#39718a"/><path d="M-1 1 L1 -1 M0 6 L6 0 M5 7 L7 5" stroke="#83b3c9" stroke-width="1"/></pattern></defs>`;
for(let x=0;x<rows[0].length;x++)if(x%xStep===0||x===rows[0].length-1)out+=`<text x="${p+(x+.5)*s}" y="16" text-anchor="middle" font-size="11" fill="#526b76">${x}</text>`;
const pending=new Set(f.pending_cell_overlay.map(c=>c.x+','+c.y));
for(let y=0;y<rows.length;y++){
if(y%yStep===0||y===rows.length-1)out+=`<text x="12" y="${top+(y+.5)*s+4}" text-anchor="middle" font-size="11" fill="#526b76">${y}</text>`;
for(let x=0;x<rows[y].length;x++){
const value=rows[y][x],kind=actual?'O':status[y][x];let fill=value==='#'?'#71858e':'#eef3f5',label='',labelColor='#315769';
if(kind==='?'){fill='#ffffff';label='?'}
if(kind==='P'){fill=`url(#${id}${value==='#'?'predwall':'pred'})`;label=value==='#'?'P×':'P';if(value==='#')labelColor='#ffffff'}
if(kind==='C'){fill='#fff1d5';label='!'}
const description=actual?'actual '+(value==='#'?'blocked':'free')+' (retrospective)':kind==='?'?'unknown':kind==='C'?'conflicting predictions':(kind==='P'?'predicted ':'observed ')+(value==='#'?'blocked':'free');
const gap=s>=12?1:.35;
out+=`<g><title>[${x},${y}] ${esc(description)}</title><rect x="${p+x*s+gap}" y="${top+y*s+gap}" width="${s-2*gap}" height="${s-2*gap}" fill="${fill}" stroke="#d6e1e6" stroke-width="${s>=12?.6:.35}"/>`;
if(label&&cellText)out+=`<text x="${p+(x+.5)*s}" y="${top+(y+.5)*s+4}" text-anchor="middle" font-size="11" fill="${labelColor}">${label}</text>`;
if(!actual&&pending.has(x+','+y)){const corner=Math.min(6,s*.5);out+=`<path d="M${p+(x+1)*s-gap-corner} ${top+y*s+gap} h${corner} v${corner} Z" fill="#d29b32"/>`}
out+='</g>'}}
const pt=q=>`${p+(q[0]+.5)*s},${top+(q[1]+.5)*s}`;
if(f.trail.length>1)out+=`<polyline points="${f.trail.map(pt).join(' ')}" fill="none" stroke="#176f91" stroke-width="${Math.max(1,Math.min(2,s*.1))}" stroke-dasharray="2 4" opacity=".75"/>`;
if(!actual&&f.route.remaining_path.length>1)out+=`<polyline points="${f.route.remaining_path.map(pt).join(' ')}" fill="none" stroke="#9360a6" stroke-width="${Math.max(1.4,Math.min(3,s*.13))}" ${f.route_validity.status==='invalid'?'stroke-dasharray="6 4"':''} opacity=".9"/>`;
for(const [q,color,text] of [[f.goal,'#a66a16','G'],[f.position,'#176f91','A']])out+=`<circle cx="${p+(q[0]+.5)*s}" cy="${top+(q[1]+.5)*s}" r="${Math.max(7,Math.min(10,s*.4))}" fill="${color}"/><text x="${p+(q[0]+.5)*s}" y="${top+(q[1]+.5)*s+4}" text-anchor="middle" font-size="11" font-weight="bold" fill="white">${text}</text>`;
return out+'</svg>'}
function renderMaps(){const r=D.runs[active],f=r.frames[index];let rows=f.map_views.effective,status=f.map_views.status;const layer=$('layer').value;if(layer==='observed'){rows=f.map_views.observed;status=rows.map(row=>Array.from(row,ch=>ch==='?'?'?':'O').join(''))}if(layer==='disclosed'){rows=f.public_disclosed.grid;status=rows.map(row=>Array.from(row,ch=>ch==='?'?'?':'O').join(''))}$('modelMap').innerHTML=grid(rows,status,f,false);$('actualMap').innerHTML=grid(r.retrospective_truth.grid,null,f,true)}
function render(){const r=D.runs[active];index=Math.max(0,Math.min(index,r.frames.length-1));const f=r.frames[index],c=f.map_views.counts,p=f.forecast_progress;$('run').value=active;$('step').max=r.frames.length-1;$('step').value=index;$('stepLabel').textContent=`${index} / ${r.frames.length-1} accepted decisions`;$('previous').disabled=index===0;$('next').disabled=index===r.frames.length-1;document.querySelectorAll('tr[data-run]').forEach(tr=>tr.classList.toggle('selected',+tr.dataset.run===active));
$('metrics').innerHTML=[['Tick',f.tick],['Accepted observed',c.observed],['Predicted',c.predicted],['Conflict',c.conflict],['Unknown',c.unknown],['Publicly sensed',f.public_disclosed.count],['Route',f.route_validity.status]].map(([k,v])=>`<span>${esc(k)}<b>${esc(v)}</b></span>`).join('');
renderMaps();
$('forecastProgress').innerHTML=`<span>First predictions: <b>${p.first_unique_targets}</b> target cells</span><span>Later tested: <b>${p.first_unique_correct}/${p.first_unique_tested}</b> correct</span><span>Still untested: <b>${p.first_unique_unresolved}</b></span><span>New contradictions this action: <b>${f.newly_contradicted_forecasts}</b> forecast instances</span>`;
$('stageTitle').textContent=f.stage;$('rationale').textContent=f.decision?f.decision.rationale:'Only the occupied starting cell is initially accepted. The first local sensor receipt is available for integration.';$('expected').textContent=f.decision?'Expected: '+f.decision.anticipation.expected:'';$('refute').textContent=f.decision?'Could refute: '+f.decision.anticipation.could_refute:'';$('decision').textContent=JSON.stringify(f.decision,null,2);
$('versions').textContent=JSON.stringify({state_after_tick:f.tick,assessment_before_tick:f.before_tick,map_model:f.map_model_id,execution_model:f.execution_model_id,plan:f.route.id,mode:f.route.mode,target:f.route.target,remaining_commands:f.route.remaining_commands,compiled_from:f.route.dependencies,validity:f.route_validity,shadow_path_differs:f.route.shadow_path_differs,shadow_reachability_differs:f.route.shadow_reachability_differs},null,2);
$('pending').textContent=JSON.stringify({pending_observation_ids:f.pending_observation_ids,sensed_not_integrated:f.pending_cell_overlay,newly_disclosed_cells:f.newly_disclosed_cells,newly_integrated_cells:f.newly_integrated_cells,native_counts:f.map_views.counts},null,2);
$('patterns').innerHTML=f.patterns.length?f.patterns.map(p=>`<tr><td>${esc(p.id)} · ${esc(p.name)}</td><td>${esc(JSON.stringify(p.source_bounds))}</td><td>${p.captured_cells}</td></tr>`).join(''):'<tr><td colspan="3">No patch captured at this stage.</td></tr>';$('projections').innerHTML=f.projections.length?f.projections.map(p=>`<tr><td>${esc(p.id)}</td><td>${esc(p.pattern_id)}</td><td>${esc(JSON.stringify(p.target_anchor))} · ${p.quarter_turns*90}°</td><td>${p.active?'active':'withdrawn'}</td><td>${p.fresh_forecasts}</td><td>${p.contradictions.length}</td></tr>`).join(''):'<tr><td colspan="6">No projected instance at this stage.</td></tr>';
$('evaluation').textContent=JSON.stringify({forecast_population:r.evaluation.forecast_population,observed_testing:r.evaluation.observed_testing,retrospective_private_scoring:r.evaluation.retrospective_private_scoring,planning_influence:r.evaluation.planning_influence,contradiction_repairs:r.evaluation.contradiction_repairs,replay:r.replay},null,2);$('provenance').textContent=JSON.stringify({scope:D.scope,controller_provenance:D.controller_provenance,interpretation:D.interpretation,source_freeze:D.source_freeze,summary:D.summary,prelive:D.prelive},null,2)}
function selectRun(value){active=value;index=0;$('milestones').replaceChildren();for(const m of D.runs[active].milestones){const b=document.createElement('button');b.type='button';b.textContent=m.label;b.onclick=()=>{index=m.index;render()};$('milestones').appendChild(b)}render()}
$('run').onchange=()=>selectRun(+$('run').value);$('step').oninput=()=>{index=+$('step').value;render()};$('previous').onclick=()=>{index--;render()};$('next').onclick=()=>{index++;render()};$('layer').onchange=()=>render();document.querySelectorAll('tr[data-run]').forEach(tr=>tr.onclick=()=>{selectRun(+tr.dataset.run);$('run').scrollIntoView({behavior:'smooth',block:'start'})});selectRun(0);
let mapWidth=$('modelMap').clientWidth;const resizeMaps=()=>{const width=$('modelMap').clientWidth;if(width!==mapWidth){mapWidth=width;renderMaps()}};if(typeof ResizeObserver!=='undefined'){new ResizeObserver(resizeMaps).observe($('modelMap'))}else{window.addEventListener('resize',resizeMaps)}
</script></body></html>'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v014")
    arguments = parser.parse_args()
    build(arguments.output)
