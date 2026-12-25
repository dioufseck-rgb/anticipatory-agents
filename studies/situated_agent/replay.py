"""Phase-A offline parity checks, with optional archived L1 response replay.

No LLM generation or exact optimizer is called. ED1's 12 recorded initial
snapshots support adapter/direct query parity, not replay of unavailable live
query journals. L1 archived responses are checked only when --l1-run is given.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from studies.experiment_design_ed1 import service
from studies.experiment_design_ed1.run import cases
from .adapters import ED1KernelAdapter, L1ModelStoreAdapter, source_hashes
from .decision import ComputedDecider, FixedExperimentDesigner

ROOT = Path(__file__).resolve().parents[2]


def stable(response):
    value = deepcopy(response)
    value.pop('wall_seconds', None)
    value.pop('cpu_seconds', None)
    return value


def physics(response):
    return [(p['root_action'], p['planning_replication_id'], p['status'],
             p['terminal_cost'], p['end_snapshot']) for p in response['paths']]


def initial_parity(snapshot, seed, *, store=None):
    kernel = ED1KernelAdapter(snapshot, planning_seed=seed, model_store=store)
    direct = (store.model.service(snapshot, planning_seed=seed, work_limit=100000) if store else
              service.ExperimentService(snapshot, planning_seed=seed, work_limit=100000))
    request = FixedExperimentDesigner(8).design(kernel)
    actual = kernel.submit(request)
    expected = direct.submit(request.to_ed1())
    if stable(actual) != stable(expected):
        raise AssertionError('adapter changed ED1 query semantics')
    choice = ComputedDecider(strict=True).select(snapshot, kernel, request, actual)
    return {'snapshot_id': kernel.snapshot_id, 'model_version': kernel.model_version,
            'exact_query_parity': True, 'status': choice.status, 'action': choice.action,
            'complete_paired_futures': len(choice.scenario_ids)}


def replay_archived_l1(folder, store):
    folder = Path(folder)
    manifest = json.loads((folder/'manifest.json').read_text())
    snapshots = cases(manifest['case_seed'], manifest['operations'])
    checked = []
    for i, initial in enumerate(snapshots):
        for arm in ('S', 'B'):
            path = folder/f'operation-{i+1}-{arm}.json'
            if not path.exists():
                raise FileNotFoundError(f'archived episode missing: {path.name}')
            episode = json.loads(path.read_text())
            state = deepcopy(initial)
            by_snapshot = {d['snapshot_id']: d for d in episode['decisions']}
            for step in episode['steps']:
                if service.snapshot_id(state) != step['snapshot_id_before']:
                    raise AssertionError('archived state reconstruction differs')
                if not step['forced']:
                    decision = by_snapshot[step['snapshot_id_before']]
                    kernel = ED1KernelAdapter(state, planning_seed=manifest['planning_seed']+i,
                                              work_limit=manifest['controller_config']['work_limit'],
                                              max_rounds=manifest['controller_config']['max_design_rounds'],
                                              model_store=store if arm == 'B' else None)
                    for query in decision['experiments']:
                        actual = kernel.submit(query['request'])
                        if stable(actual) != stable(query['response']):
                            raise AssertionError(f'archived query mismatch: operation {i+1}/{arm}')
                        checked.append({'operation': i+1, 'arm': arm,
                                        'snapshot_id': kernel.snapshot_id,
                                        'query_id': query['request']['query_id'], 'exact_query_parity': True})
                obs = step['observation']
                state = {'now': obs['time'], 'jobs': deepcopy(initial['jobs']),
                         'done': deepcopy(obs['job_completion_times']), 'machines': deepcopy(obs['machines'])}
    return checked


def run(*, l1_run=None):
    freeze = json.loads((ROOT/'results/ed1/live/development_freeze.json').read_text())
    ed1 = [initial_parity(s, freeze['planning_seed_start_PRIVATE']+i)
           for i, s in enumerate(freeze['snapshots'])]
    artifact = ROOT/'results/l1/live-001/built_model.py'
    archived_admission = json.loads((ROOT/'results/l1/live-001/admission.json').read_text())
    with tempfile.TemporaryDirectory() as tmp:
        report = L1ModelStoreAdapter.admit(artifact, Path(tmp)/'artifact', origin='supplied',
                                          source_review=archived_admission['source_review'], trusted_code=True)
        if (report['status'] != archived_admission['status'] or
                report['source_sha256'] != archived_admission['source_sha256'] or
                report['behavioral'] != archived_admission['behavioral']):
            raise AssertionError('L1 admission result differs')
        store = L1ModelStoreAdapter(Path(tmp)/'artifact', trusted_code=True)
        l1_snapshots = cases(7700000, 3)
        l1 = [initial_parity(s, 9800000+i, store=store) for i, s in enumerate(l1_snapshots)]
        cross = []
        for i, snapshot in enumerate(l1_snapshots):
            supplied = ED1KernelAdapter(snapshot, planning_seed=9800000+i)
            built = store.service(snapshot, planning_seed=9800000+i)
            designer = FixedExperimentDesigner(8)
            left = supplied.submit(designer.design(supplied)); right = built.submit(designer.design(built))
            if physics(left) != physics(right):
                raise AssertionError('equal-future physical predictions differ')
            cross.append({'operation': i+1, 'physical_predictions_equal': True,
                          'paired_futures_per_action': len(left['paired_complete_replications']),
                          'supplied_transitions': left['work_used'], 'built_transitions': right['work_used']})
        archived = replay_archived_l1(l1_run, store) if l1_run is not None else []
        return {'kind': 'phase_a_offline_parity', 'api_calls': 0, 'source_hashes': dict(source_hashes()),
                'ed1_initial_states': ed1, 'l1_initial_states': l1,
                'l1_admission_matches': True, 'l1_artifact_sha256': sha256(artifact.read_bytes()).hexdigest(),
                'l1_equal_future_cross_model_comparison': cross,
                'l1_archived_query_replay': archived,
                'l1_archived_query_replay_status': 'verified' if l1_run is not None else 'not_requested',
                'ed1_archived_live_query_replay_status': 'not_performed_raw_journals_not_loaded',
                'limitations': ['No fresh LLM decisions reproduced or generated.',
                                'Initial-state parity is not a replay of every archived ED1 query.',
                                'Native work counts may differ between equivalent model representations.',
                                'No structural migration or C2 gain established.']}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--l1-run', type=Path)
    p.add_argument('--out', type=Path)
    args = p.parse_args(); result = run(l1_run=args.l1_run)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'api_calls': 0, 'ed1_initial_states': len(result['ed1_initial_states']),
                      'l1_initial_states': len(result['l1_initial_states']),
                      'l1_admission_matches': result['l1_admission_matches'],
                      'l1_archived_queries': len(result['l1_archived_query_replay'])}, indent=2))


if __name__ == '__main__':
    main()
