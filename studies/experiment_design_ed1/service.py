"""Snapshot-bound, budgeted experiment service using native PythonPDEVS.

The service accepts no actual-world outcome stream and imports no oracle or
solver. Each simulator invocation restores a copy; all phase changes and action
commits execute inside Workshop.intTransition. This is a local research API,
not a sandbox for untrusted code. It has no network/LLM client.
"""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from math import isfinite, prod
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter, process_time

from jsonschema import Draft202012Validator
from pypdevs.simulator import Simulator

from studies.workshop_b2.reference import Workshop
from studies.workshop_b2.spec import check, cost
from .policy import fixed_rule, legal_actions, next_event

MODEL_VERSION = 'workshop-b2-pypdevs-2.4.2-ed1-v1'
SCHEMA = json.loads((Path(__file__).resolve().parents[2] / 'ED1_EXPERIMENT_CONTRACT.schema.json').read_text())
VALIDATOR = Draft202012Validator(SCHEMA)


def snapshot_id(state):
    return sha256(json.dumps(state, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def validate_snapshot(state):
    if set(state) != {'now', 'jobs', 'done', 'machines'}:
        raise ValueError('snapshot must contain public plant state only')
    check(state)
    jobs = state['jobs']
    if not jobs or not set(jobs) <= set('ABCDE'):
        raise ValueError('ED1 v1 supports one to five jobs named A through E')
    if not isfinite(state['now']) or state['now'] < 0:
        raise ValueError('invalid clock')
    for p in jobs.values():
        if set(p) != {'release', 'setup', 'process', 'inspect', 'rework', 'due', 'weight'}:
            raise ValueError('unknown job fields')
        for key in ('release', 'setup', 'process', 'inspect', 'rework', 'due', 'weight'):
            x = p[key]
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x):
                raise ValueError('job values must be finite numbers')
            if x < 0 or (key in ('setup', 'process', 'inspect', 'rework') and x == 0):
                raise ValueError('durations must be positive; other job values nonnegative')
    for m in state['machines']:
        if set(m) != {'job', 'phase', 'end', 'inspections'}:
            raise ValueError('unknown machine fields')
        if m['inspections'] not in (0, 1):
            raise ValueError('invalid first-inspection history')
        if m['end'] is not None and not isfinite(m['end']):
            raise ValueError('invalid commitment deadline')
        if m['phase'] == 'rework' and m['inspections'] != 1:
            raise ValueError('rework requires observed failure')
        if m['phase'] in ('idle', 'setup', 'process') and m['inspections'] != 0:
            raise ValueError('invalid phase/history combination')
    if any(not isfinite(t) for t in state['done'].values()):
        raise ValueError('invalid completion time')


@dataclass
class WorkBudget:
    limit: int
    used: int = 0
    simulator_calls: int = 0

    @property
    def remaining(self):
        return self.limit - self.used


def observation(state):
    """Dated public state view, never latent inspection draws."""
    return {
        'time': state['now'],
        'machines': deepcopy(state['machines']),
        'technician_busy': any(m['phase'] in ('setup', 'inspect') for m in state['machines']),
        'ready_for_inspection': [m['job'] for m in state['machines'] if m['phase'] == 'await_inspection'],
        'job_completion_times': deepcopy(state['done']),
    }


class MeteredTransitions:
    def __init__(self, snapshot, action, until, outcomes, budget, trace):
        super().__init__(snapshot, action, until, outcomes)
        self.budget = budget
        self.trace = trace

    def intTransition(self):
        # The simulator termination predicate stops at the budget boundary.
        # This guard is defensive: no transition may execute without a credit.
        if self.budget.remaining <= 0:
            raise RuntimeError('transition budget overrun')
        before = deepcopy(self.state['plant'])
        pending = deepcopy(self.state['pending'])
        self.budget.used += 1
        result = super().intTransition()
        after = result['plant']
        check(after)
        if self.trace is not None:
            kind = 'action_commit' if pending is not None else (
                'event' if after['now'] > before['now'] else 'observation_barrier')
            self.trace.append({'kind': kind, 'action': pending, **observation(after)})
        return result


class MeteredWorkshop(MeteredTransitions, Workshop):
    pass


def native_advance(state, action, until, outcomes, budget, trace=None, *, workshop_class=Workshop):
    """Stop inside native execution at completion OR the logical-work cap."""
    if not budget.remaining:
        return deepcopy(state), False
    model_class = MeteredWorkshop if workshop_class is Workshop else type(
        "MeteredCandidate", (MeteredTransitions, workshop_class), {})
    root = model_class(state, action, until, outcomes, budget, trace)
    simulator = Simulator(root)
    simulator.setClassicDEVS(False)
    simulator.loglevel = None
    simulator.setTerminationCondition(lambda clock, model: model.state['finished'] or budget.remaining == 0)
    budget.simulator_calls += 1
    simulator.simulate()
    return deepcopy(root.state['plant']), root.state['finished']


def rollout(snapshot, root_action, outcomes, failure_probability, horizon, budget, outputs, *, advance_fn=native_advance):
    state = deepcopy(snapshot)
    trace = [] if 'event_trace' in outputs else None
    action = root_action
    epochs = 0
    start_used, start_calls = budget.used, budget.simulator_calls
    reason = 'budget'
    root_committed = False
    while budget.remaining:
        native_action = legal_actions(state)[action]
        if native_action is not None:
            state, barrier_complete = advance_fn(state, native_action, state['now'], outcomes, budget, trace)
            root_committed = True
            if not barrier_complete:
                break
        at = next_event(state)
        if at is None:
            raise RuntimeError('nonterminal rollout has no next event')
        if not budget.remaining:
            break
        state, _ = advance_fn(state, None, at, outcomes, budget, trace)
        root_committed = True
        epochs += 1
        if len(state['done']) == len(state['jobs']):
            reason = 'completed'
            break
        if horizon['kind'] == 'events' and epochs >= horizon['event_epochs']:
            reason = 'horizon'
            break
        action = fixed_rule(state, failure_probability)
    terminal = len(state['done']) == len(state['jobs'])
    result = {
        'root_action': root_action,
        'root_committed': root_committed,
        'status': 'completed' if terminal else ('not_started' if budget.used == start_used else 'truncated'),
        'stop_reason': 'completed' if terminal else reason,
        'event_epochs': epochs,
        'transitions': budget.used - start_used,
        'simulator_calls': budget.simulator_calls - start_calls,
        'accrued_cost': cost(state),
        'terminal_cost': cost(state) if terminal else None,
        'end_snapshot': state,
        'remaining_commitments': [deepcopy(m) for m in state['machines'] if m['job'] is not None],
        'unfinished_jobs': sorted(set(state['jobs']) - set(state['done'])),
    }
    view = observation(state)
    if trace is not None:
        result['event_trace'] = trace
    if 'job_completion_times' in outputs:
        result['job_completion_times'] = view['job_completion_times']
    if 'resource_occupancy' in outputs:
        result['resource_occupancy'] = {k: view[k] for k in ('time', 'machines', 'technician_busy')}
    if 'readiness' in outputs:
        result['readiness'] = {'time': state['now'], 'ready_for_inspection': view['ready_for_inspection'],
                               'legal_actions': list(legal_actions(state))}
    return result


def summarize(paths, roots):
    summaries = {}
    for root in roots:
        selected = [p for p in paths if p['root_action'] == root]
        costs = [p['terminal_cost'] for p in selected if p['status'] == 'completed']
        full = len(costs) == len(selected)
        summaries[root] = {
            'requested': len(selected), 'completed': len(costs),
            'truncated': sum(p['status'] == 'truncated' for p in selected),
            'not_started': sum(p['status'] == 'not_started' for p in selected),
            # A complete-only mean can be biased by budget-dependent censoring.
            'completed_subset_mean': mean(costs) if costs else None,
            'mean_terminal_cost': mean(costs) if costs and full else None,
            'sample_sd': stdev(costs) if len(costs) > 1 and full else None,
            'all_requested_paths_completed': full,
        }
    return summaries


class ExperimentService:
    """One decision's private planning stream, immutable snapshot and work cap.

    Query IDs are single use. All submissions, including invalid ones, consume
    a round. Results are copied on return. invalidate() closes this snapshot's
    service after the real operation changes; historical ledger entries remain.
    """
    def __init__(self, snapshot, *, planning_seed, failure_probability=0.3, work_limit=512, max_rounds=3,
                 advance_fn=native_advance, model_version=MODEL_VERSION):
        validate_snapshot(snapshot)
        if not 0 <= failure_probability <= 1 or not isfinite(failure_probability):
            raise ValueError('invalid failure probability')
        if type(work_limit) is not int or work_limit < 0 or type(max_rounds) is not int or max_rounds <= 0:
            raise ValueError('invalid budget')
        if type(planning_seed) is not int:
            raise ValueError('planning seed must be a harness-owned integer')
        self._snapshot = deepcopy(snapshot)
        self.snapshot_id = snapshot_id(snapshot)
        self.model_version = model_version
        self._advance = advance_fn
        self.failure_probability = failure_probability
        self._seed = planning_seed
        self._stream_id = sha256(f'ED1:{planning_seed}:{self.snapshot_id}:{failure_probability}'.encode()).hexdigest()[:16]
        self.budget = WorkBudget(work_limit)
        self.max_rounds = max_rounds
        self.rounds = 0
        self._ids = set()
        self._ledger = []
        self._active = True

    @property
    def snapshot(self):
        return deepcopy(self._snapshot)

    @property
    def ledger(self):
        return deepcopy(self._ledger)

    def invalidate(self):
        self._active = False
        for entry in self._ledger:
            entry['stale'] = True

    def _outcomes(self, replication, conditions):
        # Index-addressed draws preserve CRN across roots, rounds and conditions.
        # This seed never comes from the actual environment's outcome stream.
        values = {}
        for job in sorted(self._snapshot['jobs']):
            raw = sha256(f'ED1-planning-v1:{self._seed}:{self.snapshot_id}:{replication}:{job}'.encode()).digest()
            u = int.from_bytes(raw[:8], 'big') / 2**64
            values[job] = 'fail' if u < self.failure_probability else 'pass'
        values.update(conditions)
        for m in self._snapshot['machines']:
            if m['inspections']:
                values[m['job']] = 'fail'
        return values

    def _validate(self, request):
        if not self._active:
            return 'stale_snapshot'
        if self.rounds > self.max_rounds:
            return 'round_limit'
        if next(VALIDATOR.iter_errors(request), None) is not None:
            return 'invalid_contract'
        if request['snapshot_id'] != self.snapshot_id:
            return 'stale_snapshot'
        if request['model_version'] != self.model_version:
            return 'model_version_mismatch'
        if request['query_id'] in self._ids:
            return 'duplicate_query_id'
        if not set(request['root_actions']) <= set(legal_actions(self._snapshot)):
            return 'illegal_root_action'
        seen = set()
        resolved = set(self._snapshot['done']) | {m['job'] for m in self._snapshot['machines'] if m['inspections']}
        for condition in request['conditions']:
            job = condition['job']
            if job not in self._snapshot['jobs']:
                return 'unknown_condition_job'
            if job in seen:
                return 'duplicate_or_contradictory_condition'
            if job in resolved:
                return 'condition_overwrites_observation'
            seen.add(job)
        mass = prod(self.failure_probability if c['first_inspection'] == 'fail' else 1 - self.failure_probability
                    for c in request['conditions'])
        if mass == 0:
            return 'zero_probability_condition'
        if self.budget.remaining == 0:
            return 'work_budget_exhausted'
        return None

    def submit(self, request):
        request = deepcopy(request)
        self.rounds += 1
        error = self._validate(request)
        entry = {'round': self.rounds, 'request': request, 'stale': not self._active}
        if error:
            response = {'status': 'rejected', 'error': error, 'rounds_remaining': max(0, self.max_rounds - self.rounds),
                        'work_remaining': self.budget.remaining}
        else:
            self._ids.add(request['query_id'])
            start_work, start_calls = self.budget.used, self.budget.simulator_calls
            wall, cpu = perf_counter(), process_time()
            conditions = {c['job']: c['first_inspection'] for c in request['conditions']}
            paths = []
            for r in range(request['replications']):
                outcomes = self._outcomes(r, conditions)
                for action in request['root_actions']:
                    path = rollout(self._snapshot, action, outcomes, self.failure_probability,
                                   request['horizon'], self.budget, request['outputs'], advance_fn=self._advance)
                    path['planning_replication_id'] = f'{self._stream_id}:r{r}'
                    paths.append(path)
            complete_sets = [{p['planning_replication_id'] for p in paths
                              if p['root_action'] == a and p['status'] == 'completed'} for a in request['root_actions']]
            paired = sorted(set.intersection(*complete_sets))
            response = {
                'status': 'ok', 'query_id': request['query_id'], 'snapshot_id': self.snapshot_id,
                'model_version': self.model_version, 'query_type': request['query_type'],
                'conditions': deepcopy(request['conditions']), 'continuation_policy': request['continuation_policy'],
                'horizon': deepcopy(request['horizon']),
                'failure_probability': self.failure_probability,
                'condition_probability': prod(self.failure_probability if v == 'fail' else 1 - self.failure_probability
                                              for v in conditions.values()),
                'sampling_scope': 'conditional' if conditions else 'unconditional',
                'sampling_note': 'Planning samples under fixed_rule_v1; not optimal values. Reused replication IDs are not new independent evidence.',
                'paths': paths, 'summary': summarize(paths, request['root_actions']),
                'paired_complete_replications': paired,
                'work_used': self.budget.used - start_work,
                'simulator_calls': self.budget.simulator_calls - start_calls,
                'work_remaining': self.budget.remaining,
                'rounds_remaining': self.max_rounds - self.rounds,
                'wall_seconds': perf_counter() - wall, 'cpu_seconds': process_time() - cpu,
            }
        entry['response'] = deepcopy(response)
        self._ledger.append(entry)
        return response


def make_request(service, *, query_id='query-1', roots=None, conditions=None, event_epochs=None, replications=1, outputs=None):
    roots = list(legal_actions(service.snapshot)) if roots is None else list(roots)
    return {'query_id': query_id, 'snapshot_id': service.snapshot_id, 'model_version': service.model_version,
            'query_type': 'compare_actions' if len(roots) > 1 else 'scenario_diagnostic',
            'root_actions': roots, 'conditions': conditions or [], 'continuation_policy': 'fixed_rule_v1',
            'horizon': {'kind': 'events', 'event_epochs': event_epochs} if event_epochs is not None else {'kind': 'completion'},
            'replications': replications, 'outputs': outputs or ['cost', 'remaining_commitments']}


def fixed_experiments(service, *, case_index, decision_index, replications=8):
    """F: rotate roots without inspecting values, then one path per root per round."""
    roots = sorted(legal_actions(service.snapshot))
    if not roots:
        raise ValueError('fixed experiments require a nonterminal decision')
    offset = (case_index + decision_index) % len(roots)
    roots = roots[offset:] + roots[:offset]
    return service.submit(make_request(service, query_id='fixed-1', roots=roots, replications=replications))
