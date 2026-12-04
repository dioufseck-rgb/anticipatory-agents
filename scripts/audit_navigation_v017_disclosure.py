"""Postrun verification of all actual prequote public surfaces under hidden S.

These fixed-response re-executions select no new actions or LLM decisions.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from anticipatory_agents import bridge
from anticipatory_agents.runtime import AgentRuntime
from anticipatory_agents.serialization import read_json,write_json,digest
from anticipatory_agents.navigation_delayed_stakes_cases import make_delayed_stakes_case
from anticipatory_agents.navigation_delayed_stakes_registration import register
from studies.navigation_v017 import require_freeze


def surfaces(runtime,state):
    return {'packet':runtime.packet(state),'summary':runtime.summary(state),
            'public_episode':runtime.public_episode(state),'organization':runtime.organization(state)}


def audit(row):
    session=ROOT/row['session'];original=read_json(session/'private/config.json')
    factors=original['initialization']['case']['private_metadata']
    variants=[]
    for stakes in (1,3,9):
        config=copy.deepcopy(original)
        config['initialization']['stakes']=stakes
        config['initialization']['case']=make_delayed_stakes_case(evidence=factors['evidence'],dead_end=factors['dead_end'],stakes=stakes)
        runtime=AgentRuntime.from_config(config)
        # Native initialization through the same registered runtime.
        variants.append([runtime,runtime.new_state()])
    checks=[];locked=False
    for directory in bridge._attempts(session):
        before=[surfaces(runtime,state) for runtime,state in variants]
        if not before[0]==before[1]==before[2]:
            raise AssertionError('A public prequote surface depends on the hidden stakes')
        if before[1]['packet']!=read_json(directory/'request.json'):
            raise AssertionError('Alternate-stakes prefix does not bind to retained request')
        raw=(directory/'response.txt').read_bytes()
        results=[];decisions=[]
        for variant in variants:
            variant[1],result,decision=bridge._apply_raw(variant[0],variant[1],raw)
            results.append(result);decisions.append(decision)
        forecast=bool(results[1]['accepted'] and decisions[1]['action']=='forecast')
        if not forecast and not results[0]==results[1]==results[2]:
            raise AssertionError('A prequote result or rejection leaks the hidden stakes')
        checks.append({'attempt':directory.name,'public_views_equal':True,'public_view_sha256':digest(before[1]),
                       'accepted':results[1]['accepted'],'forecast':forecast})
        if forecast:
            quotes=[state['locked_forecast'] for runtime,state in variants]
            if not quotes[0]==quotes[1]==quotes[2]:raise AssertionError('Locked quote changed with hidden stake')
            locked=True
            break
    if not locked:raise ValueError('Completed cohort requires a retained locked forecast')
    return {'condition':row['condition'],'replicate':row['replicate'],'session':row['session'],
            'passed':True,'hidden_stakes_checked':[1,3,9],'locked_quotes_equal':True,
            'public_surfaces':['packet','summary','public_episode','organization'],'checks':checks}


def build():
    register();freeze=require_freeze('delayed_stakes')
    manifest=read_json(ROOT/'runs/v017/delayed_stakes/study.json')
    rows=[audit(row) for row in manifest['sessions']]
    result={'status':'passed','analysis_status':'Postrun integrity verification of retained action prefixes.',
            'source_freeze':freeze,'episodes':len(rows),'new_policy_runs':0,'new_llm_decisions':0,
            'all_actual_prequote_public_views_stakes_invariant':True,'runs':rows}
    write_json(ROOT/'validation/v017-disclosure-prefixes.json',result)
    return result


if __name__=='__main__':
    result=build()
    print(json.dumps({k:v for k,v in result.items() if k!='runs'},indent=2))
