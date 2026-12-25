"""Independent, evaluator-only checks for the C2 attention-handling factorial.

Actual outcomes are passed solely to the existing physical audit. Gate verdicts
are reconstructed from delivered public reports and the independent calendar
oracle; the verdict procedure has no argument for a private outcome stream.
"""
from copy import deepcopy
import json
from math import isclose, isfinite

from studies.workshop_b2 import oracle
from studies.workshop_b2.spec import check
from .workshop_clock_audit import AuditError, audit_episode_result


ORIGINS = {'report', 'timer', 'revalidation'}
OUTCOMES = {'charged', 'forced_wait', 'inspection_barrier', 'terminal'}


def _require(condition, message):
    if not condition:
        raise AuditError(message)


def _number(value, label):
    _require(type(value) in (int, float) and isfinite(value) and value >= 0,
             label + ' must be finite and nonnegative')


def _snapshot_key(snapshot):
    return json.dumps(snapshot, sort_keys=True, separators=(',', ':'), allow_nan=False)


def gate_verdict_from_reports(snapshot, observed, available_at, *, terminal=False):
    """Return the supplied gate predicate using public evidence only.

    'inspection_barrier' is a conservative information limit, distinct from
    physical proof that all operational interventions are unavailable.
    """
    check(snapshot)
    _number(available_at, 'availability time')
    _require(available_at >= snapshot['now'], 'gate projects before the latest public snapshot')
    if terminal:
        return 'terminal'
    observed = deepcopy(observed)
    for machine in snapshot['machines']:
        if machine['job'] is not None and machine['inspections']:
            observed[machine['job']] = 'fail'
    if any(machine['phase'] == 'inspect' and machine['inspections'] == 0 and
           machine['job'] not in observed and machine['end'] <= available_at
           for machine in snapshot['machines']):
        return 'inspection_barrier'
    projected = oracle.advance(snapshot, None, available_at, observed)
    return 'charged' if oracle.legal(projected) else 'forced_wait'


