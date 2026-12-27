"""Run one depot agent. Offline by default; --live needs a key and a cap.

  python -m studies.depot_agent.run --scripted --condition workload --out runs/depot/s1
  python -m studies.depot_agent.run --live --arm constitution --condition no_change \
      --weeks 12 --cap-usd 5 --out runs/depot/live-1

Set ANTHROPIC_API_KEY or OPENAI_API_KEY in the shell first. Never put a key in a
command, a file in this repository or a chat.

A stopped live run continues with --resume: recorded responses are replayed,
not bought again. Outputs under runs/ may contain full model transcripts.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from studies.depot0.sandbox import preflight
from . import references
from .native_depot import CONDITIONS, PRICES
from .llm import MODELS, live_client
from .direct import run_direct
from .episode import Settings, run_episode
from .evidence import ARMS
from .reference_agent import ScriptedClient

HERE = Path(__file__).parent


def fingerprint():
    files = [*sorted(HERE.glob('*.py')), HERE.parent / 'depot0/sandbox.py', HERE.parent / 'depot0/worker_bootstrap.py',
             *(HERE.parent / 'depot2_rebuild' / n for n in ('world.py', 'independent.py', 'planner.py', 'baselines.py', 'novelty.py')),
             *(HERE.parent / 'depot2_confirmatory' / n for n in ('design.py', 'policies.py'))]
    return {str(p.relative_to(HERE.parent)): sha256(p.read_bytes()).hexdigest() for p in files}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    kind = p.add_mutually_exclusive_group(required=True)
    kind.add_argument('--live', action='store_true'); kind.add_argument('--scripted', action='store_true')
    p.add_argument('--arm', choices=(*ARMS, 'direct'), default='constitution')
    p.add_argument('--condition', choices=CONDITIONS, default='no_change')
    p.add_argument('--prices', choices=tuple(PRICES), default='original')
    p.add_argument('--seed', type=int, default=1); p.add_argument('--future', type=int); p.add_argument('--weeks', type=int, default=104)
    p.add_argument('--model', choices=tuple(MODELS), default='claude-opus-5-6')
    p.add_argument('--effort', choices=('low', 'medium', 'high', 'xhigh', 'max'), default='high')
    p.add_argument('--cap-usd', type=float); p.add_argument('--resume', action='store_true')
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args(argv)
    if a.live and not (a.cap_usd and a.cap_usd > 0):
        p.error('--live needs --cap-usd')
    if a.scripted and a.arm == 'direct':
        p.error('the direct agent has no scripted version')
    if not preflight()['passed']:
        raise SystemExit('The isolated worker is not available here (needs Linux, bubblewrap, /usr/bin/python3.13).')
    manifest = dict(live=a.live, arm=a.arm, condition=a.condition, prices=a.prices, seed=a.seed,
                    future=a.seed if a.future is None else a.future, weeks=a.weeks,
                    model=a.model if a.live else 'scripted', effort=a.effort, cap_usd=a.cap_usd,
                    world='rebuilt native Depot-2 (studies/depot2_rebuild)', sources=fingerprint(),
                    commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=HERE, text=True).strip())
    path = a.out / 'manifest.json'
    if a.resume:
        saved = json.loads(path.read_text())
        changed = [k for k in manifest if k not in ('cap_usd', 'commit') and saved[k] != manifest[k]]
        if changed:
            raise SystemExit('cannot resume, changed: ' + ', '.join(changed))
    else:
        a.out.mkdir(parents=True, exist_ok=False)
        path.write_text(json.dumps(manifest, indent=2))
    client = live_client(a.out / 'journal.jsonl', model=a.model, effort=a.effort, cap_usd=a.cap_usd,
                          resume=a.resume) if a.live else ScriptedClient(prices=a.prices)

    def progress(week, weeks, callbacks):
        if (week + 1) % 13 == 0:
            print(f"week {week + 1}: ${sum(w['cost'] for w in weeks):,.0f}, call-backs {len(callbacks)}, "
                  f"API ${client.accounting()['usd']:.2f}", flush=True)
    if a.arm == 'direct':
        result = run_direct(client, condition=a.condition, seed=a.seed, future=a.future, prices=a.prices, weeks=a.weeks, progress=progress)
    else:
        result = run_episode(client, a.arm, condition=a.condition, seed=a.seed, future=a.future, prices=a.prices,
                             settings=Settings(weeks=a.weeks), progress=progress)
    result['references'] = references.compare(condition=a.condition, seed=a.seed, future=a.future, prices=a.prices,
                                              weeks=len(result['weeks']))
    (a.out / 'result.json').write_text(json.dumps(result, indent=1))
    print(json.dumps({k: result[k] for k in ('status', 'total_cost', 'references', 'fallback_weeks', 'callbacks', 'api')}, indent=1))


if __name__ == '__main__':
    main()
