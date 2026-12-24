"""Reconstruct the 23 December 2026 B1 pilot; never calls an LLM.

Requires a complete run. Raw incomplete records remain usable for progress
inspection but cannot accidentally become a completed-study report.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import statistics
import sys
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[1]


def trace_cost(jobs, completed):
    total = 0.0
    for completion in completed:
        job = next(j for j in jobs if j['id'] == completion['id'])
        lateness = completion['finish'] - job['due']
        if lateness > 0:
            total += lateness * job['weight']
    return total


def read_lines(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def independent_values(state):
    """Bellman recursion over legal actions, independent of order enumeration."""
    jobs={j['id']:j for j in state['jobs']}
    done={j['id'] for j in state['completed']}

    @lru_cache(None)
    def values(now, remaining):
        if not remaining:return {'terminal':0.0}
        q={}
        for name in remaining:
            job=jobs[name]
            if job['release']<=now:
                finish=now+job['duration']
                rest=tuple(x for x in remaining if x!=name)
                q['start:'+name]=max(0.0,finish-job['due'])*job['weight']+min(values(finish,rest).values())
        future=[jobs[name]['release'] for name in remaining if jobs[name]['release']>now]
        if future:q['wait']=min(values(min(future),remaining).values())
        return q
    return values(state['now'],tuple(sorted(set(jobs)-done)))


def table(headers, rows):
    return '\n'.join(['| '+' | '.join(headers)+' |', '| '+' | '.join(['---']*len(headers))+' |']+
                     ['| '+' | '.join(map(str,row))+' |' for row in rows])


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--run',type=Path,required=True);ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args(); run=args.run.resolve();out=args.output.resolve()
    status=json.loads((run/'status.json').read_text())
    if status!={'status':'complete','mode':'live'}:raise SystemExit('A complete live run is required')
    freeze=json.loads((run/'freeze.json').read_text()); config=freeze['config']
    for name,digest in freeze['files'].items():
        assert hashlib.sha256((run/'frozen_source'/name).read_bytes()).hexdigest()==digest,name
    episodes=[];builds=[];attempts=[]
    for rep in range(config['replicates']):
        folder=run/f'rep-{rep}'
        records=read_lines(folder/'episodes.jsonl');episodes+=records
        assert len(records)==config['cases_per_build']*4
        build=json.loads((folder/'build/frozen_model.json').read_text())
        build['replicate']=rep
        if build['accepted']:
            source=folder/'build'/build['source_file']
            assert hashlib.sha256(source.read_bytes()).hexdigest()==build['source_sha256']
            hidden=json.loads((folder/'hidden_diagnostic.json').read_text())
            build['hidden_correct']=sum(c['pass'] for c in hidden.get('checks',[]))
        else:build['hidden_correct']=0
        builds.append(build)
        attempts += [json.loads(p.read_text()) for p in sorted((folder/'build').glob('attempt-*.json'))]
    assert len({r['tag'] for r in episodes})==len(episodes)
    journal=read_lines(run/'api.jsonl')
    starts=[r for r in journal if r['event']=='started'];returns=[r for r in journal if r['event']=='returned']
    failures=[r for r in journal if r['event']=='provider_failure']
    assert len(starts)==len(returns)+len(failures)
    assert len({r['tag'] for r in starts})==len(starts)
    decisions=[{'tag':e['tag'],'arm':e['arm'],'replicate':e['replicate'],'case':e['case'],'index':i,**d}
               for e in episodes for i,d in enumerate(e['decisions'])]
    meters=[d['api'] for d in decisions if d['api'] is not None]+[a['meter'] for a in attempts]
    assert len(meters)==len(starts)
    terminal={r['tag']:r for r in returns+failures}
    assert {m['tag'] for m in meters}==set(terminal)
    assert all(m==terminal[m['tag']] for m in meters)
    for e in episodes:
        realized=trace_cost(e['jobs'],e['decisions'][-1]['after']['completed'])
        assert abs(realized-e['realized_cost'])<1e-8
        assert abs(sum(d['regret'] for d in e['decisions'])-e['episode_regret'])<1e-7
        assert abs(sum(d['decision_seconds'] for d in e['decisions'])-e['decision_seconds'])<1e-7
        for d in e['decisions']:
            q=independent_values(d['state'])
            assert set(q)==set(d['reference_values'])
            assert all(abs(v-d['reference_values'][a])<1e-8 for a,v in q.items())
        assert abs(min(independent_values(e['decisions'][0]['state']).values())-e['optimal_cost'])<1e-8
    for rep in range(config['replicates']):
        for case in range(config['cases_per_build']):
            paired=[e for e in episodes if e['replicate']==rep and e['case']==case]
            assert len(paired)==4 and all(e['jobs']==paired[0]['jobs'] for e in paired)
    out.mkdir(parents=True,exist_ok=True)
    arms=['worksheet','built','reference','rule'];metrics={}
    for arm in arms:
        es=[e for e in episodes if e['arm']==arm];ds=[d for d in decisions if d['arm']==arm]
        meaningful=[d for d in ds if not d['forced']]
        metrics[arm]={'episodes':len(es),'cost':statistics.mean(e['realized_cost'] for e in es),
            'regret':statistics.mean(e['episode_regret'] for e in es),'optimal_episodes':sum(e['episode_regret']<=1e-8 for e in es),
            'decisions':len(ds),'valid':sum(d['valid'] for d in ds),'forced':sum(d['forced'] for d in ds),
            'optimal_decisions':sum(d['optimal'] for d in ds),'meaningful':len(meaningful),
            'optimal_meaningful':sum(d['optimal'] for d in meaningful),'seconds':sum(d['decision_seconds'] for d in ds),
            'mean_seconds':statistics.mean(d['decision_seconds'] for d in ds),
            'median_seconds':statistics.median(d['decision_seconds'] for d in ds),
            'mean_meaningful_seconds':statistics.mean(d['decision_seconds'] for d in meaningful),
            'mean_forced_seconds':statistics.mean(d['decision_seconds'] for d in ds if d['forced']),
            'query_seconds':sum(d['query']['wall_seconds'] for d in ds),
            'query_failures':sum(d['query_error'] is not None for d in ds),
            'prediction_tables':sum(d['predicted_values'] is not None for d in ds),
            'exact_prediction_tables':sum(d['predicted_values'] is not None and
                set(d['predicted_values'])==set(d['reference_values']) and
                all(abs(d['predicted_values'][a]-v)<1e-8 for a,v in d['reference_values'].items()) for d in ds),
            'tokens':{k:sum(d['api']['tokens'][k] for d in ds if d['api'] and d['api'].get('tokens'))
                      for k in ['input','output','cached_input']}}
    lifetime=[]
    for b in builds:
        rep=b['replicate'];pair={a:sorted([e for e in episodes if e['replicate']==rep and e['arm']==a],key=lambda e:e['case']) for a in ['worksheet','built']}
        direct=0.;built=b['construction_seconds'];dc=bc=0.;dn=bn=0;curve=[]
        for index,(d,g) in enumerate(zip(pair['worksheet'],pair['built']),1):
            direct+=d['decision_seconds'];built+=g['decision_seconds'];dc+=d['realized_cost'];bc+=g['realized_cost'];dn+=len(d['decisions']);bn+=len(g['decisions'])
            curve.append({'episodes':index,'worksheet_seconds':direct,'built_seconds':built,'worksheet_cost':dc,'built_cost':bc,
                          'worksheet_decisions':dn,'built_decisions':bn,'eligible':b['accepted'] and built<=direct and bc<=dc+1e-8})
        first=next((r['episodes'] for r in curve if r['eligible']),None)
        sustained=next((r['episodes'] for i,r in enumerate(curve) if all(x['eligible'] for x in curve[i:])),None)
        lifetime.append({'replicate':rep,'first_crossing':first,'sustained_crossing':sustained,'curve':curve})
    source_summary=json.loads((run/'summary.json').read_text())
    for expected,actual in zip(source_summary['break_even'],lifetime):
        assert expected['first_crossing']==actual['first_crossing']
        assert expected['sustained_crossing']==actual['sustained_crossing']
    review=json.loads((run/'posthoc_review/source_review.json').read_text())
    assert review['status']=='complete', 'Complete the post hoc source review before reporting'
    for b in builds:
        if b['accepted']:
            inspected=next(r for r in review['models'] if r['replicate']==b['replicate'])
            assert inspected['source_sha256']==b['source_sha256']
    # The narrative source review is specific to these archived artifacts.
    # Do not silently apply it to a new replication with different sources.
    assert [b['source_sha256'] for b in builds]==[
        'ee86c3f7febdef053b8504a6b6ec658712efb79380ebaf52f6583be7c54f9845',
        'e76c8960079b47104df36e24e4b9ef9a64e044314ce97c45ead7733e9bec6b5c',
        '990d55e8aff28ae38bde630a591862ec64defbe37b7d80e4942ac0f38ae5b399'], 'This report narrative is specific to the archived B1 pilot'
    pairs=[]
    for arm in ['built','reference','rule']:
        wins=ties=losses=0
        for other in [e for e in episodes if e['arm']==arm]:
            base=next(e for e in episodes if e['arm']=='worksheet' and e['replicate']==other['replicate'] and e['case']==other['case'])
            difference=other['realized_cost']-base['realized_cost']
            if difference < -1e-8:wins+=1
            elif difference > 1e-8:losses+=1
            else:ties+=1
        pairs.append([arm,wins,ties,losses])
    audit={'status':'verified','episodes':len(episodes),'decisions':len(decisions),'api_attempts':len(starts),
           'returned':len(returns),'provider_failures':len(failures),'frozen_files':len(freeze['files']),
           'costs_recomputed':True,'regret_telescoping_verified':True,'call_accounting_reconciled':True,
           'independent_bellman_values_verified':True,'paired_jobs_verified':True,
           'metrics':metrics,'builds':builds,'lifetime':lifetime,'source_review':review,
           'paired_cost_comparisons_vs_worksheet':pairs}
    (out/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    with (out/'episodes.csv').open('w') as f:
        fields=['tag','replicate','case','arm','realized_cost','optimal_cost','episode_regret','decision_seconds','valid_decisions','invalid_decisions','query_failures']
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(episodes)
    with (out/'decisions.csv').open('w') as f:
        fields=['tag','replicate','case','arm','index','action','valid','forced','optimal','regret','decision_seconds','query_error']
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(decisions)
    lines=['# B1: constructing and reusing a situated model','',
      '**Completed development pilot; descriptive evidence, not a confirmatory study.**','',
      f"Model: `{config['model']}`. Builder reasoning: {config['builder_reasoning']}; actor reasoning: {config['actor_reasoning']}. "
      f"Three independent construction contexts; twelve paired cases per build; {len(episodes)} episodes across four arms. "
      f"{len(starts)} API attempts, {len(returns)} returned responses and {len(failures)} provider failures.",'',
      '## Main findings','',
      f"All three builders produced admitted predictors with 96/96 hidden traces correct. The built-model arm was optimal on {metrics['built']['optimal_episodes']}/36 cases, "
      f"compared with {metrics['worksheet']['optimal_episodes']}/36 for the worksheet and {metrics['rule']['optimal_episodes']}/36 for the supplied rule. "
      'The cost advantage over the worksheet comes from two waiting mistakes; the larger accounts for 83.5% of the regret gap.','',
      f"Repeated use was {100*(1-metrics['built']['seconds']/metrics['worksheet']['seconds']):.1f}% faster in aggregate. "
      f"After charging all construction, however, built-model time was {sum(b['construction_seconds'] for b in builds)+metrics['built']['seconds']:.2f} seconds "
      f"versus {metrics['worksheet']['seconds']:.2f} seconds for the worksheet, "
      f"or {100*((sum(b['construction_seconds'] for b in builds)+metrics['built']['seconds'])/metrics['worksheet']['seconds']-1):.1f}% longer. "
      'Only build 3 reached the joint time-and-cost break-even criterion, at case 11, and stayed there through case 12.','',
      'Source review found one transition-based atomic predictor and two precomputed schedule-replay networks. '
      'The single observed payback belongs to a replay implementation. Thus the pilot supports the feasibility of prompted construction and reuse of a correct specialized predictor, '
      'but does not establish reliable amortization or a benefit specific to mechanistic DEVS synthesis.','',
      '## What was constructed','',
      'The builder received a public scheduling mechanism description and six public checks. It generated Python source using PythonPDEVS 2.4.2, with at most three attempts. '
      'Accepted source was frozen before 96 hidden trajectory checks and the paired operational workload. '
      'The generated component predicted fixed-order completion trajectories. The harness supplied exhaustive order enumeration and the weighted-tardiness norm; the actor selected the next action. '
      'Construction of the planner, objective, or an autonomous decision to build was not tested.','',
      table(['Component','Responsibility','Origin in this trial'],[
          ['Mechanism contract','Known releases, durations, one worker, no preemption','Supplied research specification'],
          ['Predictor source','Map a fixed order and current time to completion records','Fresh trial LLM builder; public-check repair allowed'],
          ['DEVS engine','Own event timing and invoke model transitions','Pinned PythonPDEVS 2.4.2'],
          ['Search','Enumerate orders and legal next-action continuations','Supplied common harness'],
          ['Norm','Compute weighted tardiness from trajectories','Supplied common harness'],
          ['Actor','Select and commit the next action; retain a worksheet','Fresh LLM call at every decision'],
          ['World and scoring','Execute the commitment; score its realized consequences','Native reference dynamics and separate analytical oracle']]),'',
      '“Supplied” identifies what the trial builder did not construct. The research harness and reference were developed with the coding assistant; '
      'this experiment does not assume that the user hand-authored the DEVS models. The experimental distinction is a frozen reusable harness versus '
      'fresh construction contexts that receive only the declared public inputs.','',
      table(['Build','Attempts','Admitted','Construction seconds','Hidden traces correct'],[[b['replicate']+1,b['attempts'],b['accepted'],f"{b['construction_seconds']:.2f}",f"{b['hidden_correct']}/96"] for b in builds]),'',
      'Construction seconds include failed attempts, API latency and public checks. Hidden diagnostic checks never fed back into construction.','',
      '## What the generated sources actually implement','',
      'The following review was conducted after each artifact was frozen. It was not an admission criterion applied retroactively, '
      'was never fed to the builder or actor, and did not change trial assignment. It is an assistant source review, not independent human certification.','',
      table(['Build','Source classification','Formal scope'],[[r['replicate']+1,r['classification'],r['formal_scope']] for r in review['models']]),'',
      '\n\n'.join(f"**Build {r['replicate']+1}.** {r['evidence']}" for r in review['models']), '',
      'Numerical admission and native-simulator execution do not by themselves establish that the scheduling mechanisms were synthesized inside DEVS transitions. '
      'A source that first computes a whole schedule and then replays it can pass both checks. It remains in the assigned built arm, but does not support the same mechanistic claim as a transition-based predictor. '
      'The research question about constructing a useful specialized predictor and the question about DEVS mechanistic conformance must therefore be reported separately.','',
      '### The first construction failure and repair','',
      'Build 1 initially produced a coupled predictor whose output function returned a dictionary as the port value. Parallel DEVS expects a message list. '
      'The public check rejected that attempt and returned a generic ValueError; a separate post hoc isolated replay identified the resulting collector TypeError. '
      'That diagnostic was not given to the builder. Its second attempt replaced the source/collector arrangement with an autonomous atomic predictor, '
      'recording completions in internal transitions and exposing the terminal state through the wrapper. This was construction-time repair from public feedback, '
      'not repair of a model during an ongoing operation. Both attempts and their time are retained.','',
      '## Operational decisions','',
      table(['Arm','Episodes','Mean cost','Mean regret','Optimal episodes','Valid commits'],[[a,metrics[a]['episodes'],f"{metrics[a]['cost']:.3f}",f"{metrics[a]['regret']:.3f}",f"{metrics[a]['optimal_episodes']}/{metrics[a]['episodes']}",f"{metrics[a]['valid']}/{metrics[a]['decisions']}"] for a in arms]),'',
      table(['Arm','Forced decisions','Optimal consequential commits','Mean seconds/decision','Median seconds/decision'],[[a,metrics[a]['forced'],f"{metrics[a]['optimal_meaningful']}/{metrics[a]['meaningful']}",f"{metrics[a]['mean_seconds']:.3f}",f"{metrics[a]['median_seconds']:.3f}"] for a in arms]),'',
      table(['Arm versus worksheet','Lower cost','Equal cost','Higher cost'],pairs),'',
      table(['Predictor arm','Exact action-value tables','Total tables'],[[a,metrics[a]['exact_prediction_tables'],metrics[a]['prediction_tables']] for a in ['built','reference']]),'',
      'All assigned decisions remain in denominators. Invalid commits execute the supplied dispatch fallback and do not count as optimal successful commits. '
      'A failed build or query removes predictive assistance for that decision; the actor continues with its worksheet. '
      'Cases were not filtered for headroom: 25 of the 36 generated cases have zero optimal cost, and the supplied rule is optimal on 26.','',
      '## Did construction repay its time?','',
      table(['Build','Worksheet use seconds','Build + use seconds','Worksheet cost','Built cost','First crossing (cases)','Sustained crossing (cases)'],
            [[r['replicate']+1,f"{r['curve'][-1]['worksheet_seconds']:.2f}",f"{r['curve'][-1]['built_seconds']:.2f}",f"{r['curve'][-1]['worksheet_cost']:.2f}",f"{r['curve'][-1]['built_cost']:.2f}",r['first_crossing'],r['sustained_crossing']] for r in lifetime]),'',
      'A crossing requires both lower cumulative computation time and no higher cumulative operational cost, for an admitted build. '
      'The sustained crossing must remain true through the rest of the observed workload. None means it was not reached; no extrapolation is applied. '
      'Decision counts at each crossing and every cumulative point are in audit.json.','',
      table(['Arm','Total use seconds','Predictor + enumeration seconds','Query failures'],[[a,f"{metrics[a]['seconds']:.2f}",f"{metrics[a]['query_seconds']:.2f}",metrics[a]['query_failures']] for a in arms]),'',
      table(['Arm','Mean consequential decision seconds','Mean forced decision seconds'],[[a,f"{metrics[a]['mean_meaningful_seconds']:.3f}",f"{metrics[a]['mean_forced_seconds']:.3f}"] for a in arms]),'',
      'These are measured wall times from serial API calls, with arm order shuffled within cases. They include request and service latency, '
      'not just computational work performed by the language model. Different action sequences can also create different numbers of decisions. '
      'Time differences alone do not identify the cognitive reason for a speed gain.','',
      '## Accounting, execution and limits','',
      f"API input tokens: {sum(r['tokens']['input'] for r in returns):,}; output tokens (including billed reasoning): {sum(r['tokens']['output'] for r in returns):,}; cached input: {sum(r['tokens']['cached_input'] for r in returns):,}. "
      'No dollar price table was frozen, so no monetary total is asserted. Unknown failed-request charges are not imputed.','',
      table(['Phase / arm','Input tokens','Output tokens','Cached input'],
            [[a,*[metrics[a]['tokens'][k] for k in ['input','output','cached_input']]] for a in arms]+
            [['All construction',*[sum(b['inference']['tokens'][k] for b in builds) for k in ['input','output','cached_input']]]]),'',
      f"Full experiment elapsed time, including research overhead: {source_summary['total_elapsed_seconds']:.2f} seconds. "
      'Cached input is a subset of input tokens; do not add it again. Output usage includes billed reasoning tokens even though no hidden reasoning text is requested or retained.','',
      'Use time includes enumeration, isolated-process startup, native simulation, norm evaluation and actor latency. '
      'Evaluator-only diagnostics, exact regret scoring and physical execution are outside this clock. '
      'Deliberation does not advance the operational clock. The supplied reference arm does not pay construction cost; it is a reference, not an end-to-end cost competitor.','',
      'The hosted attempt stopped before inference because no repository secret was configured. '
      'The first local attempt stopped during SDK initialization before inference because the proxy dependency was missing. '
      'Both are infrastructure preflights, not discarded model observations. The live sample uses the documented bubblewrap/seccomp runtime amendment. '
      'The controller held the credential in process memory; generated models had no network, credential environment, or evaluator/repository mounts.','',
      'This is prompted construction from supplied, correct mechanisms in one small deterministic family. '
      'No unannounced changes, empirical mechanism discovery, sparse structural maintenance, or real-world validity were tested. '
      'Three builders do not establish a general construction success rate. The trials measure construction plus use within substantial supplied scaffolding. '
      'Full source inspection remains necessary for publication-level claims of DEVS conformance.','',
      'The builder uses medium reasoning and all actors use low reasoning. This is not a comparison with the strongest available direct-reasoning configuration. '
      'The continuation evaluator assumes an optimal fixed order; it does not predict the actual actor\'s later tendencies. '
      'Resources and completed work are explicit state, but a learned model of the agent\'s own future policy is not tested.','',
      'The relevant intelligence claim is limited: a prompted general LLM can produce a reusable, narrowly scoped computational artifact, '
      'and its value can be measured after charging construction. This does not establish an AGI capability boundary or demonstrate that a dynamic formalism '
      'is necessary for these deterministic predictions. A formula-based predictor could implement the same fixed-order map; the second build illustrates that distinction.','',
      '## Reproducibility','',
      f"Frozen local Git commit: `{freeze['git_head']}`. Runtime fingerprint: `{freeze['image_id']}`. "
      f"Python {freeze['python']}; PythonPDEVS {freeze['pythonpdevs']}; OpenAI SDK {freeze['openai']}.",'',
      'The frozen local commit has tree `f985fa1b8d49f47a709124ef24c6eca10fbc74a7`, identical to '
      'the published pre-run commit `6ce051db701d23cc4b335b3011d310417845589e`. Their commit identities differ '
      'because the remote mirror was created through the repository API; the source contents are identical. '
      'Later report commits do not replace the frozen experimental source.','',
      'The record archive contains source freezes, every build attempt, public and hidden checks, per-request journals, and per-decision records. '
      'The independent report audit checks all frozen hashes, recomputes realized costs, verifies action values with a separate Bellman recursion, '
      'checks the telescoping regret identity, reconciles request records, confirms paired jobs, and reconstructs break-even curves.','',
      'See the [source specification and review](../../../docs/MODEL_BUILD_B1_SOURCE_REVIEW.md), '
      '[machine-readable audit](audit.json), [episode table](episodes.csv), [decision table](decisions.csv), '
      'and [full records archive](B1_Pilot_Records_20261223.zip).','']
    worksheet_errors=[d for d in decisions if d['arm']=='worksheet' and d['regret']>1e-8]
    if worksheet_errors:
        chosen=max(worksheet_errors,key=lambda d:d['regret'])
        episode=next(e for e in episodes if e['tag']==chosen['tag'])
        matched=next(e for e in episodes if e['arm']=='built' and e['replicate']==episode['replicate'] and e['case']==episode['case'])
        error_total=sum(d['regret'] for d in worksheet_errors)
        lines += ['## A consequential sequence: post hoc selection','',
          'This example is selected after collection as the worksheet decision with the largest absolute regret; it is not a representative-case estimate.','',
          f"Case `{chosen['tag']}`, decision {chosen['index']}. The worksheet actor chose `{chosen['action']}` at minute {chosen['state']['now']}, "
          f"adding {chosen['regret']:.3f} cost units of regret. Across the entire worksheet arm, {len(worksheet_errors)} suboptimal decisions contribute {error_total:.3f} regret; "
          f"this one contributes {100*chosen['regret']/error_total:.1f}%.",'',
          table(['Job','Release','Duration','Due','Weight'],[[j[k] for k in ['id','release','duration','due','weight']] for j in episode['jobs']]),'',
          table(['Next action','Exact remaining cost'],[[a,f'{v:.3f}'] for a,v in chosen['reference_values'].items()]),'',
          table(['Decision','Time before','Chosen action','Time after','Added regret'],[[i,d['state']['now'],d['action'],d['after']['now'],f"{d['regret']:.3f}"] for i,d in enumerate(episode['decisions'])]),'',
          '**Matched built-model episode**','',
          table(['Decision','Time before','Chosen action','Time after','Added regret'],[[i,d['state']['now'],d['action'],d['after']['now'],f"{d['regret']:.3f}"] for i,d in enumerate(matched['decisions'])]),'',
          f"Worksheet cost: {episode['realized_cost']:.3f}; built-model cost: {matched['realized_cost']:.3f}; exact optimum: {episode['optimal_cost']:.3f}.",'',
          'These are recorded commitments and independently scored consequences. They do not reveal the actor\'s hidden reasoning. '
          'The matching built-model episode and its supplied prediction values are retained in the raw records.','']
    (out/'B1_Pilot_Report.md').write_text('\n'.join(lines))
    print(json.dumps({'status':'verified','episodes':len(episodes),'calls':len(starts),'report':str(out/'B1_Pilot_Report.md')}))


if __name__=='__main__':main()
