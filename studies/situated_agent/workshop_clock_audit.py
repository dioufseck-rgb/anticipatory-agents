"""Evaluator-only checks for the autonomous workshop clock integration.

This module receives private outcome draws. It must never be imported by an
operating controller, mapper, or model-experiment service. Physical transitions
are checked against the independent B2 calendar oracle, not the DEVS world.
"""
from copy import deepcopy
from math import isfinite

from studies.workshop_b2 import oracle
from studies.workshop_b2.spec import check, cost


class AuditError(AssertionError):
    pass


def _truth(initial, outcomes):
    if not isinstance(outcomes, dict) or not set(outcomes) <= set(initial['jobs']):
        raise ValueError('outcomes must refer only to declared jobs')
    if any(value not in ('pass', 'fail') for value in outcomes.values()):
        raise ValueError('invalid outcome')
    return {job: outcomes.get(job, 'pass') for job in initial['jobs']}


def _native_for_id(state, action_id):
    """Independent public-ID resolution through oracle legality, no actor helper."""
    if not isinstance(action_id, str):
        raise ValueError('unknown action ID')
    if action_id == 'wait':
        return None
    candidates = []
    for action in oracle.legal(state):
        if action[0] == 'start':
            label = 'start:' + action[2]
        else:
            label = 'inspect:' + state['machines'][action[1]]['job']
        if label == action_id:
            candidates.append(action)
    if not candidates:
        raise ValueError('illegal action ID')
    return list(min(candidates, key=lambda a: a[1]))


def _new_first_results(before, until, outcomes):
    return {m['job']: outcomes[m['job']] for m in before['machines']
            if m['phase'] == 'inspect' and m['inspections'] == 0 and m['end'] <= until}


def audit_world_trace(initial, true_outcomes, trace, *, require_complete=False):
    """Check chronological continuity and every recorded physical/action change.

    Rows: seq, time, kind, before, after, action_id, native_action,
    observed_first_inspections. Kinds: physical/action_committed/action_rejected/
    wait. Report-only microsteps may be omitted because they change no plant.
    Rejections must preserve state; specific rejection policy is checked when
    reason='illegal_action'. Other reason codes remain explicitly policy scope.
    """
    truth = _truth(initial, true_outcomes)
    previous = deepcopy(initial); check(previous)
    counts = {kind: 0 for kind in ('physical', 'action_committed', 'action_rejected', 'wait')}
    reveals = {}; commitments = []; elapsed = 0.0
    last_version = -1
    for i, row in enumerate(trace):
        try:
            if row['seq'] != i:
                raise AuditError('noncontiguous trace sequence')
            kind, at = row['kind'], row['time']
            if kind not in counts:
                raise AuditError('unknown physical trace kind')
            if type(at) not in (int, float) or not isfinite(at) or at < previous['now']:
                raise AuditError('invalid or reversed trace time')
            before, after = row['before'], row['after']
            if before != previous:
                raise AuditError('physical state continuity broken')
            check(before); check(after)
            if after['now'] != at:
                raise AuditError('after clock differs from trace timestamp')
            if after['jobs'] != initial['jobs']:
                raise AuditError('fixed-mechanism trace changes job parameters')
            if any(after['done'].get(job) != completed for job, completed in before['done'].items()):
                raise AuditError('past completion changed or erased')
            expected_results = _new_first_results(before, at, truth) if kind == 'physical' else {}
            if row.get('observed_first_inspections', {}) != expected_results:
                raise AuditError('inspection result missing, premature, or inconsistent')
            if set(expected_results) & set(reveals):
                raise AuditError('first inspection revealed twice')
            reveals.update(expected_results)
            if kind == 'physical':
                if row.get('action_id') is not None or row.get('native_action') is not None:
                    raise AuditError('physical evolution contains an intervention')
                expected = oracle.advance(before, None, at, truth)
                elapsed += at - before['now']
            elif kind == 'action_committed':
                if before['now'] != at:
                    raise AuditError('action timestamp needs a preceding physical advance')
                native = _native_for_id(before, row.get('action_id'))
                if native is None or row.get('native_action') != native:
                    raise AuditError('accepted action ID/native action mismatch')
                expected = oracle.advance(before, native, at, truth)
                commitments.append({'time': at, 'action_id': row['action_id'], 'native_action': native})
            else:
                if before['now'] != at:
                    raise AuditError('no-op/rejection must follow physical time advance')
                expected = deepcopy(before)
                if kind == 'wait':
                    if row.get('action_id') != 'wait' or row.get('native_action') is not None:
                        raise AuditError('invalid wait record')
                else:
                    if not row.get('reason'):
                        raise AuditError('rejection reason missing')
                    if row['reason'] == 'illegal_action':
                        try:
                            _native_for_id(before, row.get('action_id'))
                        except ValueError:
                            pass
                        else:
                            raise AuditError('legal action rejected as physically illegal')
            if expected != after:
                raise AuditError('trace disagrees with independent calendar oracle')
            version = row.get('report_version')
            if version is not None:
                if type(version) is not int or version < last_version:
                    raise AuditError('report version reversed')
                last_version = version
            counts[kind] += 1
            previous = deepcopy(after)
        except (KeyError, TypeError, ValueError, AssertionError) as exc:
            raise AuditError(f'trace row {i}: {exc}') from exc
    complete = len(previous['done']) == len(initial['jobs'])
    if require_complete and not complete:
        raise AuditError('operation incomplete')
    return {'valid': True, 'records_checked': len(trace), 'counts': counts,
            'physical_transitions_checked': counts['physical'],
            'actions_checked': counts['action_committed'], 'rejections_checked': counts['action_rejected'],
            'first_inspections_checked': len(reveals), 'elapsed_physical_time': elapsed,
            'commitment_checks': 'all before/after states match independent non-preemptive oracle',
            'complete': complete, 'final_state': previous, 'realized_cost': cost(previous),
            'cost_scope': 'completed-job tardiness only; unfinished charges need audit_world_outcome',
            'commitment_schedule': commitments,
            'scope': 'private evaluator only; outcome draws are never actor inputs'}


