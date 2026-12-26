"""One public depot decision through native Responses function calls.

This module imports neither a hidden world nor an evaluator. The packet's
authority supplies the only final-plan validation rules. All transcripts are
public messages, public calls/results, and opaque reasoning-item markers.
"""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import time

from studies.depot0.controller import constitution_text
from studies.depot0.sandbox import CodeSession, Limits
from studies.experiment_design_ed1.provider import EpisodeFailure, HaltRun, SpendingLimit, atomic_json, canonical
from studies.depot1.provider import NativeCall, NativeReply, public_output


ARMS = ('control', 'constitution', 'reasoning_only')
PUBLIC_PACKET_KEYS = {'packet_id', 'manager_request', 'operating_specification',
                      'goals', 'authority', 'current_plan', 'records', 'records_sha256'}
COMMON_INSTRUCTIONS = """You are answering one manager's request using the supplied
operating packet. Follow its procedures, targets, costs and authority. Submit
one four-quarter plan with submit_plan when ready. The reasoning field is a
brief public rationale for the decision, not private reasoning or a detailed
chain of thought. State foreseen consequences concisely; unknown is allowed.
Quarter list order is quarters 1-4. Only the packet's granted choices are
authorized. After submission the exact plan is shown back. Confirm that plan
or correct it once using review_plan. That review receives no costs, scores,
new evidence or recommendation. No Python runs during review. A confirm
response must repeat the submitted plan exactly. A correction replaces it.
There are at most seven model generations in total, including confirmation
and retries. One schema-only retry is available for a malformed submission or
review within that total; it provides no new analysis or evidence.
"""
TOOL_INSTRUCTIONS = '''You may use execute_python if useful, at most four calls.
It provides Python's standard library and the exact public packet object at
/work/packet.json (not a wrapper). You may read that file directly and may keep
your own flat text files in /work across calls in this decision. No persistent
file is required. There is no network, repository, evaluator or credential
access. Each call is limited to 3 CPU seconds, 6 wall seconds, 256 MiB memory,
32 KiB source, 32 KiB per output log and 64 KiB per saved file. At most 16 files
totaling 128 KiB persist. Malformed calls and execution failures count toward
the four-call limit. Calls in one response run in their supplied order. No code
runs after the first valid plan submission. Tool errors may be corrected within the
remaining calls and generations.
'''


@dataclass(frozen=True)
class Config:
    model: str = 'gpt-5.4-2026-03-05'
    reasoning: str = 'high'
    max_output_tokens: int = 32768
    max_turns: int = 7
    max_code_calls: int = 4
    max_run_seconds: float = 900.
    max_code_bytes: int = 32768
    max_input_bytes: int = 128 * 1024
    max_usd: float = 5.


class WorkerUnavailable(HaltRun):
    """Isolation failed closed; the retained decision is available in result."""
    def __init__(self, result):
        super().__init__('isolated_worker_unavailable')
        self.result = result


class DecisionHalted(HaltRun):
    """Run-level provider halt after sealing the partial decision artifact."""
    def __init__(self, result, cause):
        super().__init__(f'Depot1 decision retained after {type(cause).__name__}')
        self.result = result
        self.cause_type = type(cause).__name__


def instructions(arm):
    if arm not in ARMS:
        raise ValueError('unknown Depot1 arm')
    text = COMMON_INSTRUCTIONS
    if arm != 'reasoning_only':
        text += TOOL_INSTRUCTIONS
    if arm == 'constitution':
        text += '\n' + constitution_text()
    return text


def _authority(packet):
    authority = packet['authority']
    base = {'technician_hours_options', 'deferral_fraction_options', 'quarters'}
    overtime = {'regular_hours_per_quarter', 'annual_overtime_hours_limit'}
    if not isinstance(authority, dict) or set(authority) not in (base, base | overtime):
        raise ValueError('invalid public authority')
    hours = authority['technician_hours_options']
    deferrals = authority['deferral_fraction_options']
    if type(authority['quarters']) is not int or authority['quarters'] != 4:
        raise ValueError('exactly four quarters required')
    if not isinstance(hours, list) or not hours or any(type(v) is not int or v <= 0 for v in hours):
        raise ValueError('invalid technician hours authority')
    if not isinstance(deferrals, list) or not deferrals or any(
        type(v) not in (int, float) or not isfinite(v) or not 0 <= v <= 1 for v in deferrals):
        raise ValueError('invalid deferral authority')
    if len(set(hours)) != len(hours) or len(set(deferrals)) != len(deferrals):
        raise ValueError('duplicate authority options')
    if overtime <= set(authority):
        if any(type(authority[key]) is not int or authority[key] < 0 for key in overtime):
            raise ValueError('invalid public overtime authority')
    return authority


