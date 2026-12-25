#!/usr/bin/env python3
"""Price a direct high-effort baseline. Default is an offline request-shape dry run."""
import argparse
from dataclasses import asdict
from hashlib import sha256
from math import isfinite
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies.experiment_design_ed1.controller import Controller, ControllerConfig, MODEL
from studies.experiment_design_ed1.policy import fixed_rule
from studies.experiment_design_ed1.provider import (
    JournaledProvider, OpenAIBackend, Reply, HaltRun, atomic_json, canonical)
from studies.experiment_design_ed1.run import cases, run_episode

QUOTE = {
    'model': MODEL, 'checked_on': '2026-12-25', 'service_tier': 'default',
    'per_million': {'input': 2.5, 'cached_input': .25, 'output': 15.},
    'source': 'https://developers.openai.com/api/docs/models/gpt-5.4',
    'scope': 'Standard text requests under the long-context threshold; no regional premium.'}


class DryRuleBackend:
    name = 'e1_high_dry_request_shape_fixed_rule'
    live = False

    def submit(self, call):
        action = fixed_rule(call.payload['current_state'], call.payload['failure_probability'])
        # This is an explicit scripted stand-in, not a prediction of high-effort behavior.
        text = canonical({'action': action, 'worksheet': '', 'predictions': []})
        return Reply('dry-' + sha256(canonical(call.payload).encode()).hexdigest(), 'completed', text)


def run(out, *, live=False, max_usd=None, count=3, max_calls=75, output_cap=32768):
    if live and (max_usd is None or not isfinite(max_usd) or max_usd <= 0):
        raise ValueError('Live calibration requires an explicit positive --max-usd ceiling.')
    if live and not os.environ.get('OPENAI_API_KEY'):
        raise ValueError('OPENAI_API_KEY is not configured privately; no API request was made.')
    if not live and max_usd is not None:
        raise ValueError('--max-usd is only used with --live.')
    if count < 1 or not 1 <= output_cap <= 128000 or max_calls < 1:
        raise ValueError('cases and max calls must be positive; output cap must be 1..128000')
    out = Path(out); out.mkdir(parents=True, exist_ok=False)
    (out/'runner_source.py').write_bytes(Path(__file__).read_bytes())
    config = ControllerConfig(reasoning='high', selector_tokens=output_cap)
    inputs = cases(739000, count)
    sources = [Path(__file__).resolve(), ROOT/'studies/experiment_design_ed1/controller.py',
               ROOT/'studies/experiment_design_ed1/provider.py', ROOT/'studies/experiment_design_ed1/run.py']
    manifest = dict(kind='E1-high-cost-calibration' if live else 'E1-high-offline-request-shape',
                    date='2026-12-25', live=live, config=asdict(config), cases=inputs,
                    case_seed=739000, world_seed=1739000, planning_seed=2739000,
                    max_usd=max_usd, max_calls=max_calls, price_quote=QUOTE,
                    source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                    source_hashes={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in sources},
                    evidence_boundary='Direct high-effort cost/latency calibration only. No supplied action values or model-query evidence. '
                    'The simulated clock pauses during API deliberation. Dry mode follows a supplied rule with an empty worksheet; '
                    'its decisions and call counts are not high-effort observations.')
    atomic_json(out/'manifest.json',manifest)
    backend = OpenAIBackend(allow_live=True) if live else DryRuleBackend()
    provider = JournaledProvider(out/'provider',backend,max_usd=max_usd or 0,
                                prices=QUOTE['per_million'] if live else None,max_calls=max_calls)
    controller = Controller(provider,'D',config)
    results=[]; halt=None
    for i,state in enumerate(inputs):
        checkpoint=out/'episodes'/f'case-{i}.json'
        try:
            episode=run_episode(controller,state,assignment_id=f'e1-high-{i}',world_seed=1739000+i,
                                planning_seed=2739000+i,case_index=i,checkpoint=checkpoint)
        except HaltRun as exc:
            halt=type(exc).__name__
            episode=json.loads(checkpoint.read_text()) if checkpoint.exists() else {'status':'paused'}
        results.append(episode)
        if halt:
            break
    records=provider.records()
    # Formula scenarios describe these scripted request sizes, not expected high-effort usage.
    input_byte_upper=sum(len(r['request']['system'].encode()) + len(canonical(r['request']['payload']).encode()) + 4096
                         for r in records)
    scenarios=[]
    if not live:
        for tokens in sorted({n for n in (2048,8192,output_cap) if n <= output_cap}):
            scenarios.append(dict(assumed_output_tokens_per_call=tokens,calls=len(records),
                                  conservative_input_tokens_from_scripted_bytes=input_byte_upper,
                                  uncached_usd=(input_byte_upper*2.5+tokens*len(records)*15)/1e6))
    summary=dict(live=live,assigned_cases=count,attempted_cases=len(results),
                 completed_cases=sum(r['status']=='completed' for r in results),
                 failed_or_paused_cases=sum(r['status']!='completed' for r in results),
                 unstarted_cases=count-len(results),halt=halt,accounting=provider.accounting(),
                 output_cap=output_cap,output_only_cap_usd_per_call=output_cap*15/1e6,
                 dry_formula_scenarios=scenarios,
                 note=('Live calibration records high-effort submissions, reported usage and provider/episode elapsed time; '
                       'unknown usage remains reserved. These paused-clock runs do not establish comparative decision quality, '
                       'running-clock benefit or lifetime economics.' if live else
                       'Dry scenarios use a conservative UTF-8-byte input proxy plus framing; high-effort actions, worksheets, '
                       'reasoning-token use, number of calls, success and latency remain unmeasured until live calibration.'))
    atomic_json(out/'summary.json',summary)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--max-usd',type=float)
    parser.add_argument('--cases',type=int,default=3)
    parser.add_argument('--max-calls',type=int,default=75)
    parser.add_argument('--output-cap',type=int,default=32768)
    args=parser.parse_args()
    try:
        result=run(args.out,live=args.live,max_usd=args.max_usd,count=args.cases,
                   max_calls=args.max_calls,output_cap=args.output_cap)
    except (ValueError,FileExistsError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2))
    sys.exit(2 if result['halt'] else 1 if result['failed_or_paused_cases'] else 0)
