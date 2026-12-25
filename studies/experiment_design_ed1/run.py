"""Sequential D/F/A harness. Defaults to an offline scripted integration check.

python -m studies.experiment_design_ed1.run --out runs/ed1/mock --cases 3

Live mode requires --live, --max-usd and --prices with a matching model quote.
This CLI does not authorize spending; record user authorization before running it.
"""
import argparse
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import mean
import time

from studies.workshop_b2.reference import advance
from studies.workshop_b2.spec import cost, initial
from .controller import Controller, ControllerConfig, ScriptedBackend, PROMPT_VERSION
from .policy import legal_actions, next_event
from .provider import EpisodeFailure, HaltRun, JournaledProvider, OpenAIBackend, atomic_json
from .service import observation, snapshot_id, validate_snapshot


class Environment:
    """Hidden world draws never enter controller inputs or model experiments."""
    def __init__(self, snapshot, *, world_seed, failure_probability=.3):
        validate_snapshot(snapshot)
        self._state = deepcopy(snapshot)
        self._outcomes = {}
        for job in sorted(snapshot['jobs']):
            raw = sha256(f'ED1-world-v1:{world_seed}:{job}'.encode()).digest()
            self._outcomes[job] = 'fail' if int.from_bytes(raw[:8], 'big') / 2**64 < failure_probability else 'pass'

    @property
    def state(self):
        return deepcopy(self._state)

    def step(self, action):
        before = self.state
        actions = legal_actions(before)
        if action not in actions:
            raise ValueError('illegal actual action')
        state = before
        if actions[action] is not None:
            state = advance(state, actions[action], state['now'], self._outcomes)
        just_committed = deepcopy(state)
        state = advance(state, None, next_event(state), self._outcomes)
        validate_snapshot(state)
        observed_outcomes = {}
        for i, m in enumerate(just_committed['machines']):
            if m['phase'] == 'inspect' and m['inspections'] == 0 and m['end'] == state['now']:
                observed_outcomes[m['job']] = 'fail' if state['machines'][i]['phase'] == 'rework' else 'pass'
        self._state = state
        return {**observation(state), 'committed_action': action,
                'observed_first_inspections': observed_outcomes}


def update_predictions(predictions, before, after, action, new_predictions):
    """Old forecasts expire on intervention; evaluate only unchanged-action spans."""
    for p in predictions:
        if p['status'] == 'pending' and action != 'wait':
            p.update(status='expired_on_intervention', checked_at=before['now'])
    for p in new_predictions:
        predictions.append({**deepcopy(p), 'issued_at': before['now'], 'status': 'pending',
                            'scope': 'until_next_intervention'})
    for p in predictions:
        if p['status'] != 'pending' or p['at'] > after['now']:
            continue
        if p['event'] == 'completion':
            happened = after['done'].get(p['job']) == p['at']
        else:
            was_ready = any(m['job'] == p['job'] and m['phase'] == 'await_inspection' for m in before['machines'])
            ready = any(m['job'] == p['job'] and m['phase'] == 'await_inspection' for m in after['machines'])
            happened = not was_ready and ready and after['now'] == p['at']
        p.update(status='confirmed' if happened else 'missed', checked_at=after['now'])


def run_episode(controller, snapshot, *, assignment_id, world_seed, planning_seed, case_index,
                failure_probability=.3, max_steps=100, checkpoint=None, initial_worksheet=""):
    """Carry factual memory when requested; plant state is fresh per operation."""
    world = Environment(snapshot, world_seed=world_seed, failure_probability=failure_probability)
    worksheet = initial_worksheet
    observations, decisions, steps, predictions = [], [], [], []
    result = {'assignment_id': assignment_id, 'arm': controller.arm, 'status': 'running',
              'decisions': decisions, 'steps': steps, 'prediction_checks': predictions}
    started = time.perf_counter()
    decision_index = 0
    try:
        for step in range(max_steps):
            state = world.state
            if len(state['done']) == len(state['jobs']):
                result['status'] = 'completed'
                break
            actions = list(legal_actions(state))
            selection = None
            if len(actions) == 1:
                action = actions[0]
            else:
                decision_id = f'{assignment_id}/decision-{decision_index}'
                try:
                    selection = controller.decide(state, decision_id=decision_id, planning_seed=planning_seed,
                                                  case_index=case_index, decision_index=decision_index,
                                                  worksheet=worksheet, observations=observations,
                                                  failure_probability=failure_probability)
                finally:
                    if controller.last_record is not None:
                        decisions.append(deepcopy(controller.last_record))
                action, worksheet = selection['action'], selection['worksheet']
                decision_index += 1
            observed = world.step(action)
            update_predictions(predictions, state, world.state, action, selection['predictions'] if selection else [])
            observations.append(observed)
            steps.append({'step': step, 'snapshot_id_before': snapshot_id(state), 'action': action,
                          'forced': len(actions) == 1, 'observation': observed})
            if checkpoint:
                atomic_json(checkpoint, result)
        else:
            result.update(status='failed', error='step_limit')
        if len(world.state['done']) == len(world.state['jobs']):
            result['status'] = 'completed'
    except EpisodeFailure as exc:
        result.update(status='failed', error=str(exc))
    except HaltRun as exc:
        result.update(status='paused', error_type=type(exc).__name__, error=str(exc))
        raise
    finally:
        state = world.state
        result.update(final_state=state, final_worksheet=worksheet, accrued_cost=cost(state),
                      terminal_cost=cost(state) if result['status'] == 'completed' else None,
                      episode_wall_seconds=time.perf_counter() - started)
        if result['status'] == 'completed':
            for p in predictions:
                if p['status'] == 'pending':
                    p.update(status='expired_at_episode_end', checked_at=state['now'])
        if checkpoint:
            atomic_json(checkpoint, result)
    return result


