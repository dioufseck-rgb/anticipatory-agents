"""Approved three-run pricing adapter; frozen Depot-1 sources stay unchanged.

Only reasoning-only pricing assignments can be submitted. No transition to
the remaining probe or other pilots is implemented. Credentials are passed
in memory and excluded from journals and approval artifacts.
"""
from hashlib import sha256
from pathlib import Path
import json
import math
import time

from studies.experiment_design_ed1.provider import atomic_json, HaltRun, PendingResponse, EpisodeFailure
from .provider import OpenAIBackend, JournaledProvider
from .interface import Config, DecisionHalted, run_decision
from .design import PRICES, score_outcome


ROOT = Path(__file__).resolve().parents[2]


def check_approval(plan_dir, approval_path):
    plan_path = Path(plan_dir) / 'plan.json'
    plan = json.loads(plan_path.read_text())
    approval = json.loads(Path(approval_path).read_text())
    if (approval.get('approved') is not True or not approval.get('approved_by')
        or approval.get('scope') != 'depot1_probe_pricing_only'
        or approval.get('plan_sha256') != sha256(plan_path.read_bytes()).hexdigest()
        or approval.get('max_usd') != 15 or approval.get('max_usd_per_run') != 5
        or approval.get('remaining_probe_approved') is not False
        or approval.get('main_comparison_approved') is not False):
        raise ValueError('approval must match the three-run $15/$5 pricing scope')
    if (plan['model'] != 'gpt-5.4-2026-03-05' or plan['reasoning'] != 'high'
        or plan['prices_per_million'] != PRICES):
        raise ValueError('unsupported frozen model or prices')
    for p, digest in plan['source_sha256'].items():
        if sha256((ROOT/p).read_bytes()).hexdigest() != digest:
            raise ValueError('frozen source changed: '+p)
    assignments = [r for r in plan['assignments'] if r['phase'] == 'pricing']
    if (len(assignments) != 3 or len({r['packet_id'] for r in assignments}) != 3
        or any(r['arm'] != 'reasoning_only' or r['repeat'] != 0 for r in assignments)):
        raise ValueError('unexpected pricing assignments')
    for packet_id, digest in plan['packet_sha256'].items():
        path = ROOT/'results/depot1/offline-001/packets'/f'{packet_id}.json'
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('frozen packet changed')
    if approval.get('live_adapter_sha256') != sha256(Path(__file__).read_bytes()).hexdigest():
        raise ValueError('live adapter changed since authorization record')
    return plan, approval, assignments


class ApprovedPricingBackend(OpenAIBackend):
    live = True
    name = 'openai_depot1_approved_native_pricing_v1'

    def __init__(self, plan_dir, approval_path, *, api_key=None, offline_client=None):
        check_approval(plan_dir, approval_path)
        self.deadline = None
        if offline_client is not None:
            self.client = offline_client
        else:
            if not api_key:
                raise ValueError('API credential is not configured')
            from openai import OpenAI
            self.client = OpenAI(api_key=api_key, base_url='https://api.openai.com/v1',
                                 max_retries=0, timeout=900)

    def begin_decision(self):
        self.deadline = time.monotonic() + 900

    def _bounded(self, method, value):
        remaining = 900 if self.deadline is None else self.deadline-time.monotonic()
        if remaining <= 0:
            raise PendingResponse('decision deadline ended; reconcile any known response without reposting')
        original = self.client
        if hasattr(original, 'with_options'):
            self.client = original.with_options(timeout=min(900, remaining))
        try:
            return method(value)
        finally:
            self.client = original

    def submit(self, call):
        p = call.payload
        if (call.model != 'gpt-5.4-2026-03-05' or call.reasoning != 'high'
            or call.role != 'selector' or call.max_output_tokens != 32768
            or [t.get('name') for t in p['tools']] != ['submit_plan']
            or p.get('tool_choice') != {'type':'function','name':'submit_plan'}):
            raise ValueError('only the approved reasoning-only final function is available')
        return self._bounded(super().submit, call)

    def retrieve(self, response_id):
        return self._bounded(super().retrieve, response_id)


class PricingProvider(JournaledProvider):
    def complete(self, call_id, call):
        try:
            reply = super().complete(call_id, call)
        except EpisodeFailure:
            self.check_accounting()
            raise
        self.check_accounting()
        return reply

    def check_accounting(self):
        # Check before the controller could request its one schema retry.
        accounting = self.accounting()
        if accounting['unknown_usage_reserved_usd'] or accounting['missing_usage_records']:
            raise HaltRun('completed response usage unresolved; do not submit another generation')
        if accounting['estimated_known_usd'] > 5:
            raise HaltRun('reported cost exceeds per-decision cap')
        for row in self.records():
            if (row['usage']['input'] > row['input_token_reservation']
                or row['usage']['output'] > row['output_token_reservation']
                or row['estimated_usd'] > row['reservation_usd'] + 1e-12):
                raise HaltRun('reported usage exceeds its reservation')


