#!/usr/bin/env python3
"""Build source-backed static figures and an offline interactive results report."""
from __future__ import annotations

import base64
import html
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from anticipatory_agents.serialization import read_json, write_json
from freeze_thermal import require_verified

SCENARIOS = ("clean", "loss", "heater", "both")
NAMES = {"clean": "Unchanged plant", "loss": "More heat loss", "heater": "Weaker heater", "both": "Both changes"}
ORDER = ("fresh_llm", "adaptive_predictive", "fixed_model_predictive", "reactive_thermostat", "current_truth_reference")
LABELS = {"fresh_llm": "Fresh LLM", "adaptive_predictive": "Adaptive predictive",
          "fixed_model_predictive": "Fixed-model predictive", "reactive_thermostat": "Reactive thermostat",
          "current_truth_reference": "Privileged reference"}
COLORS = {"fresh_llm": "#067a70", "adaptive_predictive": "#3877b5", "fixed_model_predictive": "#d77e31",
          "reactive_thermostat": "#aa6571", "current_truth_reference": "#7b6ba8"}


def setup_style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#becbc8", "axes.labelcolor": "#304b48",
                         "text.color": "#193d38", "xtick.color": "#54706b", "ytick.color": "#54706b",
                         "figure.facecolor": "#f8fbf9", "axes.facecolor": "white", "savefig.facecolor": "#f8fbf9"})


def shade_bands(ax, task, bottom=15, top=23):
    duration = task["minutes_per_step"]
    for step, occupied in enumerate(task["occupied"]):
        band = task["occupied_band_c"] if occupied else task["unoccupied_band_c"]
        ax.fill_between([step * duration, (step + 1) * duration], band[0], band[1],
                        color="#dbece4", alpha=.62, linewidth=0, zorder=0)
    ax.axvline(80, color="#788e88", linestyle=(0, (3, 3)), linewidth=1)
    ax.set_xlim(0, task["steps"] * duration)
    ax.set_ylim(bottom, top)
    ax.grid(axis="y", color="#e4ebe8", linewidth=.6)


def comparison_figure(data, output):
    task = data["task"]
    index = {(row["scenario"], row["controller"]): row for row in data["runs"]}
    figure, axes = plt.subplots(4, 2, figsize=(14, 13), gridspec_kw={"width_ratios": [1.7, 1]})
    figure.subplots_adjust(left=.065, right=.985, top=.91, bottom=.16, hspace=.36, wspace=.35)
    figure.suptitle("V0.10 · Thermal control with an owned model of heater memory", fontsize=19, weight="bold", x=.04, y=.975, ha="left")
    for row_index, scenario in enumerate(SCENARIOS):
        temp, bars = axes[row_index]
        shade_bands(temp, task)
        for controller in reversed(ORDER):
            row = index[(scenario, controller)]
            times = [0] + [obs["return_step"] * 10 for obs in row["observations"]]
            values = [task["initial_temperature_c"]] + [obs["temperature_after_c"] for obs in row["observations"]]
            linestyle = "-" if controller == "fresh_llm" else ("--" if controller == "adaptive_predictive" else ":" if controller == "current_truth_reference" else "-")
            temp.plot(times, values, label=LABELS[controller], color=COLORS[controller],
                      linewidth=2.6 if controller == "fresh_llm" else 1.35, linestyle=linestyle,
                      alpha=1 if controller == "fresh_llm" else .8)
        temp.set_title(NAMES[scenario], loc="left", weight="bold", pad=9)
        temp.set_ylabel("Room temperature (°C)")
        if row_index == 3:
            temp.set_xlabel("Elapsed simulated minutes")
        temp.set_xticks([0, 40, 80, 120, 160, 200, 240])
        values = [index[(scenario, name)]["summary"]["comfort_violation_degree_minutes"] for name in ORDER]
        positions = np.arange(len(ORDER))
        bars.barh(positions, values, color=[COLORS[name] for name in ORDER], height=.58)
        bars.set_yticks(positions, [LABELS[name] for name in ORDER], fontsize=9)
        bars.invert_yaxis()
        bars.set_xlim(0, 205)
        bars.set_xticks([0, 50, 100, 150, 200])
        bars.grid(axis="x", color="#e4ebe8", linewidth=.6)
        bars.set_axisbelow(True)
        for y, value in zip(positions, values):
            bars.text(value + 3, y, f"{value:.3f}" if value else "0", va="center", fontsize=9,
                      weight="bold" if y == 0 else "normal")
        if row_index == 0:
            bars.set_title("Required-band violation · lower is better", loc="left", fontsize=11, pad=9)
        if row_index == 3:
            bars.set_xlabel("Total degree-minutes outside required bands")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    mapping = dict(zip(labels, handles))
    figure.legend([mapping[LABELS[name]] for name in ORDER], [LABELS[name] for name in ORDER],
                  ncol=3, loc="center", bbox_to_anchor=(.5, .075), frameon=False, fontsize=10)
    figure.text(.04, .016, "Shading = required temperature band. Dashed vertical line = private change time (unchanged case has no fault).\n"
                "One fresh LLM episode per condition. Synthetic dynamics; noiseless diagnostics and exact weather forecast. Reference has free current truth.",
                fontsize=9, color="#546e68")
    figure.savefig(output, dpi=165)
    plt.close(figure)


