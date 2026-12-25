#!/usr/bin/env python3
"""Read completed E1 pilot records; summarize experiment-design behavior offline."""
import argparse
from collections import Counter
import json
from pathlib import Path


def summarize(archive):
    archive = Path(archive)
    calls = [json.loads(p.read_text()) for p in (archive/'provider').glob('call-*.json')]
    by_id = {r['call_id']:r for r in calls}
    episodes = {(i,a):json.loads((archive/f'case-{i}-{a}.json').read_text()) for i in range(3) for a in ('F','A')}
    if any(e['status']!='completed' for e in episodes.values()):
        raise ValueError('All three F and A episodes must be completed before aggregate analysis.')
    result = {'kind':'completed-three-case-query-design-description','arms':{},'conditional_queries':[],
              'rejected_queries':[],'per_case':[]}
    for arm in ('F','A'):
        counts, outputs, reps, horizons, coverage, statuses = (Counter() for _ in range(6))
        for i in range(3):
            episode = episodes[i,arm]
            for d in episode['decisions']:
                counts['decisions'] += 1
                counts['decisions_without_experiment'] += not d['experiments']
                counts['explicit_stops'] += sum(r['status']=='stopped' for r in d['design_rounds'])
                counts['rejected_design_rounds'] += sum(r['status']=='rejected' for r in d['design_rounds'])
                counts['model_transitions'] += d['model_work']
                selector = by_id[d['decision_id']+'/select']
                public = selector['request']['payload']
                for entry in d['experiments']:
                    q,r = entry['request'],entry['response']; counts['queries'] += 1
                    counts['accepted_queries' if r['status']=='ok' else 'rejected_queries'] += 1
                    if r['status']!='ok':
                        result['rejected_queries'].append(dict(case=i,arm=arm,at=public['current_state']['now'],
                            error=r['error'],query=q))
                        continue
                    counts['conditional_queries' if q['conditions'] else 'unconditional_queries'] += 1
                    counts['queries_exhausting_work_budget'] += r['work_remaining']==0
                    counts['queries_without_complete_pairs'] += not r['paired_complete_replications']
                    counts['requested_paths'] += len(r['paths'])
                    outputs.update(q['outputs']); reps[q['replications']] += 1; horizons[q['horizon']['kind']] += 1
                    statuses.update(p['status'] for p in r['paths'])
                    coverage['all_legal_actions' if set(q['root_actions'])==set(public['legal_actions']) else 'subset'] += 1
                    if q['conditions']:
                        result['conditional_queries'].append(dict(case=i,arm=arm,at=public['current_state']['now'],
                            conditions=q['conditions'],condition_probability=r['condition_probability'],roots=q['root_actions'],
                            replications=q['replications'],horizon=q['horizon'],work_available_before=r['work_used']+r['work_remaining'],
                            work_used=r['work_used'],complete_pairs=len(r['paired_complete_replications']),
                            path_statuses=dict(Counter(p['status'] for p in r['paths'])),
                            selected_action=d['selection']['action']))
        arm_calls=[r for r in calls if r['call_id'].split('/')[1]==arm]
        result['arms'][arm]=dict(counts=counts,outputs_requested=outputs,replications_requested=reps,
            horizons_requested=horizons,root_coverage=coverage,path_statuses=statuses,
            api_calls=len(arm_calls),designer_calls=sum(r['request']['role']=='designer' for r in arm_calls),
            api_usd=sum(r.get('estimated_usd') or 0 for r in arm_calls),
            input_tokens=sum((r.get('usage') or {}).get('input',0) for r in arm_calls),
            output_tokens=sum((r.get('usage') or {}).get('output',0) for r in arm_calls))
    for i in range(3):
        f,a=episodes[i,'F'],episodes[i,'A']
        result['per_case'].append(dict(case=i,identical_physical_steps=f['steps']==a['steps'],
            fixed_realized_cost=f['terminal_cost'],adaptive_realized_cost=a['terminal_cost']))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(summarize(args.archive),indent=2))
