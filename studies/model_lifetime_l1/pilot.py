"""Bounded, resumable one-lineage build/reuse development pilot.

Stages: build writes source WITHOUT executing it; after external source review,
admit writes a hash-bound admission; operate runs paired D/S/B operations.
No hidden diagnostics or oracle values are supplied to builder or selectors.
"""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from studies.experiment_design_ed1.controller import Controller, ControllerConfig, ScriptedBackend
from studies.experiment_design_ed1.provider import (Call, EpisodeFailure, HaltRun, JournaledProvider,
                                                  OpenAIBackend, Reply, atomic_json, canonical)
from studies.experiment_design_ed1.run import cases, run_episode
from studies.workshop_b2 import reference, oracle
from studies.workshop_b2.validation import public_cases
from .lifecycle import admit, ReusableModel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODEL = 'gpt-5.4-2026-03-05'


class FixtureBackend(ScriptedBackend):
    name = 'l1_fixture_supplied_source_not_llm'

    def submit(self, call):
        if call.role == 'builder':
            self.submissions += 1
            return Reply(f'resp_mock_build_{self.submissions}', 'completed',
                         canonical({'source': Path(reference.__file__).read_text()}))
        return super().submit(call)


def freeze(out, *, live, operations=3, max_usd=10):
    out = Path(out)
    files = [*HERE.glob('*.py'), *HERE.glob('*.md'),
             *(ROOT/'studies/experiment_design_ed1').glob('*.py'),
             *(ROOT/'studies/workshop_b2').glob('*.py'), ROOT/'ED1_EXPERIMENT_CONTRACT.schema.json']
    manifest = {'kind': 'live_development' if live else 'offline_fixture', 'operations': operations,
                'max_usd': max_usd if live else 0, 'max_calls': 160, 'max_build_attempts': 3,
                'builder_model': MODEL, 'builder_reasoning': 'medium', 'builder_tokens': 32768,
                'controller_config': asdict(ControllerConfig()), 'case_seed': 7700000,
                'world_seed': 8700000, 'planning_seed': 9800000,
                'source_sha256': {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}}
    path = out/'manifest.json'
    if path.exists() and json.loads(path.read_text()) != manifest:
        raise HaltRun('frozen run configuration or source changed')
    atomic_json(path, manifest)
    return manifest


def provider_for(out, manifest, prices=None):
    if manifest['kind'] == 'live_development':
        if not os.environ.get('OPENAI_API_KEY'):
            raise HaltRun('OPENAI_API_KEY is not configured')
        if not prices or prices.get('model') != MODEL or not prices.get('checked_on'):
            raise HaltRun('matching dated price quote required')
        quote = Path(out)/'price_quote.json'
        if quote.exists() and json.loads(quote.read_text()) != prices:
            raise HaltRun('price quote changed')
        atomic_json(quote, prices)
        backend = OpenAIBackend(allow_live=True)
    else:
        backend = FixtureBackend()
    return JournaledProvider(Path(out)/'provider', backend, max_usd=manifest['max_usd'],
                             prices=prices['per_million'] if backend.live else None,
                             max_calls=manifest['max_calls'])


def build(out, provider, manifest):
    """Never executes generated source; a separate explicit review is mandatory."""
    out = Path(out)
    existing = sorted(out.glob('build-*/build.json'))
    if existing:
        last = json.loads(existing[-1].read_text())
        if last['status'] == 'awaiting_source_review':
            return last
        admission = existing[-1].parent/'artifact/admission.json'
        if admission.exists() and json.loads(admission.read_text())['status'] == 'admitted':
            return {'status': 'already_admitted', 'attempt': last['attempt']}
    attempt = len(existing)
    if attempt >= manifest['max_build_attempts']:
        raise HaltRun('construction attempt limit reached')
    feedback = []
    for previous in existing:
        folder = previous.parent
        record = json.loads(previous.read_text())
        assessment = folder/'artifact/admission.json'
        review = folder/'review.json'
        feedback.append({'attempt': record['attempt'], 'status': record['status'],
                         'source': (folder/'candidate.py').read_text() if (folder/'candidate.py').exists() else None,
                         'assessment': json.loads(assessment.read_text()) if assessment.exists() else None,
                         'review': json.loads(review.read_text()) if review.exists() else None})
    examples = [{'name': n, 'state': s, 'action': a, 'until': t, 'outcomes': o,
                 'expected': 'ValueError' if reject else oracle.advance(s, a, t, o)}
                for n, s, a, t, o, reject in public_cases()]
    system = ((ROOT/'studies/workshop_b2/public_contract.md').read_text() + '\n\n' +
              (HERE/'builder_contract.md').read_text() +
              '\nReturn JSON with exactly one key, source, containing the standalone module. No private reasoning.')
    call = Call('builder', MODEL, manifest['builder_reasoning'], manifest['builder_tokens'], system,
                {'response_format': 'JSON object', 'public_examples': examples, 'prior_attempts': feedback,
                 'task': 'Build the reusable Workshop class. Do not specialize to one operation.'})
    folder = out/f'build-{attempt}'
    folder.mkdir(exist_ok=True)
    record = {'attempt': attempt, 'call_id': f'build/{attempt}', 'status': 'started'}
    try:
        value = provider.complete(record['call_id'], call)
        if (not isinstance(value, dict) or set(value) != {'source'} or
                not isinstance(value['source'], str) or not 0 < len(value['source']) <= 100000):
            raise EpisodeFailure('invalid_source_contract')
        source = folder/'candidate.py'
        source.write_text(value['source'], encoding='utf-8', newline='\n')
        record.update(status='awaiting_source_review', source_sha256=sha256(source.read_bytes()).hexdigest())
    except EpisodeFailure as exc:
        record.update(status='failed', error=str(exc))
    # Pending/uncertain submissions deliberately do not consume another attempt.
    atomic_json(folder/'build.json', record)
    return record