def self_model_figure(state, output):
    task = state["task"]
    observations, expectations = state["observations"], state["expectations"]
    worlds = {m["id"]: m for m in state["world_models"]}
    executions = {m["id"]: m for m in state["execution_models"]}
    times = [row["return_step"] * 10 for row in observations]
    before = [row["step"] * 10 for row in observations]
    figure, axes = plt.subplots(2, 2, figsize=(13, 8))
    figure.subplots_adjust(left=.08, right=.97, top=.875, bottom=.15, hspace=.42, wspace=.28)
    figure.suptitle("Inside the LLM episode · room and heater both change", fontsize=18, weight="bold", x=.04, y=.975, ha="left")
    ax = axes[0, 0]
    shade_bands(ax, task, 16, 22)
    ax.plot([0] + times, [17] + [row["temperature_after_c"] for row in observations], color=COLORS["fresh_llm"], lw=2.3, label="Observed room temperature")
    ax.plot(times, [row["current_model_expected_temperature_c"] for row in expectations], color="#dc963d", lw=1.2,
            marker="o", markersize=3, label="Prospective current-model forecast")
    ax.set_title("Current-model forecasts before action", loc="left", fontsize=12, weight="bold")
    ax.set_ylabel("Temperature (°C)")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax = axes[0, 1]
    ax.plot(before, [row["heat_before_c"] for row in state["physical_history"]], color="#273e3a", lw=2, label="Actual retained heat (evaluator)")
    ax.plot(before, [row["estimated_heat_before_c"] for row in expectations], color=COLORS["fresh_llm"], lw=1.6,
            ls="--", marker="o", markersize=3, label="Owned estimate before action")
    for diagnostic in state["diagnostics"]:
        ax.scatter(diagnostic["return_step"] * 10, diagnostic["heat_after_c"], marker="D", s=58,
                   color="#e4a54a", edgecolor="white", zorder=4)
    ax.set_title("Internal state: retained heating contribution", loc="left", fontsize=12, weight="bold")
    ax.set_ylabel("Heating contribution (°C / interval)")
    ax.legend(frameon=False, fontsize=8)
    for ax, field, title, ylabel, models, model_key in (
        (axes[1, 0], "loss_rate", "Environment model: heat-loss rate", "Loss coefficient / interval", worlds, "world_model_id"),
        (axes[1, 1], "gain_c", "Execution model: heater gain", "Full-power gain (°C / interval)", executions, "execution_model_id"),
    ):
        actual = [row[field] for row in state["physical_history"]]
        estimated = [models[row[model_key]][field] for row in expectations]
        ax.step(before + [240], actual + [actual[-1]], where="post", color="#273e3a", lw=2, label="Actual coefficient (evaluator)")
        ax.step(before + [240], estimated + [estimated[-1]], where="post", color=COLORS["fresh_llm"], lw=2, ls="--", label="Owned coefficient")
        ax.set_title(title, loc="left", fontsize=12, weight="bold")
        ax.set_ylabel(ylabel)
        ax.legend(frameon=False, fontsize=8)
    for index, ax in enumerate(axes.flat):
        if index != 0:
            ax.axvline(80, color="#788e88", ls=(0, (3, 3)), lw=1)
        for diagnostic in state["diagnostics"]:
            ax.axvline(diagnostic["return_step"] * 10, color="#e4a54a", lw=.9, alpha=.65)
        ax.set_xlim(0, 240)
        ax.set_xticks([0, 40, 80, 120, 160, 200, 240])
        ax.set_xlabel("Elapsed simulated minutes")
        ax.grid(axis="y", color="#e4ebe8", lw=.6)
    figure.text(.04, .024, "Gray dashed line: hidden change. Gold line / diamond: paid measurement returned. Owned estimates use public history only.\n"
                "The model family and planner are supplied; LLM decisions select evidence, model adoption, heat-state anchoring and replanning.",
                fontsize=9, color="#546e68")
    figure.savefig(output, dpi=165)
    plt.close(figure)


