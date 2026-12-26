"""A deterministic, independently checked witness that deferral can help."""
from copy import deepcopy
from itertools import product
from pathlib import Path
import json
import time

from .world import default_law, initial_state, step
from .independent import ACTIONS, step as reference_step


def run(destination):
    begin, cpu = time.perf_counter(), time.process_time()
    law = default_law()
    law.update(arrival_rate=0., productivity_cv=0., failure_rate=0.)
    initial = initial_state()
    initial['jobs'] = [dict(id=99, kind='repair', job_type='ordinary', release=0.,
                           due=4., work=8., remaining=8., start=None,
                           last_failure_week=-1)]
    rows = []
    for plan in product(ACTIONS, repeat=2):
        native, reference = deepcopy(initial), deepcopy(initial)
        for action in plan:
            native, _ = step(native, action, law, 87099)
            reference, _ = reference_step(reference, action, law, 87099)
        if abs(native['cost'] - reference['cost']) > 1e-6:
            raise AssertionError('Native/reference disagreement')
        rows.append(dict(plan=plan, cost=native['cost'], end_jobs=len(native['jobs'])))
    complete = [r for r in rows if r['end_jobs'] == 0]
    best = min(complete, key=lambda r:r['cost'])
    early = min((r for r in complete if r['plan'][0][1] > 0), key=lambda r:r['cost'])
    result = dict(status='complete',
                  scope='Exact enumeration of 81 two-week plans in a deterministic fixture, restricted to plans completing all jobs; not the stochastic optimum.',
                  seed=87099, initial=initial, law=law, rows=rows,
                  best_complete=best, best_complete_start_pm_week1=early,
                  initial_deferral_value=early['cost'] - best['cost'],
                  native_weeks=162, independent_weeks=162,
                  wall_seconds=time.perf_counter()-begin,
                  cpu_seconds=time.process_time()-cpu, paid_calls=0)
    Path(destination).write_text(json.dumps(result, indent=2) + '\n')
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    print(json.dumps({k:v for k,v in run(args.out).items() if k not in ('rows','law','initial')}))
