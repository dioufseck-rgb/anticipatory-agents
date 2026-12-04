"""Scientific figures derived only from verified v0.15 records."""
from __future__ import annotations
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v015"
DATA = json.loads((OUT / "navigation-v0.15-evidence.json").read_text())
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "medium", "figure.facecolor": "white"})
COLORS = {"actual": "#176B83", "forecast": "#C28124", "bad": "#B44249", "known": "#147D64",
          "unknown": "#E7EAEE", "pending": "#7660A8", "path": "#30404D"}


def energies(run):
    points = [(0, 10.)]
    observations = {o["id"]: o for o in run["observations"]}
    for event in run["events"]:
        points.append((event["before"]["tick"], (event["before"]["energy"]-event["decision_fee"])/100))
        points.extend((observations[i]["returned_at_tick"], observations[i]["energy_after"]/100)
                      for i in event["observation_ids"])
    return points


def energy_figure():
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.2), sharey=True)
    for ax, run in zip(axes.flat, DATA["runs"]):
        points = energies(run)
        ax.plot(*zip(*points), color=COLORS["actual"], lw=2.2, label="Actual reserve")
        for event in run["events"]:
            forecasts = event["dispatch_forecast"]
            if forecasts:
                xs = [event["before"]["tick"]] + [event["before"]["tick"]+i+1 for i in range(len(forecasts))]
                ys = [(event["before"]["energy"]-event["decision_fee"])/100] + [f["energy_after"]/100 for f in forecasts]
                ax.plot(xs, ys, color=COLORS["forecast"], ls="--", lw=1.2, alpha=.9)
        receipts = {o["id"]: o for o in run["observations"]}
        false = [r for r in run["forecast_resolutions"] if not r["correct"]]
        for resolution in false:
            receipt = receipts[resolution["observation_id"]]
            ax.scatter(receipt["returned_at_tick"], receipt["energy_after"]/100,
                       marker="X", s=70, color=COLORS["bad"], zorder=6)
        for o in run["observations"]:
            if o["ate"]:
                ax.scatter(o["returned_at_tick"], o["energy_after"]/100, s=27, color=COLORS["known"], zorder=5)
        if run["condition"] == "gap8_exception":
            ax.annotate("One-command inspection\n3.10 reserve; refill needs 2.20", xy=(20,3.1), xytext=(13,6),
                        fontsize=9, arrowprops={"arrowstyle":"-", "color":COLORS["bad"]}, color=COLORS["path"])
        ax.set_title(f"{run['label']}  |  {run['metrics']['accepted_decisions']} paid cycles", loc="left", pad=10)
        ax.set_xlim(0, run["metrics"]["elapsed_ticks"]+.5)
        ax.set_ylim(-.25, 10.7)
        ax.set_xlabel("Physical command tick (moves and EAT)")
        ax.set_ylabel("Energy units")
        ax.grid(axis="y", color="#E6E8EC", lw=.6)
        ax.axhline(0, color="#A6ADB4", lw=.8)
    handles = [Line2D([], [], color=COLORS["actual"], lw=2, label="Actual reserve (includes cycle fees)"),
               Line2D([], [], color=COLORS["forecast"], ls="--", label="Prospective dispatch point forecast"),
               Line2D([], [], marker="o", color=COLORS["known"], ls="", label="Prepared meal"),
               Line2D([], [], marker="X", color=COLORS["bad"], ls="", label="Food forecast refuted")]
    fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False, bbox_to_anchor=(.5,.015))
    fig.suptitle("v0.15 · Food prediction, expenditure learning and reserve", x=.07, ha="left", fontsize=16)
    fig.subplots_adjust(left=.07, right=.98, top=.90, bottom=.18, hspace=.42, wspace=.16)
    fig.savefig(OUT / "navigation-v0.15-energy.png", dpi=180)
    plt.close(fig)


def map_panel(ax, run, f, title):
    grid = run["retrospective_truth"]["grid"]
    for c in f["cells"]:
        x,y = c["cell"]
        color = COLORS["known"] if c["status"] == "observed" else COLORS["forecast"] if c["status"] == "predicted" else COLORS["unknown"]
        ax.add_patch(Rectangle((x-.48,y-.48),.96,.96,facecolor=color,alpha=.16 if c["status"] != "unknown" else 1,edgecolor="none"))
        if grid[y][x] == "r":
            ax.plot([x-.2,x+.2],[y+.30,y+.30],color="#83909B",lw=1)
        if c["food"] is True:
            ax.scatter(x,y,marker="o" if c["status"]=="observed" else "D",s=40,
                       color=COLORS["known"] if c["status"]=="observed" else COLORS["forecast"],zorder=3)
        if c["pending"] and c["raw_food"]:
            ax.scatter(x,y,marker="o",s=65,facecolors="none",edgecolors=COLORS["pending"],lw=1.4,zorder=4)
    path=f["route"]["remaining_path"]
    if len(path)>1:ax.plot(*zip(*path),ls="--",color=COLORS["path"],lw=1,alpha=.8)
    for bad in f["bad"]:ax.scatter(*bad,marker="x",s=65,color=COLORS["bad"],lw=2,zorder=6)
    ax.scatter(*f["position"],s=70,color=COLORS["path"],edgecolors="white",lw=1,zorder=7)
    ax.set_xlim(.3,len(grid[0])-1.3);ax.set_ylim(3.8,.2)
    ax.set_xticks([l["position"][0] for l in run["retrospective_truth"]["landmarks"]]);ax.set_yticks([1,3])
    ax.set_title(title+f"\ntick {f['tick']} · E {f['energy']/100:.2f}",loc="left",fontsize=10,pad=8)
    ax.set_xlabel("x position");ax.set_ylabel("y")
    for spine in ax.spines.values():spine.set_visible(False)
    ax.tick_params(length=0,labelsize=9)


