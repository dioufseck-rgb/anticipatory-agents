"""Evaluator-only Q2: supplied native DEVS rollout versus a named priority rule.

This is a development check of a decision situation, not an LLM experiment.
Neither this module, its phase snapshots nor the true probability is exported.
"""
from copy import deepcopy
from itertools import product
from random import Random

from studies.workshop_b2 import oracle, reference
from studies.workshop_b2.spec import cost, initial
from studies.experiment_design_ed1 import policy
from studies.experiment_design_ed1.qualify import decision_snapshot, generated_jobs
from studies.build_evidence_e8.evidence import context_from_jobs, observable_changes, command_record


def _rollout(snapshot, first, outcomes, engine):
    state = deepcopy(snapshot)
    chosen = first
    trace = []
    for _ in range(150):
        action = policy.legal_actions(state)[chosen]
        if action is not None:
            state = engine(state, action, state['now'], outcomes)
        state = engine(state, None, policy.next_event(state), outcomes)
        trace.append(deepcopy(state))
        if len(state['done']) == len(state['jobs']):
            return cost(state), trace
        chosen = policy.fixed_rule(state, .3)
    raise RuntimeError('reference rollout did not finish')


def evaluate_scheduling(seed):
    snapshot = decision_snapshot(seed)
    roots = sorted(policy.legal_actions(snapshot))
    unresolved = sorted(set(snapshot['jobs']) - set(snapshot['done']) -
                        {m['job'] for m in snapshot['machines'] if m['inspections']})
    predicted = dict.fromkeys(roots, 0.)
    actual = dict.fromkeys(roots, 0.)
    mismatch = 0
    transitions = 0
    for bits in product(('pass', 'fail'), repeat=len(unresolved)):
        probability = .3 ** bits.count('fail') * .7 ** bits.count('pass')
        outcomes = dict(zip(unresolved, bits))
        for root in roots:
            value, trace = _rollout(snapshot, root, outcomes, reference.advance)
            other, independent = _rollout(snapshot, root, outcomes, oracle.advance)
            predicted[root] += probability * value
            actual[root] += probability * other
            mismatch += trace != independent
            transitions += len(trace)
    selected = min(roots, key=lambda a: (predicted[a], a))
    simple = policy.fixed_rule(snapshot, .3)
    return {
        'question': 2, 'seed_PRIVATE': seed,
        'scope': 'One next-action comparison; same supplied rule continuation for all actions',
        'simple': 'Previously tuned B2 priority rule; privileged known structure and rate',
        'reference': 'Native PythonPDEVS exact-outcome rehearsal; computed-selection diagnostic',
        'simple_action': simple, 'model_action': selected,
        'simple_loss': actual[simple], 'model_loss': actual[selected],
        'forecast_values_PRIVATE': predicted,
        'independent_error': max(abs(predicted[a] - actual[a]) for a in roots),
        'trace_mismatches': mismatch, 'native_transition_checks': transitions,
        'norm': 'Expected final weighted tardiness, including past completions',
        'snapshot_PRIVATE': snapshot,
    }


def scheduling_context(seed):
    """Job-sheet fields only, no canonical phase, legal menu or hidden rate."""
    return context_from_jobs(decision_snapshot(seed)['jobs'])


def operating_evidence(seed):
    """Reconstruct an ordinary current log, not an internal-state disclosure."""
    state = initial(generated_jobs(seed))
    rng = Random(seed + 90000000)
    outcomes = {j: 'fail' if rng.random() < .3 else 'pass' for j in state['jobs']}
    history = []
    seen = 0
    for _ in range(100):
        actions = policy.legal_actions(state)
        if len(actions) > 1:
            if seen == 2:
                assert state == decision_snapshot(seed)
                return dict(context=context_from_jobs(state['jobs']), history=history,
                            clock_reading=state['now'])
            seen += 1
        chosen = actions[policy.fixed_rule(state, .3)]
        if chosen is not None:
            command = dict(verb=chosen[0], machine='M'+str(chosen[1]+1))
            if chosen[0] == 'start':
                command['job'] = chosen[2]
            after = reference.advance(state, chosen, state['now'], outcomes)
            history.append(command_record(state['now'], command, True))
            history.extend(observable_changes(state, after))
            state = after
        after = reference.advance(state, None, policy.next_event(state), outcomes)
        history.extend(observable_changes(state, after))
        state = after
    raise RuntimeError('no decision context')
