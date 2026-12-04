#!/usr/bin/env python3
"""Regenerate the optional V0.5 research figure from the released JSON evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.decision_agent import digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "results-v0.5")
    parser.add_argument("--output", type=Path, default=ROOT / "assets/v0.5/decision-evidence.png")
    args = parser.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    baselines = json.loads((args.input / "baselines.json").read_text())
    live = json.loads((args.input / "live-pilot.json").read_text())
    summaries = json.loads((args.input / "summary.json").read_text())
    blue, orange, slate, teal = "#28679b", "#b85821", "#788a9b", "#177c70"
    labels = {"no_battery": "No battery", "tariff_rule": "Tariff rule", "constant_forecast": "Constant forecast",
              "lag24": "Previous day", "lag168": "Previous week", "mean7": "Seven-day mean",
              "adaptive_mae": "Selector: forecast MAE", "adaptive_cost": "Selector: decision cost",
              "perfect_forecast_reference": "Perfect forecast (future known)"}
    names, costs, colors = [], [], []
    for row in baselines:
        names.append(labels[row["strategy"]]); costs.append(row["summary"]["adjusted_objective"])
        colors.append(teal if row["strategy"] == "perfect_forecast_reference" else slate)
    for row in live:
        tag = row["session"].split("/")[-1].replace("pilot-", "L")
        names.append(tag + (" · forecast evidence" if row["evidence_mode"] == "mae" else " · decision evidence"))
        costs.append(row["summary"]["adjusted_objective"])
        colors.append(blue if row["evidence_mode"] == "mae" else orange)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.labelcolor": "#24364a", "text.color": "#24364a"})
    fig = plt.figure(figsize=(15, 10), facecolor="white")
    grid = fig.add_gridspec(2, 2, width_ratios=[1.1, 1], height_ratios=[1, 1],
                           left=.19, right=.975, top=.87, bottom=.20, wspace=.33, hspace=.44)
    ax = fig.add_subplot(grid[:, 0])
    y = list(range(len(names)))
    ax.barh(y, costs, color=colors, height=.62, alpha=.9)
    ax.set_yticks(y, labels=names); ax.invert_yaxis()
    ax.axhline(8.5, color="#d6dfe8", linewidth=1.2)
    ax.set_xlim(0, max(costs)*1.16)
    for i, cost in enumerate(costs):
        ax.text(cost+.1, i, f"{cost:.4f}", va="center", fontsize=9)
    ax.set_xlabel("Seven-day adjusted operating objective\n(arbitrary cost units; lower is better)")
    ax.set_title("A  Every controller on the same reserved week", loc="left", fontsize=12, pad=16, weight="bold")
    ax.grid(axis="x", color="#e5ebf1", alpha=.9); ax.set_axisbelow(True)

    ax2 = fig.add_subplot(grid[0, 1])
    adaptive = {}
    for row in baselines:
        s = row["summary"]
        if s["forecast_mae"] is None or row["strategy"] == "perfect_forecast_reference":
            continue
        selected = row["strategy"].startswith("adaptive_")
        ax2.scatter(s["forecast_mae"], s["adjusted_objective"], color=slate,
                    marker="s" if selected else "o", s=58 if selected else 32, zorder=4)
        if selected:
            adaptive[row["strategy"]] = (s["forecast_mae"], s["adjusted_objective"])
    if adaptive:
        a, b = adaptive["adaptive_mae"], adaptive["adaptive_cost"]
        ax2.annotate("", xy=b, xytext=a, arrowprops={"arrowstyle": "->", "color": "#334d64", "lw": 1.4})
        ax2.annotate("Same candidates,\ncost ranking", xy=b, xytext=(30, 27), textcoords="offset points", fontsize=9,
                     arrowprops={"arrowstyle": "-", "color": "#748799", "lw": .8})
    for row in live:
        s = row["summary"]
        color = blue if row["evidence_mode"] == "mae" else orange
        ax2.scatter(s["forecast_mae"], s["adjusted_objective"], color=color, s=42, zorder=5, alpha=.9)
    ax2.annotate("Constant forecast", xy=(baselines[2]["summary"]["forecast_mae"], baselines[2]["summary"]["adjusted_objective"]),
                 xytext=(-8, 12), textcoords="offset points", ha="right", fontsize=9)
    ax2.set_xlabel("Prospective forecast MAE (virtual kWh)")
    ax2.set_ylabel("Adjusted objective")
    ax2.set_title("B  Accuracy and operating cost differ", loc="left", fontsize=12, pad=14, weight="bold")
    ax2.grid(color="#e5ebf1"); ax2.set_axisbelow(True)

    example = next(r for r in live if r["session"].endswith("pilot-02"))
    actual = [v for day in example["episode"]["daily"] for v in day["actual_load_kwh"]]
    predicted = [v for day in example["episode"]["daily"] for v in day["forecast_kwh"]]
    ax3 = fig.add_subplot(grid[1, 1])
    ax3.plot(range(168), actual, color="#263b50", linewidth=1.3, label="Observed demand")
    ax3.plot(range(168), predicted, color=orange, linewidth=1.05, alpha=.8, label="L02 forecast")
    ax3.set_xticks([0, 24, 48, 72, 96, 120, 144], ["1", "2", "3", "4", "5", "6", "7"])
    ax3.set_xlim(0, 168); ax3.set_ylim(bottom=0)
    ax3.set_xlabel("Operating day (168 consecutive hours)"); ax3.set_ylabel("Virtual-site kWh per hour")
    ax3.set_title("C  Prespecified example: controller L02", loc="left", fontsize=12, pad=14, weight="bold")
    ax3.grid(color="#e5ebf1"); ax3.set_axisbelow(True)
    ax3.legend(frameon=False, loc="upper right", fontsize=8)

    fig.suptitle("V0.5 · Judging models by the decisions they produce", x=.19, y=.968, ha="left", fontsize=20, weight="bold")
    fig.text(.19,.923,"One real demand week · unchanged virtual battery · 3 fresh LLM contexts per evidence condition", fontsize=11, color="#51687c")
    handles = [Line2D([],[],color=blue,marker="o",linestyle="",label="LLM: forecast evidence"),
               Line2D([],[],color=orange,marker="o",linestyle="",label="LLM: decision evidence"),
               Line2D([],[],color=slate,marker="s",linestyle="",label="Conventional comparisons"),
               Line2D([],[],color=teal,marker="s",linestyle="",label="Future-informed reference")]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(.18,.055), ncol=2, frameon=False, fontsize=10)
    fig.text(.19,.028,"Adjusted objective = gross cost − 0.171 × (final SoC − 2). Repeated contexts share the same 168 hours; no inferential error bars.",fontsize=9,color="#51687c")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=170, facecolor="white")
    plt.close(fig)
    args.output.with_suffix(".json").write_text(json.dumps({
        "input_sha256": digest({"baselines": baselines, "live": live}),
        "prespecified_example": "live_decision_sessions/pilot-02",
        "figure_scope": "All primary operating scores; causal-model accuracy versus cost; prespecified raw demand/forecast trace.",
        "matplotlib_version": matplotlib.__version__,
        "uses_inferential_error_bars": False,
    }, indent=2, sort_keys=True) + "\n")
    print(args.output)


if __name__ == "__main__":
    main()
