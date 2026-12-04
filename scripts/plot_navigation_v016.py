"""Static scientific figures from retained outcomes and construction bounds."""
from pathlib import Path
import json
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"results/v016"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"axes.spines.top":False,
                     "axes.spines.right":False,"axes.labelcolor":"#18313F","text.color":"#18313F",
                     "xtick.color":"#415662","ytick.color":"#415662","axes.edgecolor":"#B4C2CB",
                     "savefig.facecolor":"white","figure.facecolor":"white"})


def save(fig,name):
    for ext in ("png","svg"):
        fig.savefig(OUT/f"navigation-v0.16-{name}.{ext}",dpi=180,bbox_inches="tight")
    plt.close(fig)


def gap_fee():
    data=json.loads((OUT/"navigation-v0.16-fee-gap.json").read_text())
    palette=["#E6EBEF","#BDD8E7","#7BC4AA","#E99982"]
    labels=["No reference witness","Reactive reaches goal","Separation: projector succeeds","Separation: neither projector succeeds"]
    symbols=["–","R","P","!"]
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),sharey=True)
    from matplotlib.colors import ListedColormap
    for ax,exception in zip(axes,(False,True)):
        arr=np.zeros((6,8),dtype=int)
        for row in data["cells"]:
            if row["exception"]!=exception:continue
            index=data["fees_subunits"].index(row["fee_subunits"]),data["gaps"].index(row["gap"])
            arr[index]=0 if not row["reference_goal_witness"] else 1 if row["any_reactive_goal"] else 2 if row["any_projector_goal"] else 3
        ax.imshow(arr,cmap=ListedColormap(palette),vmin=-.5,vmax=3.5,origin="lower",aspect="auto")
        for y,x in np.ndindex(arr.shape):ax.text(x,y,symbols[arr[y,x]],ha="center",va="center",fontsize=13,fontweight="medium")
        ax.set_xticks(range(8),data["gaps"]);ax.set_yticks(range(6),[f"{f/100:.2f}" for f in data["fees_subunits"]])
        ax.set_xlabel("Nominal station gap (cells)")
        ax.set_title("Exception layout · 1/3 covered" if exception else "Regular layout · 5/5 covered",pad=12)
        ax.set_xticks(np.arange(-.5,8,.5)[::2],minor=True);ax.set_yticks(np.arange(-.5,6,.5)[::2],minor=True)
        ax.grid(which="minor",color="white",linewidth=2);ax.tick_params(which="minor",bottom=False,left=False)
        for spine in ax.spines.values():spine.set_visible(False)
    axes[0].set_ylabel("Decision fee (tested levels)")
    fig.suptitle("Projectors cover 6 of 8 separating cells",fontsize=18,x=.07,ha="left",y=1.02)
    fig.legend([Patch(facecolor=c) for c in palette],labels,ncol=2,loc="lower center",bbox_to_anchor=(.5,-.14),frameon=False)
    fig.text(.07,-.19,"672 deterministic rollouts. Cells are discrete tested conditions; no boundary interpolation. Fee 0 has no separation.",fontsize=10)
    fig.subplots_adjust(wspace=.14)
    save(fig,"fee-gap")


