#!/usr/bin/env python3
"""Independently verify a completed C2-WORKSHOP-1 attention archive.

Usage: python scripts/audit_workshop_attention_archive.py ARCHIVE [--output FILE]
No evidence files are modified. The optional output must be outside ARCHIVE.
"""
from collections import Counter
import argparse
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.audit_workshop_clock_archive import close, load_traces, read_json, require
from studies.situated_agent.attention_audit import audit_attention_episode

POLICIES = ('reactive', 'periodic', 'rule_timer', 'resource_timer', 'model_timed')


def setting_id(notify, delay, gate_report, gate_timer):
    return f'{notify}/d{delay:g}/r{int(gate_report)}t{int(gate_timer)}'


def assignment_id(row):
    return (row['split'], row['case_index'], row['policy'], row['period'], row['notify'],
            row['delay'], row['gate_report'], row['gate_timer'], row['attention_rate'])


def expected_assignments(manifest, selected):
    expected = []
    for notify, delay, gr, gt in manifest['dials']:
        setting = setting_id(notify, delay, gr, gt)
        for period in manifest['periods']:
            for index in range(len(manifest['tuning_inputs'])):
                expected.append(('tuning', index, 'periodic', period, notify, delay, gr, gt,
                                 manifest.get('attention_rate', 1)))
        for policy in manifest.get('policies', POLICIES):
            for index in range(len(manifest['development_inputs'])):
                expected.append(('development', index, policy, selected[setting] if policy == 'periodic' else None,
                                 notify, delay, gr, gt, manifest.get('attention_rate', 1)))
    return Counter(expected)


def verify_tuning(manifest, records, saved):
    indexed = {row['setting']: row for row in saved}
    require(len(indexed) == len(saved) == len(manifest['dials']), 'tuning setting coverage differs')
    selected = {}
    for notify, delay, gr, gt in manifest['dials']:
        setting = setting_id(notify, delay, gr, gt)
        stored = indexed[setting]
        scores = []
        for period in manifest['periods']:
            rows = [r for r in records if r['split'] == 'tuning' and r['setting'] == setting and r['period'] == period]
            require(len(rows) == len(manifest['tuning_inputs']), 'tuning case count differs at ' + setting)
            scores.append({'period': period, 'mean_cost': mean(r['total_cost'] for r in rows),
                           'mean_charged': mean(r['attention_metrics']['charged_decisions'] for r in rows)})
        saved_scores = {row['period']: row for row in stored['scores']}
        require(len(saved_scores) == len(stored['scores']) == len(scores), 'duplicate or missing tuning period')
        for score in scores:
            require(score['period'] in saved_scores, 'tuning period missing')
            for key in ('mean_cost', 'mean_charged'):
                close(saved_scores[score['period']][key], score[key], setting + ' tuning ' + key)
        chosen = min(scores, key=lambda row: (row['mean_cost'], row['mean_charged'], -row['period']))['period']
        require(stored['selected_period'] == chosen, 'selected period violates cost/charged/largest-period tie rule')
        selected[setting] = chosen
    return selected


def csv_bool(value):
    require(value in ('True', 'False', 'true', 'false', '1', '0'), 'invalid CSV boolean')
    return value in ('True', 'true', '1')


def verify_summary(manifest, records, saved, selected):
    policies = manifest.get('policies', POLICIES)
    indexed = {(row['setting'], row['policy']): row for row in saved}
    require(len(indexed) == len(saved) == len(manifest['dials']) * len(policies), 'summary coverage differs')
    groups = {}
    for notify, delay, gr, gt in manifest['dials']:
        setting = setting_id(notify, delay, gr, gt)
        for policy in policies:
            rows = [r for r in records if r['split'] == 'development' and r['setting'] == setting and r['policy'] == policy]
            groups[setting, policy] = rows
            require(len(rows) == len(manifest['development_inputs']), 'development case count differs')
            stored = indexed[setting, policy]
            require(stored['notify'] == notify, 'summary notification label differs')
            close(float(stored['delay']), delay, 'summary delay')
            require(csv_bool(stored['gate_report']) == gr and csv_bool(stored['gate_timer']) == gt,
                    'summary gate flags differ')
            period = float(stored['period']) if stored['period'] else None
            require(period == (selected[setting] if policy == 'periodic' else None), 'summary period differs')
            metrics = [r['attention_metrics'] for r in rows]
            expected = {'cases': len(rows), 'completed': sum(r['status'] == 'completed' for r in rows),
                        'mean_operating_cost': mean(r['operating_cost'] for r in rows),
                        'mean_total_cost': mean(r['total_cost'] for r in rows),
                        'mean_charged': mean(m['charged_decisions'] for m in metrics),
                        'mean_gate_checks': mean(m['gate_checks'] for m in metrics),
                        'mean_fast_skips': mean(m['fast_skips'] for m in metrics),
                        'mean_report_count': mean(m['report_count'] for m in metrics)}
            for key, value in expected.items():
                close(float(stored[key]), value, setting + '/' + policy + ' ' + key)
    return groups


