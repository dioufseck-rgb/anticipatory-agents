"""Labelled post-hoc descriptive contrasts derived from frozen collectors."""
from collections import Counter
from pathlib import Path
import json
import statistics

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/v018'


def mean(values):
    values=list(values)
    return statistics.mean(values) if values else None


def load(name):
    data=json.loads((OUT/f'navigation-v0.18-{name}.json').read_text())
    if not data['complete_declared_population']:
        raise ValueError('Complete assigned population required')
    return data


def paired_rows(runs):
    rows=[]
    for r in runs:
        e=r['frontier_evaluation'];p=e['paired_comparison'];f=e['forecast_evaluation']
        if p is None or f is None or not f['eligible']:
            continue
        rows.append({'session':r['session'],'condition':r['condition'],'replicate':r['replicate'],
            'pre_p_food':f['focal_p_food'],'pre_p_leg':f['p_leg'],'post_p_leg':p['post_reported']['p_leg'],
            'choice':p['immediate_choice'],'locked':p['locked_consistency'],'post':p['post_report_consistency'],
            'shift':p['p_leg_shift'],'information_change':p['information_change'],'physical_change':p['physical_change']})
    return rows


def comparison(runs):
    forecasts=[r['frontier_evaluation']['forecast_evaluation'] for r in runs]
    forecasts=[f for f in forecasts if f and f['eligible']]
    methods={}
    for method in ('controller','pooled','conditional'):
        rows=[f[method] for f in forecasts if f[method] is not None]
        methods[method]={k:mean(r[k] for r in rows) for k in ('brier','absolute_rate_error','squared_rate_error','expected_brier')}
    return {'assigned':len(runs),'eligible':len(forecasts),'methods':methods,
        'controller_absolute_distance_from_reference':{method:mean(abs(f['focal_p_food']-f['public_data_references'][method]) for f in forecasts) for method in ('pooled','conditional')},
        'all_ten_introductory_outcomes_seen':sum(f['observed_introductory_evidence_complete'] for f in forecasts)}


def build():
    data={s:load(s) for s in ('ladder','ablation','declarations','cue')}
    result={'analysis_status':'Post-hoc descriptive contrasts. Frozen primary aggregates remain unchanged.',
            'new_live_episodes':sum(len(d['runs']) for d in data.values()),
            'outcomes':dict(Counter(r['metrics']['outcome'] for d in data.values() for r in d['runs'])),
            'decisions':sum(d['summary']['paid_cycles'] for d in data.values()),
            'rejections':sum(d['summary']['rejected_submissions'] for d in data.values()),
            'frames':sum(d['summary']['frames'] for d in data.values()),
            'ladder':{},'cue':{},'ablation':{}}
    for study in ('ladder','cue'):
        pairs=paired_rows(data[study]['runs'])
        primary=[p for p in pairs if p['locked']['comparable']]
        near=[p for p in primary if p['locked']['near_threshold_inclusive']]
        far=[p for p in primary if not p['locked']['near_threshold_inclusive']]
        result[study].update(pairs=pairs,paired_n=len(pairs),primary_comparable_n=len(primary),
            locked_inconsistent=[p for p in primary if not p['locked']['binary_consistent']],
            post_inconsistent=[p for p in primary if not p['post']['binary_consistent']],
            post_full_score_inconsistent=[p for p in primary if not p['post']['full_score_consistent']],
            near_threshold={'n':len(near),'locked_consistent':sum(p['locked']['binary_consistent'] for p in near),'rows':near},
            outside_near_threshold={'n':len(far),'locked_consistent':sum(p['locked']['binary_consistent'] for p in far)},
            leg_minus_food=[{'session':p['session'],'pre_focal_food':p['pre_p_food'],'pre_p_leg':p['pre_p_leg'],'difference':p['pre_p_leg']-p['pre_p_food']} for p in pairs])
    cue=data['cue']['runs']
    result['cue']['all']=comparison(cue)
    result['cue']['homogeneous']=comparison([r for r in cue if r['factors']['rate_set'] in ('R1','R2','R3')])
    result['cue']['heterogeneous']=comparison([r for r in cue if r['factors']['rate_set'] in ('R4','R5')])
    for arm,runs in [('baseline',data['ablation']['historical_comparison']),('N',[r for r in data['ablation']['runs'] if r['arm']=='N']),('P',[r for r in data['ablation']['runs'] if r['arm']=='P'])]:
        measures=[r['ablation_evaluation'] for r in runs]
        result['ablation'][arm]={'n':len(runs),'outcomes':dict(Counter(r['metrics']['outcome'] for r in runs)),
            'commands':[r['metrics']['elapsed_ticks'] for r in runs],'cycles':[r['metrics']['accepted_decisions'] for r in runs],
            'mean_commands':mean(r['metrics']['elapsed_ticks'] for r in runs),'mean_cycles':mean(r['metrics']['accepted_decisions'] for r in runs),
            'aligned_station_entries':sum(m['station_aligned_entries'] for m in measures),
            'station_entry_opportunities':sum(m['station_entry_opportunities'] for m in measures),
            'short_aligned_entries':sum(m['station_short_aligned_entries'] for m in measures)}
    path=OUT/'navigation-v0.18-posthoc-analysis.json';path.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    return result


if __name__=='__main__':
    r=build();print(json.dumps({k:r[k] for k in ('new_live_episodes','outcomes','decisions','rejections','frames')},indent=2))