def cases(seed, count):
    # Reuse the B2 generator only in the host, never pass its solver or seeds to
    # the controller. Parameter ranges remain the existing workshop's ranges.
    from studies.workshop_b2_use.b2_use import gen_case
    names = dict(r='release', s='setup', p='process', q='inspect', w2='rework', d='due', w='weight')
    return [initial({chr(65 + j): {names[k]: v if k == 'w' else v / 2 for k, v in job.items()}
                     for j, job in enumerate(gen_case(seed + i, 5))}) for i in range(count)]


def run_assignments(out, provider, snapshots, *, config=None, world_seed=8400000, planning_seed=9500000,
                    arms=('D', 'F', 'A')):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    config = config or ControllerConfig()
    source_dir = Path(__file__).resolve().parent
    manifest = {'protocol': 'ED1-integration-v1', 'prompt_version': PROMPT_VERSION,
                'controller_config': asdict(config), 'world_seed_start_PRIVATE': world_seed,
                'planning_seed_start_PRIVATE': planning_seed, 'snapshots': snapshots, 'arms': list(arms),
                'backend': provider.backend.name, 'python': platform.python_version(),
                'source_sha256': {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(source_dir.glob('*.py'))}}
    manifest_path = out / 'manifest.json'
    if manifest_path.exists() and json.loads(manifest_path.read_text()) != manifest:
        raise HaltRun('run manifest differs; use a new output directory for changed code or assignments')
    atomic_json(manifest_path, manifest)
    results = []
    stop = None
    try:
        for i, snapshot in enumerate(snapshots):
            for arm in arms:
                assignment_id = f'case-{i}/{arm}'
                path = out / f'case-{i}-{arm}.json'
                if path.exists():
                    existing = json.loads(path.read_text())
                    if existing['status'] in ('completed', 'failed'):
                        results.append(existing)
                        continue
                controller = Controller(provider, arm, config)
                result = run_episode(controller, snapshot, assignment_id=assignment_id,
                                     world_seed=world_seed + i, planning_seed=planning_seed + i,
                                     case_index=i, checkpoint=path)
                results.append(result)
    except HaltRun as exc:
        stop = {'type': type(exc).__name__, 'reason': str(exc)}
    summary = {'kind': 'live_development_run' if provider.backend.live else 'scripted_integration_only',
               'planned_assignments': len(snapshots) * len(arms), 'terminal_assignments': len(results),
               'completed_assignments': sum(r['status'] == 'completed' for r in results),
               'failed_assignments': sum(r['status'] == 'failed' for r in results), 'halt': stop,
               'provider': provider.accounting(), 'arms': {}}
    for arm in arms:
        selected = [r for r in results if r['arm'] == arm]
        complete = [r for r in selected if r['status'] == 'completed']
        calls = [r for r in provider.records() if r['call_id'].split('/')[1] == arm]
        summary['arms'][arm] = {'assigned': len(snapshots), 'completed': len(complete),
                                'failed': sum(r['status'] == 'failed' for r in selected),
                                'mean_cost_completed_only': mean(r['terminal_cost'] for r in complete) if complete else None,
                                'nontrivial_decisions': sum(len(r['decisions']) for r in selected),
                                'model_transitions': sum(d.get('model_work', 0) for r in selected for d in r['decisions']),
                                'designer_calls': sum(r['request']['role'] == 'designer' for r in calls),
                                'selector_calls': sum(r['request']['role'] == 'selector' for r in calls),
                                'known_api_usd': sum(r.get('estimated_usd') or 0 for r in calls),
                                'unknown_usage_reserved_usd': sum(r['reservation_usd'] for r in calls if r.get('estimated_usd') is None)}
    atomic_json(out / 'summary.json', summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--cases', type=int, default=3)
    parser.add_argument('--case-seed', type=int, default=6300000)
    parser.add_argument('--world-seed', type=int, default=8400000)
    parser.add_argument('--planning-seed', type=int, default=9500000)
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--max-usd', type=float)
    parser.add_argument('--prices', type=Path, help='JSON with model, checked_on and per_million input/cached_input/output')
    args = parser.parse_args()
    if args.cases <= 0:
        parser.error('--cases must be positive')
    config = ControllerConfig()
    if args.live:
        if args.max_usd is None or args.max_usd <= 0 or args.prices is None:
            parser.error('live mode requires --max-usd and --prices; record ED1 spending authorization first')
        quote = json.loads(args.prices.read_text())
        if quote.get('model') != config.model or not quote.get('checked_on'):
            parser.error('price quote must identify the configured model and checked_on date')
        quote_path = args.out / 'price_quote.json'
        if quote_path.exists() and json.loads(quote_path.read_text()) != quote:
            parser.error('price quote changed; use a new run directory for the amendment')
        atomic_json(quote_path, quote)
        backend = OpenAIBackend(allow_live=True)
        prices = quote['per_million']
    else:
        if args.max_usd is not None or args.prices is not None:
            parser.error('spending/prices flags require --live')
        backend, prices = ScriptedBackend(), None
    provider = JournaledProvider(args.out / 'provider', backend, max_usd=args.max_usd or 0, prices=prices)
    summary = run_assignments(args.out, provider, cases(args.case_seed, args.cases), config=config,
                              world_seed=args.world_seed, planning_seed=args.planning_seed)
    print(json.dumps(summary, indent=2))
    return 2 if summary['halt'] else (1 if summary['failed_assignments'] else 0)


if __name__ == '__main__':
    raise SystemExit(main())
