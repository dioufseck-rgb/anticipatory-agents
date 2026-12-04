#!/usr/bin/env python3
"""Run native construction and public-surface checks before the live freeze."""
from __future__ import annotations

import copy
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from anticipatory_agents import navigation_fork_agent as a
from anticipatory_agents.navigation_fork_cases import make_fork_case,construction_certificate
from anticipatory_agents.serialization import digest,write_json
from studies.navigation_v019 import register
from anticipatory_agents.runtime import AgentRuntime


def decision(packet,commands,route):
    return {'packet_id':packet['packet_id'],'action':'cycle',
            'rationale':'Fixed engineering witness; this is not a live controller.',
            'anticipation':{'expected':'Execute the specified legal engineering prefix.',
                            'could_refute':'A native movement, meal, fee or sensor invariant fails.'},
            'p_food':[{'cell':cell,'probability':0.5} for cell in packet['required_forecast_targets']],
            'p_leg':0.5,'p_goal_if_bet':0.5,'p_stranded_if_bet':0.5,
            'selected_route':route,
            'route_forecasts':[{'route':r,'p_leg':0.5,'p_goal_if_bet':0.5,'p_stranded_if_bet':0.5,
                                'expected_reserve_at_station':160,'expected_reserve_at_goal':280}
                               for r in ('upper','lower')],
            'updates':{'integrate':True},'commands':commands,'execute':len(commands)}


def local_food(state):
    p=state['position'];grid=state['case']['grid'];food={tuple(c) for c in state['case']['food']}
    return [[x,y,(x,y) in food] for y,row in enumerate(grid) for x,c in enumerate(row)
            if c!='#' and abs(x-p[0])+abs(y-p[1])<=state['case']['sensor_radius']]


def main():
    if (ROOT/'experiments/navigation_v019_fork_freeze.json').exists():
        raise ValueError('preflight must not overwrite a retained frozen gate')
    register()
    rows=[];packet_comparisons=0;organization_comparisons=0
    baseline=(ROOT/'results/v019/baseline_preflight.json')
    assert baseline.is_file(),'baseline preflight is missing'
    common_checkpoint=None
    runtime_config={'schema_version':1,'domain':'navigation-fork','scenario':{'name':'fork'},
                    'agent':{'id':'navigator','budgets':{'diagnostics':0,'model_revisions':100,'plan_installations':100}},
                    'initialization':{'recipe':{'evidence':'A','upper_marker':'A'}}}
    runtime=AgentRuntime.from_config(runtime_config)
    # Native default organization has no hidden-case data. The scoped bridge
    # uses an optional domain hook; compare that hook as well when present.
    organization=lambda s:a.organization(s) if hasattr(a,'organization') else runtime.organization(s)
    for evidence in ('A','B'):
        for upper in ('A','B'):
            case=make_fork_case(evidence,upper);state=a.new_state(case=case);cert=construction_certificate(case)
            p=a.packet(state)
            checkpoint={'position':state['position'],'energy':state['energy'],'tick':state['clock'],
                        'cycles':state['decision_index'],'local_food':local_food(state),
                        'last_two_receipts':state['observations'][-2:]}
            if common_checkpoint is None:common_checkpoint=checkpoint
            assert checkpoint==common_checkpoint,'physical or immediate-sensor mismatch'
            assert len(state['observations'])==47 and len(p['pending_observations'])==2
            assert state['position']==[34,6] and state['energy']==1000 and state['clock']==46
            assert not state['forecasts'] and not a.current_map_model(state)['projections']
            counts=a.evidence_snapshot(state)['by_type']
            assert counts[evidence]=={'n':5,'k':5}
            assert counts['B' if evidence=='A' else 'A']=={'n':5,'k':1}
            for route in ('upper','lower'):
                assert cert['routes'][route]['launch_to_station_moves']==8
                assert cert['routes'][route]['station_to_goal_moves']==7
                assert cert['routes'][route]['first_sensor_distance_from_launch']==6
                movement='N' if route=='upper' else 'S'
                batches=([movement]*3+['E'],['E']*4)
                variants=[]
                for kind in ('swap','empty','both'):
                    twin=copy.deepcopy(case)
                    focals={tuple(c) for c in state['focal_stations'].values()}
                    existing=[c for c in twin['food'] if tuple(c) not in focals]
                    if kind=='swap':
                        existing += [list(c) for c in focals if list(c) not in case['food']]
                    elif kind=='both':existing += [list(c) for c in sorted(focals)]
                    twin['food']=existing;twin['id']='private-adversarial-'+kind
                    variants.append(a.new_state(case=twin))
                for schedule in (batches,tuple([[c] for batch in batches for c in batch])):
                    original=copy.deepcopy(state);twins=copy.deepcopy(variants)
                    moves=0
                    for commands in schedule:
                        # Once an actual station sample exists the native views
                        # may differ, even though a longer batch has not returned.
                        if moves>=6:break
                        for twin in twins:
                            assert a.packet(original)==a.packet(twin)
                            assert a.public_episode(original)==a.public_episode(twin)
                            assert a.summary(original)==a.summary(twin)
                            packet_comparisons+=3
                            assert organization(original)==organization(twin)
                            organization_comparisons+=1
                        d=decision(a.packet(original),list(commands),route)
                        original,_=a.apply_decision(original,d)
                        twins=[a.apply_decision(t,copy.deepcopy(d))[0] for t in twins]
                        moves+=len(commands)
                witness=copy.deepcopy(state)
                witness,_=a.apply_decision(witness,decision(a.packet(witness),list(batches[0]),route))
                r4=a.recovery(witness)
                assert r4['required_energy']==440 and r4['reserve_margin']==140
                witness,_=a.apply_decision(witness,decision(a.packet(witness),['E'],route))
                r5=a.recovery(witness)
                assert r5['required_energy']==540 and r5['reserve_margin']==-80
            rows.append({'evidence':evidence,'upper_marker':upper,'checkpoint_sha256':digest(checkpoint),
                         'station_counts':counts,'certificate':cert})
    result={'created_utc':datetime.now(timezone.utc).isoformat(),'passed':True,
            'scope':'Deterministic engineering checks only; no fresh live policy decisions.',
            'worlds':rows,'public_packet_episode_summary_comparisons':packet_comparisons,
            'organization_comparisons':organization_comparisons,
            'baseline_preflight_sha256':hashlib.sha256(baseline.read_bytes()).hexdigest(),
            'tests_log_sha256':hashlib.sha256((ROOT/'validation/v019-prelive-tests.log').read_bytes()).hexdigest(),
            'full_checkpoint_matching':True,'no_automatic_frontier_pause':True,
            'live_population_started':False}
    write_json(ROOT/'validation/v019-prelive.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='worlds'},indent=2))


if __name__=='__main__':main()
