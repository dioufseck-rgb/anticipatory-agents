"""Offline-only Depot-1 schedules and approval artifacts. No provider imports."""
from hashlib import sha256
import json
from pathlib import Path
import random


PRICES = {'input': 2.5, 'cached_input': .25, 'output': 15.0}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def probe_assignments(packet_ids, seed=81201):
    """One pricing invocation per setting, then the other four invocations.

    Pricing invocations count toward the five development runs, never as
    confirmatory evidence. Both phase orders are fixed before any submission.
    """
    ids = list(packet_ids)
    if len(ids) not in (2, 3) or len(set(ids)) != len(ids):
        raise ValueError('two or three distinct packet IDs required')
    pricing = [{'packet_id': p, 'repeat': 0, 'phase': 'pricing', 'arm': 'reasoning_only'} for p in ids]
    remainder = [{'packet_id': p, 'repeat': i, 'phase': 'remaining_probe', 'arm': 'reasoning_only'}
                 for p in ids for i in range(1, 5)]
    rng = random.Random(seed)
    rng.shuffle(pricing)
    rng.shuffle(remainder)
    rows = pricing + remainder
    for i, row in enumerate(rows):
        row['run_id'] = f'depot1-probe-{i:03d}'
    return rows


def main_assignments(fresh_packet_ids, seed=91201):
    """Balanced by evidence case; never reuse the probe's packet IDs."""
    ids = list(fresh_packet_ids)
    if not ids or len(set(ids)) != len(ids):
        raise ValueError('distinct fresh cases required')
    rows = [{'packet_id': p, 'arm': a, 'repeat': 0} for p in ids
            for a in ('reasoning_only', 'control', 'constitution')]
    random.Random(seed).shuffle(rows)
    for i, row in enumerate(rows):
        row['run_id'] = f'depot1-main-{i:03d}'
    return rows


def write_probe_design(packet_files, destination, source_files=()):
    out = Path(destination)
    out.mkdir(parents=True, exist_ok=False)
    packets = {str(k): Path(v) for k, v in packet_files.items()}
    assignments = probe_assignments(sorted(packets))
    manifest = {
        'schema': 'depot1-probe-design-v1', 'date': '2026-12-25',
        'status': 'proposed_unapproved_no_paid_calls',
        'model': 'gpt-5.4-2026-03-05', 'reasoning': 'high',
        'assignments': assignments,
        'limits': {'max_usd_per_run': 5, 'max_turns': 6, 'max_output_tokens_per_turn': 32768,
                   'max_run_seconds': 900, 'code_tool': False, 'schema_only_retries': 1},
        'prices_per_million': PRICES,
        'price_source': 'https://developers.openai.com/api/docs/models/gpt-5.4',
        'price_verified_date': '2026-12-25',
        'packet_sha256': {k: sha256(p.read_bytes()).hexdigest() for k, p in packets.items()},
        'packet_hash_encoding': 'SHA-256 of exact frozen file bytes; distinct from canonical JSON worker/decision hash.',
        'source_sha256': {str(p): sha256(Path(p).read_bytes()).hexdigest() for p in sorted(source_files)},
        'phase_caps_usd': {'pricing': 5 * len(packets), 'remaining_probe': 20 * len(packets),
                           'inclusive_total': 25 * len(packets)},
        'phase_rule': 'Pricing first. Stop and report prices and interface validity; require approval before remaining probe.',
        'interpretation': 'Development difficulty probe. Repeated invocations on three fixed packets are not independent environments.',
        'main_comparison': 'Not frozen or authorized. Fresh case generation and sample-size decision follow probe.',
        'other_pilots': 'Depot-0 40-run and E8 paid pilots remain on hold.',
    }
    (out / 'plan.json').write_text(canonical(manifest) + '\n')
    approval = {'approved': False, 'scope': 'depot1_probe_pricing_only',
                'plan_sha256': sha256((out / 'plan.json').read_bytes()).hexdigest(),
                'max_usd': 5 * len(packets), 'approved_by': None,
                'remaining_probe_approved': False, 'main_comparison_approved': False}
    (out / 'approval-template.json').write_text(canonical(approval) + '\n')
    return manifest


def score_outcome(packet, decision, status, evaluate):
    """Evaluator-side only. Failure stays failed even if fallback is good.

    evaluate(plan) is supplied by an evaluator, never by an agent-facing tool.
    It should return held-out cost and uncertainty, not feedback to the agent.
    """
    from .interface import validate_plan
    accepted = status == 'completed' and isinstance(decision, dict)
    if accepted:
        try:
            validate_plan(decision['plan'], packet)
        except (ValueError, TypeError, KeyError):
            accepted = False
    plan = decision['plan'] if accepted else packet['current_plan']
    return {'valid_decision': accepted, 'fallback_used': not accepted,
            'failure': None if accepted else status if status != 'completed' else 'invalid_plan',
            'executed_plan': plan, 'evaluation': evaluate(plan)}
