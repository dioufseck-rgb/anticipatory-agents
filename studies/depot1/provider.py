"""Offline-qualified native Responses adapter and conservative journal.

The ED1 journal supplies serialized reservations, uncertain-POST stops and
known-ID retrieval. This module replaces JSON-mode requests with native tools.
Only public output items survive normalization. Production live construction
is deliberately disabled until a separately approved Depot1 plan exists.
"""
from dataclasses import dataclass, field
from copy import deepcopy

from studies.experiment_design_ed1.provider import (
    Call, EpisodeFailure, HaltRun, JournaledProvider as BaseJournaledProvider,
    Reply, SpendingLimit, canonical,
)


NativeCall = Call


@dataclass
class NativeReply:
    response_id: str
    status: str = 'completed'
    output: list = field(default_factory=list)
    usage: dict | None = None
    error_code: str | None = None


def _get(value, key, default=None):
    return value.get(key, default) if isinstance(value, dict) else getattr(value, key, default)


def public_output(items):
    """Whitelist public fields without materializing raw SDK/reasoning objects."""
    result = []
    for item in items or []:
        kind = _get(item, 'type')
        if kind == 'function_call':
            clean = {'type': kind}
            for key in ('id', 'call_id', 'name', 'arguments', 'status'):
                value = _get(item, key)
                if value is not None:
                    # Arguments are public tool inputs, including malformed ones.
                    try:
                        canonical(value)
                    except (TypeError, ValueError):
                        value = '[non-JSON public field omitted]'
                    clean[key] = deepcopy(value)
        elif kind == 'message':
            content = []
            for part in _get(item, 'content', []) or []:
                typ = _get(part, 'type')
                key = 'text' if typ == 'output_text' else 'refusal' if typ == 'refusal' else None
                if key and isinstance(_get(part, key), str):
                    content.append({'type': typ, key: _get(part, key)})
            clean = {'type': kind, 'role': 'assistant', 'content': content}
            if isinstance(_get(item, 'id'), str):
                clean['id'] = _get(item, 'id')
        elif kind == 'reasoning':
            # Never save summaries, encrypted contents, or arbitrary item fields.
            clean = {'type': 'reasoning', 'content_omitted': True}
            if isinstance(_get(item, 'id'), str):
                clean['id'] = _get(item, 'id')
        else:
            clean = {'type': kind if isinstance(kind, str) else 'unknown',
                     'unsupported_item': True}
        result.append(clean)
    return result


class OpenAIBackend:
    """Native SDK-shaped transport using an explicitly injected offline client.

    No SDK construction, environment/credential read, or live CLI is provided.
    The shape is exercised with a recording client, not a paid API call.
    """
    name = 'openai_responses_native_offline_v1'
    live = False

    def __init__(self, *, client=None, offline_client=False, allow_live=False):
        if allow_live:
            raise ValueError('Depot1 live transport disabled pending an approved plan')
        if client is None or offline_client is not True:
            raise ValueError('an explicitly offline injected client is required')
        self.client = client

    @staticmethod
    def normalize(response):
        u = _get(response, 'usage')
        details = _get(u, 'input_tokens_details')
        usage = None if u is None else {
            'input': _get(u, 'input_tokens'),
            'cached_input': _get(details, 'cached_tokens', 0),
            'output': _get(u, 'output_tokens'),
        }
        error = _get(_get(response, 'error'), 'code') or _get(
            _get(response, 'incomplete_details'), 'reason')
        visible = {'response_id': _get(response, 'id'), 'status': _get(response, 'status'),
                   'output': public_output(_get(response, 'output', [])),
                   'usage': usage, 'error_code': error}
        return Reply(visible['response_id'], visible['status'], canonical(visible), usage, error)

    def submit(self, call):
        p = call.payload
        request = dict(model=call.model, instructions=call.system,
                       input=deepcopy(p['input']), tools=deepcopy(p['tools']),
                       tool_choice=deepcopy(p.get('tool_choice', 'auto')),
                       parallel_tool_calls=True, reasoning={'effort': call.reasoning},
                       max_output_tokens=call.max_output_tokens, store=True,
                       background=True, service_tier='default')
        if p.get('previous_response_id'):
            request['previous_response_id'] = p['previous_response_id']
        return self.normalize(self.client.responses.create(**request))

    def retrieve(self, response_id):
        return self.normalize(self.client.responses.retrieve(response_id))