def audit_world_outcome(final_state, reported, *, horizon, unfinished_penalty):
    """Independently check the horizon norm, including stalled operations."""
    expected = _horizon_norm(final_state, horizon, unfinished_penalty)
    if any(reported.get(key) != value for key, value in expected.items()):
        raise AuditError('reported outcome differs from independent horizon norm')
    return {'valid': True, 'fields_checked': len(expected), 'norm': expected,
            'scope': 'offline norm check; separate from attention and computation charges'}


def _horizon_norm(final_state, horizon, unfinished_penalty):
    check(final_state)
    if (type(horizon) not in (int, float) or not isfinite(horizon) or horizon <= 0 or
            type(unfinished_penalty) not in (int, float) or not isfinite(unfinished_penalty) or
            unfinished_penalty < 0):
        raise ValueError('invalid norm parameters')
    unfinished = sorted(set(final_state['jobs']) - set(final_state['done']))
    if unfinished and final_state['now'] != horizon:
        raise AuditError('unfinished operation must be evaluated at the declared horizon')
    tardiness = cost(final_state)
    lateness = sum(final_state['jobs'][job]['weight'] * max(0, horizon - final_state['jobs'][job]['due'])
                   for job in unfinished)
    penalty = unfinished_penalty * len(unfinished)
    return {'status': 'unfinished' if unfinished else 'completed',
            'completed_jobs': len(final_state['done']), 'unfinished_jobs': unfinished,
            'completed_tardiness': tardiness, 'unfinished_lateness': lateness,
            'unfinished_penalty': penalty, 'operating_cost': tardiness + lateness + penalty}


def audit_episode_result(initial, true_outcomes, result, *, horizon=100,
                         unfinished_penalty=100, attention_rate=0):
    """Check retained physical trace, terminal norm and the experiment summary."""
    if type(attention_rate) not in (int, float) or not isfinite(attention_rate) or attention_rate < 0:
        raise ValueError('invalid attention rate')
    physical = audit_world_trace(initial, true_outcomes, result['world_trace'])
    final_state = physical['final_state']
    if result['final_state'] != final_state:
        raise AuditError('result final state differs from audited trace')
    norm = _horizon_norm(final_state, horizon, unfinished_penalty)
    for key in ('status', 'unfinished_jobs', 'operating_cost'):
        if result.get(key) != norm[key]:
            raise AuditError('summary differs from independent horizon norm: ' + key)
    if 'outcome' in result:
        audit_world_outcome(final_state, result['outcome'], horizon=horizon,
                            unfinished_penalty=unfinished_penalty)
    wakes = sum(row['event'] == 'decision_start' for row in result['agent_trace'])
    attention = attention_rate * wakes
    if (result['wakeups'] != wakes or result['attention_cost'] != attention or
            result['total_cost'] != norm['operating_cost'] + attention):
        raise AuditError('wake count, attention charge or total differs from traced decisions')
    return {'valid': True, 'records_checked': physical['records_checked'],
            'physical_transitions_checked': physical['physical_transitions_checked'],
            'actions_checked': physical['actions_checked'], 'first_inspections_checked': physical['first_inspections_checked'],
            'commitments_preserved': True, 'norm': norm, 'wakeups_checked': wakes,
            'attention_cost': attention, 'total_cost': norm['operating_cost'] + attention}


