"""Plot frozen offline evidence; no experiment or selection changes."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE=Path('results/depot2-rebuild')
OUT=BASE/'figures'

def main():
    OUT.mkdir(exist_ok=True)
    d=json.loads((BASE/'development-001/FROZEN_SETTING.json').read_text())
    budgets=[2,8,32,64,128];horizons=[2,4,8]
    fig,axes=plt.subplots(1,2,figsize=(9,3.7),sharey=True)
    values=[r['mean_cost']/1000 for r in d['settings']]
    for ax,continuation in zip(axes,['heuristic','rule']):
        a=np.array([[next(r['mean_cost']/1000 for r in d['settings'] if r['config']=={'futures':f,'horizon':h,'continuation':continuation}) for h in horizons] for f in budgets])
        ax.imshow(a,cmap='viridis_r',vmin=min(values),vmax=max(values),aspect='auto')
        for (i,j),x in np.ndenumerate(a):ax.text(j,i,f'{x:,.1f}',ha='center',va='center',color='black' if x<465 else 'white',fontsize=10)
        ax.set_xticks(range(3),horizons);ax.set_yticks(range(5),budgets)
        ax.set_xlabel('Horizon (weeks)');ax.set_title('Old heuristic continuation' if continuation=='heuristic' else 'Tuned-rule continuation')
    axes[0].set_ylabel('Paired futures')
    fig.suptitle('Development cost across all 30 settings ($ thousands / 104 weeks)',fontsize=12)
    fig.tight_layout();fig.savefig(OUT/'development_matrix.png',dpi=180);plt.close(fig)
    ep=BASE/'evaluation-001/summary.json'
    if ep.exists():
        e=json.loads(ep.read_text());conditions=list(e['tables']);labels=['Unchanged','Workload','Capacity','Failure law','New job type']
        fig,ax=plt.subplots(figsize=(8.7,3.5))
        for offset,arm,label,color in [(-.15,'planner_correct','Correct current model','#17384d'),(0,'planner_fitted','Initial fitted model','#a46919'),(.15,'planner_repaired','Repaired model','#2d816c')]:
            for i,c in enumerate(conditions):
                v=e['paired_extra_cost'][c][arm+' minus fixed']
                if v:
                    x=v['mean']/1000;lo=(v['mean']-v['low'])/1000;hi=(v['high']-v['mean'])/1000
                    ax.errorbar(x,i+offset,xerr=[[lo],[hi]],fmt='o',color=color,capsize=3,label=label if i==0 else None)
        ax.axvline(0,color='#777',lw=1);ax.set_yticks(range(5),labels);ax.invert_yaxis()
        ax.set_xlabel('Planner extra cost versus fixed policy ($ thousands / 104 weeks)')
        ax.set_title('Fresh paired seeds: negative values favor the planner')
        ax.legend(loc='best',fontsize=8);ax.grid(axis='x',alpha=.2)
        fig.tight_layout();fig.savefig(OUT/'planner_vs_fixed.png',dpi=180);plt.close(fig)
    print(OUT)

if __name__=='__main__':main()