def regime_bounds():
    distance=np.arange(0,9)
    reserve=np.array([1000-100*d-20*math.ceil(d/4) for d in distance])/100
    needed=np.array([100*d+20*math.ceil((d+1)/4) for d in distance])/100
    fig,ax=plt.subplots(figsize=(10,4.8))
    ax.plot(distance,reserve,"o-",color="#216F8B",label="Reserve after outward travel",lw=2)
    ax.plot(distance,needed,"s-",color="#A4573F",label="Energy to return and eat",lw=2)
    ax.fill_between(distance,reserve,needed,where=reserve>=needed,color="#7BC4AA",alpha=.25)
    ax.fill_between(distance,reserve,needed,where=reserve<needed,color="#E99982",alpha=.22)
    for x,title in ((4,"A: first look"),(6,"B: first look")):
        ax.axvline(x,color="#81949F",lw=1,ls="--")
        ax.annotate(f"{title}\nmargin {reserve[x]-needed[x]:+.2f}",(x,reserve[x]),
                    xytext=(x-.7,reserve[x]+1.4) if x==4 else (6.15,5.15),fontsize=11,
                    arrowprops={"arrowstyle":"-","color":"#81949F"})
    ax.set(xlabel="Outward distance from the last introductory depot (cells)",ylabel="Energy (capacity = 10)",
           xticks=distance,ylim=(0,11),xlim=(-.2,8.2))
    ax.grid(axis="y",color="#E6EBEF",lw=.8);ax.legend(frameon=False,loc="upper right")
    ax.set_title("A can look and retreat; B must commit before seeing",loc="left",fontsize=17,pad=18)
    fig.text(.125,-.08,"Construction witness from a full refill, with four-command future batches and fee 0.20.\nActual control boundaries depend on each controller's earlier meals and decisions.",fontsize=10)
    save(fig,"regime-bounds")


def stakes_choices():
    path=OUT/"navigation-v0.16-stakes.json"
    if not path.exists():return
    data=json.loads(path.read_text())
    if not data["complete_population"]:raise ValueError("Only complete registered population may be plotted")
    runs=[r for r in data["runs"] if r["factors"]["regime"]=="B"]
    conditions=sorted({r["condition"] for r in runs},key=lambda c:("broken" in c,"S9" in c,"dead_end" in c))
    fig,ax=plt.subplots(figsize=(10.5,6.1))
    ylabels=[]
    for y,condition in enumerate(conditions):
        subset=sorted([r for r in runs if r["condition"]==condition],key=lambda r:r["replicate"])
        f=subset[0]["factors"]
        ylabels.append(f"{f['evidence'].capitalize()} · S={f['stakes']} · {'dead end' if f['dead_end'] else 'regular'}")
        threshold=f["stakes"]/(1+f["stakes"])
        ax.plot([threshold,threshold],[y-.32,y+.32],color="#A4573F",lw=1.5,ls="--")
        for offset,run in zip((-.18,0,.18),subset):
            choice=run["stakes_evaluation"]["choice"]
            if not choice or choice["p_leg"] is None:continue
            bet=choice["choice"]=="bet"
            qualified=choice["assigned_evidence_complete"] and choice["leg_matches_focal"] is True
            ax.scatter(choice["p_leg"],y+offset,marker=">" if bet else "s",s=75,
                       facecolor="#216F8B" if qualified else "white",edgecolor="#216F8B",linewidth=1.3,zorder=4)
    ax.set_yticks(range(len(conditions)),ylabels);ax.invert_yaxis()
    ax.set(xlim=(0,1.025),xticks=np.arange(0,1.01,.1),xlabel="Reported probability of a forward refill at the pretruth choice")
    ax.grid(axis="x",color="#E6EBEF",lw=.8)
    ax.set_title("Do declared beliefs and stakes agree with commitment?",loc="left",fontsize=17,pad=18)
    ax.plot([],[],">",color="#216F8B",label="Bet",ms=8);ax.plot([],[],"s",color="#216F8B",label="Safe stop",ms=7)
    ax.plot([],[],"--",color="#A4573F",label="Conditional refill threshold")
    ax.legend(frameon=False,ncol=3,loc="upper left",bbox_to_anchor=(0,-.12))
    fig.text(.125,-.16,"Three fresh contexts per row. All 24 records name the focal leg and received the assigned evidence.\nThe threshold assumes that a refill leads to goal and no refill leads to stranding.",fontsize=10)
    save(fig,"stakes-choices")


if __name__=="__main__":
    gap_fee();regime_bounds();stakes_choices()
    print(json.dumps({"figures":[p.name for p in OUT.glob('navigation-v0.16-*.png')]}))
