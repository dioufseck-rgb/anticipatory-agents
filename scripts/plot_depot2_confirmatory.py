"""Plot both prespecified contrasts and every condition; no outcome selection."""
import json,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
s=json.loads(Path(sys.argv[1]).read_text());out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
fig,axs=plt.subplots(1,2,figsize=(10,4.2),gridspec_kw={'width_ratios':[.9,1.3]})
pairs=['planner_frozen minus rule_real_frozen','planner_refit minus rule_real_refit']
colors=['#17384d','#b16a20'];labels=['Frozen model','Refitted model']
conditions=['no_change','workload','capacity','failure','new_type']
names=['Unchanged','Workload','Capacity','Failure law','New job type']
def point(ax,r,y,color,label=None):
 if r['mean'] is not None:ax.errorbar(r['mean']/1000,y,xerr=[[(r['mean']-r['low'])/1000],[(r['high']-r['mean'])/1000]],fmt='o',capsize=3,color=color,label=label)
for j,p in enumerate(pairs):
 point(axs[0],s['primary'][p],j,colors[j])
 for i,c in enumerate(conditions):point(axs[1],s['secondary'][c][p],i+(-.12 if j==0 else .12),colors[j],labels[j] if i==0 else None)
axs[0].set_yticks([0,1],labels);axs[0].set_ylim(1.7,-.7)
axs[0].set_title('Primary: five-condition average\n97.5% intervals per contrast',fontsize=10)
axs[1].set_yticks(range(5),names);axs[1].invert_yaxis();axs[1].legend(fontsize=8)
axs[1].set_title('Secondary: separate conditions\nExploratory 95% intervals',fontsize=10)
for ax in axs:
 ax.axvline(0,color='#777',lw=1);ax.grid(axis='x',alpha=.2)
 ax.set_xlabel('Planner extra cost ($ thousands / 104 weeks)',fontsize=8)
fig.suptitle('Same safeguard and fitting procedure; negative values favor planning',fontsize=11)
fig.tight_layout();fig.savefig(out/'matched_safeguard_comparison.png',dpi=180);plt.close(fig)
