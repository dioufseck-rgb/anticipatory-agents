"""Exact explanatory fixture diagrams for the completed navigation study."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Circle,FancyArrowPatch
from studies.navigation_v013 import seeded_state
from anticipatory_agents.navigation_world import actual_grid


def board(ax,grid,position,goal):
    for y,row in enumerate(grid):
        for x,cell in enumerate(row):
            ax.add_patch(Rectangle((x,y),.96,.96,color="#a9bbc2" if cell=="#" else "#edf3f5",zorder=0))
    for p,color,text in ((goal,"#dda038","G"),(position,"#126c8b","A")):
        ax.add_patch(Circle((p[0]+.48,p[1]+.48),.25,color=color,zorder=6))
        ax.text(p[0]+.48,p[1]+.48,text,ha="center",va="center",color="white",weight="bold",fontsize=11,zorder=7)
    ax.set_xlim(-.15,len(grid[0])+.15);ax.set_ylim(5.3,-.7);ax.set_aspect("equal");ax.axis("off")


def arrow(ax,a,b,color):
    ax.add_patch(FancyArrowPatch((a[0]+.48,a[1]+.48),(b[0]+.48,b[1]+.48),
                                arrowstyle="-|>",mutation_scale=17,lw=3,color=color,zorder=5))


def main():
    fig,axs=plt.subplots(1,3,figsize=(15,5.5))
    specs=[("stale_plan","1  Repair the preparation"),("combined_change","2  Move to learn"),("trapped","3  Preserve the unknown")]
    for ax,(condition,title) in zip(axs,specs):
        s=seeded_state(condition);grid=actual_grid(s['case'],s['clock'])
        board(ax,grid,s['position'],s['goal']);ax.set_title(title,loc="left",fontweight="bold",fontsize=14,pad=12)
    arrow(axs[0],[3,1],[3,2],"#bf4d3b");arrow(axs[0],[3,1],[4,1],"#13846e")
    axs[0].text(0,5.0,"The old E command hits the south wall.\nRecompiled N moves east.\nNo new diagnosis or model revision.",fontsize=11,va="top",color="#294651")
    arrow(axs[1],[2,1],[2,0],"#bf4d3b");arrow(axs[1],[2,1],[1,1],"#13846e")
    axs[1].text(0,5.0,"W fails: two rotations remain possible.\nS moves west: one rotation remains.\nOrdinary route actions supplied evidence.",fontsize=11,va="top",color="#294651")
    for p in ([2,0],[3,1],[2,2],[1,1]):
        axs[2].text(p[0]+.48,p[1]+.48,"×",color="#bf4d3b",fontsize=21,ha="center",va="center",weight="bold")
    axs[2].text(0,3.5,"Every command fails at the same position.\nAll four neighbors are blocked.\nAll four rotations still fit the evidence.",fontsize=11,va="top",color="#294651")
    fig.suptitle("Navigation v0.13: three distinctions the live agents used",x=.025,ha="left",fontsize=20,fontweight="bold")
    fig.text(.025,.02,"Exact fixture diagrams shown retrospectively. A = agent; G = goal. The actual-world state was hidden during live decisions.",fontsize=10,color="#536b76")
    fig.subplots_adjust(left=.025,right=.99,top=.84,bottom=.19,wspace=.16)
    path=ROOT/'results/v013/navigation-v0.13-cases.png';path.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(path,dpi=180,bbox_inches="tight",facecolor="white");plt.close(fig);print(path)


if __name__=='__main__':main()
