"""Verify an extracted release without selecting any new live decisions."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies import navigation_v015, navigation_v016, navigation_v016_baselines


def read(relative):
    return json.loads((ROOT / relative).read_text())


def verify_manifest():
    manifest = read('MANIFEST.json')
    bad = []
    for name, expected in manifest['files'].items():
        p = ROOT / name
        actual = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        if actual != expected:
            bad.append(name)
    if bad:
        raise ValueError('Release manifest differs: ' + repr(bad))
    return {'matched': True, 'files': len(manifest['files']), 'mismatches': []}


def replay_one(item):
    module, row = item
    start = time.monotonic()
    result = subprocess.run([sys.executable, '-m', module, 'replay', '--session', row['session']],
                            cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr + result.stdout)
    data = json.loads(result.stdout)
    if not data['matched']:
        raise ValueError('Native replay mismatch: ' + row['session'])
    return {'session': row['session'], 'elapsed_seconds': round(time.monotonic() - start, 3), 'result': data}


def validate():
    started = datetime.now(timezone.utc).isoformat()
    manifest = verify_manifest()
    freezes = {'v015': navigation_v015.verify_freeze(), 'deterministic': navigation_v016_baselines.verify_freeze(),
               'gap9': navigation_v016.verify('gap9'), 'stakes': navigation_v016.verify('stakes')}
    if not all(v['matched'] for v in freezes.values()):
        raise ValueError('A prospective freeze differs')
    tests = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', '*navigation*.py', '-q'],
                           cwd=ROOT, capture_output=True, text=True)
    if tests.returncode:
        raise ValueError(tests.stdout + tests.stderr)
    count = re.search(r'Ran (\d+) tests', tests.stderr)
    if not count:
        raise ValueError('Navigation test count was not recorded')

    populations = [("studies.navigation_v015", read('runs/v015/study.json')['sessions'])]
    populations += [("studies.navigation_v016", read(f'runs/v016/{study}/study.json')['sessions']) for study in ('gap9', 'stakes')]
    if [len(rows) for _, rows in populations] != [4, 6, 30]:
        raise ValueError('Registered live population changed')
    with ThreadPoolExecutor(max_workers=4) as pool:
        replays = list(pool.map(replay_one, [(module, row) for module, rows in populations for row in rows]))

    gap = read('results/v016/navigation-v0.16-gap9.json')
    stakes = read('results/v016/navigation-v0.16-stakes.json')
    sweep = read('results/v016/navigation-v0.16-fee-gap.json')
    projectors = read('results/v016/navigation-v0.16-projectors.json')
    controls = read('results/v016/navigation-v0.16-stakes-baselines.json')
    if len(sweep['rows']) != 672 or len(projectors['rows']) != 32 or len(controls['rows']) != 110:
        raise ValueError('Deterministic population changed')
    if not stakes['complete_population'] or stakes['summary']['exact_replays'] != 30 or gap['summary']['exact_replays'] != 6:
        raise ValueError('Live aggregate incomplete')
    if any(row['ledger_residual'] != 0 or row['rejected_submissions'] != 0
           for d in (sweep, projectors, controls) for row in d['rows']):
        raise ValueError('A deterministic ledger or rejection differs')
    standalone = ROOT / 'results/v016/navigation-v0.16-report.html'
    if not standalone.exists() or not (ROOT / 'docs/V016_POSTRUN_REVIEW.md').exists():
        raise ValueError('Report or independent review missing')
    presentation = read('validation/v016-inline-presentation.json')
    if presentation['status'] != 'passed' or len(presentation['terminals']) != 40:
        raise ValueError('Presentation validation did not cover the entire population')
    return {'status': 'passed', 'started_utc': started, 'completed_utc': datetime.now(timezone.utc).isoformat(),
            'relocated_root': str(ROOT), 'manifest': manifest, 'source_freezes': freezes,
            'navigation_tests': {'count': int(count.group(1)), 'exit_code': tests.returncode,
                                 'stdout': tests.stdout, 'stderr': tests.stderr},
            'exact_replays': len(replays), 'new_live_exact_replays': 36, 'preserved_v015_exact_replays': 4,
            'replays': replays, 'primary_deterministic_rollouts': 814, 'verification_traces': 14,
            'gap9_summary': gap['summary'], 'stakes_summary': stakes['summary'],
            'presentation': presentation, 'fresh_llm_inference': False,
            'limits': ['Exact replay re-executes retained decisions; it is not an independent stochastic replication.',
                       'Presentation checks execute a minimal DOM; no browser screenshot or font-layout test is claimed.']}


if __name__ == '__main__':
    print(json.dumps(validate(), indent=2, allow_nan=False))
