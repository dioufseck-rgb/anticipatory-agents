"""Build the V0.8 standalone report and exact-data scientific figures."""
from __future__ import annotations
import base64
import html
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from anticipatory_agents.contact_bridge import read_json, write_json


def figures(data, plan):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    assets=ROOT/'assets'
    assets.mkdir(exist_ok=True)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'axes.titleweight':'bold','font.family':'DejaVu Sans'})
    cases=['clean','terrain','body','both']
    names=['Clean','Height error','Movement error','Both errors']
    styles=[('LLM','#147d72'),('residual_adaptive','#344e72'),('fixed_fast','#d58443'),('cautious_fixed','#9c8fb5')]
    fig,axes=plt.subplots(1,2,figsize=(14,5.3),gridspec_kw={'width_ratios':[1.35,1]})
    x=np.arange(4)
    for i,(label,color) in enumerate(styles):
        records=data['live'] if label=='LLM' else [r for r in data['controls'] if r['strategy']==label]
        vals=[next(r for r in records if r['scenario']==s)['summary'] for s in cases]
        pos=x+(i-1.5)*.19
        axes[0].bar(pos,[v['elapsed_ms']/1000 for v in vals],width=.18,color=color,
                    label={'LLM':'Fresh LLM','residual_adaptive':'Adaptive rule','fixed_fast':'Fixed fast','cautious_fixed':'Fixed cautious'}[label])
        axes[1].bar(pos,[v['recovery_events'] for v in vals],width=.18,color=color)
    for ax in axes:
        ax.set_xticks(x,names)
        ax.set_axisbelow(True)
        ax.grid(axis='y',alpha=.18)
    axes[0].set_ylabel('Simulated completion time (seconds)')
    axes[0].set_title('Task time includes diagnosis and recovery',loc='left')
    axes[1].set_ylabel('Recoverable contact mismatches')
    axes[1].set_title('Caution and correction have different costs',loc='left')
    axes[1].yaxis.get_major_locator().set_params(integer=True)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,frameon=False,ncols=4,loc='upper left',bbox_to_anchor=(.065,.9))
    fig.suptitle('Terrain and anticipated contact · V0.8',x=.07,y=.99,ha='left',fontsize=18,fontweight='bold')
    fig.text(.07,.015,'One constructed world; one fresh LLM context per condition. Ordinary controls share count budgets. Synthetic timing model; no human safety thresholds.',fontsize=9,color='#465363')
    fig.subplots_adjust(left=.075,right=.985,bottom=.18,top=.73,wspace=.22)
    comparison=assets/'contact-results-v0.8.png'
    fig.savefig(comparison,dpi=170,facecolor='white')
    plt.close(fig)

    fig=plt.figure(figsize=(14,8.8))
    gs=fig.add_gridspec(4,2,width_ratios=[1.15,1],hspace=.48,wspace=.25)
    mapax=fig.add_subplot(gs[:,0])
    case=plan['cases'][0]
    for yy,row in enumerate(case['grid']):
        for xx,cell in enumerate(row):
            if cell=='#':
                continue
            h=case['heights_mm'][yy][xx]
            color=plt.cm.viridis(.12+.75*h/160)
            mapax.add_patch(plt.Rectangle((xx-.46,yy-.46),.92,.92,facecolor=color,edgecolor='white'))
            mapax.text(xx,yy,str(h),ha='center',va='center',color='white' if h<100 else '#17323a',fontsize=10,fontweight='bold')
    for key,color,ls,label in [('duration','#147d72','-','Grade-aware: 12 moves'),('distance','#d58443','--','Fewest moves: 8 moves')]:
        path=data['gradient_route_check'][key]['world_path']
        px,py=zip(*path)
        offset=-.23 if key=='duration' else .23
        mapax.plot(px,[p+offset for p in py],color=color,lw=3,ls=ls,label=label)
    mapax.scatter([1],[3],s=120,marker='o',facecolor='white',edgecolor='#183a4a',lw=2,zorder=8)
    mapax.scatter([9],[3],s=150,marker='*',facecolor='white',edgecolor='#183a4a',lw=1.5,zorder=8)
    mapax.text(1,2.3,'START',ha='center',fontsize=10,fontweight='bold')
    mapax.text(9,2.3,'GOAL',ha='center',fontsize=10,fontweight='bold')
    for xy in case['terrain_cells']:
        mapax.add_patch(plt.Rectangle((xy[0]-.49,xy[1]-.49),.98,.98,fill=False,edgecolor='#db5c64',lw=2.4))
    mapax.set_xlim(.1,9.9);mapax.set_ylim(6,1.9);mapax.set_aspect('equal')
    mapax.set_xticks([]);mapax.set_yticks([])
    for spine in mapax.spines.values():spine.set_visible(False)
    mapax.set_title('Height changes what a useful route is',loc='left',fontsize=14,pad=20)
    mapax.legend(frameon=False,loc='lower center',bbox_to_anchor=(.5,-.18))
    mapax.text(.5,-.28,'Tiles show supplied height in mm. Pink outlines mark the two\n8 mm depressions in the terrain/both conditions (evaluator view).\nHorizontal spacing: 250 mm. Curves show initial planned routes.',transform=mapax.transAxes,ha='center',va='top',fontsize=9,color='#465363')
    for i,(scenario,label) in enumerate(zip(cases,names)):
        ax=fig.add_subplot(gs[i,1])
        record=next(r for r in data['live'] if r['scenario']==scenario)
        obs=[o for o in record['episode']['observations'] if o.get('actual_contact_ms') is not None]
        ax.axhspan(-20,20,color='#147d72',alpha=.09)
        ax.axhline(0,color='#687888',lw=.7)
        ax.plot(range(1,len(obs)+1),[o['contact_error_ms'] for o in obs],marker='o',color='#147d72',lw=1.7,ms=4)
        for j,o in enumerate(obs,1):
            if o['recovery_required']:
                ax.scatter([j],[o['contact_error_ms']],color='#d58443',s=42,zorder=5)
        ax.set_title(label,loc='left',fontsize=11)
        ax.set_ylim(-55,95);ax.set_yticks([-40,0,40,80]);ax.set_ylabel('Error (ms)',fontsize=9)
        ax.set_xlim(.5,max(len(obs),12)+.5);ax.set_xticks(range(1,max(len(obs),12)+1))
        ax.grid(axis='y',alpha=.18)
        if i==3:ax.set_xlabel('Executed contact number')
        else:ax.set_xticklabels([])
    fig.suptitle('Each step commits to a place and a time',x=.06,y=.99,ha='left',fontsize=18,fontweight='bold')
    fig.text(.55,.015,'Fresh LLM runs. Positive = late; negative = early.\nShading shows the fast support window; orange marks a recovery.',fontsize=9,color='#465363')
    fig.subplots_adjust(top=.9,bottom=.09,left=.06,right=.98)
    trajectory=assets/'contact-predictions-v0.8.png'
    fig.savefig(trajectory,dpi=170,facecolor='white')
    plt.close(fig)
    return comparison,trajectory


