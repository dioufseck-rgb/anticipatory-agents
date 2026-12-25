"""Independent, evaluator-only checks for C2-WORKSHOP-2.

Physics and costs reuse the existing calendar audit. Every preparation window,
duration and prepared action is recomputed from delivered public reports with
the calendar oracle and the separate b2_use implementation of the rule. The
agent, its callbacks and its planning model are never imported here.
"""
from copy import deepcopy

from studies.experiment_design_ed1.qualify import to_use
from studies.workshop_b2 import oracle
from studies.workshop_b2_use import b2_use
from .attention_audit import audit_attention_episode, gate_verdict_from_reports
from .workshop_clock_audit import AuditError, audit_episode_result

PREPARED = {'none': (), 'likely': ('pass',), 'conditional': ('pass', 'fail')}


def _require(condition, message):
    if not condition:
        raise AuditError(message)


def expected_window(snapshot, observed, now, delay, prepare_time, *, terminal=False):
    """(job, result time) when prepared work would be ready before waiting work."""
    if terminal:
        return None
    pending = [(m['end'], m['job']) for m in snapshot['machines']
               if m['phase'] == 'inspect' and not m['inspections'] and m['job'] not in observed]
    if not pending:
        return None
    _require(len(pending) == 1, 'one technician cannot run two inspections')
    at, job = pending[0]
    return (job, at) if at <= now + prepare_time and now + prepare_time < at + delay else None


def expected_action(snapshot, observed, available, failure_probability=.3):
    """The supplied rule, through its independent implementation."""
    state = oracle.advance(snapshot, None, available, observed)
    if len(state['done']) == len(state['jobs']):
        return None, False
    converted, jobs = to_use(state)
    if not b2_use.actions(converted, jobs):
        return None, False
    action = b2_use.rule(converted, jobs, failure_probability)
    operational = bool(oracle.legal(state))
    return (None if action[0] == 'wait' else action[0] + ':' + sorted(state['jobs'])[action[2]]), operational