def review_and_admit(out, attempt, review, *, live):
    folder = Path(out)/f'build-{attempt}'
    record = json.loads((folder/'build.json').read_text())
    if record['status'] != 'awaiting_source_review':
        raise HaltRun('attempt is not awaiting review')
    source = folder/'candidate.py'
    if review.get('source_sha256') != sha256(source.read_bytes()).hexdigest():
        raise HaltRun('review does not match source')
    if review.get('safe_to_execute') is not True:
        record.update(status='source_review_rejected')
        atomic_json(folder/'review.json', review)
        atomic_json(folder/'build.json', record)
        return record
    atomic_json(folder/'review.json', review)
    report = admit(source, folder/'artifact', origin='llm_built' if live else 'supplied',
                   source_review=review, trusted_code=True, build_receipt=record['call_id'] if live else None)
    record['status'] = 'admitted' if report['status'] == 'admitted' else 'behaviorally_rejected'
    atomic_json(folder/'build.json', record)
    return report


def operate(out, provider, manifest):
    out = Path(out)
    artifacts = [p for p in sorted(out.glob('build-*/artifact/admission.json'))
                 if json.loads(p.read_text())['status'] == 'admitted']
    if len(artifacts) != 1:
        raise HaltRun('exactly one admitted build is required')
    model = ReusableModel(artifacts[0].parent, trusted_code=True)
    snapshots = cases(manifest['case_seed'], manifest['operations'])
    memory = {a: '' for a in ('D', 'S', 'B')}
    episodes = []
    for i, snapshot in enumerate(snapshots):
        # Rotate execution order; world/planning seeds stay paired across arms.
        order = ('D', 'S', 'B')
        order = order[i % 3:] + order[:i % 3]
        for arm in order:
            path = out/f'operation-{i+1}-{arm}.json'
            if path.exists() and json.loads(path.read_text())['status'] in ('completed', 'failed'):
                result = json.loads(path.read_text())
            else:
                kwargs = {'service_factory': model.service} if arm == 'B' else {}
                controller = Controller(provider, 'D' if arm == 'D' else 'F',
                                        ControllerConfig(**manifest['controller_config']), **kwargs)
                result = run_episode(controller, snapshot, assignment_id=f'operation-{i+1}/{arm}',
                                     world_seed=manifest['world_seed']+i, planning_seed=manifest['planning_seed']+i,
                                     case_index=i, initial_worksheet=memory[arm], checkpoint=path)
            memory[arm] = result['final_worksheet']
            episodes.append({'operation': i+1, 'arm': arm, 'status': result['status'],
                             'task_cost': result['terminal_cost'], 'decisions': len(result['decisions'])})
            summary = {'kind': manifest['kind'], 'assigned_operations': manifest['operations']*3,
                       'artifact_sha256': model.model_hash, 'episodes': episodes,
                       'provider': provider.accounting(), 'construction_reused': True}
            atomic_json(out/'summary.json', summary)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', choices=['build', 'admit', 'operate'])
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--live', action='store_true')
    p.add_argument('--prices', type=Path)
    p.add_argument('--max-usd', type=float, default=10)
    p.add_argument('--operations', type=int, default=3)
    p.add_argument('--attempt', type=int, default=0)
    p.add_argument('--review', type=Path)
    args = p.parse_args()
    if not 1 <= args.operations <= 3 or not 0 < args.max_usd <= 10:
        p.error('this development pilot permits 1-3 operations and at most USD 10')
    if args.live and args.stage != 'admit' and not os.environ.get('OPENAI_API_KEY'):
        p.error('OPENAI_API_KEY is not configured; no API calls made')
    manifest = freeze(args.out, live=args.live, operations=args.operations, max_usd=args.max_usd)
    if args.stage == 'admit':
        if not args.review: p.error('--review required')
        result = review_and_admit(args.out, args.attempt, json.loads(args.review.read_text()), live=args.live)
    else:
        quote = json.loads(args.prices.read_text()) if args.prices else None
        provider = provider_for(args.out, manifest, quote)
        result = build(args.out, provider, manifest) if args.stage == 'build' else operate(args.out, provider, manifest)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
