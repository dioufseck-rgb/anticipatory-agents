"""Start the one run described in experiments/depot_agent_launch.json."""
import json
import os
from pathlib import Path
import sys

from .llm import MODELS
from .run import main

FILE = Path(__file__).resolve().parents[2] / 'experiments/depot_agent_launch.json'
FIELDS = {'approved', 'model', 'effort', 'arm', 'condition', 'prices', 'seed', 'future', 'weeks', 'cap_usd'}
HIGHEST_CAP = 25.


def arguments(launch, out):
    if set(launch) != FIELDS:
        raise ValueError('launch file fields differ')
    if launch['approved'] is not True:
        return None
    if type(launch['cap_usd']) not in (int, float) or not 0 < launch['cap_usd'] <= HIGHEST_CAP:
        raise ValueError(f'cap_usd must be above 0 and at most {HIGHEST_CAP}')
    if launch['model'] not in MODELS:
        raise ValueError('unknown model')
    found = ['--live', '--out', str(out)]
    for name in sorted(FIELDS - {'approved'}):
        found += ['--' + name.replace('_', '-'), str(launch[name])]
    return found


if __name__ == '__main__':
    launch = json.loads(FILE.read_text())
    args = arguments(launch, sys.argv[1])
    if args is None:
        print('Not approved in the launch file. No API calls made.')
    else:
        variable = {'anthropic': 'ANTHROPIC_API_KEY', 'openai': 'OPENAI_API_KEY'}[MODELS[launch['model']][0]]
        if not os.environ.get(variable):
            raise SystemExit(f'Missing repository Actions secret {variable}. No API calls made.')
        main(args)
