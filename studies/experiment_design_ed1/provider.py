"""Serial, journaled JSON responses. Network use is opt-in via OpenAIBackend.

Only visible output text and usage are stored; never raw response objects or
reasoning traces. An uncertain POST is never retried. Known IDs use retrieval.
"""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import time


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        stream.write(canonical(value) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


class HaltRun(RuntimeError):
    """Do not start another generation until this run-level issue is resolved."""


class UncertainSubmission(HaltRun):
    pass


class PendingResponse(HaltRun):
    pass


class SpendingLimit(HaltRun):
    pass


class EpisodeFailure(RuntimeError):
    """Known failure ends the episode. Other independent assignments may run."""


@dataclass(frozen=True)
class Call:
    role: str
    model: str
    reasoning: str
    max_output_tokens: int
    system: str
    payload: dict


@dataclass
class Reply:
    response_id: str
    status: str
    text: str = ''
    usage: dict = None
    error_code: str = None


class JournaledProvider:
    def __init__(self, directory, backend, *, max_usd=0, prices=None, max_calls=1000,
                 max_input_bytes=256000, max_polls=450, poll_seconds=2):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.backend = backend
        self.max_usd = max_usd
        self.prices = prices
        self.max_calls = max_calls
        self.max_input_bytes = max_input_bytes
        self.max_polls = max_polls
        self.poll_seconds = poll_seconds
        if type(max_calls) is not int or max_calls <= 0 or type(max_input_bytes) is not int or max_input_bytes <= 0:
            raise ValueError('invalid call/input limits')
        if type(max_polls) is not int or max_polls < 0 or poll_seconds < 0:
            raise ValueError('invalid polling limits')
        if not isfinite(max_usd) or max_usd < 0:
            raise ValueError('invalid dollar ceiling')
        if backend.live:
            if max_usd <= 0 or not prices or set(prices) != {'input', 'cached_input', 'output'}:
                raise ValueError('live calls require an explicit ED1 ceiling and input/cached_input/output prices per million')
            if any(not isfinite(v) or v < 0 for v in prices.values()) or prices['input'] <= 0 or prices['output'] <= 0:
                raise ValueError('invalid prices')
            if prices['cached_input'] > prices['input']:
                raise ValueError('cached input price exceeds uncached price')
        config = {'backend': backend.name, 'live': backend.live, 'max_usd': max_usd,
                  'prices': prices, 'max_calls': max_calls, 'max_input_bytes': max_input_bytes}
        with self._lock():
            path = self.directory / 'provider_config.json'
            if path.exists() and json.loads(path.read_text()) != config:
                raise HaltRun('provider configuration changed; record an explicit amendment in a new run')
            atomic_json(path, config)

    @contextmanager
    def _lock(self):
        path = self.directory / '.writer.lock'
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            raise HaltRun('provider journal locked; verify no writer is running before removing a stale lock') from None
        os.close(fd)
        try:
            yield
        finally:
            path.unlink()

    def _path(self, call_id):
        return self.directory / ('call-' + sha256(call_id.encode()).hexdigest() + '.json')

    def records(self):
        return [json.loads(p.read_text()) for p in sorted(self.directory.glob('call-*.json'))]

    def accounting(self):
        rows = self.records()
        known = sum(r.get('estimated_usd') or 0 for r in rows)
        reserved = sum(r['reservation_usd'] for r in rows if r.get('estimated_usd') is None)
        usage = {'input': 0, 'cached_input': 0, 'output': 0}
        for row in rows:
            for key in usage:
                usage[key] += (row.get('usage') or {}).get(key, 0)
        return {'generation_submissions': len(rows), 'live_generation_submissions': len(rows) if self.backend.live else 0,
                'estimated_known_usd': known, 'unknown_usage_reserved_usd': reserved,
                'tokens_with_reported_usage': usage, 'missing_usage_records': sum(r.get('usage') is None for r in rows),
                'active_provider_seconds': sum(r.get('active_seconds', 0) for r in rows)}

    def _reservation(self, call):
        if self.backend.live and 'json' not in canonical(call.payload).lower():
            # Responses JSON mode validates input, not top-level instructions.
            # Fail locally before journaling a submission or sending a POST.
            raise EpisodeFailure('json_mode_requires_json_in_input')
        size = len(call.system.encode('utf-8')) + len(canonical(call.payload).encode('utf-8'))
        if size > self.max_input_bytes:
            raise EpisodeFailure('input_byte_limit')
        if not self.backend.live:
            return 0.0
        # Conservative text-token reservation: one token per UTF-8 byte plus
        # 4096 framing tokens. Not a provider-side spending guarantee.
        return ((size + 4096) * self.prices['input'] + call.max_output_tokens * self.prices['output']) / 1e6

    def _accept(self, row, reply):
        if not reply.response_id:
            raise UncertainSubmission('provider did not return a response ID')
        if row.get('response_id') and reply.response_id != row['response_id']:
            raise HaltRun('retrieved response ID differs from the journal')
        row.update(response_id=reply.response_id, status=reply.status,
                   output_text=reply.text, usage=reply.usage, error_code=reply.error_code)
        if reply.usage is not None:
            u = reply.usage
            if set(u) != {'input', 'cached_input', 'output'} or any(type(v) is not int or v < 0 for v in u.values()) or u['cached_input'] > u['input']:
                raise HaltRun('invalid usage accounting')
            row['estimated_usd'] = (((u['input'] - u['cached_input']) * self.prices['input']
                                     + u['cached_input'] * self.prices['cached_input']
                                     + u['output'] * self.prices['output']) / 1e6) if self.backend.live else 0.0

    def complete(self, call_id, call):
        if call.role not in ('designer', 'selector', 'builder') or type(call.max_output_tokens) is not int or call.max_output_tokens <= 0:
            raise ValueError('invalid call contract')
        with self._lock():
            return self._complete_locked(call_id, call)

    def _complete_locked(self, call_id, call):
        path = self._path(call_id)
        request = asdict(call)
        digest = sha256(canonical(request).encode()).hexdigest()
        row = json.loads(path.read_text()) if path.exists() else None
        if row is not None and row['request_sha256'] != digest:
            raise HaltRun('request_conflict: same call ID has different inputs')
        blockers = [r for r in self.records() if r['status'] in ('submitting', 'uncertain_submission')]
        if blockers and (row is None or row['status'] in ('submitting', 'uncertain_submission')):
            raise UncertainSubmission('uncertain submission in journal; reconcile its response ID before new work')
        pending = [r for r in self.records() if r['status'] in ('queued', 'in_progress') and r['call_id'] != call_id]
        if pending and row is None:
            raise PendingResponse('retrieve the existing pending response before new work')
        if row is None:
            accounting = self.accounting()
            reservation = self._reservation(call)
            if accounting['generation_submissions'] >= self.max_calls:
                raise SpendingLimit('generation call limit reached')
            if accounting['estimated_known_usd'] + accounting['unknown_usage_reserved_usd'] + reservation > self.max_usd + 1e-12:
                raise SpendingLimit('insufficient remaining ceiling for the next call reservation')
            row = {'call_id': call_id, 'request': request, 'request_sha256': digest,
                   'status': 'submitting', 'response_id': None, 'reservation_usd': reservation,
                   'estimated_usd': None, 'usage': None, 'submitted_at_unix': time.time(), 'active_seconds': 0.0}
            atomic_json(path, row)
            started = time.perf_counter()
            try:
                reply = self.backend.submit(call)
                self._accept(row, reply)
            except Exception as exc:
                # Explicit HTTP rejection is terminal. Transport/5xx failures may
                # have created a response and must block all new POSTs.
                status = getattr(exc, 'status_code', None)
                row.update(status='rejected' if status is not None and 400 <= status < 500 else 'uncertain_submission',
                           error_type=type(exc).__name__, http_status=status)
                raise_error = EpisodeFailure('provider_rejected') if row['status'] == 'rejected' else UncertainSubmission('submission outcome unknown')
                raise raise_error from None
            finally:
                row['active_seconds'] += time.perf_counter() - started
                atomic_json(path, row)
        for _ in range(self.max_polls):
            if row['status'] not in ('queued', 'in_progress'):
                break
            started = time.perf_counter()
            try:
                if self.poll_seconds:
                    time.sleep(self.poll_seconds)
                self._accept(row, self.backend.retrieve(row['response_id']))
            except Exception as exc:
                row['retrieve_error_type'] = type(exc).__name__
                raise PendingResponse('known response is pending or could not be retrieved; resume with its ID') from None
            finally:
                row['active_seconds'] += time.perf_counter() - started
                atomic_json(path, row)
        if row['status'] in ('queued', 'in_progress'):
            raise PendingResponse('known response still pending; no new generation submitted')
        if row['status'] != 'completed':
            raise EpisodeFailure('provider_' + row['status'])
        try:
            def unique_object(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError('duplicate JSON key')
                    result[key] = value
                return result
            def no_constant(value):
                raise ValueError('nonfinite JSON constant')
            return json.loads(row['output_text'], object_pairs_hook=unique_object, parse_constant=no_constant)
        except (ValueError, TypeError):
            raise EpisodeFailure('invalid_json_output') from None

    def attach_recovered_id(self, call_id, response_id):
        """Explicit operator recovery only; retrieve before permitting new POSTs."""
        if not isinstance(response_id, str) or not response_id.startswith('resp_'):
            raise ValueError('a known response ID is required')
        with self._lock():
            path = self._path(call_id)
            row = json.loads(path.read_text())
            if row['status'] not in ('submitting', 'uncertain_submission') or row.get('response_id'):
                raise HaltRun('journal does not contain an unresolved ID-less submission')
            row.update(response_id=response_id, status='queued', recovery='operator_attached_known_id')
            atomic_json(path, row)


class OpenAIBackend:
    name = 'openai_responses_background_v1'
    live = True

    def __init__(self, *, allow_live=False, timeout=900, client=None):
        if not allow_live:
            raise ValueError('live backend requires explicit opt-in')
        if client is None:
            from openai import OpenAI
            client = OpenAI(max_retries=0, timeout=timeout)
        self.client = client

    @staticmethod
    def normalize(response):
        u = response.usage
        usage = None if u is None else {'input': u.input_tokens, 'output': u.output_tokens,
                                       'cached_input': getattr(u.input_tokens_details, 'cached_tokens', 0)}
        error_code = getattr(getattr(response, 'error', None), 'code', None)
        error_code = error_code or getattr(getattr(response, 'incomplete_details', None), 'reason', None)
        return Reply(response.id, response.status, response.output_text or '', usage, error_code)

    def submit(self, call):
        response = self.client.responses.create(
            model=call.model, instructions=call.system, input=canonical(call.payload),
            reasoning={'effort': call.reasoning}, max_output_tokens=call.max_output_tokens,
            text={'format': {'type': 'json_object'}}, store=True, background=True,
            service_tier='default',
        )
        return self.normalize(response)

    def retrieve(self, response_id):
        return self.normalize(self.client.responses.retrieve(response_id))
