"""Generate a concise four-page review from completed offline evidence."""
import argparse, hashlib, json
from pathlib import Path
C=('no_change','workload','capacity','failure','new_type')
L=('Unchanged','Workload','Capacity','Failure law','New job type')
A=(('fixed','Fixed'),('rule','Real-trial rule'),('refitted_rule','Refitted rule'),('planner_correct','Planner: correct'),('planner_fitted','Planner: fitted'),('planner_repaired','Planner: repaired'),('model_rule_frozen','Model rule: frozen'),('model_rule_repaired','Model rule: retuned'))
def load(p):return json.loads(Path(p).read_text())
def money(x,k=True):return ('-' if x<0 else '')+(f'${abs(x)/1000:,.1f}k' if k else f'${abs(x):,.0f}')
def ci(x,reverse=False):
 if x is None:return 'No complete pairs'
 m,l,h=x['mean'],x['low'],x['high']
 if reverse:m,l,h=-m,-h,-l
 return f'{money(m)} [{money(l)}, {money(h)}]'
def table(header,rows):return '\n'.join(['| '+' | '.join(header)+' |','|'+'|'.join('---' for _ in header)+'|']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def render(base):
 base=Path(base);p=load(base/'prepare-002/preparation.json');d=load(base/'development-001/FROZEN_SETTING.json');e=load(base/'evaluation-001/summary.json');a=load(base/'evaluation-001/trajectory_audit.json');s=load(base/'self-model-001/summary.json');sa=load(base/'self-model-001/audit.json');g=load(base/'GUARD_COMPARISON.json')
 for c in C:load(base/f'guard-ablation-{c}-001/summary.json')
 for name,digest in g['source_receipt_hashes'].items():
  if hashlib.sha256((base/name).read_bytes()).hexdigest()!=digest:raise ValueError('Guard source changed: '+name)
 if not p['source_hashes']==d['source_hashes']==e['source_hashes']:raise ValueError('Source freeze differs')
 if len(d['settings'])!=30 or len(e['rows'])!=320 or g['additional_episodes']!=80:raise ValueError('Incomplete coverage')
 if a['status']!='passed' or sa['status']!='passed' or s['source_changes_during_execution']:raise ValueError('Audit failure')
 t=e['tables'];pairs=e['paired_extra_cost'];cfg=d['selected'];pages=[]
 wins=sum(t[c]['planner_correct']['mean_cost']<t[c]['fixed']['mean_cost'] for c in C);excludes=sum(pairs[c]['planner_correct minus fixed']['high']<0 for c in C)
 main=table(('Condition','Fixed mean','Correct planner','Saving [95% CI]'),[(label,money(t[c]['fixed']['mean_cost']),money(t[c]['planner_correct']['mean_cost']),ci(pairs[c]['planner_correct minus fixed'],True)) for c,label in zip(C,L)])
 pages.append(f'''# Situated-agent research: offline continuation

26 December 2026 • Depot-2 reconstruction • No paid calls or live stages

## 1. A stronger planner, with a bounded claim

All 30 development settings were tested. The frozen choice is **{cfg['futures']} paired futures, {cfg['horizon']} weeks, tuned-rule continuation**. On eight fresh paired seeds per condition, the correct-current-model planner costs less than fixed in {wins}/5 conditions; {excludes}/5 paired intervals exclude zero in its favor.

{main}

Synthetic dollars per 104 weeks; k means thousand. Positive saving favors the planner. Intervals bootstrap eight paired seeds 2,000 times; conditions reuse those seeds.

![Correct-current planner versus fixed](../results/depot2-rebuild/figures/planner_vs_fixed.png)

**Privileged diagnostic:** the correct arm receives the true current law, but no future change timing or realized draws. This tests control quality given that law, not evidence-equal learning or repair. Fitted/repaired arms use public records and supplied conventional structure.

This is a new implementation with declared assumptions. The original Depot-2 source and trajectories were not recovered; retained historical reports remain separate and were not numerically reproduced.
''')
 primary=[]
 for arm,label in A:
  cells=[]
  for c in C:
   row=t[c][arm];cells.append(('≥' if row['failure_count'] else '')+money(row['mean_cost'])+(f" ({row['failure_count']}/8)" if row['failure_count'] else ''))
  primary.append((label,*cells))
 guarded=[]
 for c,label in zip(C,L):
  cells=[]
  for arm in ('rule_guarded','refitted_rule_guarded'):
   row=g['tables'][c][arm];cells.append(money(row['mean_accrued_cost_or_bound'])+'; '+ci(row['contrasts']['planner_correct']['guarded_minus_comparator']))
  guarded.append((label,*cells))
 truncated=sum(r['completed_weeks']<e['weeks'] for r in e['rows'])
 pages.append(f'''## 2. Rules, safeguards and retained failures

All 320 primary attempts remain: {e['failures']} job-cap flags, including {truncated} truncated paths. Each cell averages eight attempts. ≥ marks conservative lower bounds; parentheses give cap flags/8. One flag occurs after all 104 weeks, so its horizon cost is fully observed.

{table(('Primary method',*L),primary)}

### Guard-only diagnostic on reused seeds

The planner's quota-four catch-up guard was added to both real-trial rules, retaining coefficients and proposed hours. All 80 episodes complete. Cells give guarded mean cost; then correct-planner saving [95% CI].

{table(('Condition','Guarded rule: cost; planner saving','Guarded refit: cost; planner saving'),guarded)}

Capacity seed 56000 shows the feedback: all four primary rule variants hold 48 hours/quota zero from week 49 to the stop. Unstarted preventive jobs generate corrective work, sustaining deferral. All end with 96 preventive jobs; fixed completes without incidents. Calendar-service and incident checks found no discrepancy.

The guard is supplied code. Correct-planner comparisons still confer privileged law information. These post-hoc intervals reuse eight seeds and lack multiplicity adjustment; they are not independent efficacy evidence. Primary failures remain unchanged.

With public-record model repair, the planner saves $4.1k, $9.9k and $20.9k versus guarded refitting in the unchanged, workload and capacity conditions; their paired intervals exclude zero. Savings are not established for failure-law or new-type changes. This supports a narrower practical claim than the oracle comparison.
''')
 fixed=sum(r['completed_weeks'] for x in p['fixed_grid'] for r in x['episodes']);rule=sum(r['completed_weeks'] for x in p['rule_grid'] for r in x['episodes']);devweeks=sum(r['completed_weeks'] for x in d['settings'] for r in x['cases']);forecasts=sum(x['forecast_weeks'] for x in d['settings'])
 experience=table(('Use','Native weeks','Model-simulated weeks'),[('Shared history',f"{p['history_native_weeks']:,}",'0'),('Fixed-action tuning',f'{fixed:,}','0'),('Real-trial rule tuning',f'{rule:,}','0'),('Initial model-rule tuning','0',f"{p['synthetic_tuning']['simulated_weeks']:,} + {p['original_synthetic_tuning_52']['simulated_weeks']:,} retained precursor"),('Planner setting selection',f'{devweeks:,}',f'{forecasts:,}')])
 selfrows=[]
 for key,label in (('correct_without_guard','No safeguard'),('correct_with_guard','Safeguard')):
  row=s['complete_four_arm_contrasts'][key];selfrows.append((label,money(row['mean_saving'],False),f"[{money(row['ci95'][0],False)}, {money(row['ci95'][1],False)}]"))
 novel=[x for x in a['unfamiliar_first_appearances'] if x['condition']=='new_type' and x['arm'] in ('planner_repaired','model_rule_repaired')];immediate=sum(x['alert_week']==x['week'] for x in novel)
 pages.append(f'''## 3. Experience, self-models and visible novelty

Operating experience means synthetic hidden-world trials, not actual depot records. Shared history is counted once; the amendment copies records without adding operating experience.

{experience}

Model-only tuning uses {p['history_native_weeks']} history weeks, with no native candidate scores, to tune the supplied 18-setting family. It retunes after detected model changes but still fails in capacity/new-type tests. Planner selection consumes {devweeks:,} native weeks: controller/model selection is not free experience.

Additional study expenditure: {e['native_weeks']:,} primary-evaluation native weeks, {g['additional_native_weeks']:,} guard weeks, and {sa['replayed_actual_weeks']:,} self-model weeks plus one setup week. Online synthetic retuning, forecasts and verification computation remain in separate receipts.

### Self-model: exact behavior prediction, no established cost gain

All {sum(x['completed'] for x in s['arms'])}/{sum(x['attempted'] for x in s['arms'])} episodes complete at the frozen budget. The finite cycle deploys one planning choice followed by H−1 tuned-rule actions; it differs from the primary weekly-replanning controller.

{table(('Correct versus wrong continuation','Mean saving','95% paired interval'),selfrows)}

Both intervals include zero. Supplied correct conditional behavior predictions do not establish an economic gain in this experiment.

**Visible novelty:** {immediate}/{len(novel)} repaired paths flag the unfamiliar category on its first delivered weekly record. Early detection does not prevent the model-retuned rule's {t['new_type']['model_rule_repaired']['failure_count']}/8 new-type cap flags. This is label recognition within an existing schema; repair acts afterward. Clearance is excluded. No result establishes live LLM construction, diagnosis, repair or learned self-knowledge.
''')
 ga=load(base/'GUARD_TRAJECTORY_AUDIT.json')
 if ga.get('status')!='passed':raise ValueError('Guard audit did not pass')
 pages.append(f'''## 4. Development and reproduction

The full matrix crosses five future counts (2, 8, 32, 64, 128), three horizons (2, 4, 8 weeks) and two continuations. Four development seeds cross four conditions. Lowest accrued operating cost selects the setting, with deterministic tie-breaking; final outcomes never alter it.

![Full development matrix](../results/depot2-rebuild/figures/development_matrix.png)

### Reproduce in new directories

```bash
python -m studies.depot2_rebuild.archive unpack --root results/depot2-rebuild
python -m unittest discover -s tests -p 'test_depot2_rebuild*.py'
python -m studies.depot2_rebuild.reproduce all --out results/depot2-rebuild/reproduction-001
```

Unpack first after cloning: trace and summary JSON archives are lossless. The wrapper checks all six numerical-source hashes before each stage. It reproduces preparation and its 104-week synthetic amendment, development, evaluation, main audits, loss-triggered same-state diagnosis, and self-model tests. All 18 amended grid rows were separately rerun and matched exactly. Guard ablations have separate scripts and receipts.

### Limits that remain material

Queue/calendar semantics, seasonal/work-distribution shapes, and linear age-hazard structure are supplied. Conventional repair changes estimates; it cannot insert the true threshold failure law. The planner uses approximate terminal liability, fixed continuation and a supplied guard. Computation does not advance operating time; wall timings depend on the host.

Main audits cover {a['episodes']} attempts/{a['archived_native_weeks']:,} weeks, including stopped paths. Self-model replay checks {sa['replayed_actual_weeks']:,} weeks against the separate engine; all 80 guard paths pass their action/trajectory audit. Functional agreement checks the synthetic implementation, not real-world validity. Eight seeds limit precision; retain failure-inclusive costs and conditional comparison denominators.

Historical original reports remain distinct from this reconstruction. The remaining research question is value after matching safeguards and model evidence. These numerical diagnostics establish no LLM competence. No live stage is authorized or started.
''')
 return '\n<!-- pagebreak -->\n\n'.join(pages)

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--base',type=Path,default=Path('results/depot2-rebuild'))
 parser.add_argument('--out',type=Path,default=Path('docs/DEPOT2_REBUILD_RESEARCH_UPDATE.md'))
 args=parser.parse_args();text=render(args.base);args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(text);print(args.out)
