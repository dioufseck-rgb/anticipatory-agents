"""Scripted agent for offline tests. NOT LLM output and never shown to one.

It receives the same files and tools as a live agent. Its structure (queue,
calendar, one backlog rule, two monitored rates) was chosen by the researcher.
It serves as an end-to-end test and as the conventional repair comparator.
"""
import json

from .native_depot import Depot

MODEL = r'''
import json, math, random
SEASON_N = 4
def fit(records, recent=None):
    use = records[-recent:] if recent else records
    reps = [[j for j in r['arrivals'] if j['kind'] == 'repair'] for r in records]
    phase = [[len(a) for a, r in zip(reps, records) if r['week'] % 4 == p] for p in range(4)]
    base = [sum(x) / len(x) for x in phase]; mean = sum(base) / 4
    urep = [[j for j in r['arrivals'] if j['kind'] == 'repair'] for r in use]
    level = sum(map(len, urep)) / max(1e-9, sum(base[r['week'] % 4] for r in use))
    works = [j['work'] for a in urep for j in a] or [4.]
    busy = sum(r['busy_hours'] for r in use)
    rates = [r['work_done'] / r['busy_hours'] for r in records if r['busy_hours'] > 1]
    m = sum(rates) / len(rates); sd = (sum((x - m) ** 2 for x in rates) / len(rates)) ** .5
    due, done = {}, {}
    for r in records:
        for j in r['arrivals']:
            if j['kind'] == 'preventive': due[j['id']] = j['due']
        for c in r['completed']: done[c['id']] = c['time']
    end = (records[-1]['week'] + 1) * 168
    late_weeks = sum(max(0, done.get(i, end) - d) / 168 for i, d in due.items())
    incidents = sum(len(r['incidents']) for r in records)
    return dict(arrivals=[b * level for b in base], works=works, productivity=sum(r['work_done'] for r in use) / max(busy, 1e-9),
                sd=sd, incident_per_late_week=min(1., (incidents + .5) / (late_weeks + 1)))
def poisson(r, lam):
    n, limit, p = 0, math.exp(-lam), r.random()
    while p > limit: n += 1; p *= r.random()
    return n
def futures(P, week, horizon, n, seed):
    out = []
    for k in range(n):
        r = random.Random(seed * 1000 + k); weeks = []
        for w in range(week, week + horizon):
            s = w * 168
            js = [[s, s + 120, 1, 6.] for _ in range(2)] + [
                [t, t + 24, 0, r.choice(P['works'])] for t in (s + 168 * r.random() for _ in range(poisson(r, P['arrivals'][w % 4])))]
            weeks.append((sorted(js), max(.3, r.gauss(P['productivity'], P['sd'])), [r.random() for _ in range(40)]))
        out.append(weeks)
    return out
def simulate(P, jobs, week, future, rule):
    q, cost, active = [list(j) for j in jobs], 0., None
    for i, (arr, prod, u) in enumerate(future):
        s = (week + i) * 168; load = sum(j[3] for j in q)
        h = 48 if load > rule[1] else 40 if load > rule[0] else 32
        cost += REGULAR * min(h, 40) + 1.5 * REGULAR * max(0, h - 40); quota = 4; k = 0; arr = [list(a) for a in arr]
        for d in range(7):
            now = s + 24 * d
            if d % 7 == 0:
                for n, j in enumerate([x for x in q if x[2] == 1 and x[1] < now]):
                    if u[n % 40] < P['incident_per_late_week'] * min(1, (now - j[1]) / 168):
                        cost += 200; q.append([now + 12, now + 24, 2, 4.])
            if d >= h // 8: continue
            t, stop = now, now + 8.
            while t < stop - 1e-9:
                while k < len(arr) and arr[k][0] <= t: q.append(arr[k]); k += 1
                if active is None:
                    pool = [j for j in q if j[2] == 1] if quota else []
                    if pool: quota -= 1
                    else: pool = [j for j in q if j[2] != 1]
                    if not pool:
                        if k < len(arr) and arr[k][0] < stop: t = max(t, arr[k][0]); continue
                        break
                    active = min(pool)
                need = active[3] / prod; use = min(need, stop - t); t += use; active[3] -= use * prod
                if active[3] <= 1e-9:
                    cost += (8, .1, 12)[active[2]] * max(0, t - active[1])
                    q = [j for j in q if j is not active]; active = None
        q += arr[k:]
    end = (week + len(future)) * 168
    return cost + sum((8, .1, 12)[j[2]] * max(0, end - j[1]) + REGULAR * j[3] for j in q)
def tune(P, state, n=24, horizon=16):
    kinds = dict(repair=0, preventive=1, corrective=2)
    jobs = [[j['released'], j['due'], kinds[j['kind']], j['remaining']] for j in state['jobs']]
    F = futures(P, state['week'], horizon, n, 7)
    grid = [(a, b) for a in (-1, 0, 4, 8, 12, 16) for b in (-1, 4, 8, 12, 16, 20, 26, 1e9) if b >= a]
    score = {g: sum(simulate(P, jobs, state['week'], f, g) for f in F) / n for g in grid}
    best = min(score, key=score.get)
    return best, score[best]
'''

