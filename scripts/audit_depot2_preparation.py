"""Independent replay of every retained native tuning transition."""
import gzip,json,sys,time,math
from pathlib import Path
from scripts.audit_depot2_confirmatory import close
from studies.depot2_rebuild import world,independent
from studies.depot2_confirmatory.experiment import check_sources
root=Path(sys.argv[1]);p=json.loads((root/'preparation.json').read_text());check_sources(p['source_hashes'])
start=time.perf_counter();weeks=0;episodes=0
for family,key in [('fixed','fixed_grid'),('rule','rule_grid')]:
 grid=p[key]
 eligible=[(i,c) for i,c in enumerate(grid['candidates']) if c['complete']]
 winner=min(eligible,key=lambda x:(x[1]['mean_cost_or_bound'],x[0]))
 assert winner[0]==grid['selected_index'] and winner[1]['params']==grid['params']
 family_weeks=0
 for index,c in enumerate(grid['candidates']):
  for row in c['cases']:
   state=world.initial_state();n=0
   with gzip.open(root/f"train-{family}-{index}-{row['seed']}.jsonl.gz",'rt') as f:
    for line in f:
     t=json.loads(line);close(t['before'],state)
     a=tuple(t['action']);assert a in independent.ACTIONS
     if any(j['kind']=='pm' and j['remaining']>1e-8 for j in state['jobs']):assert a[1]==4
     state,record=independent.step(state,a,world.current_law('no_change',state['week']),row['seed'])
     close(state,t['after']);close(record,t['record']);n+=1
   close(state,row['final_state']);assert n==row['completed_weeks']
   close(state['cost'],row['cost']);assert math.isclose(sum(row['cost_components'].values()),row['cost'],rel_tol=1e-10,abs_tol=2e-6)
   family_weeks+=n;episodes+=1
 assert family_weeks==p[family+'_tuning_native_weeks'];weeks+=family_weeks
check_sources(p['source_hashes'])
r={'status':'passed','native_tuning_episodes_replayed':episodes,'independent_replay_weeks':weeks,'all_candidates_retained':True,'selection_recomputed':True,'source_freeze_verified':True,'wall_seconds':time.perf_counter()-start}
(root/'AUDIT.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
