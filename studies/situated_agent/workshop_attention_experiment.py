"""Frozen C2-WORKSHOP-1 factorial: report/timer attention and timer representation."""
import argparse
import csv
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from importlib.metadata import version
from itertools import product
import json
from pathlib import Path
import platform
from statistics import mean
import subprocess
from time import perf_counter

from studies.experiment_design_ed1.run import cases
from .workshop_clock import outcomes_for
from .workshop_clock_experiment import TraceArchive, dump, write_csv, freeze_sources as inherited_sources
from .workshop_attention import run_attention_episode
from .attention_audit import audit_attention_episode

ROOT = Path(__file__).resolve().parents[2]
POLICIES = ('reactive', 'periodic', 'rule_timer', 'resource_timer', 'model_timed')
PERIODS = (.5, 1., 2., 4.)
GATE_PRICES = (0., .01, .1, 1.)
DIALS = tuple(product(('all', 'readiness_silent'), (0., .5, 2.), (False, True), (False, True)))


class AttentionArchive(TraceArchive):
    """Same lossless archive format, with 32 traces per finalized chunk."""
    def add(self, result):
        trace = {k: result.pop(k) for k in ('world_trace', 'agent_trace', 'decision_trace', 'model_queries')}
        key = sha256(json.dumps(trace, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
        if key not in self.index and key not in self.pending:
            self.pending[key] = trace
        if len(self.pending) >= 32:
            self.flush()
        return key

    def checkpoint(self):
        # Checkpoints are rewritten per assignment. Fast lossless compression
        # avoids paying maximum compression repeatedly on the same pending data.
        name = 'pending_traces.json.gz'; path = self.out / name
        if self.pending:
            raw = json.dumps(self.pending, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
            temporary = path.with_suffix('.tmp')
            temporary.write_bytes(gzip.compress(raw, compresslevel=1, mtime=0)); temporary.replace(path)
        elif path.exists():
            path.unlink()
        dump(self.out / 'trace_index.json', {**self.index, **dict.fromkeys(self.pending, name)})


def freeze_sources():
    hashes = inherited_sources()
    path = ROOT / 'docs/C2_WORKSHOP_ATTENTION_PROTOCOL.md'
    hashes[str(path.relative_to(ROOT))] = sha256(path.read_bytes()).hexdigest()
    return hashes


def setting_id(notify, delay, gr, gt):
    return f'{notify}/d{delay:g}/r{int(gr)}t{int(gt)}'


def analyze(records):
    rows = [r for r in records if r['split'] == 'development']
    lookup = {(r['notify'], r['delay'], r['gate_report'], r['gate_timer'], r['policy'], r['case_index']): r for r in rows}
    effects = []
    representation = []
    for notify, delay, policy in product(('all', 'readiness_silent'), (0., .5, 2.), POLICIES):
        cells = {(gr, gt): [lookup[notify, delay, gr, gt, policy, i] for i in range(24)]
                 for gr, gt in product((False, True), repeat=2)}
        base, both = cells[False, False], cells[True, True]
        diff = [b['total_cost'] - a['total_cost'] for a, b in zip(base, both)]
        gates = sum(r['attention_metrics']['gate_checks'] for r in both)
        effects.append(dict(notify=notify, delay=delay, policy=policy,
                            mean_full=mean(r['total_cost'] for r in base),
                            mean_both_gates=mean(r['total_cost'] for r in both),
                            mean_difference=mean(diff), wins=sum(d < -1e-9 for d in diff),
                            ties=sum(abs(d) <= 1e-9 for d in diff), losses=sum(d > 1e-9 for d in diff),
                            mean_report_effect=mean(r['total_cost'] for r in cells[True, False]) - mean(r['total_cost'] for r in base),
                            mean_timer_effect=mean(r['total_cost'] for r in cells[False, True]) - mean(r['total_cost'] for r in base),
                            mean_interaction=mean(r['total_cost'] for r in both)
                                - mean(r['total_cost'] for r in cells[True, False])
                                - mean(r['total_cost'] for r in cells[False, True])
                                + mean(r['total_cost'] for r in base),
                            aggregate_gate_price_break_even=-sum(diff)/gates if gates else None))
    for notify, delay, gr, gt in DIALS:
        a = [lookup[notify, delay, gr, gt, 'resource_timer', i] for i in range(24)]
        b = [lookup[notify, delay, gr, gt, 'model_timed', i] for i in range(24)]
        representation.append(dict(setting=setting_id(notify, delay, gr, gt), cases=24,
                                   exact_trace_matches=sum(x['trace_key'] == y['trace_key'] for x, y in zip(a, b)),
                                   mean_model_minus_resource=mean(y['total_cost']-x['total_cost'] for x,y in zip(a,b)),
                                   resource_alarm_seconds=sum(x['forecast_metrics']['alarm_host_seconds'] for x in a),
                                   native_alarm_seconds=sum(x['forecast_metrics']['alarm_host_seconds'] for x in b),
                                   resource_alarm_calls=sum(x['forecast_metrics']['alarm_calls'] for x in a),
                                   native_alarm_calls=sum(x['forecast_metrics']['alarm_calls'] for x in b)))
    return dict(gating_effects=effects, representation_pairs=representation)


def write_report(out, summaries, analysis, audit):
    lookup = {(r['setting'], r['policy']): r for r in summaries}
    lines = ['# C2-WORKSHOP-1: attention gates and equivalent timer representations', '',
             '25 December 2026. Supplied-component offline development experiment. **No LLM calls; USD 0 API cost.**', '',
             'Reports always update state. Report-origin and timer-origin wake gates are crossed independently. '
             'A gate skips a full deliberation only when public-state projection shows no operational action '
             'at its availability time, when an unseen inspection result blocks that projection, or at termination. '
             'A mixed report/timer opportunity requires both switches. Revalidation restarts remain charged.', '',
             'Every clock uses the same supplied action rule. The algebraic resource alarm and native model '
             'alarm target the same legal-action-set milestone. Both encode workshop mechanisms; this is '
             'not a model-versus-no-model comparison.', '',
             '## Mean total cost: gates off → both gates on', '',
             'Full deliberations cost one synthetic loss unit; gates have zero simulated latency and zero '
             'primary attention price. Periods are tuned separately on twelve cases, then fixed for twenty-four '
             'fresh development cases. The full 2×2 factorial is retained in `summary.csv`.', '',
             '| Reports | Delay | Report-driven | Periodic | Simple event | Resource algebraic | Native model |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for notify, delay in product(('all', 'readiness_silent'), (0., .5, 2.)):
        values = []
        for p in POLICIES:
            a, b = lookup[setting_id(notify,delay,False,False),p], lookup[setting_id(notify,delay,True,True),p]
            values.append(f"{a['mean_total_cost']:.3f} → {b['mean_total_cost']:.3f}")
        lines.append(f"| {notify} | {delay:g} | " + ' | '.join(values) + ' |')
    matched = sum(r['exact_trace_matches'] for r in analysis['representation_pairs'])
    lines += ['', '## Interpretation boundaries and evidence', '',
              f"- {audit['retained_assignments']} assigned episodes retained: 1,152 tuning and 2,880 development.",
              f"- {audit['physical_records_checked']} physical/action records independently checked.",
              f'- Algebraic/native representation pairs with exactly equal complete traces: **{matched}/576**.',
              '- `analysis.json` retains report effects, timer effects, their interaction and every paired win/tie/loss. '
              'An unchanged rule choosing wait among real alternatives is never bypassed.',
              '- `gate_price.csv` charges each gate check 0, 0.01, 0.1 or 1 loss unit on the same trajectories. '
              'The period remains the one chosen at gate price zero. This is price sensitivity, not simulated gate latency.',
              '- Gate, projection and alarm host timings overlap and must not be added. Projection metrics cover '
              'gate/selection preparation, excluding inherited revalidation and action application. Host alarm timing '
              'is an implementation measurement, not an LLM or lifetime speed result.',
              '- Reactive control keeps no proactive alarm. Its silent-readiness failures remain visible and penalized. '
              'Periodic control retains absolute cadence. No gate may widen those clock privileges.',
              '- These 24 synthetic development cases do not establish optimality, real operating value, LLM construction '
              'or maintenance. The roadmap headroom gate still needs an information-matched reference.', '',
              '## Reproduction', '', '```bash',
              'python -m studies.situated_agent.workshop_attention_experiment --out results/architecture/workshop-attention-local',
              'python scripts/audit_workshop_attention_archive.py results/architecture/workshop-attention-001',
              '```', '',
              'The manifest fixes source hashes, inputs, private world streams, clock policies and gate settings '
              'before any tuning. The private streams are evaluator/world inputs only. Each assignment is '
              'checkpointed with exact trace identity; rejected actions and unfinished operations remain in the archive.', '']
    (out / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')


def run(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=False)
    tune, test = cases(735000,12), cases(736000,24)
    tune_truth = [outcomes_for(s,1735000+i) for i,s in enumerate(tune)]
    test_truth = [outcomes_for(s,1736000+i) for i,s in enumerate(test)]
    manifest = dict(protocol='C2-WORKSHOP-1-v0.1', date='2026-12-25',
                    frozen_at_utc=datetime.now(timezone.utc).isoformat(),
                    local_runtime_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                    source_hashes=freeze_sources(), runtime_versions=dict(python=platform.python_version(),pypdevs=version('pypdevs')),
                    tuning_inputs=tune, development_inputs=test,
                    tuning_outcomes_EVALUATOR_ONLY=tune_truth, development_outcomes_EVALUATOR_ONLY=test_truth,
                    periods=PERIODS, dials=DIALS, policies=POLICIES, gate_prices=GATE_PRICES,
                    period_tie_rule='lowest mean cost, fewest mean charged decisions, largest period',
                    attention_rate=1, gate_price=0, gate_simulated_latency=0, horizon=100, unfinished_penalty=100,
                    selector='fixed_rule_v1', api_calls=0)
    dump(out/'manifest.json',manifest)
    archive, records, tuning, summaries, prices = AttentionArchive(out), [], [], [], []
    started = perf_counter(); checked = 0

    def failure(exc, assignment, result=None):
        archive.flush(); archive.checkpoint()
        dump(out/'failure.json',dict(status='failed',assignment=assignment,error_type=type(exc).__name__,
                                    error=str(exc),completed_assignments=len(records)))
        partial = result if result is not None else getattr(exc,'partial_record',None)
        if partial is not None:
            (out/'failed_assignment.json.gz').write_bytes(gzip.compress(json.dumps(partial,allow_nan=False).encode(),mtime=0))

    def execute(snapshot, truth, *, split, index, policy, period, notify, delay, gr, gt, setting):
        nonlocal checked
        assignment=dict(split=split,case_index=index,policy=policy,period=period,notify=notify,
                        delay=delay,gate_report=gr,gate_timer=gt,setting=setting)
        result=None
        try:
            result=run_attention_episode(snapshot,outcomes=truth,policy=policy,period=period,notify=notify,
                                         delay=delay,gate_report=gr,gate_timer=gt,attention_cost=1)
            audit=audit_attention_episode(snapshot,truth,result,attention_rate=1)
        except Exception as exc:
            failure(exc,assignment,result); raise
        checked += audit['physical_audit']['records_checked']
        result.update(**assignment, attention_rate=1, independent_audit=audit,
                      rejected_actions=sum(x['kind']=='action_rejected' for x in result['world_trace']))
        result['trace_key']=archive.add(result); records.append(result); archive.checkpoint()
        with (out/'assignment_journal.jsonl').open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')
        return result

    for notify,delay,gr,gt in DIALS:
        setting=setting_id(notify,delay,gr,gt); scores=[]
        for period in PERIODS:
            rows=[execute(s,t,split='tuning',index=i,policy='periodic',period=period,notify=notify,
                          delay=delay,gr=gr,gt=gt,setting=setting) for i,(s,t) in enumerate(zip(tune,tune_truth))]
            scores.append(dict(period=period,mean_cost=mean(r['total_cost'] for r in rows),
                               mean_charged=mean(r['wakeups'] for r in rows)))
        selected=min(scores,key=lambda r:(r['mean_cost'],r['mean_charged'],-r['period']))['period']
        tuning.append(dict(setting=setting,selected_period=selected,scores=scores))
        for policy in POLICIES:
            period=selected if policy=='periodic' else None
            rows=[execute(s,t,split='development',index=i,policy=policy,period=period,notify=notify,
                          delay=delay,gr=gr,gt=gt,setting=setting) for i,(s,t) in enumerate(zip(test,test_truth))]
            summaries.append(dict(setting=setting,notify=notify,delay=delay,gate_report=gr,gate_timer=gt,
                                  policy=policy,period=period,cases=len(rows),completed=sum(r['status']=='completed' for r in rows),
                                  mean_operating_cost=mean(r['operating_cost'] for r in rows),
                                  mean_total_cost=mean(r['total_cost'] for r in rows),
                                  mean_charged=mean(r['wakeups'] for r in rows),
                                  mean_gate_checks=mean(r['attention_metrics']['gate_checks'] for r in rows),
                                  mean_fast_skips=mean(r['attention_metrics']['fast_skips'] for r in rows),
                                  mean_report_count=mean(r['attention_metrics']['report_count'] for r in rows)))
            prices.extend(dict(setting=setting,policy=policy,gate_price=p,
                               mean_total_cost=mean(r['total_cost']+p*r['attention_metrics']['gate_checks'] for r in rows))
                          for p in GATE_PRICES)
        print(setting,'retained assignments',len(records),flush=True)
    archive.flush(); archive.checkpoint()
    if freeze_sources()!=manifest['source_hashes']:
        exc=RuntimeError('source changed during frozen run'); failure(exc,{'split':'source_verification'}); raise exc
    (out/'records.json.gz').write_bytes(gzip.compress(json.dumps(records,separators=(',',':'),allow_nan=False).encode(),mtime=0))
    journal=out/'assignment_journal.jsonl'; raw=journal.read_bytes()
    assert [json.loads(line) for line in raw.splitlines()]==records
    (out/'assignment_journal.jsonl.gz').write_bytes(gzip.compress(raw,mtime=0)); journal.unlink()
    write_csv(out/'summary.csv',summaries); write_csv(out/'gate_price.csv',prices); dump(out/'tuning.json',tuning)
    analysis=analyze(records); dump(out/'analysis.json',analysis)
    audit=dict(status='passed',retained_assignments=len(records),physical_records_checked=checked,
               unique_traces=len(archive.index),source_hashes_unchanged=True,api_calls=0,api_usd=0,
               elapsed_seconds=perf_counter()-started)
    dump(out/'audit.json',audit); write_report(out,summaries,analysis,audit)
    return audit


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--out',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().out),indent=2))
