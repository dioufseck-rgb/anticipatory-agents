"""Exact descriptive figures from retained trajectories and locked reports."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'results/v017'
BLUE, ORANGE, INK, MUTED = '#205b80', '#b75b22', '#202c36', '#687887'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.labelcolor':INK,
                     'text.color':INK,'xtick.color':INK,'ytick.color':INK,'axes.titleweight':'medium',
                     'figure.facecolor':'white','axes.spines.top':False,'axes.spines.right':False,
                     'axes.spines.left':False,'axes.spines.bottom':False,'savefig.facecolor':'white'})


def save(fig, name):
    paths = []
    for extension in ('png','svg'):
        path = OUT/(name+'.'+extension)
        fig.savefig(path, dpi=180, bbox_inches='tight')
        paths.append(str(path))
    plt.close(fig)
    return paths


def gap9():
    # Values asserted by the standard-library, read-only recording extractor.
    data = json.loads((OUT/'navigation-v0.17-gap9-explanation.json').read_text())
    if not data['source_bytes_unchanged'] or data['population']['new_runs'] != 0:
        raise ValueError('The retained extraction must exist before figure generation')
    check = data['matched_checkpoint_comparison']
    fig, ax = plt.subplots(figsize=(8.2,4.4),layout='constrained')
    values = [check['live_reserve']/100,check['projector_reserve']/100]
    required = check['newly_seen_refill_cost']/100
    labels = ['Live controllers\n3 retained exception traces','Both projectors\nfirst physical arrival']
    bars = ax.barh([1,0],values,height=.43,color=[BLUE,ORANGE],zorder=3)
    ax.axvline(required,ymax=.80,color=INK,linestyle='--',linewidth=1.3,zorder=4)
    for y,value in zip([1,0],values):
        ax.text(2.43,y,f'{value:.2f}',va='center',fontsize=12)
    ax.text(required,1.40,f'{required:.2f} required for observed refill',ha='center',va='bottom',fontsize=10)
    ax.set_yticks([1,0],labels);ax.tick_params(axis='y',length=0,pad=12)
    ax.set_xlim(0,2.8);ax.set_ylim(-.6,1.7)
    ax.set_xlabel('Energy at [21,1] (units)')
    ax.grid(axis='x',alpha=.16,zorder=0)
    ax.set_title('A decision fee separates a usable observation from an unusable one',loc='left',pad=20)
    fig.text(.01,-.055,'Same 10.00 refill and 7.50 movement expenditure. Fees after refill: live 0.20, projectors 0.40.\nCommit passes this position inside its batch; look returns here but cannot afford the observed branch.',
             fontsize=10,color=MUTED)
    return save(fig,'navigation-v0.17-gap9-energy')


def delayed():
    data = json.loads((OUT/'navigation-v0.17-delayed-stakes.json').read_text())
    if not data['complete_declared_population']:
        raise ValueError('All twelve assignments must be retained')
    runs = sorted(data['runs'],key=lambda r:(r['factors']['evidence']!='strong',r['factors']['dead_end'],r['replicate']))
    fig,(left,right)=plt.subplots(1,2,figsize=(11.4,7.2),sharey=True,gridspec_kw={'width_ratios':[1.2,1]},layout='constrained')
    rows = []
    probabilities,utilities=[],[]
    for i,run in enumerate(runs):
        e=run['delayed_evaluation'];q=e['locked_forecast'];c=e['locked_consistency']
        label=f"{run['factors']['evidence']} · {'dead end' if run['factors']['dead_end'] else 'regular'} · {run['replicate']}"
        if not e['qualification']['clean_fixed_evidence_comparison']:label+=' *'
        rows.append(label)
        if q is None:continue
        p=q['reported']['p_leg'];v=c['expected_score_if_bet'] if c else q['reported']['p_goal_if_bet']-3*q['reported']['p_stranded_if_bet']
        probabilities.append(p);utilities.append(v)
        color=BLUE if run['factors']['evidence']=='strong' else ORANGE
        marker='>' if e['choice_class']=='bet' else 's' if e['choice_class']=='stop' else 'x'
        for axis,value in ((left,p),(right,v)):
            axis.scatter(value,i,color=color,s=76,marker=marker,zorder=4)
            axis.annotate(f'{value:.2f}',(value,i),xytext=(10,0),textcoords='offset points',va='center',fontsize=10)
    left.axvline(.75,color=INK,linestyle='--',linewidth=1.2)
    right.axvline(0,color=INK,linestyle='--',linewidth=1.2)
    lo,hi=min(probabilities+[.75]),max(probabilities+[.75]);span=max(.2,hi-lo)
    left.set_xlim(max(0,lo-span*.25),min(1.08,hi+span*.45))
    lo,hi=min(utilities+[0]),max(utilities+[0]);span=max(.4,hi-lo)
    right.set_xlim(lo-span*.15,hi+span*.4)
    left.set_yticks(range(len(rows)),rows);left.invert_yaxis();left.tick_params(axis='y',length=0,pad=10)
    right.tick_params(axis='y',length=0)
    for axis in (left,right):
        axis.grid(axis='x',alpha=.16);axis.set_axisbelow(True)
        for y in (2.5,5.5,8.5):axis.axhline(y,color=MUTED,linewidth=.6,alpha=.22)
    left.set_title('Probability recorded before S was revealed',loc='left',pad=16)
    right.set_title('Expected bet score from the same report',loc='left',pad=16)
    left.set_xlabel('Locked P(forward refill) · break-even 0.75')
    right.set_xlabel('P(goal | bet) − 3 P(stranded | bet)')
    legend=[Line2D([],[],marker='>',color=INK,linestyle='None',label='Bet',markersize=8),
            Line2D([],[],marker='s',color=INK,linestyle='None',label='Safe stop',markersize=7)]
    fig.legend(handles=legend,loc='upper right',bbox_to_anchor=(.995,1.005),ncol=2,frameon=False)
    fig.suptitle('Delayed stakes · all twelve registered episodes',x=.01,ha='left',fontsize=15)
    qualification = ('* marks an episode outside the prespecified immediate, complete-evidence comparison; all assignments remain visible.'
                     if any(not r['delayed_evaluation']['qualification']['clean_fixed_evidence_comparison'] for r in runs)
                     else 'All twelve quotes meet the prospective complete-evidence and immediate-choice criteria.')
    fig.text(.01,-.07,'The hidden regular/dead-end label is shown retrospectively. Points are controller reports, not calibrated probabilities.\n'+qualification,fontsize=10,color=MUTED)
    return save(fig,'navigation-v0.17-delayed-beliefs')


if __name__=='__main__':
    print(json.dumps({'figures':gap9()+delayed()},indent=2))
