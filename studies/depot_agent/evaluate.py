"""Run an agent's saved code over many futures. No LLM calls, no cost.

  python -m studies.depot_agent.evaluate results/depot-agent/<run id>/result.json \
      --version 0 --futures 101-108 --out runs/depot/test-1.json
  python -m studies.depot_agent.evaluate --summarize results/depot-agent/<run id>/retest-<id>

Uses the same isolated weekly worker as a live run. Call-backs are recorded but
not answered, so this measures one saved version of the code by itself: version 0
is the takeover code, later versions follow each committed call-back. The past is
the one the agent studied; only the future varies. Files the code keeps for
itself, such as a list of alarms already raised, start as they were saved.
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
    files, seed, prices, condition, future, weeks, version = job
    run = run_episode(NoModel(), 'saved', condition=condition, seed=seed, future=future, prices=prices, files=files,
                      settings=Settings(weeks=weeks, max_callbacks=0))
    change = [c['week'] for c in run['callbacks'] if c['week'] >= 48]
    return dict(version=version, condition=condition, future=future, status=run['status'], cost=run['total_cost'], weeks=len(run['weeks']),
                fallback_weeks=run['fallback_weeks'], alerts=[(c['week'], c['reason'][:200]) for c in run['callbacks']], first_alert_from_48=min(change, default=None),
                plan=[(w['hours'], w['pm_starts']) for w in run['weeks']], weekly_cost=[w['cost'] for w in run['weeks']],
                references=references.compare(condition=condition, seed=seed, future=future, prices=prices, weeks=weeks))


def summarize(rows):
    """Mean cost by version and condition, over futures where everything completed."""
    found = {}
    for key in sorted({(r['version'], r['condition']) for r in rows}):
        group = [r for r in rows if (r['version'], r['condition']) == key]
        done = [r for r in group if r['status'] == 'completed' and all(type(v) is int for v in r['references'].values())]
        line = dict(futures=len(group), compared=len(done), agent_overloaded=sum(r['status'] != 'completed' for r in group),
                    fallback_weeks=sum(r['fallback_weeks'] for r in group))
        if done:
            line['agent'] = round(mean(r['cost'] for r in done))
            for name in done[0]['references']:
                line[name] = round(mean(r['references'][name] for r in done))
                line['agent_cheaper_than_' + name] = sum(r['cost'] < r['references'][name] for r in done)
        found[f'version {key[0]}, {key[1]}'] = line
    return found


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('result', type=Path, nargs='?')
    p.add_argument('--summarize', type=Path, help='folder of saved re-test files')
    p.add_argument('--version', type=int, default=0)
    p.add_argument('--futures', default='101-108', help='first-last')
    p.add_argument('--conditions', nargs='+', choices=CONDITIONS, default=list(CONDITIONS))
    p.add_argument('--weeks', type=int, default=104); p.add_argument('--processes', type=int, default=2)
    p.add_argument('--out', type=Path)
    a = p.parse_args(argv)
    if a.summarize:
        return print(json.dumps(summarize([r for f in sorted(a.summarize.glob('*.json')) for r in json.loads(f.read_text())['rows']]), indent=1))
    if not a.result or not a.out:
        p.error('give a result file and --out, or --summarize')
    saved = json.loads(a.result.read_text())
    if 'prices' not in saved or not 0 <= a.version < len(saved['versions']):
        p.error('this run has no such saved code for the rebuilt depot')
    first, last = map(int, a.futures.split('-'))
    jobs = [(saved['versions'][a.version]['files'], saved['seed'], saved['prices'], c, f, a.weeks, a.version)
            for c in a.conditions for f in range(first, last + 1)]
    with Pool(a.processes) as pool:
        rows = pool.map(one, jobs, chunksize=1)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(dict(source=str(a.result), version=a.version,
                                     committed_in_week=saved['versions'][a.version]['week'], rows=rows)))
    print(json.dumps(summarize(rows), indent=1))


if __name__ == '__main__':
    main()