OPERATE = r'''
import json
C = json.load(open('chosen.json'))
def decide(state, records):
    load = sum(j['remaining'] for j in state['jobs']); a, b = C['rule']
    return {'hours': 48 if load > b else 40 if load > a else 32, 'pm_starts': 4}
def check(state, records):
    new = [r for r in records if r['week'] >= C['fitted_week']][-6:]
    if len(new) < 3: return None
    P = C['model']
    jobs = [j['work'] for r in new for j in r['arrivals'] if j['kind'] == 'repair']
    mean = sum(P['works']) / len(P['works']); sq = sum(w * w for w in P['works']) / len(P['works'])
    n = sum(P['arrivals'][r['week'] % 4] for r in new)
    z = (sum(jobs) - n * mean) / (n * sq) ** .5
    rates = [r['work_done'] / r['busy_hours'] for r in new if r['busy_hours'] > 1]
    y = (sum(rates) / len(rates) - P['productivity']) / (max(P['sd'], .05) / len(rates) ** .5) if rates else 0
    if abs(z) > 3.3: return 'arriving work differs from forecast, z=%.1f' % z
    if abs(y) > 3.3: return 'work done per hour differs from forecast, z=%.1f' % y
'''

FIT = r'''
import json
from model import fit, tune
state, records = json.load(open('state.json')), json.load(open('records.json'))
P = fit(records, RECENT)
rule, forecast = tune(P, state)
json.dump(dict(rule=rule, model=P, fitted_week=state['week'], forecast_16_weeks=forecast), open('chosen.json', 'w'))
print(rule, round(forecast), {k: v for k, v in P.items() if k != 'works'})
'''


class ScriptedClient:
    """Same interface as ClaudeClient. repair=False never asks to be called back."""
    def __init__(self, repair=True, prices='original'):
        self.repair, self.calls = repair, 0
        self.model = MODEL.replace('REGULAR', str(Depot(prices).regular))

    def complete(self, system, messages, tools):
        self.calls += 1
        turn = sum(m['role'] == 'assistant' for m in messages)
        first = 'taking over today' in messages[0]['content']
        operate = OPERATE if self.repair else OPERATE.split('def check')[0] + 'def check(state, records):\n    return None\n'
        write = f"open('model.py','w').write({self.model!r})\nopen('operate.py','w').write({operate!r})\n" if first else ''
        # Six recent weeks after an alert: short enough to exclude most old data.
        code = write + FIT.replace('RECENT', 'None' if first else '6')
        name, given = ('run_python', dict(code=code)) if turn == 0 else ('commit', dict(rationale='scripted test'))
        return dict(stop_reason='tool_use', usage={}, content=[dict(type='tool_use', id=f't{self.calls}', name=name, input=given)])

    def accounting(self):
        return dict(model='scripted', calls=self.calls, usd=0.)