def compact_payload(data, report):
    rows = []
    for row in data["runs"]:
        rows.append({key: row[key] for key in ("scenario", "controller", "summary", "observations", "diagnostics", "world_models", "execution_models")})
        rows[-1]["decisions"] = [{"index": event["decision_index"], "step": event["before"]["step"],
                                  "return_step": event["after"]["step"], "decision": event["decision"]}
                                 for event in row["events"]]
    local = []
    for session in data["local_checks"]:
        for check in session["checks"]:
            local.append({"scenario": session["scenario"], "step": check["start_step"], "intervals": check["intervals"],
                          "changed": check["changed_model_versions"],
                          "branches": {name: {"metrics": branch["metrics"], "fallback": branch["fallback_zero_intervals"]}
                                       for name, branch in check["branches"].items()},
                          "prediction": {name: {"mae_c": model["mean_absolute_error_c"], "max_c": model["max_absolute_error_c"]}
                                         for name, model in check["fixed_action_prediction_check"]["models"].items()}})
    return {"task": data["task"], "runs": rows, "local": local, "validation": report["validation"],
            "names": NAMES, "labels": LABELS, "colors": COLORS, "order": ORDER, "scenarios": SCENARIOS}


def build():
    freeze = require_verified()
    data = read_json(ROOT / "results-v0.10/thermal/plot-data.json")
    report = read_json(ROOT / "results-v0.10/thermal/summary.json")
    tests = read_json(ROOT / "validation/v010-prelive-tests.json")
    if not all(report["validation"][key] for key in ("all_replays_matched", "all_arithmetic_matched")):
        raise ValueError("Cannot publish an unvalidated result report")
    folder = ROOT / "reports"
    folder.mkdir(exist_ok=True)
    setup_style()
    comparison_figure(data, folder / "thermal-v0.10-comparison.png")
    session = next(row["session"] for row in report["runs"] if row["controller"] == "fresh_llm" and row["scenario"] == "both")
    state = read_json(ROOT / "live-thermal" / session / "private/state.json")
    self_model_figure(state, folder / "thermal-v0.10-self-model.png")
    template = (ROOT / "scripts/thermal_report_template.html").read_text()
    payload = json.dumps(compact_payload(data, report), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    replacements = {"@@PAYLOAD@@": payload, "@@TESTS@@": str(tests["testsRun"]),
                    "@@FREEZE@@": html.escape(freeze["source_set_sha256"]),
                    "@@COMPARISON@@": base64.b64encode((folder / "thermal-v0.10-comparison.png").read_bytes()).decode(),
                    "@@SELF_MODEL@@": base64.b64encode((folder / "thermal-v0.10-self-model.png").read_bytes()).decode()}
    for key, value in replacements.items():
        if key not in template:
            raise ValueError("Report placeholder missing: " + key)
        template = template.replace(key, value)
    if "@@" in template:
        raise ValueError("Report contains an unresolved placeholder")
    (folder / "thermal-v0.10.html").write_text(template, encoding="utf-8")
    result = {"source_freeze_matched": freeze["matched"], "runs": len(data["runs"]),
              "live_episodes": report["fresh_llm_episodes"], "figures": 2,
              "self_contained": True, "source_data": "results-v0.10/thermal/plot-data.json",
              "outputs": [str(path.relative_to(ROOT)) for path in sorted(folder.glob("thermal-v0.10*"))]}
    write_json(ROOT / "validation/v010-report-build.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    build()