def verify_gate_prices(manifest, groups, saved):
    prices = manifest.get('gate_prices', (0, .01, .1, 1))
    indexed = {(row['setting'], row['policy'], float(row['gate_price'])): row for row in saved}
    require(len(indexed) == len(saved) == len(groups) * len(prices), 'gate-price table coverage differs')
    for (setting, policy), rows in groups.items():
        for price in prices:
            expected = mean(row['total_cost'] + price * row['attention_metrics']['gate_checks'] for row in rows)
            close(float(indexed[setting, policy, price]['mean_total_cost']), expected,
                  setting + '/' + policy + ' gate-price sensitivity')
    return len(indexed)


def verify_analysis(manifest, records, saved):
    development = [row for row in records if row['split'] == 'development']
    lookup = {(row['notify'], row['delay'], row['gate_report'], row['gate_timer'], row['policy'], row['case_index']): row
              for row in development}
    conditions = sorted({(notify, delay) for notify, delay, _, _ in manifest['dials']})
    policies = manifest.get('policies', POLICIES)
    count = len(manifest['development_inputs'])
    effects = {(row['notify'], row['delay'], row['policy']): row for row in saved['gating_effects']}
    require(len(effects) == len(saved['gating_effects']) == len(conditions) * len(policies), 'factorial-effect coverage differs')
    for notify, delay in conditions:
        for policy in policies:
            cells = {(gr, gt): [lookup[notify, delay, gr, gt, policy, i] for i in range(count)]
                     for gr in (False, True) for gt in (False, True)}
            base, both = cells[False, False], cells[True, True]
            differences = [b['total_cost'] - a['total_cost'] for a, b in zip(base, both)]
            averages = {cell: mean(row['total_cost'] for row in rows) for cell, rows in cells.items()}
            expected = {'mean_full': averages[False, False], 'mean_both_gates': averages[True, True],
                        'mean_difference': mean(differences), 'wins': sum(d < -1e-9 for d in differences),
                        'ties': sum(abs(d) <= 1e-9 for d in differences), 'losses': sum(d > 1e-9 for d in differences),
                        'mean_report_effect': averages[True, False] - averages[False, False],
                        'mean_timer_effect': averages[False, True] - averages[False, False],
                        'mean_interaction': averages[True, True] - averages[True, False]
                            - averages[False, True] + averages[False, False]}
            stored = effects[notify, delay, policy]
            for key, value in expected.items():
                close(stored[key], value, 'factorial analysis ' + key)
            gates = sum(row['attention_metrics']['gate_checks'] for row in both)
            if gates:
                close(stored['aggregate_gate_price_break_even'], -sum(differences) / gates, 'aggregate gate break-even')
            else:
                require(stored['aggregate_gate_price_break_even'] is None, 'zero-gate break-even must be absent')
    representation = {row['setting']: row for row in saved['representation_pairs']}
    require(len(representation) == len(saved['representation_pairs']) == len(manifest['dials']),
            'timer representation coverage differs')
    for notify, delay, gr, gt in manifest['dials']:
        pairs = [(lookup[notify, delay, gr, gt, 'resource_timer', i], lookup[notify, delay, gr, gt, 'model_timed', i])
                 for i in range(count)]
        stored = representation[setting_id(notify, delay, gr, gt)]
        expected = {'cases': count, 'exact_trace_matches': sum(a['trace_key'] == b['trace_key'] for a, b in pairs),
                    'mean_model_minus_resource': mean(b['total_cost'] - a['total_cost'] for a, b in pairs),
                    'resource_alarm_seconds': sum(a['forecast_metrics']['alarm_host_seconds'] for a, b in pairs),
                    'native_alarm_seconds': sum(b['forecast_metrics']['alarm_host_seconds'] for a, b in pairs),
                    'resource_alarm_calls': sum(a['forecast_metrics']['alarm_calls'] for a, b in pairs),
                    'native_alarm_calls': sum(b['forecast_metrics']['alarm_calls'] for a, b in pairs)}
        for key, value in expected.items():
            close(stored[key], value, 'timer representation ' + key)
    return len(effects), len(representation)