def audit_attention_episode(initial, true_outcomes, result, *, attention_rate=1,
                            gate_price=0, horizon=100, unfinished_penalty=100):
    """Audit base execution and derive a separately priced gate-cost sensitivity.

    result.total_cost remains the runtime's operating-plus-deliberation cost.
    gate_price changes only returned priced_total_cost; it is not a latency
    model and does not alter or reinterpret the recorded execution.
    """
    _number(gate_price, 'gate price')
    base = audit_episode_result(initial, true_outcomes, result, horizon=horizon,
                                unfinished_penalty=unfinished_penalty, attention_rate=attention_rate)
    for key in ('gate_report', 'gate_timer'):
        _require(type(result[key]) is bool, key + ' must be a boolean')
    _number(result['delay'], 'declared decision delay')

    # Verify that public reports contain actual settled snapshots and reveal no
    # first-inspection outcome earlier than its audited physical completion.
    actual_states = {_snapshot_key(initial)}
    initial_known = {m['job']: 'fail' for m in initial['machines'] if m['job'] is not None and m['inspections']}
    reveals = []
    for row in result['world_trace']:
        actual_states.add(_snapshot_key(row['before']))
        actual_states.add(_snapshot_key(row['after']))
        if row['observed_first_inspections']:
            reveals.append((row['time'], row['observed_first_inspections']))

    counts = dict(report_count=0, wake_opportunities=0, gate_checks=0,
                  fast_skips=0, charged_decisions=0)
    outcomes = {kind: 0 for kind in OUTCOMES}
    origin_counts = {kind: 0 for kind in ORIGINS}
    observed, latest = {}, None
    observation_version, pending_charge = 0, None
    pending_origins, pending_skip = None, None
    gate_seconds, last_time = 0.0, 0.0
    host_samples_complete = True
    invalidated_at = None
    for index, row in enumerate(result['agent_trace']):
        try:
            _number(row['time'], 'history time')
            _require(row['time'] >= last_time, 'agent history clock moved backwards')
            last_time = row['time']
            event = row['event']
            if event == 'report':
                report = row['report']; values = report['values']; snapshot = values['snapshot']
                _require(set(snapshot) == {'now', 'jobs', 'done', 'machines'}, 'unexpected public snapshot fields')
                _require(_snapshot_key(snapshot) in actual_states, 'report snapshot is absent from audited physical history')
                _require(snapshot['now'] == report['event_time'] == row['time'], 'report/physical time mismatch')
                _require(report['received_time'] == row['time'], 'report delivery time mismatch')
                available_results = deepcopy(initial_known)
                for at, results in reveals:
                    if at <= row['time']:
                        available_results.update(results)
                received = values.get('observed_first_inspections', {})
                _require(received == available_results, 'public inspection results are missing, premature, or incorrect')
                _require(all(received.get(job) == outcome for job, outcome in observed.items()),
                         'public inspection history was erased or revised')
                observed.update(received)
                latest = deepcopy(values)
                expected_terminal = len(snapshot['done']) == len(snapshot['jobs']) or snapshot['now'] >= horizon
                _require(values.get('terminal') is expected_terminal, 'public terminal flag disagrees with physical state')
                counts['report_count'] += 1
                observation_version += 1
                _require(row['observation_version'] == observation_version, 'report observation sequence differs')
            elif event == 'decision_invalidated':
                invalidated_at = row['time']
            elif event == 'replanning_deferred':
                invalidated_at = None
            elif event == 'wake_requested':
                expected_origins = sorted(origin for origin in ('report', 'timer') if origin in row['reason'])
                _require(bool(expected_origins) and row['origins'] == expected_origins,
                         'wake request origins differ from its trigger reason')
                _require(pending_origins is None, 'unconsumed wake request was overwritten')
                pending_origins = set(expected_origins)
            elif event == 'wake_origin_added':
                _require(pending_origins is not None and row['origin'] == 'report' and
                         'report' not in pending_origins, 'invalid coalesced report origin')
                _require(latest is not None and latest['snapshot']['now'] == row['time'],
                         'coalesced report origin lacks a same-time report')
                pending_origins.add('report')
                _require(set(row['origins']) == pending_origins, 'coalesced wake origins differ')
            elif event == 'wake_check':
                _require(pending_charge is None, 'charged wake lacks its decision-start event')
                _require(pending_skip is None, 'skipped wake lacks its attention-skip event')
                _require(latest is not None, 'wake gate has no delivered public state')
                origins = row['origins']
                _require(isinstance(origins, list) and bool(origins) and len(set(origins)) == len(origins)
                         and set(origins) <= ORIGINS, 'invalid or duplicate wake origins')
                if 'revalidation' in origins:
                    _require(set(origins) == {'revalidation'} and invalidated_at == row['time'],
                             'revalidation origin lacks a same-time invalidated decision')
                    _require(pending_origins is None, 'revalidation consumed an unrelated wake request')
                else:
                    _require(set(origins) == pending_origins, 'wake origins differ from retained trigger events')
                    pending_origins = None
                eligible = 'revalidation' not in origins and all(
                    result['gate_report'] if origin == 'report' else result['gate_timer'] for origin in origins)
                _require(type(row['gate_eligible']) is bool and row['gate_eligible'] == eligible,
                         'gate eligibility differs from declared origin flags')
                _require(type(row['gate_checked']) is bool and row['gate_checked'] == eligible,
                         'gate checking differs from eligible shared-gate policy')
                _require(row['outcome'] in OUTCOMES, 'unknown wake outcome')
                _require(row['observation_version'] == observation_version, 'wake used an obsolete observation sequence')
                expected_at = row['time'] + result['delay']
                _require(row['available_at'] == expected_at, 'wake availability does not include declared delay')
                expected = gate_verdict_from_reports(latest['snapshot'], observed, expected_at,
                                                     terminal=latest['terminal']) if eligible else 'charged'
                _require(row['outcome'] == expected, 'wake gate contradicts independent public-evidence predicate')
                counts['wake_opportunities'] += 1
                counts['gate_checks'] += int(eligible)
                counts['fast_skips'] += int(expected != 'charged')
                outcomes[expected] += 1
                for origin in origins:
                    origin_counts[origin] += 1
                if 'gate_host_seconds' in row:
                    _number(row['gate_host_seconds'], 'gate host seconds')
                    _require(eligible or row['gate_host_seconds'] == 0, 'unchecked gate reports host work')
                    gate_seconds += row['gate_host_seconds']
                else:
                    host_samples_complete = False
                if expected == 'charged':
                    pending_charge = row
                else:
                    pending_skip = row
            elif event == 'attention_skip':
                _require(pending_skip is not None and row['time'] == pending_skip['time'] and
                         row['reason'] == pending_skip['outcome'] and row['origins'] == pending_skip['origins'],
                         'attention skip differs from its checked wake')
                pending_skip = None
            elif event == 'decision_start':
                _require(pending_charge is not None, 'charged decision has no preceding wake check')
                _require(row['time'] == pending_charge['time'] and
                         row['observation_version'] == pending_charge['observation_version'],
                         'charged decision differs from its wake opportunity')
                _require(row['computation_duration'] == result['delay'], 'charged decision changed declared delay')
                is_revalidation = row['reason'] == 'invalidated_result'
                _require(is_revalidation == ('revalidation' in pending_charge['origins']),
                         'decision reason and revalidation origin disagree')
                required = {'report': {'report'}, 'timer': {'timer'},
                            'report_and_timer': {'report', 'timer'},
                            'coalesced_reports': {'report'}, 'report_after_ready_output': {'report'}}
                if row['reason'] in required:
                    _require(required[row['reason']] <= set(pending_charge['origins']),
                             'decision reason lacks its recorded wake origin')
                counts['charged_decisions'] += 1
                pending_charge = None
                invalidated_at = None
        except (KeyError, TypeError, ValueError, AssertionError) as exc:
            raise AuditError(f'attention history row {index}: {exc}') from exc
    _require(pending_charge is None, 'final charged wake has no decision-start event')
    _require(pending_skip is None, 'final skipped wake has no attention-skip event')
    metrics = result['attention_metrics']
    for key, value in counts.items():
        _require(type(metrics[key]) is int and metrics[key] == value, 'attention metric differs from history: ' + key)
    _require(counts['charged_decisions'] == result['wakeups'] == base['wakeups_checked'],
             'charged decisions disagree with base audit')
    _require(counts['wake_opportunities'] == counts['fast_skips'] + counts['charged_decisions'],
             'wake opportunity was neither skipped nor charged')
    _number(metrics['gate_host_seconds'], 'aggregate gate host seconds')
    if host_samples_complete:
        _require(isclose(metrics['gate_host_seconds'], gate_seconds, rel_tol=1e-12, abs_tol=1e-12),
                 'aggregate gate host seconds differs from per-wake measurements')
    forecast = result.get('forecast_metrics')
    if forecast is not None:
        for key in ('projection_calls', 'alarm_calls', 'resource_alarm_calls', 'model_alarm_calls', 'simple_alarm_calls'):
            _require(type(forecast[key]) is int and forecast[key] >= 0, 'invalid forecast counter: ' + key)
        for key in ('projection_host_seconds', 'alarm_host_seconds'):
            _number(forecast[key], key)
        _require(forecast['alarm_calls'] == sum(forecast[key] for key in
                                              ('resource_alarm_calls', 'model_alarm_calls', 'simple_alarm_calls')),
                 'forecast alarm categories do not sum to alarm calls')
        alarms = sum(row['barrier'] is None for row in result['decision_trace'])
        _require(forecast['alarm_calls'] == alarms, 'forecast alarm count differs from decision records')
        category = ('resource_alarm_calls' if result['policy'] == 'resource_timer' else
                    'model_alarm_calls' if result['policy'] == 'model_timed' else 'simple_alarm_calls')
        _require(forecast[category] == alarms, 'forecast alarm representation differs from declared policy')
    gate_cost = gate_price * counts['gate_checks']
    return {'valid': True, 'physical_audit': base, 'attention_counts': counts,
            'wake_outcomes': outcomes, 'wake_origins': origin_counts,
            'gate_predicates_checked': counts['gate_checks'],
            'gate_host_seconds': metrics['gate_host_seconds'],
            'gate_host_samples_complete': host_samples_complete,
            'gate_price': gate_price, 'gate_cost': gate_cost,
            'base_total_cost': base['total_cost'], 'priced_total_cost': base['total_cost'] + gate_cost,
            'scope': 'gate predicates use delivered reports only; private outcomes are evaluator-only physics inputs'}
