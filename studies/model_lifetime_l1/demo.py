"""Offline reuse integration check; supplied model and scripted decisions only.

python -m studies.model_lifetime_l1.demo --out runs/l1/offline-001
No API client is created. No claim about LLM construction or performance.
"""
import argparse
import importlib.metadata
import platform
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from studies.experiment_design_ed1.controller import Controller, ScriptedBackend
from studies.experiment_design_ed1.provider import JournaledProvider
from studies.experiment_design_ed1.run import cases, run_episode
from studies.workshop_b2 import reference
from .lifecycle import ReusableModel, admit, write_json
from .accounting import Charge, Ledger


def run(out, count=3):
    if count <= 0:
        raise ValueError('positive operation count required')
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    source = Path(reference.__file__)
    root = Path(__file__).resolve().parents[2]
    files = [*Path(__file__).parent.glob('*.py'),
             *(root/'studies/experiment_design_ed1').glob('*.py'),
             *(root/'studies/workshop_b2').glob('*.py'),
             root/'ED1_EXPERIMENT_CONTRACT.schema.json', root/'L1_MODEL_LIFETIME_PROTOCOL.md']
    write_json(out/'freeze.json', {'kind': 'offline_integration_only',
               'python': platform.python_version(), 'pypdevs': importlib.metadata.version('pypdevs'),
               'source_sha256': {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files},
               'case_seed': 7600000, 'world_seed': 8600000, 'planning_seed': 9700000, 'operations': count})
    report = admit(source, out / 'artifact', origin='supplied', trusted_code=True,
                   source_review={'source_sha256': sha256(source.read_bytes()).hexdigest(),
                                  'transition_derived': True, 'reviewer': 'L1 integration source review',
                                  'notes': 'Actions and phase changes derive in intTransition; constructor copies snapshot; no schedule replay.'})
    if report['status'] != 'admitted':
        raise RuntimeError('supplied reference failed admission')
    started = perf_counter()
    model = ReusableModel(out / 'artifact', trusted_code=True)
    load_seconds = perf_counter() - started
    ledger = Ledger()
    ledger.add(Charge('admit', 'validation', 0, seconds=report['validation_seconds'] + load_seconds))
    provider = JournaledProvider(out / 'provider', ScriptedBackend(), max_usd=0, prices=None)
    controller = Controller(provider, 'F', service_factory=model.service)
    memory = ''
    episodes = []
    for i, state in enumerate(cases(7600000, count)):
        result = run_episode(controller, state, assignment_id=f'operation-{i+1}/F',
                             world_seed=8600000+i, planning_seed=9700000+i, case_index=i,
                             initial_worksheet=memory, checkpoint=out / f'operation-{i+1}.json')
        memory = result['final_worksheet']
        ledger.add(Charge(f'operation-{i+1}', 'decision', i+1, seconds=result['episode_wall_seconds']))
        episodes.append({'operation': i+1, 'status': result['status'], 'task_cost': result['terminal_cost'],
                         'artifact_sha256': model.model_hash, 'decisions': len(result['decisions'])})
    summary = {'kind': 'offline_integration_only', 'origin': 'supplied', 'llm_calls': 0,
               'artifact_loads_for_reuse': model.loads, 'decision_sessions': model.sessions,
               'admissions': 1, 'operations': episodes, 'charges': ledger.records(),
               'cumulative': ledger.cumulative(count),
               'limitations': ['Scripted selector; no LLM build, maintenance, or economic result.',
                               'Admission execution and reuse each import the source once.',
                               'World clock pauses during decisions.']}
    write_json(out / 'summary.json', summary)
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--operations', type=int, default=3)
    args = p.parse_args()
    import json
    print(json.dumps(run(args.out, args.operations), indent=2))


if __name__ == '__main__':
    main()
