"""Freeze public protocol/source receipts and a separate private schedule."""
from pathlib import Path
from dataclasses import asdict
import argparse,hashlib,json,sys
from importlib import metadata
from .qualification import GateConfig
from .contracts import digest
from .evaluator import sample_schedule

ROOT=Path(__file__).resolve().parents[2]
def source_hashes():
 paths=sorted((ROOT/'studies/model_adequacy').glob('*.py'))
 paths+=sorted((ROOT/'tests').glob('test_model_adequacy*.py'))
 paths+=[ROOT/'docs/MODEL_ADEQUACY_PROTOCOL_V1.md']
 paths+=[ROOT/'studies/depot2_rebuild'/n for n in ('world.py','independent.py','baselines.py','planner.py')]
 return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
def runtime_versions():
 out={'python':sys.version}
 for name in ('numpy','numba','pypdevs'):
  try:out[name]=metadata.version(name)
  except metadata.PackageNotFoundError:out[name]='distribution metadata unavailable'
 return out
def dump(path,x):Path(path).write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def freeze(out,private_out):
 out,private_out=Path(out).resolve(),Path(private_out).resolve()
 if ROOT==private_out or ROOT in private_out.parents:raise ValueError('Private schedule must be outside the repository')
 out.mkdir(parents=True,exist_ok=False);private_out.mkdir(parents=True,exist_ok=False,mode=0o700)
 schedule=sample_schedule();dump(private_out/'EVALUATOR_SCHEDULE.json',schedule)
 (private_out/'EVALUATOR_SCHEDULE.json').chmod(0o600)
 public={'schema':'adequacy-freeze-v1','status':'PROTOCOL_FROZEN_NOT_EFFICACY_TESTED','date':'2026-12-26',
  'scope':'Offline qualification only; no provider calls, no live agent experiment',
  'source_hashes':source_hashes(),'runtime':runtime_versions(),'private_schedule_commitment':digest(schedule),
  'future_case_count':len(schedule['cases']),'paired_exogenous_seeds':32,'weeks_per_case':104,
  'capability_operations':['request_public_window','submit_proposal'],'gate':asdict(GateConfig()),
  'planned_arms':['frozen_model','scheduled_linear_refit','scheduled_numeric_rebuild','bounded_model_maintenance_agent','scheduled_full_rebuild_agent'],
  'planned_controls':'all controllers use the same safe action restriction; control policy held fixed for adequacy comparison',
  'agent_stage_status':'NOT_IMPLEMENTED_NOT_AUTHORIZED','operational_blinding_only':True,
  'private_schedule_location_disclosed_to_agent':False,'paid_calls':0,'llm_calls':0}
 dump(out/'FREEZE.json',public)
 dump(private_out/'PRIVATE_RECEIPT.json',{'public_freeze_hash':digest(public),'schedule_hash':digest(schedule),'schedule_file':'EVALUATOR_SCHEDULE.json'})
 (private_out/'PRIVATE_RECEIPT.json').chmod(0o600)
 return public

def verify(path):
 frozen=json.loads(Path(path).read_text())
 if frozen['source_hashes']!=source_hashes():raise ValueError('Frozen protocol/source mismatch')
 return frozen
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--private-out',required=True);a=p.parse_args()
 r=freeze(a.out,a.private_out);print(json.dumps({'status':r['status'],'public_out':a.out,'private_schedule_saved':True,'future_cases':r['future_case_count'],'paid_calls':0}))