def legacy_episode(initial, true_outcomes, *, selector='rule', planning_seed=0,
                   failure_probability=.3, max_steps=100):
    """Old event-driven Environment.step semantics with explicit paired outcomes.

    The existing Environment instance owns these private draws. Selection sees
    only its public snapshot; no true outcome dict reaches the planning kernel.
    Computed selection is the Phase-A complete-paired-future policy.
    """
    from studies.experiment_design_ed1.run import Environment
    from studies.experiment_design_ed1.policy import fixed_rule, legal_actions
    if selector not in ('rule', 'computed'):
        raise ValueError('unknown legacy selector')
    truth = _truth(initial, true_outcomes)
    world = Environment(initial, world_seed=0, failure_probability=failure_probability)
    world._outcomes = truth  # Evaluator-only paired exogenous assignment.
    steps = []; commitments = []; decisions = 0
    for _ in range(max_steps):
        before = world.state
        if len(before['done']) == len(before['jobs']):
            break
        choices = legal_actions(before)
        if len(choices) == 1:
            action_id = next(iter(choices))
        elif selector == 'rule':
            action_id = fixed_rule(before, failure_probability)
            decisions += 1
        else:
            from .adapters import ED1KernelAdapter
            from .decision import ComputedDecider
            kernel = ED1KernelAdapter(before, planning_seed=planning_seed,
                                      failure_probability=failure_probability)
            try:
                action_id = ComputedDecider(strict=True).decide(before, kernel).action
            finally:
                kernel.invalidate()
            decisions += 1
        native = choices[action_id]
        if native is not None:
            commitments.append({'time': before['now'], 'action_id': action_id, 'native_action': native})
        observed = world.step(action_id)
        steps.append({'before': before, 'after': world.state, 'time': before['now'],
                      'action_id': action_id, 'native_action': native, 'observation': observed})
    complete = len(world.state['done']) == len(initial['jobs'])
    return {'kind': 'legacy_event_driven_reference', 'selector': selector,
            'status': 'completed' if complete else 'step_limit', 'api_calls': 0,
            'decisions': decisions, 'steps': steps, 'final_state': world.state,
            'realized_cost': cost(world.state), 'commitment_schedule': commitments}


def compare_legacy_zero_delay(initial, true_outcomes, trace, reference_episode, *, raise_on_mismatch=True):
    """Compare non-wait commitments and completion state; ignore extra reports.

    Caller must establish zero delays and fully reported events. An idle horizon
    drain may advance 'now' beyond the old terminal clock without changing jobs,
    completion times or resource state; that clock difference is reported.
    """
    audit = audit_world_trace(initial, true_outcomes, trace)
    final = audit['final_state']; expected = reference_episode['final_state']
    same_schedule = audit['commitment_schedule'] == reference_episode['commitment_schedule']
    same_state = all(final[key] == expected[key] for key in ('jobs', 'done', 'machines'))
    same_complete = audit['complete'] and reference_episode['status'] == 'completed'
    matched = same_schedule and same_state and same_complete
    result = {'matches_legacy': matched, 'commitment_schedule_equal': same_schedule,
              'completion_state_equal': same_state, 'both_complete': same_complete,
              'new_final_time': final['now'], 'legacy_final_time': expected['now'],
              'new_cost': audit['realized_cost'], 'legacy_cost': reference_episode['realized_cost'],
              'records_checked': audit['records_checked']}
    if not matched and raise_on_mismatch:
        raise AuditError('zero-delay/all-report run differs from legacy: ' + repr(result))
    return result