class NoCodeWorker:
    def run(self, source):
        raise AssertionError('pricing scope must never execute code')


def evaluate_sealed(packet_id, plan):
    """Private evaluation after commitment; never returned to a provider."""
    import numpy as np
    from .worlds import settings, evaluate_plans
    reference = json.loads((ROOT/'results/depot1/offline-001/comparison_PRIVATE.json').read_text())
    case = reference['cases'][packet_id]
    seeds = case['companion_PRIVATE']['scoring_seeds_PRIVATE']
    baseline = case['selected_plans']['packet_only_best_found']
    costs = evaluate_plans(settings()[packet_id], [plan, baseline], seeds)['cost']
    gap = costs[0] - costs[1]
    def mean_ci(x):
        mean = float(np.mean(x))
        radius = 1.96 * float(np.std(x, ddof=1)) / math.sqrt(len(x))
        return {'mean':mean,'ci95':[mean-radius,mean+radius]}
    return {'heldout_futures':len(seeds), 'business_cost_usd':mean_ci(costs[0]),
            'gap_to_evidence_best_found_usd':mean_ci(gap),
            'evidence_best_found_cost_usd':float(costs[1].mean()),
            'scope':'Signed paired difference from frozen evidence-based best found, not an exact optimality gap.'}


def run_pricing(plan_dir, approval_path, output, *, api_key=None, offline_client=None):
    plan, approval, assignments = check_approval(plan_dir, approval_path)
    backend = ApprovedPricingBackend(plan_dir, approval_path, api_key=api_key,
                                     offline_client=offline_client)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    atomic_json(output/'plan.json',plan)
    atomic_json(output/'approval.json',approval)
    rows = []
    def save(status):
        known = sum(r['accounting']['estimated_known_usd'] for r in rows)
        reserved = sum(r['accounting']['unknown_usage_reserved_usd'] for r in rows)
        atomic_json(output/'summary.json',{
            'status':status,'scope':'depot1_probe_pricing_only','planned_assignments':3,
            'started_assignments':len(rows),'rows':rows,
            'known_usage_usd':known,'unknown_usage_reserved_usd':reserved,
            'max_usd':15,'paid_submissions':sum(r['accounting']['live_generation_submissions'] for r in rows),
            'remaining_probe_launched':False,'main_comparison_launched':False,
            'unstarted_assignments':assignments[len(rows):]})
    for assignment in assignments:
        destination = output/'runs'/assignment['run_id']
        provider = PricingProvider(destination/'provider',backend,max_usd=5,prices=PRICES,
                                     max_calls=6, max_polls=450,poll_seconds=2)
        packet = json.loads((ROOT/'results/depot1/offline-001/packets'/f"{assignment['packet_id']}.json").read_text())
        halt = None
        backend.begin_decision()
        try:
            decision = run_decision(packet,'reasoning_only',provider,NoCodeWorker(),
                                    destination/'decision',assignment['run_id'],Config())
        except DecisionHalted as exc:
            decision = exc.result
            halt = exc.cause_type
        accounting = provider.accounting()
        score = score_outcome(packet,decision['final'],decision['status'],
                             lambda p:evaluate_sealed(assignment['packet_id'],p))
        row = {**assignment,'status':decision['status'],'final':decision['final'],
               'elapsed_seconds':decision['elapsed_seconds'],'schema_retries':decision['schema_retries'],
               'code_calls':decision['code_calls'],'accounting':accounting,'score':score}
        rows.append(row)
        if accounting['estimated_known_usd'] > 5:
            halt = 'usage_exceeded_per_run_cap'
        for record in provider.records():
            if record.get('estimated_usd') is not None and record['estimated_usd'] > record['reservation_usd'] + 1e-12:
                halt = 'usage_exceeded_reservation'
        atomic_json(destination/'sealed_score_PRIVATE.json',score)
        if halt:
            atomic_json(output/'halt.json',{'run_id':assignment['run_id'],'reason':halt})
        save('halted' if halt or accounting['unknown_usage_reserved_usd'] else 'in_progress')
        print(json.dumps({'run_id':assignment['run_id'],'status':decision['status'],
                          'known_usd':accounting['estimated_known_usd'],
                          'elapsed_seconds':decision['elapsed_seconds']}),flush=True)
        if halt or accounting['unknown_usage_reserved_usd']:
            return json.loads((output/'summary.json').read_text())
    check_approval(plan_dir,approval_path)
    save('completed')
    return json.loads((output/'summary.json').read_text())
