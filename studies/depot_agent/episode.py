"""One agent taking over one depot: prepare, operate, be called back, revise.

The LLM is called at takeover, when its own check asks for it and when its code
fails, within set limits. Each call-back starts a fresh conversation, so
only the files it chose to keep carry its understanding forward.
"""
import json
from dataclasses import dataclass

from studies.depot0.sandbox import CodeSession, Limits
from .native_depot import CURRENT_PLAN, Depot, Overloaded, valid_action
from .llm import BudgetExceeded
from .evidence import TOOLS, brief, starting_files, system_prompt

WORK = Limits(cpu_seconds=60, wall_seconds=90., memory_bytes=1024 ** 3, max_file_bytes=1_500_000,
              max_artifact_bytes=4_000_000, max_output_bytes=16_000_000, work_bytes=64 * 1024 ** 2,
              max_log_bytes=24_000)
WEEKLY = Limits(**{**WORK.__dict__, 'cpu_seconds': 20, 'wall_seconds': 30.})
HOST_FILES = ('records.json', 'state.json')
MARK = 'WEEKLY_RESULT:'
RUNNER = f'''import contextlib, io, json, sys
sys.path.insert(0, '.')
state, records = json.load(open('state.json')), json.load(open('records.json'))
out = {{}}
for name in ('check', 'decide'):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            import operate
            out[name] = getattr(operate, name)(json.loads(json.dumps(state)), json.loads(json.dumps(records)))
    except Exception as exc:
        out[name + '_error'] = (type(exc).__name__ + ': ' + str(exc))[:400]
print({MARK!r} + json.dumps(out))
'''


@dataclass(frozen=True)
class Settings:
    weeks: int = 104
    takeover_turns: int = 30
    callback_turns: int = 15
    max_callbacks: int = 8
    callback_gap: int = 2          # earliest next call-back, in weeks
    max_tool_chars: int = 16_000


class Folder:
    """The agent's files. Every script runs in the isolated worker."""
    def __init__(self):
        self.files = {}

    def run(self, source, state, records, limits=WORK):
        with CodeSession({}, limits) as session:
            session.files = {**self.files, 'state.json': json.dumps(state), 'records.json': json.dumps(records)}
            result = session.execute(source)
            # Host evidence is rewritten each time; the agent cannot alter it.
            kept = {k: v for k, v in session.files.items() if k not in HOST_FILES}
        if result['status'] in ('ok', 'error') and result['artifacts']:
            self.files = kept
        return result

    def weekly(self, state, records):
        result = self.run(RUNNER, state, records, WEEKLY)
        line = next((x for x in reversed(result['stdout'].splitlines()) if x.startswith(MARK)), None)
        if line is None:
            return dict(check_error='weekly run did not finish: ' + result['status'], decide_error='no decision')
        return json.loads(line[len(MARK):])


def problems(out):
    found = [out[k] for k in ('check_error', 'decide_error') if k in out]
    if 'decide_error' not in out and not valid_action(out.get('decide')):
        found.append('decide returned something not allowed: ' + json.dumps(out.get('decide'))[:200])
    if 'check_error' not in out and not (out.get('check') is None or isinstance(out['check'], str)):
        found.append('check must return None or text')
    return found


