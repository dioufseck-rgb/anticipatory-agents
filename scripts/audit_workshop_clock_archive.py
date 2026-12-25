#!/usr/bin/env python3
"""Verify a completed C2-WORKSHOP-0 archive without modifying its evidence.

Usage: python scripts/audit_workshop_clock_archive.py ARCHIVE [--output FILE]
The optional output must be outside ARCHIVE. Source files and archive payloads
are read only. Run only after the main experiment has written audit.json.
"""
from collections import Counter
import argparse
import csv
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies.situated_agent.workshop_clock_audit import audit_episode_result

POLICIES = ('reactive', 'periodic', 'rule_timer', 'model_timed')
TRACE_FIELDS = {'world_trace', 'agent_trace', 'decision_trace', 'model_queries'}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def read_json(path):
    raw = path.read_bytes()
    if path.suffix == '.gz':
        raw = gzip.decompress(raw)
    return json.loads(raw)


def canonical_hash(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return sha256(raw).hexdigest()


def close(actual, expected, label):
    require(type(actual) in (int, float) and type(expected) in (int, float) and
            math.isfinite(actual) and math.isfinite(expected) and
            math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-9),
            f'{label}: {actual!r} differs from recomputed {expected!r}')


def assignment_id(row):
    return (row['split'], row['case_index'], row['policy'], row['period'],
            row['notify'], row['delay'], row['attention_rate'], row['selector'])


def load_traces(archive, index):
    chunks, traces = {}, {}
    for filename in set(index.values()):
        path = (archive / filename).resolve()
        require(path.parent == archive, 'trace index references a path outside archive')
        chunks[filename] = read_json(path)
    seen = set()
    for filename, chunk in chunks.items():
        require(isinstance(chunk, dict), 'trace chunk is not a mapping')
        for key, payload in chunk.items():
            require(key not in seen, 'trace identity stored more than once across indexed chunks')
            seen.add(key)
            require(index.get(key) == filename, 'trace payload has missing or incorrect index entry')
            require(set(payload) == TRACE_FIELDS, 'trace payload fields differ from declared format')
            require(canonical_hash(payload) == key, 'canonical trace hash mismatch: ' + key)
            traces[key] = payload
    require(seen == set(index), 'index contains unresolved trace identities')
    return traces


def expected_assignments(manifest, selected):
    dials = [tuple(d) for d in manifest['dials']]
    ntune, ntest = len(manifest['tuning_inputs']), len(manifest['development_inputs'])
    expected = []
    for i in range(ntest):
        expected.append(('legacy_parity', i, 'reactive', None, 'all', 0, 0, 'rule'))
    for notify, attention, delay in dials:
        setting = f'{notify}/c{attention:g}/d{delay:g}'
        for period in manifest['periods']:
            for i in range(ntune):
                expected.append(('tuning', i, 'periodic', period, notify, delay, attention, 'rule'))
        for policy in POLICIES:
            for i in range(ntest):
                expected.append(('development', i, policy, selected[setting] if policy == 'periodic' else None,
                                 notify, delay, attention, 'rule'))
    spec = manifest['computed_diagnostics']
    for i in spec['cases']:
        for policy in spec['policies']:
            expected.append(('computed_diagnostic', i, policy, None, spec['notify'], spec['delay'], 0, 'computed'))
    return Counter(expected)


def verify_tuning(manifest, records, archived):
    by_setting = {row['setting']: row for row in archived}
    require(len(by_setting) == len(archived) == len(manifest['dials']), 'tuning setting coverage differs')
    selected = {}
    for notify, attention, delay in manifest['dials']:
        setting = f'{notify}/c{attention:g}/d{delay:g}'
        stored = by_setting[setting]
        scores = []
        for period in manifest['periods']:
            rows = [r for r in records if r['split'] == 'tuning' and r['setting'] == setting and r['period'] == period]
            require(len(rows) == len(manifest['tuning_inputs']), 'tuning case count differs at ' + setting)
            scores.append({'period': period, 'mean_cost': mean(r['total_cost'] for r in rows),
                           'mean_wakes': mean(r['wakeups'] for r in rows)})
        require(len(stored['scores']) == len(scores), 'tuning period count differs')
        saved_scores = {row['period']: row for row in stored['scores']}
        require(len(saved_scores) == len(scores), 'duplicate tuning period')
        for score in scores:
            require(score['period'] in saved_scores, 'tuning period missing')
            for name in ('mean_cost', 'mean_wakes'):
                close(saved_scores[score['period']][name], score[name], setting + ' tuning ' + name)
        chosen = min(scores, key=lambda row: (row['mean_cost'], row['mean_wakes'], -row['period']))['period']
        require(stored['selected_period'] == chosen, 'tuning selected period violates declared tie rule')
        selected[setting] = chosen
    return selected


