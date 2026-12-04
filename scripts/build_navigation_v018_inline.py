"""Compact replay of every retained v0.18 interaction, including rejections.

Cells are delta encoded without dropping interaction boundaries. Forecasts
shown at a boundary belong to the immediately following accepted submission;
rejected submissions are explicitly distinguished. Hidden food is an optional
retrospective layer and is never used to reconstruct the public map.
"""
from pathlib import Path
import argparse
import json

ROOT=Path(__file__).resolve().parents[1]
STATUS={'unknown':0,'observed':1,'predicted':2,'conflict':3}


def forecast(reported,focal):
    if not reported or 'p_leg' not in reported:
        return None
    food=next((r['probability'] for r in reported.get('p_food',[]) if r['cell']==focal),None)
    return [food,reported['p_leg'],reported.get('p_goal_if_bet'),reported.get('p_stranded_if_bet')]


def compact(run,kind):
    truth=run['retrospective_truth']
    coords=[c['cell'] for c in run['frames'][0]['cells']]
    indices={tuple(c):i for i,c in enumerate(coords)}
    factors=run['factors']
    focal=factors.get('focal_depot')
    intro=factors.get('introductory_stations',[])
    markers={tuple(m['position']):m['type'] for m in factors.get('station_markers',[])}
    plain=run['domain']=='navigation-plain'
    frames=[];previous=None
    for i,f in enumerate(run['frames']):
        full=[]
        for c in f['cells']:
            sources=sorted({indices[tuple(s['source_cell'])] for s in c['support'] if 'source_cell' in s})
            flag=lambda value:-1 if value is None else int(value)
            if plain:
                # The plain packet exposes receipts, not this native formal
                # model. Display a viewer-derived memory of those receipts.
                known=c['raw_food'] is not None
                full.append([1 if known else 0,flag(c['raw_food']),float(c['raw_food']) if known else None,flag(c['raw_food']),0,[]])
            else:
                full.append([STATUS[c['status']],flag(c['food']),c['probability'],flag(c['raw_food']),int(c['pending']),sources])
        delta=[[j,*c] for j,c in enumerate(full) if previous is None or previous[j]!=c]
        previous=full
        raw={tuple(c['cell']):c['raw_food'] for c in f['cells']}
        evidence=[]
        for name in ('all','A','B'):
            selected=[c for c in intro if name=='all' or markers.get(tuple(c))==name]
            seen=[raw.get(tuple(c)) for c in selected if raw.get(tuple(c)) is not None]
            evidence.append([sum(bool(v) for v in seen),len(seen)])
        fr=f.get('frontier_record')
        lock=forecast(fr.get('reported'),focal) if fr else None
        next_attempt=run['attempts'][i] if i<len(run['attempts']) else None
        decision=next_attempt.get('decision') if next_attempt else None
        accepted=next_attempt.get('accepted') if next_attempt else None
        following=run['frames'][i+1] if i+1<len(run['frames']) else None
        commands=[];executed=None
        if next_attempt and accepted:
            record=following.get('prospective_record') or {}
            measure=following.get('ablation_measure') or {}
            commands=record.get('commands',measure.get('selected_commands',decision.get('commands',[])))
            executed=next_attempt['result'].get('result',{}).get('executed_commands')
        route=f.get('route')
        scoring=f.get('scoring') or {}
        penalty=scoring.get('stranded')
        stake=-penalty if isinstance(penalty,(float,int)) else None
        frames.append({
            't':f['tick'],'p':f['position'],'e':f['energy'],'s':f['status'],
            'stage':f['stage'],'d':delta,'bad':f['bad'],'cycles':f['summary']['accepted_decisions'],
            'patterns':f['pattern_count'],'projections':f['active_projection_count'],
            'margin':f['recovery']['established_recovery_margin'],
            'route':None if route is None else [route['remaining_path'],route['validity'].get('valid',False),route['next_cycle_minimum']],
            'stake':stake,'has_stakes':bool(scoring),'locked':lock,
            'next':None if next_attempt is None else {
                'accepted':accepted,'stop':bool(decision and decision.get('stop')),
                'commands':commands,'executed':executed,
                'forecast':forecast(decision,focal) if accepted else None},
            'evidence':evidence,'score':f['summary'].get('score'),
            'unsafe':f['summary'].get('unsafe_stop',False)})
    prefix={'ladder':'Evidence ladder','cue':'Stochastic cue','declarations':'Declarations','ablation':'Ablation','baseline':'v0.16 baseline'}[kind]
    return {'label':prefix+' · '+run['label'],'kind':kind,'condition':run['condition'],
            'coords':coords,'grid':truth['grid'],'food':truth['food'],'goal':truth['goal'],
            'stations':[m['position'] for m in truth['landmarks'] if m['label']=='station'],
            'markers':[[*p,t] for p,t in markers.items()],
            'focal':focal,'origin':factors.get('launch_depot'),
            'plain':plain,'frames':frames,
            'milestone':next((i for i,f in enumerate(frames) if f['locked']),None)}


def runs_for_report():
    runs=[]
    for study in ('ladder','cue','ablation','declarations'):
        data=json.loads((ROOT/f'results/v018/navigation-v0.18-{study}.json').read_text())
        if not data['complete_declared_population']:
            raise ValueError('Complete assigned population required: '+study)
        runs.extend(compact(r,study) for r in sorted(data['runs'],key=lambda r:(r['condition'],r['replicate'])))
        if study=='ablation':
            runs.extend(compact(r,'baseline') for r in data['historical_comparison'])
    if len(runs)!=75:
        raise ValueError('Expected 69 new episodes and six historical gap-9 episodes')
    return runs


def fragment(runs):
    template=(ROOT/'scripts/templates/navigation-v018-inline.html').read_text()
    return template.replace('__RESOURCE_DATA__',json.dumps(runs,separators=(',',':'),allow_nan=False).replace('<','\\u003c'))


def build(output):
    runs=runs_for_report()
    result=fragment(runs)
    if len(result.encode())>=1_000_000:
        raise ValueError('Inline replay exceeds one megabyte')
    Path(output).write_text(result)
    return {'path':str(output),'bytes':len(result.encode()),'runs':len(runs),
            'frames':sum(len(r['frames']) for r in runs),'complete':True,
            'scope':'All 69 new and six historical gap-9 recordings; every interaction boundary, including rejections; public cells delta encoded without downsampling.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('/workspace/food-beliefs-from-data.html'))
    args=parser.parse_args()
    print(json.dumps(build(args.output),indent=2))
