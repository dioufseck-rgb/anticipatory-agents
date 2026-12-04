"""Plot a recorded construction-and-repair story; never choose live actions.

The default input is the completed exception_upper episode. Collection verifies
its retained replay and evaluation. An already built evidence JSON can instead
be supplied. Every map, route, pending receipt, and counter comes from a retained
post-action frame; the bottom-left territory is explicitly retrospective.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import report_navigation_v014 as report


COLORS = {
    "unknown": "#ffffff", "observed_free": "#e8eff3", "observed_wall": "#667d89",
    "predicted_free": "#d2eaf5", "predicted_wall": "#39718a", "conflict": "#ffe5b2",
    "pending": "#c89124", "route": "#89509e", "trail": "#187593",
    "error": "#bb3f3f", "confirmed": "#24836e", "ink": "#203e4b", "muted": "#536b76",
}


def load_run(evidence=None):
    if evidence is not None:
        data = json.loads(Path(evidence).read_text())
        run = next(r for r in data["runs"] if r["condition"] == "exception_upper")
        if not run["replay"]["matched"] or not run["evaluation"]["invariant_audit"]["passed"]:
            raise ValueError("Evidence must contain a verified episode")
    else:
        manifest = report.read_json(ROOT / "runs/v014/study.json")
        row = next(r for r in manifest["sessions"] if r["condition"] == "exception_upper")
        state = report.read_json(ROOT / row["session"] / "private/state.json")
        if not report.agent.summary(state)["completed"]:
            raise ValueError("The storyboard requires the completed exception episode")
        run = report.collect(ROOT / row["session"], "exception_upper")
    if not run["metrics"]["completed"]:
        raise ValueError("Cannot draw a final story from an unfinished episode")
    return run


def choose_stages(run):
    frames = run["frames"]
    pair = next(p for p in run["projection_artifacts"] if
                {(20, 2), (24, 4)} <= {(c["x"], c["y"]) for c in p["cells"] if not c["blocked"]})
    influence = run["evaluation"]["planning_influence"]["details"]
    first_plan = next(p for p in influence if pair["id"] in p["projection_ids"]
                      and [20, 2] in p["predicted_positions"])
    projected = next(f for f in frames if f["route"]["id"] == first_plan["plan_id"]
                     and (f["decision"] or {}).get("action") == "replan")
    contradicted = next(f for f in frames if f["newly_contradicted_forecasts"] > 0
                       and f["map_views"]["status"][2][20] == "P"
                       and any(c["x"] == 20 and c["y"] == 2 and c["blocked"]
                               for c in f["pending_cell_overlay"]))
    corrected = next(f for f in frames if f["accepted_stage"] > contradicted["accepted_stage"]
                     and f["map_views"]["status"][2][20] == "O"
                     and f["map_views"]["effective"][2][20] == "#"
                     and (f["decision"] or {}).get("action") == "replan")
    reused = next(f for f in frames if f["accepted_stage"] > corrected["accepted_stage"]
                  and (f["decision"] or {}).get("action") == "replan"
                  and f["map_views"]["status"][6][20] == "O"
                  and f["map_views"]["effective"][6][20] == "."
                  and f["map_views"]["status"][4][24] == "P"
                  and [20, 6] in f["route"]["remaining_path"]
                  and [24, 4] in f["route"]["remaining_path"])
    final = frames[-1]
    c = final["map_views"]["counts"]
    return [
        (frames[0], "Begin with one accepted cell",
         f"Only the occupied start cell is accepted. The first sensor receipt discloses {frames[0]['public_disclosed']['count']} cells; {len(frames[0]['pending_cell_overlay'])} await integration.", []),
        (projected, "Project a larger observed pattern",
         "The copied pair predicts openings at [20,2] and [24,4]. Both forecasts enter the prepared route before disclosure.",
         [([20, 2], "prediction"), ([24, 4], "prediction")]),
        (contradicted, "A sensor receipt contradicts the analogy",
         "[20,2] is disclosed blocked at tick 31. The batch returns at tick 32; the accepted map still predicts free until integration.",
         [([20, 2], "error")]),
        (corrected, "Accept the exception and replace the route",
         "The blocked opening is now observed. The replacement route explores the southern end through an observed-free lane; the larger instance stays active.",
         [([20, 2], "error")]),
        (reused, "Reuse the part that remains useful",
         "A new route crosses observed [20,6], then predicted [24,4]. The same-policy shadow without projections has no route.",
         [([20, 6], "confirmed"), ([24, 4], "prediction")]),
        (final, "Reach the goal with an incomplete map",
         f"At tick {final['tick']}: {c['observed']} observed, {c['predicted']} predicted, {c['unknown']} unknown cells. {len(final['pending_cell_overlay'])} additional cells are sensed but pending in terminal receipts.", []),
    ]


def draw_map(ax, frame, *, truth=None, highlights=()):
    import numpy as np
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Polygon, Rectangle

    rows = truth if truth is not None else frame["map_views"]["effective"]
    status = ["O" * len(rows[0])] * len(rows) if truth is not None else frame["map_views"]["status"]
    values = np.zeros((len(rows), len(rows[0])), dtype=int)
    for y, row in enumerate(rows):
        for x, value in enumerate(row):
            kind = status[y][x]
            values[y, x] = (1 if value == "." else 2) if kind == "O" else (
                (3 if value == "." else 4) if kind == "P" else 5 if kind == "C" else 0)
    names = ["unknown", "observed_free", "observed_wall", "predicted_free", "predicted_wall", "conflict"]
    ax.imshow(values, cmap=ListedColormap([COLORS[n] for n in names]), vmin=0, vmax=5,
              interpolation="nearest", origin="upper", aspect="equal")
    for y, row in enumerate(status):
        for x, kind in enumerate(row):
            if kind == "P":
                ax.add_patch(Rectangle((x - .5, y - .5), 1, 1, fill=False,
                             edgecolor="#9ac4d7", hatch="///", linewidth=0))
    if truth is None:
        for cell in frame["pending_cell_overlay"]:
            x, y = cell["x"], cell["y"]
            ax.add_patch(Polygon([(x + .08, y - .45), (x + .45, y - .45),
                                  (x + .45, y - .08)], facecolor=COLORS["pending"], edgecolor="none"))
        path = frame["route"]["remaining_path"]
        if len(path) > 1:
            xx, yy = zip(*path)
            ax.plot(xx, yy, color=COLORS["route"], linewidth=2.2,
                    linestyle="--" if frame["route_validity"]["status"] == "invalid" else "-", zorder=4)
    trail = frame["trail"]
    if len(trail) > 1:
        xx, yy = zip(*trail)
        ax.plot(xx, yy, color=COLORS["trail"], linewidth=1.15, linestyle=(0, (2, 3)), alpha=.65, zorder=3)
    for point, kind in highlights:
        x, y = point
        color = COLORS["error"] if kind == "error" else COLORS["confirmed"] if kind == "confirmed" else COLORS["trail"]
        ax.add_patch(Rectangle((x - .48, y - .48), .96, .96, fill=False,
                             edgecolor=color, linewidth=2.0, zorder=5))
        if kind == "error":
            ax.plot([x - .28, x + .28], [y - .28, y + .28], color=color, linewidth=1.8, zorder=6)
            ax.plot([x - .28, x + .28], [y + .28, y - .28], color=color, linewidth=1.8, zorder=6)
    markers = [(frame["position"], COLORS["trail"], "A")]
    if frame["goal"] != frame["position"]:
        markers.insert(0, (frame["goal"], "#a36a1d", "G"))
    for point, color, label in markers:
        ax.scatter(*point, s=155, color=color, edgecolor="white", linewidth=.7, zorder=7)
        ax.text(*point, label, ha="center", va="center", color="white", fontsize=11, weight="bold", zorder=8)
    ax.set_xlim(-.5, len(rows[0]) - .5)
    ax.set_ylim(len(rows) - .5, -.5)
    ax.set_xticks([0, 4, 8, 12, 16, 20, 24, 28, 34])
    ax.set_yticks([0, 4, 8])
    ax.set_xticks(np.arange(-.5, len(rows[0]), 1), minor=True)
    ax.set_yticks(np.arange(-.5, len(rows), 1), minor=True)
    ax.grid(which="minor", color="#bccbd2", linewidth=.32)
    ax.tick_params(which="major", length=0, labelsize=11, colors=COLORS["muted"], pad=4)
    ax.tick_params(which="minor", length=0)
    for spine in ax.spines.values():
        spine.set_color("#bdcdd4")


def plot(run, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    stages = choose_stages(run)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
    fig = plt.figure(figsize=(16.5, 16.5), facecolor="white")
    layout = fig.add_gridspec(4, 2, left=.04, right=.98, top=.84, bottom=.07,
                             hspace=.14, wspace=.11, height_ratios=[1, 1, 1, 1])
    fig.text(.04, .968, "Navigation v0.14  |  Constructing through experience", fontsize=23,
             weight="bold", color=COLORS["ink"], va="top")
    fig.text(.04, .93, "One retained exception episode · Native accepted models and recorded controller choices", fontsize=13,
             color=COLORS["muted"], va="top")
    legend = [Patch(facecolor=COLORS["observed_free"], edgecolor="#bdcdd4", label="Observed free"),
              Patch(facecolor=COLORS["observed_wall"], label="Observed wall"),
              Patch(facecolor=COLORS["predicted_free"], edgecolor="#8cb9cd", hatch="///", label="Predicted free"),
              Patch(facecolor=COLORS["predicted_wall"], edgecolor="#8cb9cd", hatch="///", label="Predicted wall"),
              Patch(facecolor="white", edgecolor="#bdcdd4", label="Unknown"),
              Line2D([], [], marker="^", color="none", markerfacecolor=COLORS["pending"], markeredgecolor="none", markersize=9, label="Sensed, not integrated"),
              Line2D([], [], color=COLORS["route"], linewidth=2, label="Remaining route"),
              Line2D([], [], color=COLORS["trail"], linestyle="--", linewidth=1.5, label="Travel so far")]
    fig.legend(handles=legend, loc="upper left", bbox_to_anchor=(.033, .905), ncol=4,
               frameon=False, fontsize=11, columnspacing=2.2, labelspacing=.8)
    selected = []
    for index, (frame, title, caption, highlights) in enumerate(stages):
        cell = layout[index // 2, index % 2].subgridspec(3, 1, height_ratios=[.3, 1, .43], hspace=.2)
        header = fig.add_subplot(cell[0]); header.axis("off")
        ax = fig.add_subplot(cell[1])
        draw_map(ax, frame, highlights=highlights)
        decision = "setup" if frame["decision"] is None else f"after decision {frame['next_decision_index'] - 1}"
        header.text(0, 1, f"{index + 1}. {title}\nTick {frame['tick']} · {decision} · {frame['map_model_id']}",
                     va="top", fontsize=12.5, weight="bold", color=COLORS["ink"], linespacing=1.4)
        caption_ax = fig.add_subplot(cell[2]); caption_ax.axis("off")
        caption_ax.text(0, .85, textwrap.fill(caption, 88), transform=caption_ax.transAxes,
                va="top", ha="left", fontsize=11, color=COLORS["muted"], linespacing=1.4)
        selected.append({"stage": index + 1, "title": title, "accepted_stage": frame["accepted_stage"],
                         "tick": frame["tick"], "map_model_id": frame["map_model_id"], "plan_id": frame["route"]["id"]})
    cell = layout[3, 0].subgridspec(3, 1, height_ratios=[.3, 1, .43], hspace=.2)
    header = fig.add_subplot(cell[0]); header.axis("off")
    header.text(0, 1, "Actual territory · retrospective evaluator view", va="top", fontsize=12.5,
                weight="bold", color=COLORS["ink"])
    ax = fig.add_subplot(cell[1])
    draw_map(ax, stages[-1][0], truth=run["retrospective_truth"]["grid"])
    caption_ax = fig.add_subplot(cell[2]); caption_ax.axis("off")
    caption_ax.text(0, .85, "This full map was hidden from the controller. Dashed line: recorded travel.\n35 × 9 cells; 177 free. Full-map shortest path: 48 moves; arrival: 56.",
            va="top", fontsize=11, color=COLORS["muted"], linespacing=1.4)
    ax = fig.add_subplot(layout[3, 1])
    ax.axis("off")
    ax.text(0, 1, "What this sequence shows", va="top", fontsize=13, weight="bold", color=COLORS["ink"])
    paragraphs = [
        "An observed partial patch becomes a prospective map hypothesis. A crucial false-free cell is corrected, while another part still supports preparation.",
        "These are copied patterns at the same scale. Exact sensing, patch transforms, and deterministic A* are supplied. Route influence is not a causal performance gain.",
        "All panels are post-action states. The tick-31 receipt arrives within a batch ending at tick 32. Integration and replanning consume no physical ticks.",
    ]
    ax.text(0, .84, "\n\n".join(textwrap.fill(p, 85) for p in paragraphs), va="top", fontsize=11,
            color=COLORS["muted"], linespacing=1.45)
    fig.text(.04, .022, "Source: frozen v0.14 exception_upper recording, verified exact replay. Decisions are zero-indexed. A = agent; G = goal.\nObserved/predicted/unknown refer to accepted native state; amber corners mark additional raw disclosures awaiting integration.",
             fontsize=11, color=COLORS["muted"], va="bottom", linespacing=1.5)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=180, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return {"output": str(output), "condition": run["condition"], "session": run["session"],
            "exact_replay": run["replay"]["matched"], "stages": selected}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v014/navigation-v0.14-map-evolution.png")
    args = parser.parse_args()
    print(json.dumps(plot(load_run(args.evidence), args.output), indent=2))
