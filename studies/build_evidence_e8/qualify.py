"""Offline E8 qualification. No provider, API credential or live mode exists."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
from .packet import verify_packet,builder_bundle
from .admission import AdmissionGate,windows_from_operations,event_key,THRESHOLDS
from .runtime import make_fixture_artifact,load_candidate
from .fixtures import FixtureModel,context_from_jobs
from .evaluator import headroom,closed_loop_fixture,diagnostic_jobs,fitted_rate


def dump(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')

def identifiability(operations):
    """Support witnesses within the explicit H0-H4 family, not unrestricted identification."""
    windows=windows_from_operations(operations);witnesses={}
    for h in ('H0','H1','H2','H3','H4'):
        unsupported=[];model=FixtureModel(h)
        for i,w in enumerate(windows):
            response=model.forecast(w['request']);target=event_key(w['target'])
            probability=sum(s['probability'] for s in response['scenarios'] if event_key(s['events'])==target)
            if probability<=1e-12:unsupported.append({'window':i,'source':w['source'],'at':w['request']['commands'][0]['at']})
        witnesses[h]={'zero_support_windows':len(unsupported),'first_witnesses':unsupported[:3]}
    return {'scope':'Structural distinguishability only within supplied H0-H4 family. Does not prove unique true mechanism.',
        'windows':len(windows),'hypotheses':witnesses,
        'conditions':{'A':{'rules':'R1/R2/R3 not identified by incomplete procedure; rate unknown','logs':False},
                      'B':{'rules':'See actual log witnesses by hypothesis','logs':True},
                      'C':{'rules':'Same log witnesses; outdated clearance statement conflicts with observed records','logs':True},
                      'D':{'rules':'Same initial witnesses as C; questions/trials optional, not assumed used','logs':True}},
        'not_identified':['Exact failure probability from finite samples','Universal independence/stationarity','Repeat inspections can never fail outside observed record','Mechanisms outside H0-H4'],
        'rate_estimate':fitted_rate(operations)}

def run(packet,out):
    packet=Path(packet);out=Path(out);out.mkdir(parents=True,exist_ok=False)
    sources={str(p):sha256(p.read_bytes()).hexdigest() for p in sorted(Path('studies/build_evidence_e8').glob('*')) if p.is_file()}
    dump(out/'pre_run_freeze.json',dict(source_sha256=sources,packet_freeze_sha256=sha256((packet/'freeze.json').read_bytes()).hexdigest(),thresholds=THRESHOLDS,api_calls=0))
    verify_packet(packet)
    bundles={c:builder_bundle(packet,c) for c in 'ABCD'}
    ops=bundles['B']['building_logs.json'];held=json.loads((packet/'evaluator_only/heldout.json').read_text())
    identified=identifiability(ops);dump(out/'identifiability.json',identified);print('identifiability complete',flush=True)
    gate=AdmissionGate(out/'admission_PRIVATE');rows=[]
    for h in ('H0','H1','H2','H3','H4'):
        artifact=make_fixture_artifact(out/('artifact_PRIVATE_'+h),h)
        feedback=gate.admit(h,artifact,held,trusted_fixture=True)
        model,_=load_candidate(artifact,trusted_fixture=True)
        # One new receding-horizon operating case; rejected artifacts use the
        # same declared simple console sweep, not a perfect model substitute.
        execution=closed_loop_fixture(model,context_from_jobs(diagnostic_jobs(918999)),{'A':'fail','B':'pass'},fallback=not feedback['admitted'])
        rows.append({'fixture':h,'origin':'scripted_not_learned','feedback':feedback,'execution':execution})
        print('pipeline',h,feedback,flush=True)
    dump(out/'scripted_pipeline.json',{'rows':rows,'api_calls':0,'scope':'Trusted scripted artifacts through evidence-only gate and generic public forecast receding-horizon selection, with rejection fallback; no LLM builds'})
    hr=headroom(ops);dump(out/'headroom.json',hr)
    truth=json.loads((packet/'evaluator_only/design.json').read_text())['failure_probability']
    estimate=hr['fitted_parameters']
    dump(out/'parameter_evaluation_PRIVATE.json',dict(true_rate=truth,estimate=estimate,absolute_error=abs(estimate['mean']-truth),interval_contains_truth=estimate['interval95'][0]<=truth<=estimate['interval95'][1],scope='One-packet fitted-baseline check; not empirical calibration over independent builds'))
    unchanged=all(sha256(Path(p).read_bytes()).hexdigest()==h for p,h in sources.items())
    checks={'packet_hashes':True,'correct_model_admitted':rows[0]['feedback']['admitted'],
        'missing_and_invented_rejected':all(not r['feedback']['admitted'] for r in rows[1:]),
        'headroom_each_omission':hr['all_rule_gates_pass'],
        'native_reference_matches_calendar':max(r['correct_forecast_error'] for r in hr['cases'])<1e-8,
        'correct_logs_supported':identified['hypotheses']['H0']['zero_support_windows']==0,
        'sources_unchanged':unchanged}
    dump(out/'summary.json',dict(checks=checks,passed=all(checks.values()),api_calls=0,live_build_claim=False))
    return checks

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--packet',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.packet,a.out),indent=2))