def converse(client, arm, folder, depot, state, records, reason, turns, limit, log):
    """Run one conversation. Returns True once a working operate.py is committed."""
    trial = Folder(); trial.files = dict(folder.files)
    names = sorted(trial.files)
    opening = brief(depot) + f'\n## Now\nIt is Monday of week {state["week"]}. {reason}\n' + \
        ('Your files: ' + ', '.join(names) if names else 'Your folder has no files of your own yet.')
    messages = [dict(role='user', content=opening)]
    for turn in range(turns):
        reply = client.complete(system_prompt(arm), messages, TOOLS)
        messages.append(dict(role='assistant', content=reply['content']))
        entry = dict(week=state['week'], turn=turn, stop=reply['stop_reason'],
                     text=[b['text'] for b in reply['content'] if b['type'] == 'text'], tools=[])
        log.append(entry)
        if reply['stop_reason'] == 'refusal':
            return False
        calls = [b for b in reply['content'] if b['type'] == 'tool_use']
        # A reply cut off at the token limit may hold a partial call: never run it,
        # but every call must still receive a result.
        if calls and reply['stop_reason'] != 'tool_use':
            messages.append(dict(role='user', content=[dict(type='tool_result', tool_use_id=c['id'], is_error=True,
                content='Not run: the reply was cut off. Send shorter code.') for c in calls]))
            continue
        if not calls:
            left = turns - turn - 1
            messages.append(dict(role='user', content=f'Nothing is in operation until you call commit. Turns left: {left}.'))
            continue
        results, committed = [], False
        for call in calls:
            error = False
            if committed:
                text, error = 'Not run: the plan was already committed.', True
            elif call['name'] == 'run_python' and isinstance(call['input'].get('code'), str):
                try:
                    r = trial.run(call['input']['code'], state, records)
                    text = f"status: {r['status']}\n{r['stdout']}\n{r['stderr']}".strip()
                    error = r['status'] != 'ok'
                    entry['tools'].append(dict(name='run_python', code=call['input']['code'], status=r['status'],
                                               seconds=round(r['elapsed_seconds'], 2)))
                except ValueError as exc:
                    text, error = str(exc), True
            elif call['name'] == 'commit':
                found = ['operate.py does not exist'] if 'operate.py' not in trial.files else \
                    problems(trial.weekly(state, records))
                error = bool(found)
                text = 'Not committed. ' + '; '.join(found) if found else 'Committed.'
                committed = not found
                entry['tools'].append(dict(name='commit', rationale=call['input'].get('rationale'), problems=found))
            else:
                text, error = 'Unknown tool or missing input.', True
            if len(text) > limit:
                text = text[:limit // 2] + '\n...cut...\n' + text[-limit // 2:]
            results.append(dict(type='tool_result', tool_use_id=call['id'], content=text, is_error=error))
        if committed:
            folder.files = trial.files
            return True
        results.append(dict(type='text', text=f'Turns left: {turns - turn - 1}.'))
        messages.append(dict(role='user', content=results))
    return False


def run_episode(client, arm, *, condition, seed, future=None, prices='original', settings=Settings(), files=None, progress=None):
    """Operate the depot. Scores and the hidden condition never reach the agent.

    `seed` fixes the past the agent studied, `future` what happens next.
    `files` starts from code saved in an earlier run and skips the takeover.
    """
    depot, future = Depot(prices), seed if future is None else future
    state, records = depot.history(seed)
    folder, log, weeks, callbacks, versions = Folder(), [], [], [], []
    folder.files = dict(starting_files(arm) if files is None else files)
    status, budget_open, last_call = 'completed', True, -10 ** 6

    def call(reason, turns):
        nonlocal budget_open
        try:
            ok = converse(client, arm, folder, depot, depot.public_state(state), records, reason, turns,
                          settings.max_tool_chars, log)
        except BudgetExceeded as exc:
            budget_open, ok = False, False
            log.append(dict(week=state['week'], budget=str(exc)))
        if ok:
            versions.append(dict(week=state['week'], files=dict(folder.files)))
        return ok

    if files is None and not call('You are taking over today.', settings.takeover_turns):
        status = 'takeover_failed'
    for week in range(settings.weeks):
        out, used, source = {}, dict(CURRENT_PLAN), 'fallback'
        if 'operate.py' in folder.files:
            out = folder.weekly(depot.public_state(state), records)
            found = problems(out)
            reason = ('Your weekly code failed: ' + '; '.join(found)) if found else \
                ('Your check called you back: ' + out['check'][:2000]) if out.get('check') else None
            if reason and budget_open and len(callbacks) < settings.max_callbacks and week - last_call >= settings.callback_gap:
                ok = call(reason, settings.callback_turns)
                callbacks.append(dict(week=week, reason=reason, committed=ok)); last_call = week
                out = folder.weekly(depot.public_state(state), records)
                found = problems(out)
            elif reason:
                callbacks.append(dict(week=week, reason=reason, committed=None))
            if 'decide_error' not in out and valid_action(out.get('decide')):
                used, source = out['decide'], 'agent'
        try:
            record = depot.live(state, used, condition, future)
        except Overloaded as exc:
            status = 'overloaded'
            log.append(dict(week=week, overloaded=str(exc)))
            break
        records.append(record)
        weeks.append(dict(week=week, source=source, hours=used['hours'], pm_starts=used['pm_starts'],
                          cost=record['cost']['total']))
        if progress:
            progress(week, weeks, callbacks)
    if status == 'completed' and not budget_open:
        status = 'budget_reached'
    return dict(arm=arm, condition=condition, seed=seed, future=future, prices=prices, status=status, weeks=weeks,
                total_cost=round(sum(w['cost'] for w in weeks), 2),
                open_work_at_end=round(sum(j['remaining'] for j in state['native']['jobs']), 2),
                fallback_weeks=sum(w['source'] == 'fallback' for w in weeks),
                callbacks=callbacks, versions=versions, log=log, api=client.accounting())
