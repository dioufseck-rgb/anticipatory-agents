"""Create static, reproducible V0.6 scientific figures from recorded results."""

from pathlib import Path
import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ("clean", "demand", "delay")
TITLES = {"clean": "Unchanged facility", "demand": "Higher background demand", "delay": "Delayed command delivery"}
CONTROLS = ("fixed_model_4h", "fixed_model_hourly", "receipt_residual_rule",
            "current_execution_state_reference", "hindsight_physical_relaxation")
LABELS = ("LLM 1", "LLM 2", "Fixed / 4h", "Fixed / 1h", "Receipt +\nresidual", "Current\nstate*", "Hindsight**")
COLORS = ("#147d92", "#45a6b4", "#88929b", "#a2abb2", "#5c6872", "#b57a27", "#d6ac6e")


def read(path):
    return json.loads(Path(path).read_text())


def display(value):
    return 0.0 if abs(value) <= 1e-6 else value


def plot(output):
    output = Path(output)
    live = read(output / "live-pilot.json")
    controls = read(output / "baselines.json")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "axes.labelcolor": "#293541",
                         "text.color": "#182d3c", "figure.facecolor": "#fbfcfd",
                         "axes.facecolor": "#fbfcfd", "savefig.facecolor": "#fbfcfd"})
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 5.6), sharey=True)
    maximum = max(r["summary"]["deadline_shortfall_kwh"] for r in live + controls)
    top = max(.12, maximum * 1.28)
    for ax, scenario in zip(axes, SCENARIOS):
        records = sorted((r for r in live if r["scenario"] == scenario), key=lambda r: r["replicate"])
        records += [next(r for r in controls if r["scenario"] == scenario and r["strategy"] == name)
                    for name in CONTROLS]
        values = [display(r["summary"]["deadline_shortfall_kwh"]) for r in records]
        x = np.arange(len(records))
        ax.bar(x, values, color=COLORS, width=.7, zorder=3)
        for index, value in enumerate(values):
            ax.text(index, value + top * .027, "0" if value == 0 else f"{value:.3f}",
                    ha="center", va="bottom", fontsize=9, fontweight="bold")
        ax.set_xticks(x, LABELS, rotation=40, ha="right")
        ax.set_title(TITLES[scenario], pad=15)
        ax.set_ylim(0, top)
        ax.grid(axis="y", color="#dde3e8", zorder=0)
        ax.tick_params(axis="x", length=0)
    axes[0].set_ylabel("Work unfinished at its deadline (kWh)")
    fig.suptitle("V0.6 · Did the facility finish its work on time?", x=.055, y=.98,
                 ha="left", fontsize=20, fontweight="bold")
    fig.text(.055, .90, "Two fresh LLM contexts per situation • one common historical demand day • lower is better", fontsize=11)
    fig.text(.055, .04, "* Current execution state is supplied without inspection cost.  ** Future demand and jobs are supplied; delivery delay is removed.", fontsize=9)
    fig.text(.055, .012, "Controls have larger planning budgets. Values below 1e-6 are shown as zero. Energy cost and other service measures are reported separately.", fontsize=9)
    fig.subplots_adjust(left=.065, right=.985, top=.80, bottom=.28, wspace=.14)
    figure = output / "facility-results.png"
    fig.savefig(figure, dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(3, 2, figsize=(14.5, 11), sharex=True)
    job_colors = {"job-A": "#167c91", "job-B": "#bb7b27", "job-C": "#87669e"}
    for row, scenario in enumerate(SCENARIOS):
        chosen = next(r for r in live if r["scenario"] == scenario and r["replicate"] == 1)
        observations = chosen["episode"]["observations"]
        hours = [o["hour"] for o in observations]
        loads = [o["base_demand_kwh"] for o in observations]
        forecasts = [o["previously_predicted_by_plan"]["base_demand_kwh"] for o in observations]
        left, right = axes[row]
        left.step(hours + [24], loads + [loads[-1]], where="post", color="#167c91", linewidth=2,
                  label="Observed background")
        left.step(hours + [24], forecasts + [forecasts[-1]], where="post", color="#6f7b85",
                  linestyle="--", linewidth=1.7, label="Installed plan forecast")
        left.set_ylabel("Background energy / hour (kWh)")
        left.set_title(TITLES[scenario] + " · LLM 1", loc="left", fontsize=12)
        for job in chosen["summary"]["jobs"]:
            name, color = job["id"], job_colors[job["id"]]
            cumulative = np.cumsum([0] + [o["job_service_kwh"].get(name, 0) for o in observations])
            right.plot(range(25), cumulative, color=color, linewidth=2,
                       label=f"{name} ({job['energy_kwh']:.0f} kWh)")
            deadline = job["deadline_hour"]
            right.scatter([deadline], [job["energy_kwh"]], color=color, marker="D", s=32, zorder=5)
            right.plot([deadline, deadline], [cumulative[deadline], job["energy_kwh"]],
                       color="#a84242", linewidth=2.2, zorder=4)
        right.set_ylabel("Cumulative work completed (kWh)")
        right.set_ylim(-.2, 7.8)
        right.set_title("Job progress · diamonds mark required work at deadline", loc="left", fontsize=11)
        for ax in (left, right):
            ax.set_xlim(0, 24)
            ax.set_xticks(range(0, 25, 2))
            ax.grid(color="#e1e6ea", linewidth=.7)
            if scenario != "clean":
                ax.axvline(6, color="#aa4f4f", alpha=.75, linestyle=":", linewidth=1.3)
        if row == 0:
            left.legend(loc="upper left", frameon=False, fontsize=9)
            right.legend(loc="lower right", frameon=False, fontsize=9)
    for ax in axes[-1]:
        ax.set_xlabel("Simulation hour")
    fig.suptitle("What the agent predicted, and what the facility completed", x=.065, y=.99,
                 ha="left", fontsize=19, fontweight="bold")
    fig.text(.065, .946, "First registered LLM replicate in every situation, selected before outcomes. Dotted red lines mark the hidden intervention at hour 6.", fontsize=10)
    fig.text(.065, .018, "Forecasts shown are those retained by the installed plan, not revised forecasts substituted after the outcome. Red job segments show deadline deficits.", fontsize=9)
    fig.subplots_adjust(left=.075, right=.975, top=.89, bottom=.075, hspace=.36, wspace=.21)
    trajectories = output / "facility-trajectories.png"
    fig.savefig(trajectories, dpi=180)
    plt.close(fig)
    return {"outcome_figure": str(figure), "trajectory_figure": str(trajectories)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results-facility")
    args = parser.parse_args()
    print(json.dumps(plot(args.output), indent=2))
