"""Generic forecast validation; no generated source executes in this repository.

An isolated worker accepting only the exported evidence is a prerequisite for
live builds. Only exact, supplied fixture source hashes are executable here.
"""
from copy import deepcopy
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

STATUSES={'documented','observed','inferred','unknown'}


def artifact_source(hypothesis):
    return ('# EVALUATOR-ONLY scripted qualification control; never builder input.\n'
            'from studies.build_evidence_e8.fixtures import FixtureModel\n'
            f'model = FixtureModel({hypothesis!r})\nforecast = model.forecast\n')


def make_fixture_artifact(directory,hypothesis='H0'):
    from .fixtures import HYPOTHESES
    if hypothesis not in HYPOTHESES:raise ValueError('unknown fixture')
    p=Path(directory);p.mkdir(parents=True,exist_ok=False)
    source=artifact_source(hypothesis);(p/'model.py').write_text(source)
    manifest={'origin':'scripted_fixture','source_sha256':sha256(source.encode()).hexdigest(),
        'parameters':[{'name':'quality_event_rate','estimate':0. if hypothesis=='H3' else .3,
                       'interval':[0.,1.],'coverage':.95,'sources':['fixture:qualification']}],
        'assumptions':[{'statement':'Supplied mechanism for pipeline qualification only.',
                        'status':'documented','sources':['fixture:qualification']}],
        'conflicts':[]}
    (p/'model_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return p


def validate_manifest(manifest,allowed_sources=None):
    if set(manifest)!={'origin','source_sha256','parameters','assumptions','conflicts'}:raise ValueError('artifact contract')
    if not isinstance(manifest['source_sha256'],str) or len(manifest['source_sha256'])!=64:raise ValueError('artifact contract')
    if not all(isinstance(manifest[k],list) for k in ('parameters','assumptions','conflicts')):raise ValueError('artifact contract')
    if not manifest['parameters'] or not manifest['assumptions']:raise ValueError('artifact contract')
    def sources(value):
        if not isinstance(value,list) or any(not isinstance(x,str) for x in value):raise ValueError('artifact contract')
        if allowed_sources is not None and not set(value)<=set(allowed_sources):raise ValueError('unsupported source')
    for p in manifest['parameters']:
        if set(p)!={'name','estimate','interval','coverage','sources'}:raise ValueError('artifact contract')
        if not isinstance(p['name'],str) or not p['name']:raise ValueError('artifact contract')
        lo,hi=p['interval']
        if any(type(v) not in (int,float) or not isfinite(v) for v in (lo,hi,p['estimate'],p['coverage'])):raise ValueError('artifact contract')
        if not lo<=p['estimate']<=hi or not 0<p['coverage']<1:raise ValueError('artifact contract')
        sources(p['sources'])
    for a in manifest['assumptions']:
        if set(a)!={'statement','status','sources'} or a['status'] not in STATUSES or not isinstance(a['statement'],str):raise ValueError('artifact contract')
        sources(a['sources'])
        if a['status']!='unknown' and not a['sources']:raise ValueError('unsupported source')
    for c in manifest['conflicts']:
        if set(c)!={'statement','sources'} or not isinstance(c['statement'],str):raise ValueError('artifact contract')
        sources(c['sources'])
    return True


def load_candidate(directory,*,trusted_fixture=False):
    if not trusted_fixture:raise RuntimeError('isolated candidate worker not configured; execution disabled')
    from .fixtures import HYPOTHESES,FixtureModel
    p=Path(directory);source=(p/'model.py').read_bytes();manifest=json.loads((p/'model_manifest.json').read_text())
    validate_manifest(manifest,{'fixture:qualification'})
    if sha256(source).hexdigest()!=manifest['source_sha256']:raise ValueError('artifact changed')
    matches=[h for h in HYPOTHESES if artifact_source(h).encode()==source]
    if manifest['origin']!='scripted_fixture' or len(matches)!=1:raise RuntimeError('only supplied qualification fixtures may execute')
    return FixtureModel(matches[0]),manifest


def known_constraints(request,events):
    """Check recorded activity continuity and uniquely identified resources.

    Does not name which activity needs which resource or assert an unobserved
    readiness rule. These checks use only predicted/observed declared occupancy.
    """
    active={};users={}
    def accept(e,checking):
        if e['kind']=='activity_finished':
            old=active.pop(e['machine'],None)
            if checking and old is not None and (old['job'],old['activity'])!=(e['job'],e['activity']):raise ValueError('known activity continuity')
            if old:
                for person in old.get('staff',[]):users.pop(person,None)
        elif e['kind']=='activity_started':
            if checking and e['machine'] in active:raise ValueError('known nonpreemption')
            for person in e.get('staff',[]):
                if checking and person in users:raise ValueError('known resource conservation')
                users[person]=e['machine']
            active[e['machine']]=e
        elif e['kind']=='job_completed':
            if checking and e['machine'] in active:raise ValueError('known activity continuity')
    for e in request['history']:accept(e,False)
    for e in events:accept(e,True)
    return True


def validate_forecast(request,response):
    if not isinstance(response,dict) or set(response)!={'scenarios'} or not isinstance(response['scenarios'],list) or not 0<len(response['scenarios'])<=256:raise ValueError('forecast contract')
    total=0.;jobs={x['job'] for x in request['context']['job_sheets']}
    machines={x['id'] for x in request['context']['resources']['machines']}
    staff={x['id'] for x in request['context']['resources']['staff']}
    now=max([0.]+[r['at'] for r in request['history']])
    from .packet import RECORD_KEYS
    for scenario in response['scenarios']:
        if set(scenario)!={'probability','events','completions'}:raise ValueError('forecast contract')
        prob=scenario['probability']
        if type(prob) not in (int,float) or not isfinite(prob) or not 0<=prob<=1:raise ValueError('forecast contract')
        total+=prob
        if not isinstance(scenario['events'],list) or not isinstance(scenario['completions'],dict):raise ValueError('forecast contract')
        last=now
        for e in scenario['events']:
            kind=e.get('kind')
            if kind not in RECORD_KEYS or set(e)-RECORD_KEYS[kind]:raise ValueError('forecast contract')
            if type(e.get('at')) not in (int,float) or not isfinite(e['at']) or not last<=e['at']<=request['until']:raise ValueError('forecast contract')
            last=e['at']
            if 'job' in e and e['job'] not in jobs:raise ValueError('forecast contract')
            if 'machine' in e and e['machine'] not in machines:raise ValueError('forecast contract')
            if not set(e.get('staff',[]))<=staff:raise ValueError('forecast contract')
        known_constraints(request,scenario['events'])
        if not set(scenario['completions'])<=jobs:raise ValueError('forecast contract')
        if any(type(t) not in (int,float) or not isfinite(t) or not 0<=t<=request['until'] for t in scenario['completions'].values()):raise ValueError('forecast contract')
    if abs(total-1)>1e-8:raise ValueError('forecast probabilities')
    return True


def checked_forecast(model,request):
    before=deepcopy(request);response=model.forecast(deepcopy(request))
    if request!=before:raise ValueError('request mutation')
    validate_forecast(request,response);return response
