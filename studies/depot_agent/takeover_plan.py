"""Turn experiments/depot_agent_takeovers.json into the job list of a batch of takeovers.

A takeover-only run: the agent studies the past year, writes its model, code and
notes, commits, and the run stops. Each job has its own budget. The request also
states a total, and the batch is refused if the budgets add up to more.

Standard library only: it runs before anything is installed. Prints two lines for
GitHub: `jobs=<count>` and `matrix=<json>`.
"""
import json
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / 'experiments/depot_agent_takeovers.json'
FIELDS = {'approved', 'mode', 'model', 'effort', 'arms', 'pasts', 'prices', 'cap_usd', 'total_usd'}
ARMS = ('control', 'constitution', 'neutral', 'methodology', 'formalism', 'both')   # as in evidence
MODELS = ('claude-opus-5-6', 'claude-sonnet-5-6', 'gpt-5.4-2026-03-05')               # as in llm
EFFORTS = ('low', 'medium', 'high', 'xhigh', 'max')
PRICES = ('original', 'higher_labor')
MOST_JOBS, HIGHEST_CAP, HIGHEST_TOTAL, HIGHEST_PAST = 40, 5., 60., 99


def jobs(request):
    if set(request) != FIELDS:
        raise ValueError('request fields differ')
    if request['approved'] is not True:
        return []
    arms, pasts, cap, total = request['arms'], request['pasts'], request['cap_usd'], request['total_usd']
    if request['mode'] not in ('live', 'scripted'):
        raise ValueError('mode must be live or scripted')
    if request['model'] not in MODELS or request['effort'] not in EFFORTS or request['prices'] not in PRICES:
        raise ValueError('unknown model, effort or prices')
    if not isinstance(arms, list) or not arms or any(a not in ARMS for a in arms) or len(set(arms)) != len(arms):
        raise ValueError('unknown or repeated arm')
    if not isinstance(pasts, list) or not pasts or any(type(p) is not int or not 1 <= p <= HIGHEST_PAST for p in pasts) \
            or len(set(pasts)) != len(pasts):
        raise ValueError(f'pasts must be different whole numbers from 1 to {HIGHEST_PAST}')
    if type(cap) not in (int, float) or not 0 < cap <= HIGHEST_CAP:
        raise ValueError(f'cap_usd must be above 0 and at most {HIGHEST_CAP}')
    if type(total) not in (int, float) or not 0 < total <= HIGHEST_TOTAL:
        raise ValueError(f'total_usd must be above 0 and at most {HIGHEST_TOTAL}')
    count = len(arms) * len(pasts)
    if count > MOST_JOBS:
        raise ValueError(f'{count} jobs; at most {MOST_JOBS}')
    if count * cap > total + 1e-9:
        raise ValueError(f'{count} budgets of ${cap} exceed the stated total of ${total}')
    return [dict(arm=a, past=p, cap=cap, mode=request['mode'], model=request['model'], effort=request['effort'],
                 prices=request['prices']) for p in pasts for a in arms]


if __name__ == '__main__':
    found = jobs(json.loads(FILE.read_text()))
    print(f'jobs={len(found)}')
    print('matrix=' + json.dumps(dict(include=found or [dict(arm='none', past=0)]), separators=(',', ':')))
