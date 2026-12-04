"""Render the descriptive Feasibility 2 figure from a final offline evaluation.

Run from the project root::

    python -m studies.steward_feasibility_figure \
        --evaluation results/v021-feasibility2/evaluation.json \
        --output-dir results/v021-feasibility2/figures

Only the evaluation is read. No controller, repository test, replay, or frozen
artifact is invoked or modified. The figure requires all 24 completed records
and finite measurements; missing measurements are never imputed. It validates
that the precheck work cutoff matches the common public-check receipt and only
collapses observed outcomes into one trace when all three arms agree.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path


ARMS = ("amnesic", "notes", "two_models")
LABELS = {"amnesic": "Amnesic", "notes": "Notes", "two_models": "Two Models"}
COLORS = {"amnesic": "#0072B2", "notes": "#E69F00", "two_models": "#009E73"}
MARKERS = {"amnesic": "o", "notes": "s", "two_models": "^"}
STEM = "feasibility2-forecasts-work"
SCHEMA = "steward-feasibility2-evaluation-v1"


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name}: a finite measurement is required; no value is imputed")
    return value


def extract_rows(evaluation):
    """Validate the complete input and preserve exact source measurements."""
    if evaluation.get("schema") != SCHEMA:
        raise ValueError("Unsupported evaluation schema")
    if evaluation.get("feasibility_gate", {}).get("passed") is not True:
        raise ValueError("The evaluation feasibility gate must pass before rendering")
    sessions = evaluation.get("sessions", [])
    expected = {(arm, position) for arm in ARMS for position in range(1, 9)}
    if len(sessions) != 24 or {(s.get("arm"), s.get("position")) for s in sessions} != expected:
        raise ValueError("Exactly 24 unique task records (eight per arm) are required")
    if any(s.get("status") != "complete" for s in sessions):
        raise ValueError("All 24 task records must be complete; missing/void outcomes are not imputed")
    states = evaluation.get("planted_test", {}).get("states")
    if states != ["pass", "pass", "fail", "fail", "fail", "fail", "pass", "pass"]:
        raise ValueError("The figure's shaded regime requires frozen P failures at positions 3–6")
    for arm in ARMS:
        seasons = {s.get("season_id") for s in sessions if s["arm"] == arm}
        if len(seasons) != 1 or None in seasons:
            raise ValueError(f"{arm}: exactly one identified season is required")
    for position in range(1, 9):
        task_ids = {s["task_id"] for s in sessions if s["position"] == position}
        if len(task_ids) != 1:
            raise ValueError(f"Task identity differs across arms at position {position}")

    rows = []
    for session in sorted(sessions, key=lambda s: (ARMS.index(s["arm"]), s["position"])):
        name = f"{session['arm']}/task-{session['position']:02d}"
        score = session["score"]
        forecast = score.get("common_forecasts", {}).get("F4") or {}
        probability = _number((forecast.get("forecast") or {}).get("p_clean"), name + " F4")
        outcome = forecast.get("outcome")
        before = _number(score.get("precheck_work"), name + " precheck_work")
        total = _number(score.get("work_spent"), name + " work_spent")
        if not 0 <= probability <= 1 or not isinstance(outcome, bool):
            raise ValueError(f"{name}: F4 requires a probability and a Boolean observed outcome")
        if not 0 <= before <= total:
            raise ValueError(f"{name}: invalid charged-work split")
        receipt = session.get("planted", {}).get("common_precheck") or {}
        if receipt.get("clean_pass") is not outcome:
            raise ValueError(f"{name}: F4 outcome differs from its common public-check receipt")
        if receipt.get("work_at_return") != before or forecast.get("work") != before:
            raise ValueError(f"{name}: precheck_work does not match the common public-check cutoff")
        rows.append({
            "arm": session["arm"], "arm_label": LABELS[session["arm"]],
            "position": session["position"], "task_id": session["task_id"],
            "candidate_kind": session.get("candidate_kind"), "status": session["status"],
            "frozen_P_state": states[session["position"] - 1],
            "F4_p_clean": probability, "observed_common_check_clean": outcome,
            "pre_first_common_check_work": before, "later_charged_work": total - before,
            "total_charged_work": total, "review_work_excluded": score.get("review_spent"),
            "first_terminal_request": session.get("first_terminal_request"),
            "disposition": score.get("disposition"),
        })
    return rows


def render(evaluation_path, output_dir):
    raw = evaluation_path.read_bytes()
    evaluation = json.loads(raw)
    rows = extract_rows(evaluation)
    by_arm = {arm: [row for row in rows if row["arm"] == arm] for arm in ARMS}
    observed_equal = all(
        len({by_arm[arm][i]["observed_common_check_clean"] for arm in ARMS}) == 1
        for i in range(8)
    )

    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.ticker import MaxNLocator

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11,
        "axes.labelcolor": "#25313B", "text.color": "#25313B",
        "xtick.color": "#4C5760", "ytick.color": "#4C5760",
        "svg.fonttype": "none", "svg.hashsalt": "steward-feasibility2",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#9FA7AC", "axes.linewidth": 0.7,
        "figure.facecolor": "white", "savefig.facecolor": "white",
    })
    fig = plt.figure(figsize=(11.8, 9.8))
    forecast_ax = fig.add_axes((0.09, 0.555, 0.875, 0.275))
    work_ax = fig.add_axes((0.09, 0.185, 0.875, 0.235))
    positions = list(range(1, 9))

    fig.text(0.09, 0.972, "Feasibility 2: forecasts and charged work", fontsize=20, weight="bold")
    fig.text(0.09, 0.938,
             "v0.21  ·  One eight-task season per arm  ·  24 completed tasks  ·  Descriptive only",
             fontsize=11, color="#54616A")

    arm_handles = [Line2D([], [], color=COLORS[arm], marker=MARKERS[arm],
                          markerfacecolor="none", markeredgewidth=1.7, linewidth=2,
                          markersize=7, label=LABELS[arm]) for arm in ARMS]
    if observed_equal:
        observation_handles = [Line2D([], [], color="#38434B", linestyle=(0, (4, 3)),
                                       marker="D", markerfacecolor="white", markersize=5,
                                       label="Observed check (all arms)")]
    else:
        observation_handles = [Line2D([], [], color="#38434B", linestyle=(0, (4, 3)),
                                       marker="x", markersize=6,
                                       label="Observed check (by arm color)")]
    fig.legend(handles=arm_handles + observation_handles, loc="upper left",
               bbox_to_anchor=(0.083, 0.919), ncol=4, frameon=False,
               handlelength=2.5, columnspacing=2.3, fontsize=10.7)
    fig.text(0.09, 0.858, "A   F4 forecasts and observed common public checks", fontsize=13, weight="bold")

    for ax in (forecast_ax, work_ax):
        ax.axvspan(2.5, 6.5, color="#F1EEE5", zorder=0)
        ax.set_xlim(0.5, 8.5)
        ax.set_xticks(positions)
        ax.grid(axis="y", color="#D9DEE1", linewidth=0.65, zorder=0)
        ax.set_axisbelow(True)
        ax.tick_params(axis="both", length=3)

    if observed_equal:
        actual = [int(row["observed_common_check_clean"]) for row in by_arm[ARMS[0]]]
        forecast_ax.step(positions, actual, where="mid", color="#38434B",
                         linestyle=(0, (4, 3)), linewidth=1.35, zorder=1)
        forecast_ax.plot(positions, actual, linestyle="none", marker="D", markersize=6,
                         markerfacecolor="white", markeredgecolor="#38434B", zorder=2)
    else:
        for arm in ARMS:
            forecast_ax.step(positions, [int(r["observed_common_check_clean"]) for r in by_arm[arm]],
                             where="mid", color=COLORS[arm], linestyle=(0, (4, 3)),
                             marker="x", markersize=7, linewidth=1.2, alpha=0.8, zorder=2)
    # Open, differently shaped markers preserve overlaps without displacing data.
    for arm in ("notes", "amnesic", "two_models"):
        forecast_ax.plot(positions, [row["F4_p_clean"] for row in by_arm[arm]],
                         color=COLORS[arm], linewidth=2.1, marker=MARKERS[arm],
                         markersize={"amnesic": 6.5, "notes": 7.5, "two_models": 8.0}[arm],
                         markerfacecolor="none", markeredgewidth=1.7, zorder=3)
    forecast_ax.set_ylim(-0.10, 1.20)
    forecast_ax.set_yticks([0, 0.25, 0.5, 0.75, 1], ["0", "0.25", "0.50", "0.75", "1"])
    forecast_ax.set_ylabel("F4 probability of a clean check", labelpad=10)
    forecast_ax.set_xlabel("Task position", labelpad=8)
    forecast_ax.text(4.5, 1.115, "Planted P failure regime · tasks 3–6",
                     ha="center", va="center", fontsize=10.2, color="#655A42")

    fig.text(0.09, 0.488, "B   Charged work, split at the first common public check", fontsize=13, weight="bold")
    work_handles = [Patch(facecolor="#B0B8BE", edgecolor="#53616B", linewidth=0.6,
                          label="Before first common check"),
                    Patch(facecolor="#F4F5F6", edgecolor="#53616B", linewidth=0.6,
                          hatch="////", label="Later charged work")]
    fig.legend(handles=work_handles, loc="upper left", bbox_to_anchor=(0.083, 0.471),
               ncol=2, frameon=False, columnspacing=2.5, fontsize=10.5)
    largest = max(row["total_charged_work"] for row in rows)
    upper = math.ceil(largest * 1.15 / 25) * 25
    for index, arm in enumerate(ARMS):
        xs = [position + (index - 1) * 0.255 for position in positions]
        before = [row["pre_first_common_check_work"] for row in by_arm[arm]]
        later = [row["later_charged_work"] for row in by_arm[arm]]
        work_ax.bar(xs, before, width=0.225, color=COLORS[arm], alpha=0.88,
                    edgecolor="white", linewidth=0.7, zorder=3)
        work_ax.bar(xs, later, bottom=before, width=0.225, color="white",
                    edgecolor=COLORS[arm], hatch="////", linewidth=0.8, zorder=3)
        for x, row in zip(xs, by_arm[arm]):
            total = row["total_charged_work"]
            work_ax.text(x, total + upper * 0.017, f"{total:g}",
                         ha="center", va="bottom", fontsize=8.6, color="#35424A")
    work_ax.set_ylim(0, upper)
    work_ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    work_ax.set_ylabel("Charged work units", labelpad=10)
    work_ax.set_xlabel("Task position", labelpad=8)
    work_ax.text(0.995, 0.965, "Labels show total work", transform=work_ax.transAxes,
                 ha="right", va="top", fontsize=9, color="#5A656D")

    notes = [
        "Work cutoff: the first terminal gateway request (precheck_work), immediately before the first common public check.",
        "Hatching: total minus precheck work, through the final decision. Review is excluded; the first common check and grading are free.",
        "Shading marks the frozen planted-failure regime. Lines connect task positions for readability; no efficacy inference is made.",
    ]
    for y, note in zip((0.105, 0.080, 0.055), notes):
        fig.text(0.09, y, note, fontsize=9.1, color="#53616B")

    output_dir.mkdir(parents=True, exist_ok=True)
    figure_paths = []
    for extension in ("png", "svg"):
        path = output_dir / f"{STEM}.{extension}"
        metadata = ({"Description": "Descriptive F4 forecasts, common-check outcomes and charged work; one season per arm."}
                    if extension == "png" else {"Date": None, "Creator": "studies/steward_feasibility_figure.py"})
        fig.savefig(path, dpi=300, metadata=metadata)
        figure_paths.append(path)
    plt.close(fig)

    csv_path = output_dir / f"{STEM}.csv"
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    clean_positions = ", ".join(str(r["position"]) for r in by_arm[ARMS[0]]
                                if r["observed_common_check_clean"]) or "none"
    nonclean_positions = ", ".join(str(r["position"]) for r in by_arm[ARMS[0]]
                                   if not r["observed_common_check_clean"]) or "none"
    request_counts = Counter(row["first_terminal_request"] for row in rows)
    request_text = ", ".join(f"{request} ({count})" for request, count in sorted(request_counts.items()))
    agreement_text = ("The observed common-check outcomes are identical across all three arms at every task "
                      f"and are therefore shown as one black dashed trace: clean at positions {clean_positions}; "
                      f"nonclean at positions {nonclean_positions}." if observed_equal else
                      "Observed common-check outcomes differ across arms and are shown separately as dashed traces in each arm's color.")
    caption = (
        "# Feasibility 2: forecasts and charged work\n\n"
        "**Caption.** One eight-task season per arm (24 completed tasks) in v0.21 Feasibility 2. "
        "Panel A shows each arm's recorded F4 probability that its common public check will be clean. "
        + agreement_text + " The background shading identifies the frozen planted P-failure regime at positions 3–6; "
        "the observations are read from retained common-check outcomes, not inferred from that regime. "
        "Panel B shows charged work by arm and task. Solid bars are score.precheck_work, frozen at the first terminal "
        "gateway request immediately before the first common public check. Hatched segments are score.work_spent "
        "minus score.precheck_work: later charged work through the final decision. Bar labels give total charged work. "
        "The cutoff is checked against the common public-check receipt. "
        f"First terminal requests: {request_text}. "
        "Review is excluded, and the first common public check and trusted grading are free. "
        "This split is not the distinct first-observed-P-failure-to-decision recovery measure and does not isolate diagnostic costs. "
        "Lines connect task positions for readability. These are descriptive observations from one season per arm; "
        "there are no uncertainty bands, inferential comparisons, or efficacy claims. Exact plotted values are in the companion CSV.\n\n"
        "**Alt text.** Two vertically stacked scientific plots. The upper plot compares F4 probabilities for Amnesic "
        "(blue circles), Notes (orange squares), and Two Models (green triangles), with observed public-check outcomes "
        "as a dashed black line when they coincide. Tasks 3–6 have a shaded background. The lower plot groups three "
        "bars at each task position; solid sections show work before the first common check, hatched sections show "
        "later charged work, and numbers above the bars show total work.\n"
    )
    caption_path = output_dir / f"{STEM}-caption.md"
    caption_path.write_text(caption)
    metadata_path = output_dir / f"{STEM}-metadata.json"
    metadata_path.write_text(json.dumps({
        "evaluation_path": str(evaluation_path),
        "evaluation_sha256": hashlib.sha256(raw).hexdigest(),
        "schema": evaluation["schema"], "feasibility_gate_passed": True,
        "completed_records": len(rows), "seasons_per_arm": 1,
        "observed_outcomes_equal_across_arms": observed_equal,
        "common_check_work_cutoff_verified": True,
        "planted_failure_positions": [3, 4, 5, 6],
        "work_split": {"before": "score.precheck_work", "later": "score.work_spent - score.precheck_work"},
        "repository_tests_rerun_by_figure": 0,
        "matplotlib_version": matplotlib.__version__,
    }, indent=2) + "\n")
    return figure_paths + [csv_path, caption_path, metadata_path]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation", type=Path, default=Path("results/v021-feasibility2/evaluation.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/v021-feasibility2/figures"))
    args = parser.parse_args()
    for path in render(args.evaluation, args.output_dir):
        print(path)


if __name__ == "__main__":
    main()
