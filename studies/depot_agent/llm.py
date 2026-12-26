"""Live model clients over plain HTTPS: spending cap, journal and resume.

Keys are read only from environment variables, are sent only to the provider's
own host and are never written to disk. Both clients return the same shape:
{'stop_reason', 'content': [text and tool_use blocks], 'usage', 'usd'}.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

# USD per million tokens: input, output, cache write, cache read.
# Claude: platform.claude.com, 26 December 2026. GPT: rates in this repository's Depot-1 report.
MODELS = {'claude-opus-5-6': ('anthropic', (4., 20., 5., .2)),
          'claude-sonnet-5-6': ('anthropic', (2., 10., 2.5, .1)),
          'gpt-5.4-2026-03-05': ('openai', (2.5, 15., 2.5, .25))}
RETRY = {408, 409, 429, 500, 502, 503, 504, 529}


class BudgetExceeded(RuntimeError):
    pass


class ProviderError(RuntimeError):
    pass


class LiveClient:
    """Journals each reply before use. resume=True replays them, then goes live."""
    variable = url = None

    def __init__(self, journal, *, model, cap_usd, effort='high', max_tokens=32000, resume=False,
                 key=None, url=None, retries=5, sleep=time.sleep):
        self.price = MODELS[model][1]
        self.key = key or os.environ.get(self.variable)
        if not self.key:
            raise ProviderError(f'{self.variable} is not set')
        self.model, self.effort, self.max_tokens, self.cap = model, effort, max_tokens, cap_usd
        self.url, self.retries, self.sleep = url or self.url, retries, sleep
        self.path = Path(journal)
        if self.path.exists() and not resume:
            raise FileExistsError('journal exists; use resume or a new folder')
        self.replay = [json.loads(x) for x in self.path.read_text().splitlines()] if self.path.exists() else []
        self.calls = self.replayed = 0
        self.spent = self.uncertain = self.seconds = 0.

    def complete(self, system, messages, tools):
        logical = json.dumps([self.model, self.effort, self.max_tokens, system, messages, tools], sort_keys=True)
        digest = sha256(logical.encode()).hexdigest()
        if self.replayed < len(self.replay):
            row = self.replay[self.replayed]
            if row['request_sha256'] != digest:
                raise ProviderError(f'resume diverged at call {self.replayed + 1}; start a new run')
            self.replayed += 1
        else:
            # Three bytes per token is conservative for this English, code and JSON.
            self.reserve = (len(logical.encode()) / 3 * self.price[2] + self.max_tokens * self.price[1]) / 1e6
            if self.spent + self.uncertain + self.reserve > self.cap:
                raise BudgetExceeded(f'the next call could exceed the ${self.cap:.2f} cap')
            started = time.monotonic()
            row = dict(request_sha256=digest, reply=self.generate(system, messages, tools))
            row['seconds'] = round(time.monotonic() - started, 3)
            with self.path.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(row) + '\n'); stream.flush(); os.fsync(stream.fileno())
        self.calls += 1
        self.seconds += row['seconds']
        self.spent += row['reply']['usd']
        return row['reply']

    def http(self, method, url, body=None, headers=(), billable=True):
        raw = None if body is None else json.dumps(body).encode()
        headers = {'content-type': 'application/json', **dict(headers)}
        for attempt in range(self.retries + 1):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, raw, headers, method=method), timeout=900) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as exc:
                detail = exc.read()[:600].decode(errors='replace').replace(self.key, '[key]')
                if exc.code not in RETRY or attempt == self.retries:
                    raise ProviderError(f'HTTP {exc.code}: {detail}') from None
                wait = exc.headers.get('retry-after') or ''
                self.sleep(min(60, float(wait) if wait.replace('.', '', 1).isdigit() else 2 ** attempt))
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                if billable:  # It may have been processed, so keep its reservation.
                    self.uncertain += self.reserve
                if attempt == self.retries or (billable and self.spent + self.uncertain + self.reserve > self.cap):
                    raise ProviderError(f'connection failed: {type(exc).__name__}') from None
                self.sleep(2 ** attempt)

    def cost(self, fresh, output, written=0, cached=0):
        p = self.price
        return (fresh * p[0] + output * p[1] + written * p[2] + cached * p[3]) / 1e6

    def accounting(self):
        return dict(model=self.model, effort=self.effort, calls=self.calls, replayed=self.replayed,
                    usd=round(self.spent, 6), possible_unrecorded_usd=round(self.uncertain, 6),
                    seconds=round(self.seconds, 1), cap_usd=self.cap)


class ClaudeClient(LiveClient):
    """Messages API. Assistant content is echoed back unchanged, as required."""
    variable, url = 'ANTHROPIC_API_KEY', 'https://api.anthropic.com/v1/messages'

    def generate(self, system, messages, tools):
        body = dict(model=self.model, max_tokens=self.max_tokens, system=system, messages=messages, tools=tools,
                    cache_control=dict(type='ephemeral'), output_config=dict(effort=self.effort))
        r = self.http('POST', self.url, body, {'anthropic-version': '2026-10-21', 'x-api-key': self.key}.items())
        u = r['usage']
        return dict(stop_reason=r['stop_reason'], content=r['content'], usage=u, usd=self.cost(
            u.get('input_tokens', 0), u.get('output_tokens', 0),
            u.get('cache_creation_input_tokens') or 0, u.get('cache_read_input_tokens') or 0))


class GPTClient(LiveClient):
    """Responses API in background mode, so long reasoning survives proxies.

    The provider holds earlier turns, including private reasoning. A marker block
    links each reply to the next request; only its response id is journaled.
    """
    variable, url = 'OPENAI_API_KEY', 'https://api.openai.com/v1/responses'
    poll_seconds, wait_seconds = 3, 1800

    def generate(self, system, messages, tools):
        previous, new = None, messages
        for i in range(len(messages) - 1, -1, -1):
            if messages[i]['role'] == 'assistant':
                previous = next(b['id'] for b in messages[i]['content'] if b['type'] == 'provider_link')
                new = messages[i + 1:]
                break
        items = []
        for m in new:
            for b in [dict(type='text', text=m['content'])] if isinstance(m['content'], str) else m['content']:
                if b['type'] == 'tool_result':
                    items.append(dict(type='function_call_output', call_id=b['tool_use_id'],
                                      output=('ERROR\n' if b['is_error'] else '') + b['content']))
                else:
                    items.append(dict(role='user', content=b['text']))
        body = dict(model=self.model, instructions=system, input=items, max_output_tokens=self.max_tokens,
                    reasoning=dict(effort=self.effort), store=True, background=True,
                    tools=[dict(type='function', name=t['name'], description=t['description'],
                                parameters=t['input_schema'], strict=True) for t in tools])
        if previous:
            body['previous_response_id'] = previous
        auth = {'authorization': 'Bearer ' + self.key}.items()
        r = self.http('POST', self.url, body, auth)
        deadline = time.monotonic() + self.wait_seconds
        while r['status'] in ('queued', 'in_progress'):
            if time.monotonic() > deadline:
                self.uncertain += self.reserve
                raise ProviderError('response did not finish in time: ' + r['id'])
            self.sleep(self.poll_seconds)
            r = self.http('GET', self.url + '/' + r['id'], None, auth, billable=False)
        if r['status'] not in ('completed', 'incomplete'):
            self.uncertain += self.reserve
            raise ProviderError(f"response {r['status']}: {(r.get('error') or {}).get('code')}")
        content = [dict(type='provider_link', id=r['id'])]
        for item in r['output']:
            if item['type'] == 'message':
                content += [dict(type='text', text=p['text']) for p in item['content'] if p['type'] == 'output_text']
            elif item['type'] == 'function_call':
                try:
                    given = json.loads(item['arguments'])
                except json.JSONDecodeError:
                    given = {}
                content.append(dict(type='tool_use', id=item['call_id'], name=item['name'],
                                    input=given if isinstance(given, dict) else {}))
        u = r['usage']
        cached = (u.get('input_tokens_details') or {}).get('cached_tokens', 0)
        return dict(content=content, usage=u, usd=self.cost(u['input_tokens'] - cached, u['output_tokens'], 0, cached),
                    stop_reason='tool_use' if any(b['type'] == 'tool_use' for b in content) else
                    'max_tokens' if r['status'] == 'incomplete' else 'end_turn')


def live_client(journal, *, model, **options):
    return dict(anthropic=ClaudeClient, openai=GPTClient)[MODELS[model][0]](journal, model=model, **options)