def validate_plan(plan, packet):
    """Return canonical plan or raise ValueError; do not consult hidden state."""
    authority = _authority(packet)
    if not isinstance(plan, dict) or set(plan) != {'quarters'}:
        raise ValueError('plan must contain only quarters')
    quarters = plan['quarters']
    if not isinstance(quarters, list) or len(quarters) != 4:
        raise ValueError('plan must contain exactly four quarters')
    clean = []
    for quarter in quarters:
        if not isinstance(quarter, dict) or set(quarter) != {'technician_hours', 'deferral_fraction'}:
            raise ValueError('each quarter requires technician_hours and deferral_fraction only')
        hours, deferral = quarter['technician_hours'], quarter['deferral_fraction']
        if type(hours) is not int or hours not in authority['technician_hours_options']:
            raise ValueError('technician_hours is outside public authority')
        if type(deferral) not in (int, float) or not isfinite(deferral) or deferral not in authority['deferral_fraction_options']:
            raise ValueError('deferral_fraction is outside public authority')
        clean.append({'technician_hours': hours, 'deferral_fraction': float(deferral)})
    if 'annual_overtime_hours_limit' in authority:
        total = sum(max(0, q['technician_hours'] - authority['regular_hours_per_quarter']) for q in clean)
        if total > authority['annual_overtime_hours_limit']:
            raise ValueError('plan exceeds public annual overtime hours limit')
    return {'quarters': clean}


def _object(properties):
    return {'type': 'object', 'properties': properties,
            'required': list(properties), 'additionalProperties': False}


def function_tools(packet, arm='control', *, schema_only=False, review=False):
    if arm not in ARMS:
        raise ValueError('unknown Depot1 v2 arm')
    authority = _authority(packet)
    quarter = _object({
        'technician_hours': {'type': 'integer', 'enum': authority['technician_hours_options']},
        'deferral_fraction': {'type': 'number', 'enum': authority['deferral_fraction_options']},
    })
    plan = _object({'quarters': {'type': 'array', 'items': quarter, 'minItems': 4, 'maxItems': 4}})
    properties = {
        'reasoning': {'type': 'string', 'maxLength': 4000,
                      'description': 'Brief public rationale; do not provide private reasoning or chain of thought.'},
        'foreseen_consequences': {'type': 'string', 'maxLength': 4000},
    }
    if review:
        properties['disposition'] = {'type': 'string', 'enum': ['confirm', 'correct']}
    properties['plan'] = plan
    final = {'type': 'function', 'name': 'review_plan' if review else 'submit_plan', 'strict': True,
             'description': ('Confirm the displayed plan exactly, or correct it once.' if review else
                             'Submit an authorized four-quarter plan with brief public rationale.'),
             'parameters': _object(properties)}
    if arm == 'reasoning_only' or schema_only or review:
        return [final]
    return [{'type': 'function', 'name': 'execute_python', 'strict': True,
             'description': 'Run bounded Python with the exact public packet at /work/packet.json.',
             'parameters': _object({'code': {'type': 'string', 'maxLength': 32768}})}, final]


def review_message(plan):
    """Mechanical echo only. It deliberately knows no evaluator or costs."""
    return ('You submitted this plan:\n' + json.dumps(plan, allow_nan=False) +
            '\nConfirm it or correct it once using review_plan.')


def parse_arguments(value):
    if not isinstance(value, str):
        raise ValueError('function arguments must be a JSON string')
    def unique(pairs):
        obj = {}
        for key, val in pairs:
            if key in obj:
                raise ValueError('duplicate JSON key')
            obj[key] = val
        return obj
    def reject_constant(value):
        raise ValueError('non-finite JSON number')
    try:
        parsed = json.loads(value, object_pairs_hook=unique, parse_constant=reject_constant)
    except (ValueError, TypeError):
        raise ValueError('arguments must be valid JSON with unique keys and finite numbers') from None
    if not isinstance(parsed, dict):
        raise ValueError('arguments must be a JSON object')
    return parsed