def verify(archive):
    archive = Path(archive).resolve()
    require((archive / 'audit.json').is_file(), 'archive is not complete: audit.json is absent')
    manifest, completed = read_json(archive / 'manifest.json'), read_json(archive / 'audit.json')
    require(completed['status'] == 'passed', 'main run is not marked passed')
    require(not (archive / 'failure.json').exists(), 'archive contains a failure record')
    for filename, digest in manifest['source_hashes'].items():
        path = (ROOT / filename).resolve()
        require(path.is_relative_to(ROOT), 'source path lies outside repository')
        require(sha256(path.read_bytes()).hexdigest() == digest, 'frozen source changed: ' + filename)
    index = read_json(archive / 'trace_index.json')
    traces = load_traces(archive, index)
    require({path.name for path in archive.glob('traces-*.json.gz')} == set(index.values()),
            'completed trace chunks and index file references differ')
    require(not (archive / 'pending_traces.json.gz').exists(), 'completed archive still has pending traces')
    records = read_json(archive / 'records.json.gz')
    journal = gzip.decompress((archive / 'assignment_journal.jsonl.gz').read_bytes())
    require(records == [json.loads(line) for line in journal.splitlines()], 'records and assignment journal differ')
    require(set(index) == {row['trace_key'] for row in records}, 'trace index and retained assignments differ')
    identities = set()
    physical_records, physical_transitions, committed_actions = 0, 0, 0
    attention_totals = Counter()
    for row in records:
        require(row['split'] in ('tuning', 'development'), 'unknown assignment split')
        split, case_index = row['split'], row['case_index']
        inputs_key, outcomes_key = (('tuning_inputs', 'tuning_outcomes_EVALUATOR_ONLY') if split == 'tuning'
                                   else ('development_inputs', 'development_outcomes_EVALUATOR_ONLY'))
        require(type(case_index) is int and 0 <= case_index < len(manifest[inputs_key]), 'case index outside declared inputs')
        require(row['setting'] == setting_id(row['notify'], row['delay'], row['gate_report'], row['gate_timer']),
                'assignment setting label differs from its actual parameters')
        require(row['selector'] == 'rule' and row['llm_calls'] == 0, 'unexpected selector or paid calls')
        result = {**row, **traces[row['trace_key']]}
        checked = audit_attention_episode(manifest[inputs_key][case_index], manifest[outcomes_key][case_index], result,
                                          attention_rate=row['attention_rate'], gate_price=0,
                                          horizon=manifest.get('horizon', 100),
                                          unfinished_penalty=manifest.get('unfinished_penalty', 100))
        require(checked == row['independent_audit'], 'saved attention audit differs from recomputation')
        invalidated = sum(event['event'] == 'decision_invalidated' for event in result['agent_trace'])
        require(row['invalidated_decisions'] == invalidated, 'invalidated-decision count differs from trace')
        if 'rejected_actions' in row:
            rejected = sum(event['kind'] == 'action_rejected' for event in result['world_trace'])
            require(row['rejected_actions'] == rejected, 'rejected-action count differs from trace')
        physical = checked['physical_audit']
        physical_records += physical['records_checked']
        physical_transitions += physical['physical_transitions_checked']
        committed_actions += physical['actions_checked']
        attention_totals.update(checked['attention_counts'])
        identity = assignment_id(row)
        require(identity not in identities, 'duplicate retained assignment')
        identities.add(identity)
    selected = verify_tuning(manifest, records, read_json(archive / 'tuning.json'))
    require(Counter(assignment_id(row) for row in records) == expected_assignments(manifest, selected),
            'retained assignments differ from complete declared design')
    with (archive / 'summary.csv').open(newline='', encoding='utf-8') as stream:
        summary = list(csv.DictReader(stream))
    groups = verify_summary(manifest, records, summary, selected)
    with (archive / 'gate_price.csv').open(newline='', encoding='utf-8') as stream:
        price_rows = list(csv.DictReader(stream))
    prices_checked = verify_gate_prices(manifest, groups, price_rows)
    effects_checked, representation_checked = verify_analysis(manifest, records, read_json(archive / 'analysis.json'))
    require(completed['physical_records_checked'] == physical_records, 'aggregate physical audit count differs')
    require(completed['unique_traces'] == len(traces), 'unique trace count differs')
    require(completed['retained_assignments'] == len(records), 'retained assignment count differs')
    require(completed['source_hashes_unchanged'] is True, 'source freeze was not verified by main run')
    require(completed['api_calls'] == manifest['api_calls'] == 0, 'offline API declarations differ')
    return {'status': 'passed', 'archive': str(archive), 'retained_assignments_verified': len(records),
            'unique_trace_hashes_verified': len(traces), 'journal_equivalent': True,
            'planned_assignment_coverage_exact': True, 'source_hashes_verified': len(manifest['source_hashes']),
            'physical_records_verified': physical_records, 'physical_transitions_verified': physical_transitions,
            'committed_actions_verified': committed_actions, 'attention_counts_verified': dict(attention_totals),
            'tuning_selections_verified': len(selected), 'summary_rows_recomputed': len(summary),
            'gate_price_rows_recomputed': prices_checked, 'api_calls': 0,
            'factorial_effects_recomputed': effects_checked, 'representation_pairs_recomputed': representation_checked,
            'scope': 'independent offline archive audit; fixed-policy gate-price sensitivity, no retuning or LLM calls'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.output is not None and args.output.resolve().is_relative_to(args.archive.resolve()):
        parser.error('--output must be outside the evidence archive')
    try:
        result = verify(args.archive)
        status = 0
    except Exception as exc:
        result = {'status': 'failed', 'archive': str(args.archive.resolve()),
                  'error_type': type(exc).__name__, 'error': str(exc)}
        status = 1
    raw = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n'
    if args.output is not None:
        args.output.write_text(raw, encoding='utf-8')
    sys.stdout.write(raw)
    return status


if __name__ == '__main__':
    raise SystemExit(main())