class JournaledProvider(BaseJournaledProvider):
    """ED1 accounting with native request/context and token reservations."""
    def __init__(self, directory, backend, *, max_usd=5., prices=None,
                 max_calls=6, max_input_bytes=128 * 1024,
                 max_total_input_tokens=2_000_000,
                 max_total_output_tokens=6 * 32768, **kwargs):
        for value in (max_total_input_tokens, max_total_output_tokens):
            if type(value) is not int or value <= 0:
                raise ValueError('invalid total token ceiling')
        self.max_total_input_tokens = max_total_input_tokens
        self.max_total_output_tokens = max_total_output_tokens
        super().__init__(directory, backend, max_usd=max_usd, prices=prices,
                         max_calls=max_calls, max_input_bytes=max_input_bytes, **kwargs)
        # Frozen journal configuration includes token ceilings, not just dollars.
        from studies.experiment_design_ed1.provider import atomic_json
        import json
        path = self.directory / 'native_limits.json'
        limits = {'max_total_input_tokens': max_total_input_tokens,
                  'max_total_output_tokens': max_total_output_tokens}
        with self._lock():
            if path.exists() and json.loads(path.read_text()) != limits:
                raise HaltRun('native token ceilings changed')
            atomic_json(path, limits)

    @staticmethod
    def input_reservation(call):
        p = call.payload
        prior_bytes = p.get('prior_input_bytes', 0)
        prior_output = p.get('prior_output_token_allowance', 0)
        if any(type(x) is not int or x < 0 for x in (prior_bytes, prior_output)):
            raise ValueError('invalid context reservation')
        size = len(call.system.encode()) + len(canonical(p).encode())
        # Byte/token upper bound for public text plus all previous generated
        # token allowances, including internal reasoning retained server-side.
        return size + prior_bytes + prior_output + 4096

    def _reservation(self, call):
        size = len(call.system.encode()) + len(canonical(call.payload).encode())
        if size > self.max_input_bytes:
            raise EpisodeFailure('input_byte_limit')
        current_input = self.input_reservation(call)
        # The frozen standard, nonregional rates do not include long-context
        # multipliers. Refuse before a POST when the conservative bound crosses
        # the pricing threshold; do not silently under-reserve that request.
        if current_input > 272000:
            raise EpisodeFailure('conservative_context_limit')
        used_input = used_output = 0
        for row in self.records():
            usage = row.get('usage')
            used_input += usage['input'] if usage is not None else self.input_reservation(Call(**row['request']))
            used_output += usage['output'] if usage is not None else row['request']['max_output_tokens']
        if used_input + current_input > self.max_total_input_tokens:
            raise SpendingLimit('insufficient input token ceiling for reservation')
        if used_output + call.max_output_tokens > self.max_total_output_tokens:
            raise SpendingLimit('insufficient output token ceiling for reservation')
        if not self.backend.live:
            return 0.
        return (current_input * self.prices['input'] +
                call.max_output_tokens * self.prices['output']) / 1e6

    def _accept(self, row, reply):
        # All adapters must supply a public envelope; sanitize again before any
        # disk write so an injected backend cannot accidentally retain reasoning.
        import json
        raw = json.loads(reply.text)
        safe = {'response_id': reply.response_id, 'status': reply.status,
                'output': public_output(raw.get('output', [])),
                'usage': reply.usage, 'error_code': reply.error_code}
        reply = Reply(reply.response_id, reply.status, canonical(safe), reply.usage, reply.error_code)
        super()._accept(row, reply)
        row['output_items'] = safe['output']
        row['input_token_reservation'] = self.input_reservation(Call(**row['request']))
        row['output_token_reservation'] = row['request']['max_output_tokens']

    def complete(self, call_id, call):
        value = super().complete(call_id, call)
        return NativeReply(**value)


NativeJournaledProvider = JournaledProvider