def frames(record):
    episode=record['episode']
    terrain=episode['terrain_models'][0]
    body=episode['body_models'][0]
    installed=episode['plans'][0]
    state={'position':episode['start'],'clock_ms':0,'attempted_moves':0,'terrain':terrain,'body':body,
           'plan':installed,'cursor':0,'action':'initial plan','rationale':'Supplied provisional models and a compiled route.',
           'observation':None,'diagnostic':None}
    out=[json.loads(json.dumps(state))]
    for event in episode['events']:
        decision,result=event['decision'],event['result']
        action=decision['action']
        state['action']=action;state['rationale']=decision['rationale'];state['diagnostic']=None
        if action=='advance':
            for obs in result:
                state['position']=obs['to'];state['clock_ms']=obs['returned_at_ms'];state['observation']=obs
                if 'move_index' in obs:
                    state['attempted_moves']=obs['move_index']+1
                    state['cursor']=obs['route_index']+1
                out.append(json.loads(json.dumps(state)))
        elif action=='replan':
            state['plan']=result;state['cursor']=0
            out.append(json.loads(json.dumps(state)))
        elif action=='revise_models':
            state['terrain']=next(m for m in episode['terrain_models'] if m['id']==result['terrain_model_id'])
            state['body']=next(m for m in episode['body_models'] if m['id']==result['body_model_id'])
            out.append(json.loads(json.dumps(state)))
        else:
            state['clock_ms']=result['sampled_at_ms'];state['diagnostic']=result
            out.append(json.loads(json.dumps(state)))
    return out


def build():
    data=read_json(ROOT/'results-contact/results.json');plan=read_json(ROOT/'experiment_plan_v08.json')
    comparison,trajectory=figures(data,plan)
    visual={'cases':plan['cases'],'records':[]}
    for record in data['live']+data['controls']:
        label=record.get('strategy','LLM')
        visual['records'].append({'scenario':record['scenario'],'label':label,'summary':record['summary'],
                                 'frames':frames(record),'checks':record.get('frozen_route_checks',[])})
    embed=lambda path: 'data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
    source=(ROOT/'scripts/contact_report_template.html').read_text()
    source=source.replace('__DATA__',json.dumps(visual,separators=(',',':')).replace('<','\\u003c'))
    source=source.replace('__COMPARISON_IMAGE__',embed(comparison)).replace('__TRAJECTORY_IMAGE__',embed(trajectory))
    source=source.replace('__FREEZE_HASH__',__import__('hashlib').sha256((ROOT/'experiment_plan_v08.json').read_bytes()).hexdigest())
    forecasts=[o['controller_anticipation_check'] for r in data['live'] for o in r['episode']['observations'] if 'controller_anticipation_check' in o]
    source=source.replace('__PREDICTION_COVERAGE__',f"All {sum(r['summary']['contact_count'] for r in data['live'])} executed LLM contacts had a command-level expectation committed before physics. The LLM also supplied {len(forecasts)} optional next-contact forecasts: {sum(f['absolute_error_ms']==0 for f in forecasts)} exact and {sum(f['absolute_error_ms'] not in (0,None) for f in forecasts)} contradicted. Contacts inside a multi-step batch do not each receive a new optional verbal forecast.")
    target=ROOT/'contact-v0.8-report.html';target.write_text(source)
    write_json(ROOT/'validation/v08-report-build.json',{'records':len(visual['records']),
        'frames':sum(len(r['frames']) for r in visual['records']),'report_bytes':target.stat().st_size,
        'images':[str(comparison),str(trajectory)],'source_results_sha256':__import__('hashlib').sha256((ROOT/'results-contact/results.json').read_bytes()).hexdigest()})
    print(json.dumps({'report':str(target),'frames':sum(len(r['frames']) for r in visual['records'])},indent=2))


if __name__=='__main__':build()
