"""Deterministic engineering fixtures, never a hidden-pool efficacy experiment."""
from copy import deepcopy
from pathlib import Path
import argparse,gzip,json,time
from studies.depot2_rebuild.world import initial_state,default_law,step
from .contracts import digest,linear_model,public_frame
from .qualification import conventional_candidate,rebuilt_candidate
from .runner import AdequacyBroker
from .freeze import dump,verify


def challenge_state():
 state=initial_state()
 state['jobs']=[dict(id=9000+i,kind='pm',job_type='PM',release=-168.,due=-72.,work=30.,remaining=30.,start=None,last_failure_week=-1) for i in range(24)]
 return state


def run_fixture(challenge=False):
 # These known, hand-authored worlds exercise protocol branches. They are not
 # sampled from the private evaluator pool and do not establish agent discovery.
 truth=default_law();state=challenge_state() if challenge else initial_state()
 if challenge:truth['failure_extra']=.35
 nominal=default_law();nominal['new_work_mean']=4.
 if challenge:nominal['failure_rate']=.001
 incumbent=linear_model(nominal);frames=[];seed=1640001 if challenge else 1640000
 for _ in range(12):
  before=deepcopy(state);state,record=step(state,(48,4),truth,seed)
  frames.append(public_frame(before,(48,4),record,state))
 controls={'conventional_linear':conventional_candidate(frames),'supplied_numeric_rebuild':rebuilt_candidate(frames)}
 broker=AdequacyBroker(state,frames,incumbent)
 initial_packet=broker.packet()
 locked=broker.submit({'intent':'revise','reason':'Deterministic supplied numerical-control qualification fixture; no model call or agent discovery.',
  'evidence_record_ids':[f['record_id'] for f in frames],'candidate_model':controls['supplied_numeric_rebuild']})
 receipt=None
 for _ in range(8):
  broker.before_action((48,4));state,record=step(state,(48,4),truth,seed);receipt=broker.observe(state,record)
 broker.ledger.verify()
 return {'fixture':'deliberately_aged_pm_challenge' if challenge else 'guarded_stationary_null',
  'claims':'Protocol rehearsal only; candidate is a supplied numerical control, not LLM discovery or an operating-benefit result.',
  'initial_packet':initial_packet,'locked':locked,'controls':controls,'public_frames':broker.frames,
  'ledger':broker.ledger.events,'qualification':receipt,
  'counts':{'native_operating_weeks':20,'provider_calls':0,'llm_calls':0,
   'shadow_native_forecast_weeks':sum(f['candidate_native_weeks'] for e in broker.ledger.events if e['event']=='FORECAST_ISSUED' for f in e['forecasts']),
   'qualification_native_weeks':receipt.get('semantics',{}).get('native_candidate_weeks',0)+receipt.get('decision_sensitivity',{}).get('candidate_forecast_weeks',0)},
  'evaluator_fixture_description':{'open_hand_authored_fixture':True,'initial_pm_count':24 if challenge else 0,'failure_extra':truth['failure_extra'],'nominal_failure_rate':nominal['failure_rate']},
  'realized_operating_benefit':None}


def run(out,freeze_path):
 frozen=verify(freeze_path);out=Path(out);out.mkdir(parents=True,exist_ok=False);start=time.perf_counter()
 fixtures=[run_fixture(False),run_fixture(True)]
 for fixture in fixtures:
  with gzip.open(out/(fixture['fixture']+'.json.gz'),'wt') as f:json.dump(fixture,f,sort_keys=True,allow_nan=False)
 summary={'schema':'adequacy-rehearsal-v1','status':'OFFLINE_ENGINEERING_FIXTURES_ONLY','freeze_hash':digest(frozen),
  'source_hashes':frozen['source_hashes'],'private_evaluation_pool_executed':False,'provider_calls':0,'llm_calls':0,
  'elapsed_seconds':time.perf_counter()-start,'fixtures':[{'fixture':f['fixture'],'qualification':f['qualification'],'counts':f['counts'],'artifact':f['fixture']+'.json.gz','artifact_content_hash':digest(f)} for f in fixtures],
  'limitations':['Hand-authored challenge states are not natural guarded-controller outcomes.','No model-generated repair, hidden-pool efficacy, live stage, or realized operating benefit is established.','Public source reveals representational capacity; blinding is limited to the runtime packet interface.']}
 verify(freeze_path);dump(out/'summary.json',summary);return summary

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);parser.add_argument('--freeze',required=True);args=parser.parse_args()
 result=run(args.out,args.freeze)
 print(json.dumps({'status':result['status'],'fixtures':[{k:f[k] for k in ('fixture','qualification','counts')} for f in result['fixtures']],'provider_calls':0}))
