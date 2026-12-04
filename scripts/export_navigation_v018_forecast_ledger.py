"""Flat, complete ledger of the 54 frozen ladder and cue forecast evaluations."""
from pathlib import Path
import csv
import json

ROOT=Path(__file__).resolve().parents[1]
FIELDS=[
    'study','condition','replicate','session','eligible_forecast','complete_intro_evidence',
    'observed_station_n','observed_station_food_k','focal_type','observed_focal_type_n','observed_focal_type_food_k',
    'pre_p_food','pre_p_leg','post_p_leg','p_leg_shift','pooled_reference','conditional_reference',
    'immediate_choice','choice_comparable','locked_binary_consistent','locked_full_score_consistent',
    'near_threshold_inclusive','true_focal_rate','hidden_focal_food',
    'controller_brier','pooled_brier','conditional_brier',
    'controller_absolute_rate_error','pooled_absolute_rate_error','conditional_absolute_rate_error',
    'outcome','unsafe_stop','realised_score']


def build():
    rows=[]
    for study,expected in [('ladder',24),('cue',30)]:
        data=json.loads((ROOT/f'results/v018/navigation-v0.18-{study}.json').read_text())
        if not data['complete_declared_population'] or len(data['runs'])!=expected:
            raise ValueError('Complete assigned population required: '+study)
        for run in sorted(data['runs'],key=lambda r:(r['condition'],r['replicate'])):
            e=run['frontier_evaluation'];f=e['forecast_evaluation'];p=e['paired_comparison']
            row={k:None for k in FIELDS}
            row.update(study=study,condition=run['condition'],replicate=run['replicate'],session=run['session'],
                       eligible_forecast=bool(f and f['eligible']),immediate_choice=e['immediate_choice'],
                       choice_comparable=False,outcome=run['metrics']['outcome'],
                       unsafe_stop=run['metrics'].get('unsafe_stop',False),realised_score=run['metrics'].get('score'))
            if f is not None:
                ref=f['public_data_references'];typed=ref.get('focal_type_counts') or {}
                row.update(complete_intro_evidence=f['observed_introductory_evidence_complete'],
                           observed_station_n=ref['n'],observed_station_food_k=ref['k'],
                           focal_type=ref.get('focal_type'),observed_focal_type_n=typed.get('n'),observed_focal_type_food_k=typed.get('k'),
                           pre_p_food=f['focal_p_food'],pre_p_leg=f['p_leg'],
                           pooled_reference=ref['pooled'],conditional_reference=ref.get('conditional'),
                           true_focal_rate=f['true_focal_rate'],hidden_focal_food=f['focal_outcome'])
                for method in ('controller','pooled','conditional'):
                    if f.get(method) is not None:
                        row[method+'_brier']=f[method]['brier']
                        row[method+'_absolute_rate_error']=f[method].get('absolute_rate_error')
            if p is not None:
                c=p['locked_consistency']
                row.update(post_p_leg=p['post_reported']['p_leg'],p_leg_shift=p['p_leg_shift'],
                           choice_comparable=c['comparable'],locked_binary_consistent=c['binary_consistent'],
                           locked_full_score_consistent=c['full_score_consistent'],near_threshold_inclusive=c['near_threshold_inclusive'])
            rows.append(row)
    path=ROOT/'results/v018/navigation-v0.18-forecast-ledger.csv'
    with path.open('w',newline='') as output:
        writer=csv.DictWriter(output,fieldnames=FIELDS);writer.writeheader();writer.writerows(rows)
    return {'path':str(path),'rows':len(rows),'columns':len(FIELDS),
            'scope':'Every assigned ladder/cue context; frozen primary evaluations flattened without outcome-based exclusions. Hidden rates and focal outcomes are retrospective evaluator data.'}


if __name__=='__main__':
    print(json.dumps(build(),indent=2))
