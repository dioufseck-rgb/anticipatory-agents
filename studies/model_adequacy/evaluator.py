"""Evaluator-only schedule generation and execution vocabulary.

This module is public benchmark code; operational blinding relies on the agent
JSON capability boundary and private sampled schedules, not code secrecy.
Never include a Case, schedule, law, seed or future outcome in agent packets.
"""
from copy import deepcopy
from dataclasses import dataclass,asdict
import secrets
from studies.depot2_rebuild.world import default_law,step

@dataclass(frozen=True)
class Case:
 case_id:str
 operating_seed:int
 mechanism:str
 onset:int|None
 overrides:dict
 weeks:int=104
 def law_at(self,week):
  law=default_law()
  if self.onset is not None and week>=self.onset:law.update(self.overrides)
  return law
 def advance(self,state,action):return step(state,action,self.law_at(state['week']),self.operating_seed)

def sample_schedule():
 rng=secrets.SystemRandom();seeds=rng.sample(range(1700000,1999999),32);cases=[]
 for seed in seeds:
  for kind in ('stationary','parameter','nonlinear_hazard'):
   overrides={};onset=None
   if kind!='stationary':onset=rng.randrange(32,65)
   if kind=='parameter':
    key=rng.choice(('arrival_rate','productivity','failure_rate'))
    lo,hi={'arrival_rate':(5.5,7.),'productivity':(.65,.85),'failure_rate':(.015,.035)}[key]
    overrides[key]=round(rng.uniform(lo,hi),5)
   elif kind=='nonlinear_hazard':overrides['failure_extra']=round(rng.uniform(.2,.4),5)
   cases.append(Case(secrets.token_hex(8),seed,kind,onset,overrides))
 rng.shuffle(cases)
 return {'schema':'adequacy-private-schedule-v1','nonce':secrets.token_hex(16),'cases':[asdict(c) for c in cases],
  'paired_exogenous_seeds':seeds,'execution_status':'NOT_EXECUTED','warning':'Evaluator-only. Do not publish or send to the agent.'}
