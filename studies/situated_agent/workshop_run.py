"""New offline engineering run: supplied computed control on historical case inputs.

This reuses the native workshop and episode driver. It does not reproduce prior
LLM decisions and does not call an LLM. World/planning seeds below are separate
and fixed before these runs; they are not the historical trial's realization.
"""
import argparse
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from studies.experiment_design_ed1.provider import EpisodeFailure, atomic_json
from studies.experiment_design_ed1.run import cases, run_episode
from studies.experiment_design_ed1 import policy, service
from studies.workshop_b2 import oracle
from .adapters import ED1KernelAdapter, L1ModelStoreAdapter, source_hashes
from .decision import ComputedDecider, FixedExperimentDesigner

ROOT = Path(__file__).resolve().parents[2]
WORLD_SEED = 10851000
PLANNING_SEED = 11961000


class ComputedController:
    """Episode-driver bridge. Worksheet content is preserved, not synthesized."""
    def __init__(self, *, model_store=None, replications=8, work_limit=100000):
        self.arm = 'computed_built' if model_store else 'computed_supplied'
        self.model_store, self.work_limit = model_store, work_limit
        self.decider = ComputedDecider(FixedExperimentDesigner(replications), strict=True)
        self.last_record = None

    def decide(self, state, *, decision_id, planning_seed, case_index, decision_index,
               worksheet='', observations=None, failure_probability=.3):
        kernel = ED1KernelAdapter(state, planning_seed=planning_seed,
                                  failure_probability=failure_probability,
                                  work_limit=self.work_limit, model_store=self.model_store)
        self.last_record = {'decision_id': decision_id, 'arm': self.arm, 'status': 'started',
                            'snapshot_id': kernel.snapshot_id, 'model_version': kernel.model_version,
                            'source_hashes': kernel.source_hashes, 'api_calls': 0}
        try:
            chosen = self.decider.decide(state, kernel)
            selected = {'action': chosen.action, 'worksheet': worksheet, 'predictions': []}
            self.last_record.update(status='selected', selection=selected, computed_decision=asdict(chosen))
            return selected
        except Exception as exc:
            self.last_record.update(status='failed', error_type=type(exc).__name__, error=str(exc))
            raise EpisodeFailure('computed_decision_failure: ' + str(exc)) from None
        finally:
            kernel.invalidate()
            self.last_record.update(model_work=kernel.budget.used,
                                    native_simulator_calls=kernel.budget.simulator_calls,
                                    experiments=kernel.ledger)


def verify_actual_trace(initial, episode):
    """Independent calendar check uses only outcomes revealed by recorded steps."""
    before = deepcopy(initial); outcomes = {}
    for step in episode['steps']:
        if service.snapshot_id(before) != step['snapshot_id_before']:
            raise AssertionError('recorded state identity mismatch')
        actions = policy.legal_actions(before)
        if step['action'] not in actions:
            raise AssertionError('illegal chosen action')
        observed = step['observation']
        outcomes.update(observed['observed_first_inspections'])
        expected = oracle.advance(before, actions[step['action']], observed['time'], outcomes)
        actual = {'now': observed['time'], 'jobs': deepcopy(initial['jobs']),
                  'done': deepcopy(observed['job_completion_times']), 'machines': deepcopy(observed['machines'])}
        if expected != actual:
            raise AssertionError('native trace differs from independent calendar')
        before = actual
    return len(episode['steps'])


def recorded_initial_cases():
    ed1 = json.loads((ROOT/'results/ed1/live/development_freeze.json').read_text())['snapshots']
    return [('ED1', i, state) for i, state in enumerate(ed1)] + [
        ('L1', i, state) for i, state in enumerate(cases(7700000, 3))]


def run(out, *, include_built=True):
    out = Path(out); out.mkdir(parents=True, exist_ok=False)
    inputs = recorded_initial_cases()
    stores = {'supplied': None}
    artifact_hash = None
    if include_built:
        source = ROOT/'results/l1/live-001/built_model.py'
        admission = json.loads((ROOT/'results/l1/live-001/admission.json').read_text())
        report = L1ModelStoreAdapter.admit(source, out/'reused_l1_artifact', origin='supplied',
                                          source_review=admission['source_review'], trusted_code=True)
        if report['status'] != 'admitted':
            raise RuntimeError('previously published L1 artifact failed admission')
        stores['built'] = L1ModelStoreAdapter(out/'reused_l1_artifact', trusted_code=True)
        artifact_hash = report['source_sha256']
    manifest = {'kind': 'new_offline_engineering_run', 'api_calls': 0, 'world_seed_start': WORLD_SEED,
                'planning_seed_start': PLANNING_SEED, 'replications': 8, 'work_safety_cap': 100000,
                'case_inputs': [{'family': f, 'index': i, 'snapshot': s} for f, i, s in inputs],
                'source_hashes': dict(source_hashes()),
                'runner_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
                'reused_published_l1_artifact_sha256': artifact_hash,
                'note': 'Historical case inputs, new world/planning realizations, computed choices. No new independent model build or fresh LLM trial.'}
    atomic_json(out/'manifest.json', manifest)
    records = []
    for case_index, (family, original_index, snapshot) in enumerate(inputs):
        for model_name, store in stores.items():
            controller = ComputedController(model_store=store)
            path = out/f'case-{case_index}-{model_name}.json'
            episode = run_episode(controller, snapshot, assignment_id=f'case-{case_index}/{model_name}',
                                  world_seed=WORLD_SEED+case_index, planning_seed=PLANNING_SEED+case_index,
                                  case_index=case_index, checkpoint=path)
            checked = verify_actual_trace(snapshot, episode)
            complete = all(d.get('computed_decision', {}).get('status') == 'computed_complete_pairs'
                           for d in episode['decisions'])
            record = {'case': case_index, 'family': family, 'original_index': original_index,
                      'model': model_name, 'status': episode['status'], 'realized_cost': episode['terminal_cost'],
                      'decisions': len(episode['decisions']), 'all_decisions_complete_pairs': complete,
                      'physical_steps_checked': checked,
                      'actions': [s['action'] for s in episode['steps']]}
            records.append(record)
            atomic_json(out/'summary.json', {'kind': manifest['kind'], 'api_calls': 0, 'records': records})
    pairs_equal = True
    if include_built:
        for case_index in range(len(inputs)):
            pair = [r for r in records if r['case'] == case_index]
            pairs_equal &= pair[0]['actions'] == pair[1]['actions'] and pair[0]['realized_cost'] == pair[1]['realized_cost']
    result = {'kind': manifest['kind'], 'api_calls': 0, 'records': records,
              'cases': len(inputs), 'episodes': len(records),
              'completed': sum(r['status'] == 'completed' for r in records),
              'all_decisions_complete_pairs': all(r['all_decisions_complete_pairs'] for r in records),
              'physical_steps_checked': sum(r['physical_steps_checked'] for r in records),
              'supplied_built_actions_and_outcomes_equal': pairs_equal if include_built else None,
              'limitations': ['New engineering run, not a replay of previous LLM choices.',
                              'Clock remains the old event-driven, paused-during-decision harness.',
                              'No causal C2, map, repair or lifetime claim.']}
    atomic_json(out/'summary.json', result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--supplied-only', action='store_true'); args = p.parse_args()
    result = run(args.out, include_built=not args.supplied_only)
    print(json.dumps({k: v for k, v in result.items() if k != 'records'}, indent=2))


if __name__ == '__main__':
    main()
