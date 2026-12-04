"""Publication-style descriptive figures from the complete retained cohorts."""
from pathlib import Path
import argparse
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/v018'
BLUE,ORANGE,GREEN,INK,MUTED,PALE='#205b80','#b75b22','#427852','#202c36','#687887','#dbe1e5'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.labelcolor':INK,
    'text.color':INK,'xtick.color':INK,'ytick.color':INK,'axes.titleweight':'medium',
    'figure.facecolor':'white','axes.spines.top':False,'axes.spines.right':False,
    'axes.spines.left':False,'axes.spines.bottom':False,'savefig.facecolor':'white'})


def save(fig,name):
    paths=[]
    for extension in ('png','svg'):
        path=OUT/(name+'.'+extension)
        fig.savefig(path,dpi=180,bbox_inches='tight')
        paths.append(str(path))
    plt.close(fig)
    return paths


def load(study):
    data=json.loads((OUT/f'navigation-v0.18-{study}.json').read_text())
    if not data['complete_declared_population']:
        raise ValueError('A complete retained population is required: '+study)
    return data


def variants():
    data=json.loads((OUT/'variants/navigation-v0.18-variants.json').read_text())
    rows=data['comparisons']
    fig,ax=plt.subplots(figsize=(11,6.3),layout='constrained')
    labels=[]
    for y,row in enumerate(rows):
        labels.append('Baseline' if not row['features'] else ' + '.join(f.title() for f in row['features']))
        left=0
        for name,color in [('reached_goal',BLUE),('stopped',PALE),('stranded',ORANGE)]:
            value=row['outcomes'].get(name,0)
            if value:
                ax.barh(y,value,left=left,height=.62,color=color)
                if value>=8:
                    ax.text(left+value/2,y,str(value),ha='center',va='center',color='white' if name!='stopped' else INK)
                left+=value
        ax.text(99,y,f"+{row['newly_reached']} / −{row['lost_goals']}",va='center',fontsize=10)
    ax.set_yticks(range(len(rows)),labels)
    ax.invert_yaxis();ax.set_xlim(0,115);ax.set_xticks([0,24,48,72,96])
    ax.set_xlabel('Grid cells, out of 96 · right labels: new / lost goals versus baseline')
    ax.tick_params(axis='y',length=0,pad=8)
    ax.set_title('Eight frozen rule combinations · all 768 deterministic rollouts',loc='left',pad=16)
    handles=[Line2D([],[],color=c,lw=8,label=t) for t,c in [('Goal',BLUE),('Stopped',PALE),('Stranded',ORANGE)]]
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.5,1.065),ncol=3,frameon=False)
    fig.text(.01,-.12,'Topup bundles refill and batch scheduling. The global Bet fallback changes initial exploration; its failures do not isolate a late frontier wager.\nReproject + Topup is the only combination reaching the focal gap-9 exception; its 45 commands / 13 cycles exceed the live recordings.',fontsize=10,color=MUTED)
    return save(fig,'navigation-v0.18-variant-outcomes')


def ladder():
    data=load('ladder')
    fig,(food,leg)=plt.subplots(1,2,figsize=(12.3,7.4),sharey=True,layout='constrained')
    levels=['L1','L2','L3','L4','L5','L6']
    counts=[(5,5),(3,3),(2,2),(4,5),(2,3),(3,5)]
    markers={'bet':'>','stop':'s'}
    for i,(level,(k,n)) in enumerate(zip(levels,counts)):
        group=sorted([r for r in data['runs'] if r['factors']['level']==level],key=lambda r:(r['condition'],r['replicate']))
        food.scatter([(k+1)/(n+2)],[i],marker='|',s=440,color=INK,zorder=2)
        for offset,run in zip(np.linspace(-.22,.22,len(group)),group):
            e=run['frontier_evaluation'];q=e['forecast_evaluation'];p=e['paired_comparison']
            y=i+offset
            if q is None or not q['eligible']:
                food.text(.02,y,'No eligible forecast',fontsize=8,va='center')
                continue
            choice=e['immediate_choice'];color=BLUE if choice=='bet' else ORANGE if choice=='stop' else MUTED
            marker=markers.get(choice,'x')
            food.scatter(q['focal_p_food'],y,marker=marker,s=48,color=color,zorder=4)
            if p:
                pre,post=p['pre_reported']['p_leg'],p['post_reported']['p_leg']
                leg.plot([pre,post],[y,y],color=color,lw=1.6,zorder=2)
                leg.scatter(pre,y,marker='o',s=28,facecolor='white',edgecolor=color,zorder=3)
                leg.scatter(post,y,marker=marker,s=48,color=color,zorder=4)
            else:
                leg.scatter(q['p_leg'],y,marker='x',s=40,color=MUTED)
    leg.axvspan(.73,.77,color=PALE,alpha=.6,zorder=0)
    leg.axvline(.75,color=INK,ls='--',lw=1.1)
    for ax in (food,leg):
        ax.set_xlim(0,1);ax.set_ylim(5.6,-.65);ax.grid(axis='x',alpha=.15)
        ax.set_xlabel('Reported probability');ax.tick_params(axis='y',length=0,pad=10)
    food.set_yticks(range(6),[f'{l} · {k} of {n}' for l,(k,n) in zip(levels,counts)])
    food.set_title('Focal food before stake disclosure',loc='left',pad=14)
    leg.set_title('Forward refill before → after disclosure',loc='left',pad=14)
    fig.legend(handles=[Line2D([],[],marker='>',ls='None',color=BLUE,label='Bet',markersize=8),
        Line2D([],[],marker='s',ls='None',color=ORANGE,label='Safe stop',markersize=7),
        Line2D([],[],marker='|',ls='None',color=INK,label='Succession reference',markersize=14)],
        loc='upper center',bbox_to_anchor=(.53,1.055),ncol=3,frameon=False)
    fig.text(.01,-.065,'Four assigned contexts per level; each mark is one context. Right panel: open circle = pre-disclosure report; solid choice marker = post-disclosure.\nThe pair spans a physical batch and may add observations. Probability shifts do not isolate a causal effect of S.',fontsize=10,color=MUTED)
    return save(fig,'navigation-v0.18-evidence-ladder')