def _validate_final(arguments, packet, *, initial=None):
    fields = {'plan', 'reasoning', 'foreseen_consequences'}
    if initial is not None:
        fields.add('disposition')
    if set(arguments) != fields:
        raise ValueError('Function arguments must contain only the required fields.')
    if any(not isinstance(arguments[key], str) or len(arguments[key]) > 4000
           for key in ('reasoning', 'foreseen_consequences')):
        raise ValueError('Public explanations must be strings of at most 4000 characters.')
    result = {'reasoning': arguments['reasoning'],
              'foreseen_consequences': arguments['foreseen_consequences'],
              'plan': validate_plan(arguments['plan'], packet)}
    if initial is not None:
        if arguments['disposition'] not in ('confirm', 'correct'):
            raise ValueError('disposition must be confirm or correct.')
        if arguments['disposition'] == 'confirm' and result['plan'] != initial['plan']:
            raise ValueError('A confirm response must repeat the displayed plan exactly; use correct to replace it.')
        result['disposition'] = arguments['disposition']
    return result


def _error(code, message):
    return {'status': 'error', 'error': code, 'message': message}


def run_decision(public_packet, arm, provider, worker, directory, run_id, config=None):
    """Run one offline-qualified session; one receipt for every public call.

    Real use passes the same CodeSession packet or worker=None. An injectable
    worker/provider permits offline failure testing without making API calls.
    """
    config = config or Config()
    if getattr(getattr(provider, 'backend', None), 'live', False):
        raise ValueError('Depot1 v2 live execution is disabled pending separate approval')
    if (config.max_turns != 7 or config.max_code_calls != 4 or
        type(config.max_output_tokens) is not int or not 0 < config.max_output_tokens <= 32768 or
        type(config.max_code_bytes) is not int or not 0 < config.max_code_bytes <= 32768 or
        type(config.max_input_bytes) is not int or not 0 < config.max_input_bytes <= 128 * 1024 or
        type(config.max_run_seconds) not in (int, float) or not isfinite(config.max_run_seconds) or not 0 < config.max_run_seconds <= 900 or
        type(config.max_usd) not in (int, float) or not isfinite(config.max_usd) or not 0 <= config.max_usd <= 5):
        raise ValueError('unsupported Depot1 v2 limits')
    if getattr(provider, 'max_usd', config.max_usd) > config.max_usd:
        raise ValueError('provider dollar ceiling exceeds decision ceiling')
    packet = deepcopy(public_packet)
    if not isinstance(packet, dict) or set(packet) != PUBLIC_PACKET_KEYS:
        raise ValueError('expected the exact public packet, with no wrapper or private fields')
    _authority(packet)
    encoded = json.dumps(packet, sort_keys=True, allow_nan=False).encode()
    if len(encoded) > config.max_input_bytes:
        raise ValueError('public packet exceeds input byte ceiling')
    system = instructions(arm)
    destination = Path(directory)
    destination.mkdir(parents=True, exist_ok=False)
    own_worker = worker is None
    if own_worker:
        worker = CodeSession(packet, Limits(max_source_bytes=config.max_code_bytes))
    if isinstance(worker, CodeSession) and worker.packet != encoded:
        raise ValueError('worker public packet differs from model public packet')
    first_input = [{'role': 'user', 'content': canonical(packet)}]
    next_input = first_input
    prior_input_bytes = 0
    previous_id = None
    initial = None
    final = None
    confirmation = None
    confirmation_attempts = 0
    records = []
    code_calls = generations = schema_retries = 0
    pending_retry = False
    status = 'generation_limit'
    failure = None
    provider_halt = None
    start = time.monotonic()
    seen_ids = set()
    for turn in range(config.max_turns):
        if time.monotonic() - start >= config.max_run_seconds:
            status = 'time_limit'
            break
        schema_only = pending_retry
        if schema_only:
            schema_retries += 1
            pending_retry = False
        reviewing = initial is not None
        if reviewing:
            confirmation_attempts += 1
        force_submission = turn >= config.max_turns - 2
        payload = {'input': next_input, 'tools': function_tools(packet, arm, schema_only=schema_only or force_submission, review=reviewing),
                   'previous_response_id': previous_id, 'prior_input_bytes': prior_input_bytes,
                   'prior_output_token_allowance': turn * config.max_output_tokens,
                   'tool_choice': {'type': 'function', 'name': 'review_plan' if reviewing else 'submit_plan'}
                                  if reviewing or schema_only or force_submission or arm == 'reasoning_only' else 'auto'}
        call = NativeCall('selector', config.model, config.reasoning, config.max_output_tokens, system, payload)
        generations += 1
        try:
            if len(system.encode()) + len(canonical(payload).encode()) > config.max_input_bytes:
                raise EpisodeFailure('input_byte_limit')
            reply = provider.complete(f'{run_id}:turn:{turn}', call)
        except EpisodeFailure as exc:
            status, failure = 'provider_failure', str(exc)
            records.append({'turn': turn, 'provider_failure': failure, 'schema_only_retry': schema_only})
            break
        except HaltRun as exc:
            provider_halt = exc
            status = 'spending_limit' if isinstance(exc, SpendingLimit) else 'provider_halt'
            failure = type(exc).__name__
            records.append({'turn': turn, 'provider_halt': failure, 'schema_only_retry': schema_only})
            break
        if isinstance(reply, dict):
            reply = NativeReply(**reply)
        outputs = public_output(reply.output)
        record = {'turn': turn, 'response_id': reply.response_id, 'status': reply.status,
                  'output_items': outputs, 'function_outputs': [],
                  'schema_only_retry': schema_only, 'phase': 'review' if reviewing else 'proposal', 'usage': reply.usage}
        records.append(record)
        incomplete = reply.status != 'completed'
        if incomplete:
            status = 'provider_failure'
            failure = 'response_not_completed'
        late = time.monotonic() - start >= config.max_run_seconds
        if late:
            record['late'] = True
            status = 'time_limit'
        next_input = []
        final_failed = False
        malformed_envelope = False
        unavailable = False
        function_count = 0
        for item in outputs:
            if item['type'] != 'function_call':
                continue
            function_count += 1
            name, call_id = item.get('name'), item.get('call_id')
            envelope_valid = isinstance(call_id, str) and bool(call_id) and call_id not in seen_ids
            if not envelope_valid:
                result = _error('invalid_call_id', 'A unique non-empty call_id is required.')
                malformed_envelope = True
            elif incomplete:
                result = _error('response_not_completed', 'The provider response did not complete; this call was not executed.')
            elif late:
                result = _error('time_limit', 'The decision wall-time allowance has ended.')
            elif final is not None:
                result = _error('decision_already_submitted', 'A reviewed final plan was already accepted; this call was not executed.')
            elif initial is not None and not reviewing:
                result = _error('review_pending', 'The submitted plan must first be shown back in a separate review turn; this call was not executed.')
            elif unavailable:
                result = _error('worker_unavailable', 'The isolation facility is unavailable.')
            elif final_failed:
                result = _error('schema_retry_pending', 'The malformed final must be corrected in the schema-only retry.')
            elif name == 'execute_python':
                if code_calls >= config.max_code_calls:
                    result = _error('code_limit', 'The four-call Python allowance is exhausted.')
                else:
                    code_calls += 1
                    if arm == 'reasoning_only' or schema_only or reviewing or force_submission:
                        result = _error('tool_not_available', 'Python is not available in this request.')
                    else:
                        try:
                            args = parse_arguments(item.get('arguments'))
                            if set(args) != {'code'} or not isinstance(args['code'], str):
                                raise ValueError('execute_python requires only a string code field')
                            if len(args['code'].encode()) > config.max_code_bytes:
                                raise ValueError('code exceeds the source byte allowance')
                        except ValueError as exc:
                            result = _error('invalid_arguments', str(exc))
                        else:
                            (destination / f'code-{code_calls:02}.py').write_text(args['code'], encoding='utf-8')
                            try:
                                result = worker.run(args['code'])
                            except Exception:
                                result = _error('worker_error', 'Code execution failed without a valid receipt.')
                            if result.get('status') == 'unavailable':
                                unavailable = True
            elif name == ('review_plan' if reviewing else 'submit_plan'):
                try:
                    candidate = _validate_final(parse_arguments(item.get('arguments')), packet, initial=initial if reviewing else None)
                except ValueError as exc:
                    result = _error('invalid_plan_schema', str(exc))
                    final_failed = True
                    if schema_only or schema_retries:
                        status = 'invalid_final'
                    elif turn + 1 >= config.max_turns:
                        status = 'schema_retry_unavailable'
                    else:
                        pending_retry = True
                        record['schema_retry_scheduled'] = True
                else:
                    if reviewing:
                        confirmation = candidate
                        final = {key: value for key, value in candidate.items() if key != 'disposition'}
                        result = {'status': 'accepted', 'plan': final['plan']}
                        status = 'completed'
                    else:
                        initial = candidate
                        result = {'status': 'pending_confirmation', 'plan': initial['plan']}
                        status = 'confirmation_required'
            else:
                result = _error('unknown_tool', 'Only the functions supplied in this request are available.')
            if isinstance(call_id, str):
                seen_ids.add(call_id)
            receipt = {'type': 'function_call_output', 'call_id': call_id,
                       'output': canonical(result)}
            record['function_outputs'].append(receipt)
            if envelope_valid:
                next_input.append(receipt)
            if time.monotonic() - start >= config.max_run_seconds and final is None:
                late = True
                status = 'time_limit'
        if not function_count:
            record['protocol_error'] = 'no_function_call'
            if not incomplete and not late:
                final_failed = True
                if schema_only or schema_retries:
                    status = 'invalid_final'
                elif turn + 1 >= config.max_turns:
                    status = 'schema_retry_unavailable'
                else:
                    pending_retry = True
                    record['schema_retry_scheduled'] = True
        # Review has one substantive opportunity. A malformed review may use
        # the one shared schema retry, but cannot reopen planning or code use.
        if reviewing and final is None and not final_failed and not incomplete and not late and not malformed_envelope:
            final_failed = True
            if schema_only or schema_retries:
                status = 'invalid_final'
            elif turn + 1 >= config.max_turns:
                status = 'schema_retry_unavailable'
            else:
                pending_retry = True
                record['schema_retry_scheduled'] = True
        phase_succeeded = final is not None if reviewing else initial is not None
        if schema_only and not phase_succeeded:
            status = 'invalid_final'
        atomic_json(destination / f'turn-{turn:02}.json', record)
        if unavailable:
            status = 'worker_unavailable'
            break
        if final is not None or incomplete or late or (schema_only and not phase_succeeded) or malformed_envelope or (final_failed and not pending_retry):
            if malformed_envelope and final is None and not late:
                status = 'invalid_call_envelope'
            break
        if not isinstance(reply.response_id, str) or not reply.response_id:
            status = 'invalid_response_id'
            break
        if pending_retry:
            function_name = 'review_plan' if reviewing else 'submit_plan'
            next_input.append({'role': 'user', 'content': f'Schema-only retry: correct the {function_name} argument schema using the same packet and displayed plan. No new analysis or Python call is requested. This is the single schema-only retry.'})
        elif initial is not None and not reviewing:
            message = review_message(initial['plan'])
            next_input.append({'role': 'user', 'content': message})
            record['review_message'] = message
            atomic_json(destination / f'turn-{turn:02}.json', record)
        prior_input_bytes += len(canonical(payload['input']).encode())
        previous_id = reply.response_id
    result = {'run_id': run_id, 'arm': arm, 'status': status, 'failure': failure,
              'interface_version': 'depot1-v2-confirmation',
              'initial_submission': initial, 'confirmation': confirmation,
              'confirmation_attempts': confirmation_attempts,
              'plan_changed': (final['plan'] != initial['plan']) if final is not None and initial is not None else None,
              'final': final, 'plan': final['plan'] if final else None,
              'code_calls': code_calls, 'turns': generations, 'generations': generations,
              'schema_retries': schema_retries, 'elapsed_seconds': time.monotonic() - start,
              'instruction_sha256': sha256(system.encode()).hexdigest(),
              'packet_sha256': sha256(encoded).hexdigest(),
              'behavior': {'model_built': None, 'form': None, 'worth_doing': None,
                           'coding_status': 'pending public artifact review; code use alone is not model construction'},
              'records': records}
    atomic_json(destination / 'decision.json', result)
    if own_worker:
        worker.files.clear()
    if status == 'worker_unavailable':
        raise WorkerUnavailable(result)
    if provider_halt is not None:
        raise DecisionHalted(result, provider_halt) from None
    return result