def verify_summary(manifest, records, saved_rows, selected):
    indexed = {(row['setting'], row['policy']): row for row in saved_rows}
    require(len(indexed) == len(saved_rows) == len(manifest['dials']) * len(POLICIES),
            'summary setting/policy coverage differs')
    comparisons = []
    for notify, attention, delay in manifest['dials']:
        setting = f'{notify}/c{attention:g}/d{delay:g}'
        per_policy = {}
        for policy in POLICIES:
            rows = sorted((r for r in records if r['split'] == 'development' and r['setting'] == setting
                           and r['policy'] == policy), key=lambda r: r['case_index'])
            per_policy[policy] = rows
            require(len(rows) == len(manifest['development_inputs']), 'development case count differs')
            stored = indexed[setting, policy]
            require(stored['notify'] == notify, 'summary notification label differs')
            close(float(stored['attention']), attention, 'summary attention')
            close(float(stored['delay']), delay, 'summary delay')
            expected_period = selected[setting] if policy == 'periodic' else None
            actual_period = float(stored['period']) if stored['period'] else None
            require(actual_period == expected_period, 'summary period differs')
            expected = {'cases': len(rows), 'completed': sum(r['status'] == 'completed' for r in rows),
                        'mean_operating_cost': mean(r['operating_cost'] for r in rows),
                        'mean_attention_cost': mean(r['attention_cost'] for r in rows),
                        'mean_total_cost': mean(r['total_cost'] for r in rows),
                        'mean_wakes': mean(r['wakeups'] for r in rows),
                        'rejected_actions': sum(r['rejected_actions'] for r in rows),
                        'invalidated_decisions': sum(r['invalidated_decisions'] for r in rows)}
            for name, value in expected.items():
                close(float(stored[name]), value, setting + '/' + policy + ' ' + name)
        differences = [a['total_cost'] - b['total_cost']
                       for a, b in zip(per_policy['model_timed'], per_policy['rule_timer'])]
        comparisons.append({'notify': notify, 'delay': delay, 'attention': attention,
                            'wins': sum(d < -1e-8 for d in differences),
                            'ties': sum(abs(d) <= 1e-8 for d in differences),
                            'losses': sum(d > 1e-8 for d in differences),
                            'mean_difference': mean(differences)})
    return comparisons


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
    records = read_json(archive / 'records.json.gz')
    journal = gzip.decompress((archive / 'assignment_journal.jsonl.gz').read_bytes())
    require(records == [json.loads(line) for line in journal.splitlines()], 'records and assignment journal differ')
    require(set(index) == {row['trace_key'] for row in records}, 'trace index and retained assignments differ')
    require(not (archive / 'pending_traces.json.gz').exists(), 'completed archive still has pending trace checkpoint')
    physical_records, physical_transitions, committed_actions, inspection_results = 0, 0, 0, 0
    independent = {}
    for row in records:
        split, i = row['split'], row['case_index']
        inputs_key, outcomes_key = (('tuning_inputs', 'tuning_outcomes_EVALUATOR_ONLY') if split == 'tuning'
                                   else ('development_inputs', 'development_outcomes_EVALUATOR_ONLY'))
        require(type(i) is int and 0 <= i < len(manifest[inputs_key]), 'case index outside declared inputs')
        result = {**row, **traces[row['trace_key']]}
        checked = audit_episode_result(manifest[inputs_key][i], manifest[outcomes_key][i], result,
                                       horizon=manifest['horizon'], unfinished_penalty=manifest['unfinished_penalty'],
                                       attention_rate=row['attention_rate'])
        require(checked == row['independent_audit'], 'saved per-assignment audit differs from recomputation')
        rejected = sum(event['kind'] == 'action_rejected' for event in result['world_trace'])
        invalidated = sum(event['event'] == 'decision_invalidated' for event in result['agent_trace'])
        require(row['rejected_actions'] == rejected, 'rejected-action count differs from trace')
        require(row['invalidated_decisions'] == invalidated, 'invalidated-decision count differs from trace')
        require(row['llm_calls'] == 0, 'unexpected LLM calls in offline run')
        physical_records += checked['records_checked']
        physical_transitions += checked['physical_transitions_checked']
        committed_actions += checked['actions_checked']
        inspection_results += checked['first_inspections_checked']
        identity = assignment_id(row)
        require(identity not in independent, 'duplicate retained assignment')
        independent[identity] = checked
    selected = verify_tuning(manifest, records, read_json(archive / 'tuning.json'))
    require(Counter(assignment_id(row) for row in records) == expected_assignments(manifest, selected),
            'retained assignments differ from the complete declared design')
    with (archive / 'summary.csv').open(newline='', encoding='utf-8') as stream:
        summaries = list(csv.DictReader(stream))
    comparisons = verify_summary(manifest, records, summaries, selected)
    require(comparisons == completed['model_simple_pairs'], 'model/simple pair results differ from recomputation')
    require(completed['physical_records_checked'] == physical_records, 'aggregate physical audit count differs')
    require(completed['unique_traces'] == len(traces), 'unique trace count differs')
    require(completed['retained_assignments'] == len(records), 'retained assignment count differs')
    require(completed['primary_assignments'] == sum(r['split'] in ('tuning', 'development') for r in records),
            'primary assignment count differs')
    require(completed['legacy_parity_cases'] == sum(r['split'] == 'legacy_parity' for r in records),
            'legacy parity count differs')
    require(completed['computed_diagnostics'] == sum(r['split'] == 'computed_diagnostic' for r in records),
            'computed diagnostic count differs')
    require(completed['api_calls'] == manifest['api_calls'] == 0 and completed['api_usd'] == 0,
            'offline cost declarations differ')
    return {'status': 'passed', 'archive': str(archive), 'retained_assignments_verified': len(records),
            'unique_trace_hashes_verified': len(traces), 'journal_equivalent': True,
            'planned_assignment_coverage_exact': True, 'source_hashes_verified': len(manifest['source_hashes']),
            'physical_records_verified': physical_records, 'physical_transitions_verified': physical_transitions,
            'committed_actions_verified': committed_actions, 'first_inspection_results_verified': inspection_results,
            'tuning_selections_verified': len(selected), 'summary_rows_recomputed': len(summaries),
            'paired_comparisons_recomputed': len(comparisons), 'api_calls': 0,
            'scope': 'offline archive verification; no new policy evaluation or LLM calls'}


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
        result = {'status': 'failed', 'error_type': type(exc).__name__, 'error': str(exc),
                  'archive': str(args.archive.resolve())}
        status = 1
    raw = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n'
    if args.output is not None:
        args.output.write_text(raw, encoding='utf-8')
    sys.stdout.write(raw)
    return status


if __name__ == '__main__':
    raise SystemExit(main())
