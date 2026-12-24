"""Serialization, fixtures, and structural assertions; no event evolution."""
from copy import deepcopy


def initial(jobs):
    return {'now': 0.0, 'jobs': deepcopy(jobs), 'done': {},
            'machines': [{'job': None, 'phase': 'idle', 'end': None, 'inspections': 0} for _ in range(2)]}


def fixture():
    return initial({
        'A': dict(release=0, setup=1, process=4, inspect=1, rework=2, due=7, weight=5),
        'B': dict(release=0, setup=1, process=3, inspect=1, rework=3, due=8, weight=2),
        'C': dict(release=2, setup=1, process=2, inspect=1, rework=1, due=10, weight=1)})


def check(s):
    active=[m['job'] for m in s['machines'] if m['job'] is not None]
    assert len(s['machines']) == 2
    assert len(active)==len(set(active)) and not set(active)&set(s['done'])
    assert set(active)|set(s['done']) <= set(s['jobs'])
    assert sum(m['phase'] in ('setup','inspect') for m in s['machines'])<=1
    for m in s['machines']:
        assert m['phase'] in ('idle','setup','process','await_inspection','inspect','rework')
        assert (m['job'] is None)==(m['phase']=='idle')
        if m['phase'] in ('setup','process','inspect','rework'):
            assert m['end'] > s['now']
        else: assert m['end'] is None
    assert all(t<=s['now'] for t in s['done'].values())


def cost(s):
    return sum(max(0,t-s['jobs'][j]['due'])*s['jobs'][j]['weight'] for j,t in s['done'].items())
