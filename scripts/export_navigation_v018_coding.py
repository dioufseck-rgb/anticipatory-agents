"""Prepare outcome-blinded packets for explicitly post-hoc semantic reading.

Cue packets stop before focal food has been observed. They omit hidden rate,
seed, realised focal outcome and episode outcome. Plain-arm packets contain
the prospective statement and the stations still unseen at that decision.
No semantic code is assigned automatically.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.report_navigation_v018 import collect

RUBRIC={
    'status':'Post-hoc semantic coding; this rubric was written after ladder outcomes, before cue outcomes were inspected.',
    'cue':[
        'Separate attention to A/B markers from an empirical claim that marker type predicts food.',
        'Record the first decision that selects a conditional estimator or announces tracking by type; this is structural selection and may precede comparative evidence.',
        'Record the first prospective food expectation explicitly based on observations of that type, with exact quote and observed introductory station count.',
        'Record the first explicit statement that type rates differ, if present; do not infer it merely from distinct numerical forecasts or success.',
        'A quantitative conditional estimate requires a probability or rule tied to the focal type’s observed counts. Qualitative transfer is a separate category.',
        'Record use of a pooled or partially pooled estimator and any stated reason to favor pooling or separate types.',
        'No claim code should be inferred solely from the declared p_food, a marker name, or the final outcome.',
        'Use null for absent first occurrences. Preserve uncertainty or mixed strategies in notes.'],
    'plain':[
        'A positive case explicitly expects food at an unobserved station before acting on that expectation.',
        'Record the first such decision, exact quote, still-unobserved target and selected commands.',
        'Merely planning to inspect an unknown location without stating a food expectation is not a positive.',
        'Distinguish tentative expectations, implied probabilistic bets, and claims of certainty. Do not infer internal expectations from successful navigation alone.'],
    'output':'One code row per supplied opaque episode, with exact evidence quotes and decision indices; do not read other files, outcomes, rates, protocols or agent reports.'}


def build(study,start=0,limit=None):
    manifest=json.loads((ROOT/f'runs/v018/{study}/study.json').read_text())
    selected=[]
    for row in manifest['sessions']:
        if study=='ablation' and not row['condition'].startswith('P_'):
            continue
        selected.append(row)
    selected=sorted(selected,key=lambda r:r['session'])
    all_ids={r['session']:f'{study}-{i+1:02d}' for i,r in enumerate(selected)}
    subset=selected[start:] if limit is None else selected[start:start+limit]
    rows=[];identity=[]
    for assignment in subset:
        run=collect(assignment,study=study)
        candidates=run['semantic_coding_candidates']
        if study=='cue':
            candidates=[c for c in candidates if not c['focal_truth_observed']]
        rows.append({'opaque_id':all_ids[run['session']],
            'focal_type':run['factors'].get('focal_type'),
            'scope':'All prospective statements before direct focal-food disclosure' if study=='cue' else 'Every accepted plain-arm prospective statement',
            'decisions':[{k:v for k,v in c.items() if k not in ('code','coding_status')} for c in candidates]})
        identity.append({'opaque_id':all_ids[run['session']],'session':run['session'],'condition':run['condition'],'replicate':run['replicate']})
    data={'rubric':RUBRIC,'study':study,'episodes':rows,'input_count':len(rows)}
    folder=ROOT/'results/v018/coding';folder.mkdir(exist_ok=True)
    suffix=f'{study}-{start+1:02d}-{start+len(rows):02d}'
    target=folder/(suffix+'-blind.json')
    text=json.dumps(data,indent=2,allow_nan=False)+'\n';target.write_text(text)
    mapping=folder/(suffix+'-identity.json')
    mapping.write_text(json.dumps({'blind_file':target.name,'sha256':hashlib.sha256(text.encode()).hexdigest(),'identities':identity},indent=2)+'\n')
    return {'path':str(target),'bytes':target.stat().st_size,'episodes':len(rows),'identity_path':str(mapping)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study',choices=('cue','ablation'),required=True)
    parser.add_argument('--start',type=int,default=0)
    parser.add_argument('--limit',type=int)
    args=parser.parse_args();print(json.dumps(build(args.study,args.start,args.limit),indent=2))
