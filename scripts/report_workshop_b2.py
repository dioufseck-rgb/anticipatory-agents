"""Audit a completed B2 build collection. No API calls or candidate execution."""
import argparse,hashlib,json,shutil
from pathlib import Path


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--run',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    run=a.run;out=a.output
    status=json.loads((run/'status.json').read_text());assert status['status']=='collection_complete'
    freeze=json.loads((run/'freeze.json').read_text())
    for path,sha in freeze['files'].items():assert hashlib.sha256((run/'frozen_source'/path).read_bytes()).hexdigest()==sha
    journal=[json.loads(x) for x in (run/'api.jsonl').read_text().splitlines()]
    starts=[r for r in journal if r['event']=='started'];end=[r for r in journal if r['event']!='started']
    assert len(starts)==len(end) and len({r['tag'] for r in starts})==len(starts)
    terminal={r['tag']:r for r in end};rows=[]
    review=json.loads((run/'source_review.json').read_text());out.mkdir(parents=True,exist_ok=True)
    for i in range(freeze['config']['replicates']):
        folder=run/f'rep-{i}';f=json.loads((folder/'frozen_model.json').read_text());attempts=[json.loads(x.read_text()) for x in sorted(folder.glob('attempt-*.json'))]
        for attempt in attempts:assert attempt['meter']==terminal[attempt['meter']['tag']]
        record={'build':i+1,**f,'attempts':len(attempts),'provider_failures':sum(x['meter']['event']=='provider_failure' for x in attempts)}
        if f['source']:
            source=folder/f['source'];assert hashlib.sha256(source.read_bytes()).hexdigest()==f['sha256']
            h=json.loads((folder/'hidden.json').read_text());record.update(hidden_correct=sum(c['pass'] for c in h.get('checks',[])),hidden_evaluated=len(h.get('checks',[])),hidden_pass=h['pass'])
            rev=next(r for r in review['models'] if r['build']==i+1);assert rev['sha256']==f['sha256'];record['source_review']=rev
            shutil.copyfile(source,out/f'build_{i+1}.py')
        rows.append(record)
    assert sum(r['attempts'] for r in rows)==len(starts)
    returned=[x for x in end if x['event']=='returned'];failed=[x for x in end if x['event']=='provider_failure']
    known=[x for x in returned if x.get('tokens') is not None]
    summary={'status':'audited','api_calls':len(starts),'returned':len(returned),'provider_failures':len(failed),'builds':rows,'source_review':review,
             'tokens':{k:sum(x['tokens'][k] for x in known) for k in ['input','output','cached_input']},
             'returned_calls_without_usage':len(returned)-len(known),'failed_call_tokens':'unknown; not imputed','frozen_file_hashes_verified':True}
    (out/'audit.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=['# B2 live model-construction pilot','',
      '**Infrastructure-blocked: no model source returned; no modeling conclusion is supported.**' if not returned else '**Development pilot; not a construction success-rate estimate.**','',
      'Three independently assigned builds; at most three public-feedback attempts per build. No automatic API retries.','',
      f"API calls: {len(starts)}; returned responses: {len(returned)}; provider failures: {len(failed)}.",'',
      '| Build | Attempts | Provider failures | Behaviorally admitted | Hidden states correct | Construction seconds |','| --- | --- | --- | --- | --- | --- |']
    for r in rows:lines.append(f"| {r['build']} | {r['attempts']} | {r['provider_failures']} | {r['behaviorally_admitted']} | {str(r.get('hidden_correct','—'))+'/'+str(r.get('hidden_evaluated','—'))} | {r['construction_seconds']:.2f} |")
    lines += ['','Provider failures are retained in the assigned denominator, but do not establish a model defect. Behavioral admission and mechanistic source review are reported separately. Hidden failures never feed back into repair.','',
              '## Source review','',review['scope'],'']
    for r in review['models']:lines += [f"**Build {r['build']}: {r['classification']}.** {r['evidence']}",'']
    lines += ['## What this measures','','The trial builder receives the public workshop contract and nine public checks, without the reference implementation, hidden cases, evaluator source, or other builder contexts. The world mechanisms are supplied; the generated artifact must implement them. Resource occupation, phase readiness, non-preemption, simultaneous completions, and snapshot restoration now matter to predictions.','',
      'Candidate code runs in the existing isolated native-PythonPDEVS boundary. Source is frozen before hidden diagnostics. The independent reference and calendar oracle were checked before collection; six selected mechanism mutants were rejected. This checks known defects, not all possible modeling errors.','',
      'The conditional tree and action generator remain supplied scaffolding. This collection does not test actor decision quality, optimal policy search, automatic recognition that a model should be built, real-world adequacy, unannounced structural change, or construction-time payback. No B1 cost or speed claim is carried over to B2.','',
      f"Returned-call input/output/cached-input tokens: {summary['tokens']['input']:,} / {summary['tokens']['output']:,} / {summary['tokens']['cached_input']:,}. Cached input is a subset of input. Failed-call usage is unknown. No monetary estimate is asserted.",'',
      'The audit reconciles request journals with build attempts and verifies frozen dependency and accepted-source hashes. It does not independently certify model semantics. The raw archive retains every request, visible source response, check, timing, and freeze; no hidden reasoning text is requested or retained.','']
    (out/'B2_Build_Report.md').write_text('\n'.join(lines))
    print(json.dumps({'calls':len(starts),'provider_failures':len(failed),'builds':len(rows),'status':'audited'}))


if __name__=='__main__':main()
