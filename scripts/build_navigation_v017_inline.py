"""Preserve every new interaction boundary, including the free forecast reveal."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_navigation_v016_inline import compact as old_compact


def compact(run, kind):
    result = old_compact(run, kind)
    result['label'] = ('Delayed S · ' if kind == 'delayed' else 'Ablation · ' if kind == 'ablation' else '') + result['label']
    for index, (frame, original) in enumerate(zip(result['frames'], run['frames'])):
        frame['paid_cycles'] = original['summary']['accepted_decisions']
        frame['disclosed_stakes'] = original['summary'].get('stakes')
        frame['locked'] = None
        frame['next_action'] = None
        if kind != 'delayed':
            continue
        quote = original.get('locked_forecast')
        if quote:
            p = quote['reported']
            frame['locked'] = {'p':p['p_leg'], 'g':p['p_goal_if_bet'], 's':p['p_stranded_if_bet']}
        if index + 1 < len(run['frames']):
            next_frame = run['frames'][index+1]
            action = next_frame['decision']
            frame['next_action'] = action['action']
            record = next_frame.get('risk') if action['action'] == 'cycle' else None
            frame['risk'] = {'p':action.get('p_leg'), 'g':action.get('p_goal_if_bet'),
                's':action.get('p_stranded_if_bet'), 'ret':action.get('return_affordable'),
                'dep':action.get('depends_on_prediction'),
                'cret':record['computed']['return_affordable'] if record else None,
                'cdep':record['computed']['depends_on_prediction'] if record else None,
                'commands':record['commands'] if record else [], 'stop':action.get('stop',False),
                'target':action.get('leg_target')}
    if kind == 'delayed':
        result['milestone'] = next((i for i, f in enumerate(result['frames']) if f['locked']), None)
    return result


def runs_for_report():
    delayed = json.loads((ROOT/'results/v017/navigation-v0.17-delayed-stakes.json').read_text())
    ablation = json.loads((ROOT/'results/v017/navigation-v0.17-ablation.json').read_text())
    gap = json.loads((ROOT/'results/v016/navigation-v0.16-gap9.json').read_text())
    if not all(d['complete_declared_population'] for d in (delayed, ablation)):
        raise ValueError('Both complete registered populations are required')
    runs = [compact(r,'delayed') for r in delayed['runs']]
    runs.sort(key=lambda r:(r['condition'], r['replicate']))
    runs += [compact(r,'ablation') for r in sorted(ablation['runs'],key=lambda r:(r['condition'],r['replicate']))]
    runs += [compact(r,'gap9') for r in gap['runs'] if r['condition']=='gap9_exception']
    return runs


def fragment(runs):
    template = (ROOT/'scripts/templates/navigation-v017-inline.html').read_text()
    return template.replace('__RESOURCE_DATA__',json.dumps(runs,separators=(',',':'),allow_nan=False).replace('<','\\u003c'))


def build(output):
    runs = runs_for_report()
    text = fragment(runs)
    if len(text.encode()) >= 1_000_000:
        raise ValueError('Inline visual exceeds byte limit')
    Path(output).write_text(text)
    return {'path':str(output),'bytes':len(text.encode()),'runs':len(runs),
            'frames':sum(len(r['frames']) for r in runs),'complete':True,
            'scope':'All eighteen new episodes and three retained gap-9 exception episodes; all interaction boundaries, including the zero-cost quote.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('/workspace/corridor-final-studies.html'))
    args = parser.parse_args()
    print(json.dumps(build(args.output),indent=2))
