"""Reconcile the four frozen pricing trials offline; never calls a provider.

Run from the repository root with the project environment:
  python results/depot0/pricing-live-001/audit_live.py
"""
from hashlib import sha256
from pathlib import Path
import json
import math
import re
import statistics
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from studies.depot0.experiment import check_plan
from studies.depot0.scorer import score_final


def main():
    live = Path(__file__).resolve().parent
    plan = json.loads((live / 'plan.json').read_text())
    summary = json.loads((live / 'summary.json').read_text())
    approval = json.loads((live / 'approval.json').read_text())
    packets = ROOT / 'results/depot0/offline-002/packets'
    checks = {'frozen_sources_packets_assignments': check_plan(packets, plan)}
    checks['approval_matches_plan'] = (
        approval['approved'] is True
        and approval['scope'] == plan['scope'] == 'pricing_4'
        and approval['plan_sha256'] == sha256((live / 'plan.json').read_bytes()).hexdigest()
    )
    calls = [json.loads(p.read_text()) for p in sorted((live / 'provider').glob('call-*.json'))]
    decisions = {a['run_id']: json.loads((live / 'runs' / a['run_id'] / 'decision.json').read_text())
                 for a in plan['assignments']}
    rows = summary['rows']
    checks['four_original_assignments_retained'] = (
        len(rows) == len(decisions) == len(calls) == 4
        and [r['run_id'] for r in rows] == [a['run_id'] for a in plan['assignments']]
        and len({c['call_id'] for c in calls}) == 4
        and {c['call_id'] for c in calls} == {a['run_id'] + ':turn:0' for a in plan['assignments']}
    )
    checks['provider_usage_complete'] = all(c['status'] == 'completed' and c['usage'] for c in calls)
    prices = approval['prices_per_million']
    def price(c):
        u = c['usage']
        return ((u['input'] - u['cached_input']) * prices['input']
                + u['cached_input'] * prices['cached_input']
                + u['output'] * prices['output']) / 1_000_000
    total = sum(price(c) for c in calls)
    checks['token_pricing_matches_journals'] = all(math.isclose(price(c), c['estimated_usd'], abs_tol=1e-12) for c in calls)
    checks['summary_cost_matches'] = math.isclose(total, summary['accounting']['estimated_known_usd'], abs_tol=1e-12)
    checks['within_approved_cap'] = total <= approval['max_usd']
    checks['no_unresolved_usage'] = (summary['accounting']['missing_usage_records'] == 0
                                   and summary['accounting']['unknown_usage_reserved_usd'] == 0)
    checks['scores_reproduce'] = all(
        row['score'] == score_final(row['packet_id'], decisions[row['run_id']]['final'],
                                   failure=None if row['decision_status'] == 'completed' else row['decision_status'])
        for row in rows)
    checks['failures_retained'] = all(
        row['score']['fallback_used'] and not row['score']['valid_decision']
        and not row['score']['optimal_valid_decision']
        for row in rows if row['decision_status'] != 'completed')
    checks['zero_code_execution_receipts'] = (
        all(d['code_calls'] == 0 for d in decisions.values())
        and not list((live / 'runs').glob('*/code-*.py'))
        and not list((live / 'runs').glob('*/turn-*.json')))
    # Inspect only retained experiment records. Report a boolean, never content.
    sensitive_paths = [live / 'approval.json', live / 'summary.json', live / 'plan.json',
                       *list((live / 'provider').glob('*.json')),
                       *list((live / 'runs').glob('*/decision.json'))]
    key_pattern = re.compile(rb'sk-(?:proj-)?[A-Za-z0-9_-]{20,}')
    checks['no_api_credential_pattern_in_retained_records'] = all(
        key_pattern.search(p.read_bytes()) is None for p in sensitive_paths)
    seconds = [d['elapsed_seconds'] for d in decisions.values()]
    observed_tokens = {k: sum(c['usage'][k] for c in calls) for k in ('input', 'cached_input', 'output')}
    checks['token_totals_match'] = observed_tokens == summary['accounting']['tokens_with_reported_usage']
    result = {
        'schema': 'depot0-live-pricing-audit-v1', 'date': '2026-12-25',
        'all_checks_passed': all(checks.values()), 'checks': checks,
        'assignments': 4, 'accepted_decisions': sum(r['score']['valid_decision'] for r in rows),
        'failed_decisions': sum(not r['score']['valid_decision'] for r in rows),
        'optimal_valid_decisions': sum(r['score']['optimal_valid_decision'] for r in rows),
        'code_calls': sum(d['code_calls'] for d in decisions.values()),
        'usage_derived_usd': total, 'invoice_reconciled': False, 'tokens': observed_tokens,
        'decision_elapsed_seconds_total': sum(seconds),
        'decision_elapsed_seconds_mean': statistics.mean(seconds),
        'decision_elapsed_seconds_range': [min(seconds), max(seconds)],
        'forty_runs_linear_cost_projection_usd': total * 10,
        'forty_runs_linear_seconds_projection': sum(seconds) * 10,
        'projection_limit': 'Four confounded single-turn trials. All observed failed-call charges are included; no successful multi-turn/code exchange was observed or priced. Not a budget guarantee.',
        'behavior_review_blinded': False,
        'scope_limit': 'Pricing and interface qualification only; no treatment effect or general construction claim.',
        'source_summary_sha256': sha256((live / 'summary.json').read_bytes()).hexdigest(),
    }
    (live / 'audit.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result['all_checks_passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