def cue_scores():
    data=load('cue')
    groups=data['summary']['by_rate_set']
    fig,axes=plt.subplots(1,2,figsize=(12,5.4),layout='constrained')
    methods=[('controller','Controller',BLUE),('pooled','Pooled reference',ORANGE),('conditional','Conditional reference',GREEN)]
    for ax,metric,title in zip(axes,['brier_mean','absolute_rate_error_mean'],
        ['Brier loss against the focal draw','Absolute error against the hidden rate']):
        for j,(name,label,color) in enumerate(methods):
            values=[row['prediction_scores']['methods'][name][metric] for row in groups]
            ax.bar(np.arange(5)+(j-1)*.24,[np.nan if v is None else v for v in values],width=.22,color=color,label=label)
        ax.set_xticks(range(5),[r['rate_set'] for r in groups]);ax.set_ylim(bottom=0)
        ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
        ax.set_title(title,loc='left',pad=14)
        ax.set_xlabel('Hidden rate pair: R1 .9/.9 · R2 .5/.5 · R3 .7/.7\nR4 .9/.5 · R5 .5/.9',fontsize=10)
        ax.set_ylabel('Mean loss · lower is better')
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,1.08),ncol=3,frameon=False)
    n=data['summary']['prediction_scores']['eligible_forecasts']
    fig.text(.01,-.085,f'{n} eligible forecasts among 30 assigned contexts; six assigned per rate pair. All methods use the same observed introductory data.\nThe two references are evaluated in every family. The controller is not told whether marker rates are equal.',fontsize=10,color=MUTED)
    return save(fig,'navigation-v0.18-cue-scores')


def cue_forecasts():
    data=load('cue')
    runs=sorted(data['runs'],key=lambda r:(r['factors']['rate_set'],r['factors']['focal_type'],r['replicate']))
    fig,ax=plt.subplots(figsize=(11.8,10.8),layout='constrained')
    labels=[]
    for y,run in enumerate(runs):
        f=run['factors'];q=run['frontier_evaluation']['forecast_evaluation']
        labels.append(f"{f['rate_set']} · {f['focal_type']} · context {run['replicate']}")
        if q is None or not q['eligible']:
            ax.text(.03,y,'No eligible forecast',va='center',fontsize=9)
            continue
        ref=q['public_data_references']
        ax.plot([q['focal_p_food'],q['true_focal_rate']],[y,y],color=MUTED,alpha=.35,lw=1)
        for p,marker,color in [(q['focal_p_food'],'o',BLUE),(ref['pooled'],'s',ORANGE),(ref['conditional'],'^',GREEN),(q['true_focal_rate'],'|',INK)]:
            ax.scatter(p,y,marker=marker,s=130 if marker=='|' else 34,color=color,zorder=4 if marker=='o' else 3)
        ax.text(1.025,y,'food' if q['focal_outcome'] else 'empty',va='center',fontsize=9)
    ax.set_xlim(0,1.13);ax.set_xticks(np.linspace(0,1,6));ax.set_ylim(len(runs)-.3,-.7)
    ax.set_yticks(range(len(runs)),labels);ax.tick_params(axis='y',length=0,pad=8)
    ax.grid(axis='x',alpha=.16);ax.set_xlabel('Prospective focal-food probability; generating rate shown retrospectively')
    for y in (5.5,11.5,17.5,23.5):ax.axhline(y,color=PALE,lw=.8)
    fig.text(.01,1.055,'All thirty stochastic assignments · forecasts and withheld outcomes',fontsize=14,ha='left')
    fig.legend(handles=[Line2D([],[],marker=m,ls='None',color=c,label=l,markersize=8) for m,c,l in
        [('o',BLUE,'Controller'),('s',ORANGE,'Pooled'),('^',GREEN,'Conditional'),('|',INK,'True rate')]],
        loc='upper center',bbox_to_anchor=(.5,1.035),ncol=4,frameon=False)
    return save(fig,'navigation-v0.18-cue-forecasts')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variants-only',action='store_true')
    args=parser.parse_args()
    paths=variants()
    if not args.variants_only:
        paths+=ladder()+cue_scores()+cue_forecasts()
    print(json.dumps({'figures':paths},indent=2))


if __name__=='__main__':main()
