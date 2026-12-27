"""Run an agent's saved code over many futures. No LLM calls, no cost.

  python -m studies.depot_agent.evaluate results/depot-agent/<run id>/result.json \
      --futures 101-108 --out runs/depot/test-1.json

Uses the same isolated weekly worker as a live run. Call-backs are recorded but
not answered, so this measures the code as it stood at takeover. The past is the
one the agent studied; only the future varies.
"""
import argparse
import json
from multiprocessing import Pool
from pathlib import Path
from statistics import mean

from . import references
from .episode import Settings, run_episode
from .native_depot import CONDITIONS


class NoModel:
    def accounting(self):
        return dict(model=None, calls=0, usd=0.)


def one(job):
    files, seed, prices, condition, future, weeks = job
    run = run_episode(NoModel(), 'saved', condition=condition, seed=seed, future=future, prices=prices, files=files,
                      settings=Settings(weeks=weeks, max_callbacks=0))
    change = [c['week'] for c in run['callbacks'] if c['week'] >= 48]
    return dict(condition=condition, future=future, status=run['status'], cost=run['total_cost'], weeks=len(run['weeks']),
                fallback_weeks=run['fallback_weeks'], alerts=len(run['callbacks']), first_alert_from_48=min(change, default=None),
                plan=[(w['hours'], w['pm_starts']) for w in run['weeks']], weekly_cost=[w['cost'] for w in run['weeks']],
                references=references.compare(condition=condition, seed=seed, future=future, prices=prices, weeks=weeks))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('result', type=Path)
    p.add_argument('--futures', default='101-108', help='first-last')
    p.add_argument('--conditions', nargs='+', choices=CONDITIONS, default=list(CONDITIONS))
    p.add_argument('--weeks', type=int, default=104); p.add_argument('--processes', type=int, default=2)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args(argv)
    saved = json.loads(a.result.read_text())
    if 'prices' not in saved or not saved['versions']:
        p.error('this run has no saved code for the rebuilt depot')
    first, last = map(int, a.futures.split('-'))
    jobs = [(saved['versions'][0]['files'], saved['seed'], saved['prices'], c, f, a.weeks)
            for c in a.conditions for f in range(first, last + 1)]
    with Pool(a.processes) as pool:
        rows = pool.map(one, jobs, chunksize=1)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(dict(source=str(a.result), rows=rows)))
    for c in a.conditions:
        group = [r for r in rows if r['condition'] == c]
        done = [r for r in group if r['status'] == 'completed']
        line = dict(agent=round(mean(r['cost'] for r in done)) if done else None, overloaded=len(group) - len(done))
        for name in group[0]['references']:
            values = [r['references'][name] for r in done]
            line[name] = round(mean(values)) if values and all(type(v) is int for v in values) else 'overloaded in some'
        print(c, json.dumps(line))


if __name__ == '__main__':
    main()