def audit_contingent_episode(initial, true_outcomes, result, *, horizon=100, unfinished_penalty=100):
    prepare, delay = result['prepare'], result['delay']
    _require(prepare in PREPARED, 'unknown preparation mode')
    metrics = result['attention_metrics']
    if prepare == 'none':
        checked = audit_attention_episode(initial, true_outcomes, result, attention_rate=1,
                                          horizon=horizon, unfinished_penalty=unfinished_penalty)
        _require(not any(metrics[k] for k in ('prepared_plans', 'branches_prepared', 'branches_selected',
                                              'branch_misses', 'extra_branches')), 'unprepared arm used branches')
        return dict(valid=True, records_checked=checked['physical_audit']['records_checked'],
                    windows_checked=0, branches_checked=0, selections_checked=0, misses_checked=0)
    base = audit_episode_result(initial, true_outcomes, result, horizon=horizon,
                                unfinished_penalty=unfinished_penalty, attention_rate=1)
    outcomes = PREPARED[prepare]
    prepare_time = delay * (1 + result['branch_time'] * (len(outcomes) - 1))
    contract = dict(serialization='public_state_v1', model='workshop_b2.reference.v1',
                    rule='fixed_rule_v1', failure_probability=.3, delay=delay,
                    prepare_time=prepare_time, prepare=prepare, policy=result['policy'], lead=result['lead'])
    reveals = [(r['time'], r['observed_first_inspections']) for r in result['world_trace']
               if r['observed_first_inspections']]
    states = [r[k] for r in result['world_trace'] for k in ('before', 'after')] + [initial]
    counts = dict.fromkeys(('wake_opportunities', 'gate_checks', 'fast_skips', 'charged_decisions', 'report_count',
                            'prepared_plans', 'branches_prepared', 'branches_selected', 'branch_misses'), 0)
    latest, observed, charge, plan, selected, missed = None, {}, None, None, None, None
    wake_origins, invalidated_at = None, None
    for index, row in enumerate(result['agent_trace']):
        event, now = row['event'], row['time']
        try:
            if missed is not None:
                _require(event == 'decision_invalidated' and now == missed, 'missed branch was not replanned')
                missed = None
            if event == 'wake_requested':
                wake_origins = row['origins']
            elif event == 'wake_origin_added':
                wake_origins = row['origins']
            elif event == 'decision_invalidated':
                invalidated_at = now
            elif event == 'report':
                latest = row['report']['values']
                _require(latest['snapshot'] in states, 'report snapshot absent from audited physics')
                _require(latest['snapshot']['now'] == now, 'report is not current')
                known = {}
                for at, results in reveals:
                    if at <= now:
                        known.update(results)
                _require(latest['observed_first_inspections'] == known, 'result reported early, late or wrongly')
                observed = deepcopy(known)
                counts['report_count'] += 1
            elif event == 'wake_check':
                snapshot, terminal = latest['snapshot'], latest['terminal']
                origins = row['origins']
                _require(origins and origins == sorted(set(origins)) and
                         set(origins) <= {'report', 'timer', 'revalidation'}, 'invalid wake origins')
                _require((origins == ['revalidation'] and invalidated_at == now) or
                         ('revalidation' not in origins and origins == wake_origins), 'wake origin provenance differs')
                eligible = 'revalidation' not in origins and result['gate_report']
                _require(row['gate_eligible'] is eligible and row['gate_checked'] is eligible, 'gate eligibility differs')
                window = expected_window(snapshot, observed, now, delay, prepare_time, terminal=terminal)
                _require(row['prepared'] is (window is not None), 'preparation window differs')
                available = now + (prepare_time if window else delay)
                _require(row['available_at'] == available, 'availability time differs')
                if not eligible:
                    verdict = 'charged'
                elif window:
                    ready = [expected_action(snapshot, {**observed, window[0]: o}, available)[1] for o in outcomes]
                    verdict = 'charged' if any(ready) else 'forced_wait_prepared'
                else:
                    verdict = gate_verdict_from_reports(snapshot, observed, available, terminal=terminal)
                _require(row['outcome'] == verdict, 'gate verdict differs')
                counts['wake_opportunities'] += 1
                counts['gate_checks'] += eligible
                counts['fast_skips'] += verdict != 'charged'
                charge = (window, available) if verdict == 'charged' else None
            elif event == 'decision_start':
                _require(charge is not None, 'deliberation without a charged wake')
                window, available = charge
                _require(row['computation_duration'] == available - now, 'declared computing time differs')
                counts['charged_decisions'] += 1
                plan = dict(window=window, available=available, number=row['decision_number'],
                            snapshot=deepcopy(latest['snapshot']), observed=deepcopy(observed))
                charge, selected = None, None
            elif event == 'plan_prepared':
                _require(plan is not None and plan['window'] == (row['job'], row['result_time']) and
                         plan['number'] == row['decision_number'], 'prepared plan differs from its window')
                _require(row['job'] not in observed, 'result was already known')
                _require(tuple(sorted(row['branches'])) == tuple(sorted(outcomes)), 'prepared results differ')
                _require(set(row['certificates']) == set(outcomes), 'prepared certificates differ')
                for outcome, action in row['branches'].items():
                    hypothetical = {**plan['observed'], row['job']: outcome}
                    expected = expected_action(plan['snapshot'], hypothetical,
                                               plan['available'])[0]
                    _require(action == expected, 'prepared action differs from the supplied rule')
                    certificate = dict(valid_at=plan['available'],
                                       state=oracle.advance(plan['snapshot'], None, plan['available'], hypothetical),
                                       observed=hypothetical, contract=contract)
                    _require(row['certificates'][outcome] == certificate, 'prepared state certificate differs')
                plan['branches'] = row['branches']
                plan['certificates'] = row['certificates']
                counts['prepared_plans'] += 1
                counts['branches_prepared'] += len(outcomes)
            elif event in ('branch_selected', 'branch_missing'):
                job = plan['window'][0]
                _require(row['job'] == job and now == plan['available'] and now >= plan['window'][1],
                         'branch resolved at the wrong time')
                _require(job in observed and row['result'] == observed[job], 'branch resolved without a reported result')
                if event == 'branch_selected':
                    _require(row['result'] in outcomes and row['action'] == plan['branches'][row['result']],
                             'selected action was not the prepared one')
                    selected = row
                    counts['branches_selected'] += 1
                else:
                    _require(row['result'] not in outcomes, 'prepared result was discarded')
                    counts['branch_misses'] += 1
                    missed = now
            elif event == 'proposal_emitted' and selected is not None:
                _require(row['action'] == selected['action'] and row['decision_number'] == selected['decision_number'],
                         'proposal differs from the selected branch')
                certificate = plan['certificates'][selected['result']]
                _require(now == certificate['valid_at'] and observed == certificate['observed'] and
                         oracle.advance(latest['snapshot'], None, now, observed) == certificate['state'],
                         'proposal used a stale prepared state certificate')
        except (KeyError, TypeError, ValueError, AssertionError) as exc:
            raise AuditError(f'agent history row {index}: {exc}') from exc
    _require(missed is None and charge is None, 'history ends inside an unresolved decision')
    for key, value in counts.items():
        _require(metrics[key] == value, 'metric differs from history: ' + key)
    _require(metrics['extra_branches'] == counts['branches_prepared'] - counts['prepared_plans'], 'extra branches differ')
    return dict(valid=True, records_checked=base['records_checked'], windows_checked=counts['wake_opportunities'],
                branches_checked=counts['branches_prepared'], selections_checked=counts['branches_selected'],
                misses_checked=counts['branch_misses'])
