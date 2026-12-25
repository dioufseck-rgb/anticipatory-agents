#!/usr/bin/env python3
"""Complete a bounded matched development pilot using existing ED1 controllers."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies.experiment_design_ed1.controller import ControllerConfig, ScriptedBackend
from studies.experiment_design_ed1.provider import JournaledProvider, OpenAIBackend, HaltRun, EpisodeFailure, atomic_json
from studies.experiment_design_ed1.run import run_assignments

class StopOnAccessFailure(JournaledProvider):
    def complete(self, call_id, call):
        try:
            return super().complete(call_id, call)
        except EpisodeFailure:
            records=self.records()
            if any(r.get('http_status') in (401,403,429) for r in records):
                raise HaltRun('provider_access_or_rate_limit_rejected; no further submissions') from None
            raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if args.live and not os.environ.get('OPENAI_API_KEY'):
        parser.error('OPENAI_API_KEY missing; no call submitted')
    baseline=ROOT/'results/e1-high-calibration/live-001'
    manifest=json.loads((baseline/'manifest.json').read_text())
    previous=json.loads((baseline/'summary.json').read_text())
    assert previous['completed_cases']==3 and previous['halt'] is None
    used=previous['accounting']['estimated_known_usd']
    assert previous['accounting']['unknown_usage_reserved_usd']==0
    config=ControllerConfig(reasoning='low',selector_tokens=manifest['config']['selector_tokens'])
    ceiling=round(10-used,7)
    sources=[Path(__file__).resolve(),*sorted((ROOT/'studies/experiment_design_ed1').glob('*.py')),
             *sorted((ROOT/'studies/workshop_b2').glob('*.py'))]
    protocol=dict(kind='E1-matched-development-pilot-v1',live=args.live,
        historical_baseline='results/e1-high-calibration/live-001',
        historical_baseline_manifest_sha256=sha256((baseline/'manifest.json').read_bytes()).hexdigest(),
        historical_baseline_summary_sha256=sha256((baseline/'summary.json').read_bytes()).hexdigest(),
        planned_assignments=[dict(case=i,arm=a) for i in range(3) for a in ('D','F','A')],
        config=asdict(config),case_seed=manifest['case_seed'],world_seed=manifest['world_seed'],
        planning_seed=manifest['planning_seed'],price_quote=manifest['price_quote'],
        prior_spend_usd=used,incremental_ceiling_usd=ceiling,combined_ceiling_usd=10,max_calls=240,
        source_sha256={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in sources},
        scope='Three previously observed calibration cases, not fresh confirmatory evidence. '
        'D/F/A share factual memory, supplied rule, low reasoning and selector cap. '
        'F has fixed native PythonPDEVS experiments; A selects experiments. '
        'Model rollouts use supplied fixed_rule_v1, not exact optimal continuation. '
        'Historical high D was collected first; wall clock pauses in all arms. '
        'Compare failure counts, pathwise action regret, realized cost, API cost and wall time. '
        'No building, repair, model-clock anticipation or lifetime claim.')
    if args.resume:
        assert json.loads((args.out/'pilot_protocol.json').read_text())==protocol,'Resume protocol differs'
    else:
        args.out.mkdir(parents=True,exist_ok=False)
        atomic_json(args.out/'pilot_protocol.json',protocol)
        (args.out/'runner_source.py').write_bytes(Path(__file__).read_bytes())
    backend=OpenAIBackend(allow_live=True) if args.live else ScriptedBackend()
    provider=StopOnAccessFailure(args.out/'provider',backend,max_usd=ceiling if args.live else 0,
        prices=manifest['price_quote']['per_million'] if args.live else None,max_calls=240)
    result=run_assignments(args.out,provider,manifest['cases'],config=config,
        world_seed=manifest['world_seed'],planning_seed=manifest['planning_seed'],arms=('D','F','A'))
    result['source_hashes_unchanged']=all(sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in protocol['source_sha256'].items())
    atomic_json(args.out/'summary.json',result)
    print(json.dumps(result,indent=2),flush=True)
    return 2 if result['halt'] else 1 if result['failed_assignments'] or not result['source_hashes_unchanged'] else 0

if __name__=='__main__':
    raise SystemExit(main())
