"""The direct agent: the LLM itself decides every Monday. It has no code tool.

Same depot, brief and records as the other agents. Each week is a fresh request
holding every completed record, the open jobs and the agent's own notes.
"""
import json

from .evidence import brief as shared_brief
from .llm import BudgetExceeded
from .native_depot import CURRENT_PLAN, HOURS, PM_STARTS, Depot, Overloaded, valid_action

ATTEMPTS, NOTE_CHARS = 3, 3000

SYSTEM = f"""You run operations on behalf of a manager.

You are called every Monday. Review the situation, consider all relevant
factors, and decide this week's technician hours and preventive starts. Then
call `decide`.

You will not remember earlier weeks. You will see all completed records, the
current state and the notes you left last week. Notes are replaced each week
and can hold up to {NOTE_CHARS} characters."""

TOOLS = [dict(name='decide', description="Put this week's decision into operation.", input_schema=dict(
    type='object', additionalProperties=False, required=['reason', 'hours', 'pm_starts', 'notes'], properties=dict(
        reason=dict(type='string', description='For the manager: why this decision, briefly'),
        hours=dict(type='integer', enum=list(HOURS)),
        pm_starts=dict(type='integer', enum=list(PM_STARTS)),
        notes=dict(type='string', description='What you want to know next week. Replaces your earlier notes'))))]


def brief(depot):
    text = shared_brief(depot)
    for old, new in (('## Files', '## Records'), ('- `records.json`: one entry', '- Completed weeks: one entry'),
                     ('- `state.json`: the current week', '- Current state: the current week')):
        if text.count(old) != 1:
            raise ValueError('brief changed: ' + old)
        text = text.replace(old, new)
    return text


def compact(value):
    return json.dumps(value, separators=(',', ':'))


def request(depot, state, records, notes):
    past = [r for r in records if r['week'] < 0]
    blocks = [brief(depot) + '\n## Completed weeks\n' + '\n'.join(map(compact, past))]
    blocks += [compact(r) for r in records if r['week'] >= 0]
    content = [dict(type='text', text=t) for t in blocks]
    content[-1]['cache_control'] = dict(type='ephemeral')  # records only grow, so they are reused
    content.append(dict(type='text', text=f'## Current state\n{compact(state)}\n\n## Your notes from last week\n'
                        f'{notes or "None yet. You are taking over today."}\n\nIt is Monday of week {state["week"]}. '
                        "Review the situation, consider all relevant factors, and decide this week's action."))
    return [dict(role='user', content=content)]


def read(reply):
    """The decision in a reply, or None if there is not exactly one valid one."""
    calls = [b for b in reply['content'] if b['type'] == 'tool_use']
    if reply['stop_reason'] != 'tool_use' or len(calls) != 1 or calls[0]['name'] != 'decide':
        return None
    given = calls[0]['input']
    action = {k: given.get(k) for k in ('hours', 'pm_starts')}
    if not valid_action(action) or not isinstance(given.get('notes'), str):
        return None
    return action, given['notes'][:NOTE_CHARS], given.get('reason')


def run_direct(client, *, condition, seed, weeks, future=None, prices='original', progress=None):
    """Stops, rather than switching plans, if the budget runs out."""
    depot, future = Depot(prices), seed if future is None else future
    state, records = depot.history(seed)
    notes, done, log, status = '', [], [], 'completed'
    for week in range(weeks):
        messages, found = request(depot, depot.public_state(state), records, notes), None
        try:
            for attempt in range(ATTEMPTS):
                found = read(client.complete(SYSTEM, messages, TOOLS))
                if found:
                    break
        except BudgetExceeded as exc:
            status = 'budget_reached'
            log.append(dict(week=week, budget=str(exc)))
            break
        action, source = (found[0], 'agent') if found else (dict(CURRENT_PLAN), 'fallback')
        if found:
            notes = found[1]
        log.append(dict(week=week, attempts=attempt + 1, reason=found and found[2], notes=notes))
        try:
            record = depot.live(state, action, condition, future)
        except Overloaded as exc:
            status = 'overloaded'
            log.append(dict(week=week, overloaded=str(exc)))
            break
        records.append(record)
        done.append(dict(week=week, source=source, **action, cost=record['cost']['total']))
        if progress:
            progress(week, done, [])
    return dict(arm='direct', condition=condition, seed=seed, future=future, prices=prices, status=status, weeks=done,
                total_cost=round(sum(w['cost'] for w in done), 2),
                open_work_at_end=round(sum(j['remaining'] for j in state['native']['jobs']), 2),
                fallback_weeks=sum(w['source'] == 'fallback' for w in done),
                callbacks=[], versions=[], log=log, api=client.accounting())