def map_figure():
    runs=[r for r in DATA["runs"] if "exception" in r["condition"]]
    fig, axes=plt.subplots(2,4,figsize=(16,6.4))
    for row,run in enumerate(runs):
        frames=run["frames"]
        projected=next(f for f in frames if f["projection_count"])
        refuted=next(f for f in frames if f["bad"])
        after=frames[min(refuted["index"]+1,len(frames)-1)]
        for ax,f,title in zip(axes[row],[frames[0],projected,refuted,after],
                              ["Initial food unknown","Observed patch projected","Food claim refuted","Route and model revised"]):
            map_panel(ax,run,f,title)
        axes[row,0].text(0,1.55,run["label"],transform=axes[row,0].transAxes,fontsize=12,weight="medium")
    handles=[Line2D([],[],marker="o",ls="",color=COLORS["known"],label="Owned observed food"),
             Line2D([],[],marker="D",ls="",color=COLORS["forecast"],label="Owned predicted food"),
             Line2D([],[],marker="o",ls="",markerfacecolor="none",color=COLORS["pending"],label="Returned, not yet integrated"),
             Line2D([],[],marker="x",ls="",color=COLORS["bad"],label="Refuted prediction"),
             Line2D([],[],ls="--",color=COLORS["path"],label="Prepared continuation")]
    fig.legend(handles=handles,loc="lower center",ncol=3,frameon=False,bbox_to_anchor=(.5,.015))
    fig.suptitle("Explicit food maps evolve while the body spends energy",x=.045,ha="left",fontsize=16)
    fig.subplots_adjust(left=.045,right=.99,top=.77,bottom=.20,hspace=1.3,wspace=.25)
    fig.savefig(OUT/"navigation-v0.15-map-evolution.png",dpi=180)
    plt.close(fig)


def baseline_figure():
    data=DATA["baseline_sweep"]
    policies=[("threshold_3","Threshold 3"),("threshold_6","Threshold 6"),
              ("opportunistic_1","Opportunistic: 1 command"),("opportunistic_4","Opportunistic: 4 commands"),
              ("observed_resource","Observed-resource planner"),("oracle","Full-information reference")]
    palette=["#9AA4AD","#B56A4D","#317EAA","#7555A1","#29866C","#202D36"]
    fig,(ax,control)=plt.subplots(1,2,figsize=(13,5),gridspec_kw={"width_ratios":[2.2,1]})
    for (name,label),color,marker in zip(policies,palette,["v","^","o","s","D","x"]):
        rows=[r for r in data["aggregates"] if r["policy"]==name]
        ax.plot([r["gap"] for r in rows],[r["successes"] for r in rows],label=label,
                marker=marker,lw=1.7,color=color,markersize=5,alpha=.9)
    ax.set(xlabel="Nominal upper-station gap (moves)",ylabel="Goal completions out of 2 fixed cases",ylim=(-.12,2.12))
    ax.set_xticks(range(3,11));ax.set_yticks([0,1,2]);ax.grid(axis="y",color="#E6E8EC")
    ax.set_title("16 deterministic ladder worlds",loc="left")
    ax.legend(loc="lower left",bbox_to_anchor=(0,-.48),ncol=2,frameon=False,fontsize=9)
    rows=[r for r in data["on_path_controls"] if r["policy"]=="opportunistic_1"]
    control.plot([r["spacing"] for r in rows],[int(r["success"]) for r in rows],color="#317EAA",marker="o",lw=2)
    control.set(xlabel="Food spacing (unit-cost moves)",ylabel="Goal reached",ylim=(-.1,1.1))
    control.set_yticks([0,1],labels=["No","Yes"]);control.set_xticks([1,5,10,12]);control.grid(axis="y",color="#E6E8EC")
    control.set_title("Free-decision on-path control",loc="left")
    control.text(0,-.36,"One-command opportunistic eating\nand the oracle coincide at spacing ≤10.",transform=control.transAxes,fontsize=10)
    fig.suptitle("Resource scarcity exposes policy and cadence choices",x=.07,ha="left",fontsize=16)
    fig.subplots_adjust(left=.07,right=.98,top=.84,bottom=.35,wspace=.30)
    fig.savefig(OUT/"navigation-v0.15-baselines.png",dpi=180)
    plt.close(fig)


if __name__=="__main__":
    energy_figure();map_figure();baseline_figure()
    print(json.dumps({"figures":[str(OUT/name) for name in
                                ("navigation-v0.15-energy.png","navigation-v0.15-map-evolution.png","navigation-v0.15-baselines.png")]}))
