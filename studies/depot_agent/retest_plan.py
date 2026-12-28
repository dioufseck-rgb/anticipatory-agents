"""Turn experiments/depot_agent_retest.json into the job list of the free re-test.

`run` names one saved run, or a list of them. The same versions are tested in each.

Standard library only: it runs before anything is installed. Prints two lines
for GitHub: `jobs=<count>` and `matrix=<json>`.
"""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / 'experiments/depot_agent_retest.json'
CONDITIONS = ('no_change', 'workload', 'capacity', 'failure', 'new_type')   # as in native_depot
FIELDS = {'run', 'versions', 'conditions', 'first_future', 'futures', 'per_job'}
MOST_JOBS, MOST_PER_JOB = 250, 4
RUN = re.compile(r'[0-9]+(-[a-z]+-p[0-9]+)?')       # a single run, or one takeover of a batch


def jobs(request, root=ROOT):
    if set(request) != FIELDS:
        raise ValueError('request fields differ')
    runs = request['run'] if isinstance(request['run'], list) else [request['run']]
    if not runs or any(not (isinstance(r, str) and RUN.fullmatch(r)) for r in runs) or len(set(runs)) != len(runs):
        raise ValueError('run must name saved runs, each once')
    count = min(len(json.loads((root / 'results/depot-agent' / r / 'result.json').read_text())['versions']) for r in runs)
    for name in ('first_future', 'futures', 'per_job'):
        if type(request[name]) is not int or request[name] < 1:
            raise ValueError(name + ' must be a positive whole number')
    if request['per_job'] > MOST_PER_JOB or request['first_future'] < 100:
        raise ValueError('per_job too large, or futures below 100 (kept for live runs)')
    versions, conditions = request['versions'], request['conditions']
    if not versions or any(type(v) is not int or not 0 <= v < count for v in versions) or len(set(versions)) != len(versions):
        raise ValueError('unknown version')
    if not conditions or any(c not in CONDITIONS for c in conditions) or len(set(conditions)) != len(conditions):
        raise ValueError('unknown condition')
    first, last, step = request['first_future'], request['first_future'] + request['futures'] - 1, request['per_job']
    found = [dict(run=run, version=v, condition=c, futures=f'{a}-{min(a + step - 1, last)}', processes=min(step, 2))
             for run in runs for v in versions for c in conditions for a in range(first, last + 1, step)]
    if len(found) > MOST_JOBS:
        raise ValueError(f'{len(found)} jobs; at most {MOST_JOBS}')
    return found


if __name__ == '__main__':
    found = jobs(json.loads(FILE.read_text()))
    print(f'jobs={len(found)}')
    print('matrix=' + json.dumps(dict(include=found), separators=(',', ':')))
