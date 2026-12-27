"""Write a four-section report only from complete, audited offline artifacts.

No simulations or provider calls. Export the resulting Markdown with the existing
scripts.export_depot2_rebuild_report module after reviewing the narrative.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

from studies.depot2_confirmatory.design import ARMS,CONDITIONS,EVALUATION_SEEDS
from studies.depot2_confirmatory.experiment import verify_inputs
from studies.model_adequacy.freeze import verify as verify_adequacy

NAMES={
    'fixed':'Fixed guarded action','rule_real_frozen':'Operating-trial rule, frozen',
    'rule_real_refit':'Operating-trial rule, refitted','rule_model_frozen':'Model-tuned rule, frozen',
    'rule_model_refit':'Model-tuned rule, refitted','planner_frozen':'Planner, frozen',
    'planner_refit':'Planner, refitted',
}
CONDITION_NAMES={'no_change':'Unchanged','workload':'More arrivals','capacity':'Lower productivity',
                 'failure':'Changed failure law','new_type':'New job type'}
PAIRS=('planner_frozen minus rule_real_frozen','planner_refit minus rule_real_refit')


def load(path):return json.loads(Path(path).read_text())
def number(x,places=0):return 'unavailable' if x is None else f'{x:,.{places}f}'
def money(x):return 'unavailable' if x is None else ('$'+number(x))
def signed(x):return 'unavailable' if x is None else f'{x:+,.0f}'
def interval(r):return f"{signed(r['mean'])} [{signed(r['low'])}, {signed(r['high'])}]"
def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(map(str,row))+' |' for row in rows])


def describe_primary(summary):
    conclusions=[]
    for label,pair in zip(('frozen','refitted'),PAIRS):
        r=summary['primary'][pair]
        if r['n']==0:
            conclusions.append(f'The {label} comparison has no fully complete paired seed, so it supplies no primary interval.')
        elif r['high']<0:
            conclusions.append(f'For the {label} estimate, the primary interval lies below zero and favors the planner in this specified stress mixture.')
        elif r['low']>0:
            conclusions.append(f'For the {label} estimate, the primary interval lies above zero and favors the operating-trial rule in this specified stress mixture.')
        else:
            conclusions.append(f'For the {label} estimate, the primary interval includes zero; this run does not resolve the direction of its mean cost difference.')
    return ' '.join(conclusions)


def build(args):
    prepared=Path(args.prepared);evaluation=Path(args.evaluation);adequacy=Path(args.adequacy)
    # Missing summary/AUDIT raises before any output is created.
    prep=load(prepared/'preparation.json');pa=load(prepared/'AUDIT.json');s=load(evaluation/'summary.json');audit=load(evaluation/'AUDIT.json')
    a=load(adequacy/'summary.json');aa=load(adequacy/'AUDIT.json');af=verify_adequacy(Path(args.adequacy_freeze)/'FREEZE.json')
    frozen=verify_inputs(prepared,args.frozen)
    if audit.get('status')!='passed' or aa.get('status')!='PASS' or pa.get('status')!='passed':raise ValueError('All completed audits must pass')
    if pa.get('independent_replay_weeks')!=prep['fixed_tuning_native_weeks']+prep['rule_tuning_native_weeks']:raise ValueError('Preparation replay count differs')
    from studies.model_adequacy.contracts import digest
    if a.get('freeze_hash')!=digest(af):raise ValueError('Adequacy receipt freeze binding differs')
    if not audit.get('all_native_transitions_replayed') or not audit.get('summary_recomputed'):
        raise ValueError('Confirmatory evidence audit must replay all transitions and recompute summary')
    if len(s['rows'])!=len(ARMS)*len(CONDITIONS)*len(EVALUATION_SEEDS):raise ValueError('Incomplete evaluation rows')
    if s['source_hashes']!=frozen['source_hashes'] or s['design']!=frozen['design']:raise ValueError('Summary differs from frozen design')
    if a['source_hashes']!=af['source_hashes'] or not aa.get('source_freeze_verified'):
        raise ValueError('Adequacy rehearsal differs from its frozen source')
    if a.get('private_evaluation_pool_executed') or aa.get('private_schedule_read'):
        raise ValueError('This report template applies only to the public engineering rehearsal')
    if any(x.get('paid_calls',0) or x.get('llm_calls',0) or x.get('provider_calls',0) for x in (s,a,af)):
        raise ValueError('Report is limited to the declared offline zero-provider scope')
    fixture={x['fixture']:x for x in a['fixtures']}
    null=fixture['guarded_stationary_null'];challenge=fixture['deliberately_aged_pm_challenge']
    nq,cq=null['qualification'],challenge['qualification']
    if nq['status']!='INSUFFICIENT_EVIDENCE' or cq['status']!='DEFER_ACTION_IRRELEVANT':
        raise ValueError('Rehearsal result changed; revise narrative rather than silently reusing it')
    if cq.get('realized_value_used') or nq.get('realized_value_used'):raise ValueError('Unexpected realized-value selection')
    account=load(args.adequacy_accounting)
    primary_table=table(['Estimate','Planner minus rule: mean [97.5% interval]','Paired seeds'],[
        ['Frozen',interval(s['primary'][PAIRS[0]]),s['primary'][PAIRS[0]]['n']],
        ['Refitted',interval(s['primary'][PAIRS[1]]),s['primary'][PAIRS[1]]['n']]])
    condition_table=table(['Condition','Frozen difference [95% interval]','Refitted difference [95% interval]'],[
        [CONDITION_NAMES[c],interval(s['secondary'][c][PAIRS[0]]),interval(s['secondary'][c][PAIRS[1]])] for c in CONDITIONS])
    arm_rows=[]
    for arm in ARMS:
        rows=[r for r in s['rows'] if r['arm']==arm]
        arm_rows.append([NAMES[arm],money(sum(r['cost'] for r in rows)/len(rows)),
                         number(sum(r['end_work'] for r in rows)/len(rows),1),
                         sum(r['failure'] is not None for r in rows)])
    arm_table=table(['Arm','Mean cost or bound','Ending work','Failures'],arm_rows)
    model_rows=[r for r in s['rows'] if r['arm']=='rule_model_refit'];planner_rows=[r for r in s['rows'] if r['arm']=='planner_refit']
    model_mean=sum(r['cost'] for r in model_rows)/len(model_rows);planner_mean=sum(r['cost'] for r in planner_rows)/len(planner_rows)
    model_cpu=sum(r['cpu_seconds'] for r in model_rows);planner_cpu=sum(r['cpu_seconds'] for r in planner_rows)
    forecast=sum(r.get('planner_compute',{}).get('forecast_weeks',0) for r in s['rows'])
    online=sum(r.get('model_tuning_weeks',0) for r in s['rows'])
    native_tuning=prep['fixed_tuning_native_weeks']+prep['rule_tuning_native_weeks']
    ledger=table(['Work category','Operating/native weeks','Synthetic/forecast weeks'],[
        ['Reused public history',number(prep['history_native_weeks_reused'])+' (already collected)','0 new'],
        ['New guarded native tuning',number(native_tuning),'0'],
        ['Initial model-rule tuning','0',number(prep['model_tuning']['simulated_weeks'])],
        ['Fresh evaluation',number(s['native_weeks']),number(forecast)+' planner; '+number(online)+' rule'],
        ['Earlier planner-setting research',number(prep['inherited_research_selection']['native_weeks']),
         number(prep['inherited_research_selection']['forecast_weeks'])]])
    qnote='Qualification executions are distinct from these study totals and are retained in the separate dispatch accounting.'
    if args.qualification_native is not None and args.qualification_independent is not None:
        qnote=f'Additional confirmatory qualification executions used {number(args.qualification_native)} native and {number(args.qualification_independent)} independent-kernel weeks; these are separate from the study rows above.'
    frozen_counts={k:sum(f['counts'].get(k,0) for f in a['fixtures']) for k in
                   ('native_operating_weeks','shadow_native_forecast_weeks','qualification_native_weeks')}
    fixture_table=table(['Engineering fixture','Observed exposure/events','Disposition'],[
        ['Guarded stationary null',f"{nq['validation_exposures']} / {nq['validation_events']}",'Insufficient evidence'],
        ['Deliberately aged maintenance',f"{cq['validation_exposures']} / {cq['validation_events']}",'Defer: action irrelevant']])
    pages=[]
    pages.append(f'''# Depot-2: matched safeguards and repair restraint

Research update · {args.date} · completed offline confirmatory study and frozen engineering rehearsal

All operating trials are simulated in the reconstructed depot. This fresh-seed comparison tests planning after matching the catch-up safeguard and estimation procedure. It prospectively follows an earlier posthoc safety adjustment. A separate adequacy rehearsal checks whether a model change has sufficient evidence and decision relevance; it does not test an autonomous maintenance agent.

## Two primary comparisons

{primary_table}

All costs cover 104 operating weeks; a negative difference favors planning. {describe_primary(s)} There is no prespecified magnitude threshold, and the result should be interpreted with its interval and the full condition breakdown.

Each primary effect first averages the five condition differences equally within a seed, then averages across eligible paired seeds. The analysis therefore has at most 32 independent seed units, not 160 independent condition cases. Deterministic percentile bootstrap intervals use 10,000 resamples. The two 97.5% intervals give a nominal Bonferroni family level of 95%; their coverage is approximate. Equal condition weights define this stress-test mixture and do not estimate deployment frequencies.

Both policies must finish every condition successfully for a seed to enter a primary contrast. The frozen comparison omits {s['primary'][PAIRS[0]]['omitted_seed_count']} seeds and the refitted comparison omits {s['primary'][PAIRS[1]]['omitted_seed_count']}. Across all seven arms there are {s['failures']} failed and {s['truncated_attempts']} truncated attempts. Complete-pair intervals can be selective when failures occur, so the all-attempt costs or bounds remain reported separately.

## What was held constant

Seven arms share one physical action family and a quota-four override whenever maintenance work is already open. The guard also applies inside every simulated forecast and rule-tuning path. Model-using arms start from the same fit to 208 reused public records. Refitting occurs every eight delivered weeks, using up to sixteen recent records and eight weeks of prior weight. Later estimates can differ because each policy produces its own observations.

The planner remains at 128 futures, an eight-week horizon, and a fixed operating-trial-tuned rule continuation. No new planner-budget search occurred. Neither condition labels, onset, native seeds, nor true laws are controller inputs. Source hashes, chosen coefficients, input records, seed pools, comparison families, and this analysis were frozen before evaluation.

A separate preparation audit replayed all {number(native_tuning)} tuning weeks. The evaluation audit replayed {number(audit['native_weeks_replayed'])} transitions from {number(audit['episodes'])} episodes through the independent kernel, recomputed the summary, and checked continuity, costs, legal actions, safeguards, and the freeze. The maximum cost-component sum discrepancy was {audit['max_cost_sum_error']:.3g}. Shared random-tape construction and inherited model assumptions limit the independence of that cross-check; passing it establishes internal consistency, not external validity.''')
    pages.append(f'''## Where the differences occur

{condition_table}

These exploratory 95% paired-seed intervals have no multiplicity adjustment. All five conditions were prespecified. Changes begin at week 48 in the evaluator; controllers receive public records. The breakdown shows whether the aggregate conceals differing responses to load, productivity, failure law, or job type.

![Primary and condition-specific planner cost differences](../results/depot2-confirmatory/figures/matched_safeguard_comparison.png)

Points show planner cost minus the operating-trial rule. The left panel gives the primary estimands; the right preserves all five conditions. Zero marks equal cost. Intervals describe sampling uncertainty within this reconstructed experiment.

The model-tuned rules provide a separate comparison of where coefficients come from. Initial model tuning uses only synthetic paths under the common fitted estimate and never receives native trial scores. Its refitting variant also retunes coefficients after the scheduled estimate changes; the operating-trial rule keeps its coefficients. Consequently, those comparisons combine model-based coefficient selection with a different adaptation opportunity and remain secondary. They cannot by themselves identify the isolated causal contribution of a better world model. Their complete condition-specific differences and exploratory 95% intervals are retained in the [compact numerical results](https://github.com/dioufseck-rgb/anticipatory-agents/blob/architecture/situated-agent/results/depot2-confirmatory/COMPACT_RESULTS.json).

The safeguard is an active part of the tested policy family. Its effect on exploration and hazard exposure is scientifically relevant: preventing aged maintenance can remove precisely the evidence needed to identify some failure mechanisms. A small cost difference under this guard does not imply equivalence in an unrestricted action family, and strong predictive disagreement need not imply that the safe action ranking changes.''')
    pages.append(f'''## All arms and the cost of obtaining them

{arm_table}

Means give each of the 160 seed-condition cases equal weight. Ending work is the remaining service workload at the final retained boundary. If an attempt truncates, its accrued cost is a lower bound rather than a substitute estimate of full-horizon performance. The fixed baseline is retained even though it requires no fitted model.

The refitted model-tuned rule averaged {money(model_mean)}, compared with {money(planner_mean)} for the refitted planner: a descriptive gap of {money(model_mean-planner_mean)} ({100*(model_mean-planner_mean)/planner_mean:.2f}%). No equivalence margin was tested. Evaluation CPU totals were {number(model_cpu,1)} and {number(planner_cpu,1)} seconds respectively; initial tuning remains separate. This motivates a direct comparison of model-based rule design and repeated planning.

{ledger}

Native preparation evaluated all nine guarded fixed actions and eighteen guarded rule candidates over four 104-week seeds each. All attempted paths were retained. The selected fixed action is {tuple(prep['fixed_action'])}; the operating-trial coefficients are {tuple(prep['real_rule_params'])}; the initial synthetic winner is {tuple(prep['model_tuning']['params'])}. Selection required four successful paths and used the inherited grid order to resolve ties.

The planner inherits the native rule-tuning requirement because that tuned rule supplies its continuation. The model-tuned rule does not require those native scores. Both inherit supplied model structure and action semantics; the record count excludes the cost of discovering that structure. Shared history is counted once as reused evidence, and the earlier planner-setting search is separately disclosed as prior research expenditure. Online rule retuning, forecast transitions, and actual operating observations are different kinds of work, not interchangeable experience units. {qnote}

Preparation took {number(prep['wall_seconds'],1)} seconds and evaluation took {number(s['wall_seconds'],1)} seconds wall time with four episode workers. Summed per-episode CPU time was {number(sum(r['cpu_seconds'] for r in s['rows']),1)} seconds; this differs from elapsed wall time under parallel execution. Timings depend on this execution environment. Computation is logged separately and is not priced into the operating-cost objective; these differences are not net economic payback estimates.

''')
    pages.append(f'''## Frozen repair rehearsal: two reasons to abstain

{fixture_table}

The adequacy protocol was separately frozen before its two engineering fixtures. A proposal is locked after twelve public records and evaluated on the next eight through preissued forecasts. The gate checks exposure and events, predictive improvement, semantic invariants, and guarded-action sensitivity. Realized downstream operating value is not a proposal-selection input.

In the guarded stationary fixture, validation records contained {nq['validation_exposures']} hazard exposures and {nq['validation_events']} events. The disposition was insufficient evidence, because this candidate changed the hazard law. Its improved aggregate forecast score could not substitute for missing hazard exposure; scalar-only proposals face a different gate. A known change in evaluator truth is not accepted as evidence available to a situated controller.

The deliberately aged maintenance challenge exposed {cq['validation_exposures']} hazard opportunities and {cq['validation_events']} events. The candidate improved held-out hazard log loss from {cq['current_logloss']:.3f} to {cq['candidate_logloss']:.3f} and passed {cq['semantics']['native_candidate_weeks']} semantic-check weeks. Nevertheless, it did not change the selected guarded action in either of the {len(cq['decision_sensitivity']['rows'])} checked states. The gate deferred it as action irrelevant. That is an abstention finding, not evidence that admitting the repair improves operating outcomes.

The frozen rehearsal used {number(frozen_counts['native_operating_weeks'])} native operating weeks, {number(frozen_counts['shadow_native_forecast_weeks'])} shadow forecast weeks, and {number(frozen_counts['qualification_native_weeks'])} qualification/candidate weeks. Including its unfrozen development run, smoke checks, and implementation/review tests, the separate adequacy dispatch ledger records {number(account['all_known_native_kernel_weeks'])} native-kernel weeks. These engineering executions are kept separate from the confirmatory policy comparison. Both rehearsal artifacts passed their content-hash, continuity, source-freeze, and ledger audit.

## What the next offline step should resolve

The confirmatory study supports a scoped statement about these seven policies in the reconstructed depot and declared stress mixture. It does not establish general-purpose model adequacy, transfer to another simulator, or the value of model-generated repair. The challenge fixture is hand-authored and is not a naturally occurring guarded-policy trajectory. Blinding was checked at the public packet/broker boundary; provider isolation remains unimplemented, and public source reveals the representational family.

The next step is an offline calibration study for the adequacy gate on separate development streams: measure false admissions, evidence-shortage abstentions, action-irrelevance abstentions, detection delay, and computational cost. Prespecify acceptance criteria, include guarded null cases and observable alternatives, and keep the existing private evaluation pool untouched while calibration choices are made. After calibration, freeze any revised gate before a distinct efficacy test with a fixed control policy. The committed future pool has {af['future_case_count']} cases; none was executed in this rehearsal. Provider integration and live efficacy testing remain future work.

All work summarized here was offline. There were zero paid or experimental model-provider calls. Full trajectories, source and input freezes, preparation candidates, failed-path receipts where applicable, and audit outputs are retained so the claims can be checked against the actual executions.''')
    text='\n\n<!-- pagebreak -->\n\n'.join(pages)+'\n'
    if text.count('<!-- pagebreak -->')!=3:raise AssertionError('Expected four explicit report sections')
    return text


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',default='results/depot2-confirmatory/prepare-001')
    p.add_argument('--frozen',default='results/depot2-confirmatory/freeze-001')
    p.add_argument('--evaluation',default='results/depot2-confirmatory/evaluation-001')
    p.add_argument('--adequacy',default='results/model-adequacy/rehearsal-v1')
    p.add_argument('--adequacy-freeze',default='results/model-adequacy/protocol-v1')
    p.add_argument('--adequacy-accounting',default='results/model-adequacy/DISPATCH_ACCOUNTING.json')
    p.add_argument('--qualification-native',type=int)
    p.add_argument('--qualification-independent',type=int)
    p.add_argument('--date',default='December 26, 2026')
    p.add_argument('--out',default='docs/DEPOT2_CONFIRMATORY_RESEARCH_UPDATE.md')
    args=p.parse_args();text=build(args);out=Path(args.out);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(text)
    print(json.dumps({'path':str(out),'planned_pages':4,'words':len(text.split()),
                      'sha256':hashlib.sha256(text.encode()).hexdigest()}))

if __name__=='__main__':main()
