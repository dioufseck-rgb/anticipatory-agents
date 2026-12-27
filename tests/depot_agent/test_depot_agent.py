from copy import deepcopy
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import tempfile
import threading
import unittest

from studies.depot2_confirmatory import design
from studies.depot2_rebuild import independent, world as native
from studies.depot_agent import references, retest_plan
from studies.depot_agent.native_depot import CONDITIONS, HISTORY_SEEDS, LIVE_SEEDS, Depot
from studies.depot_agent import direct
from studies.depot_agent.episode import Folder, Settings, problems, run_episode
from studies.depot_agent.evidence import CONSTITUTION, TOOLS, brief, system_prompt
from studies.depot_agent.evaluate import one, summarize
from studies.depot_agent.informed import FORECAST_SEEDS, InformedPlanner
from studies.depot_agent.launch import FILE, arguments
from studies.depot_agent.llm import BudgetExceeded, ProviderError, live_client
from studies.depot_agent.reference_agent import ScriptedClient

GOOD = "def decide(s, r):\n    return {'hours': 48, 'pm_starts': 4}\ndef check(s, r):\n    return None\n"
KEY = 'test-key-not-real'


class Script:
    """Plays a list of tool calls, then text."""
    def __init__(self, *steps):
        self.steps, self.seen = list(steps), []

    def complete(self, system, messages, tools):
        self.seen.append(json.dumps(messages))
        name, given = self.steps.pop(0) if self.steps else (None, None)
        content = [dict(type='tool_use', id=f'c{len(self.seen)}', name=name, input=given)] if name else [dict(type='text', text='hello')]
        return dict(stop_reason='tool_use' if name else 'end_turn', content=content, usage={}, usd=0.)

    def accounting(self):
        return {}


def write(name, text):
    return 'run_python', dict(code=f'open({name!r}, "w").write({text!r})')


COMMIT = ('commit', dict(rationale='test'))


class WorldTests(unittest.TestCase):
    def test_same_physics_as_the_rebuilt_study(self):
        for prices, times in (('original', 1), ('higher_labor', 2)):
            depot = Depot(prices); state, _ = depot.history(3)
            plain = deepcopy(state['native'])
            for week in range(60):
                record = depot.live(state, dict(hours=48, pm_starts=2), 'capacity', 9)
                plain, raw = independent.step(plain, (48, 2), native.current_law('capacity', week + 52, onset=100), 2_200_009)
                self.assertAlmostEqual(record['cost']['total'], raw['cost'] + (times - 1) * raw['cost_components']['labor'], places=1)
                self.assertEqual(len(record['open_at_end']), len(plain['jobs']))

    def test_history_carries_over_and_time_starts_at_takeover(self):
        depot = Depot(); state, records = depot.history(4); public = depot.public_state(state)
        self.assertEqual((records[0]['week'], records[-1]['week'], public['week']), (-52, -1, 0))
        self.assertEqual([j['id'] for j in public['jobs']], [j['id'] for j in records[-1]['open_at_end']])
        self.assertTrue(all(j['released'] < 0 for j in public['jobs']))

    def test_same_past_different_futures_and_change_at_week_48(self):
        def path(condition, future, starts=(4, 4, 4)):
            depot = Depot(); state, _ = depot.history(4)
            return [depot.live(state, dict(hours=48, pm_starts=starts[w % 3]), condition, future) for w in range(60)]
        base = path('no_change', 5)
        self.assertNotEqual(base[:3], path('no_change', 6)[:3])
        for name in ('workload', 'capacity', 'new_type'):
            other = path(name, 5)
            self.assertEqual(base[:48], other[:48]); self.assertNotEqual(base[48:], other[48:])
        self.assertNotEqual(path('no_change', 5, (0, 0, 4))[48:], path('failure', 5, (0, 0, 4))[48:])

    def test_seeds_are_new(self):
        used = [*range(51000, 57000), *range(780000, 780008), *design.TRIAL_SEEDS, *design.SYNTHETIC_SEEDS, *design.EVALUATION_SEEDS,
                *range(design.FORECAST_SEED_BASE, design.FORECAST_SEED_BASE + 1000), 1_700_000, 1_999_999]
        self.assertGreater(HISTORY_SEEDS, max(used)); self.assertGreater(LIVE_SEEDS, HISTORY_SEEDS + 50_000)

    def test_conventional_controllers_run_only_at_original_prices(self):
        found = references.compare(condition='capacity', seed=2, weeks=12)
        self.assertEqual(set(found), {'usual_plan', 'fixed_48_4', 'informed_planner', 'model_rule', 'planner'})
        self.assertEqual(set(references.policies('higher_labor', 'capacity')), {'usual_plan', 'fixed_48_4', 'informed_planner'})


class EvidenceTests(unittest.TestCase):
    def test_problem_never_names_a_method(self):
        shared = (brief(Depot()) + system_prompt('control') + json.dumps(TOOLS)).lower()
        for word in ('simulat', 'model', 'forecast', 'queue', 'optimi', 'monte carlo', 'devs', 'stand-in', 'change'):
            if word == 'change':
                shared = shared.replace('nothing you change takes effect', '')
            self.assertNotIn(word, shared)

    def test_arms_differ_only_by_the_constitution(self):
        self.assertEqual(system_prompt('constitution'), system_prompt('control') + '\n\n' + CONSTITUTION)

    def test_records_hide_law_and_condition(self):
        depot = Depot(); state, _ = depot.history(1)
        records = [depot.live(state, dict(hours=48, pm_starts=4 * (w % 3 == 0)), 'new_type', 1) for w in range(60)]
        text = json.dumps([records, depot.public_state(state)])
        for word in ('productiv', 'fail', 'new', 'seed', 'condition', 'exposure', 'native', 'raw'):
            self.assertNotIn(word, text)


class EpisodeTests(unittest.TestCase):
    def test_scripted_agent_repairs_after_a_hidden_change(self):
        run = run_episode(ScriptedClient(), 'control', condition='capacity', seed=9000)
        frozen = run_episode(ScriptedClient(repair=False), 'control', condition='capacity', seed=9000)
        self.assertEqual((run['status'], run['fallback_weeks'], frozen['callbacks']), ('completed', 0, []))
        self.assertTrue(any(c['committed'] and c['week'] > 48 for c in run['callbacks']))

    def test_takeover_failure_uses_the_usual_plan(self):
        run = run_episode(Script(), 'control', condition='no_change', seed=1, settings=Settings(weeks=3, takeover_turns=2))
        self.assertEqual((run['status'], run['fallback_weeks']), ('takeover_failed', 3))

    def test_broken_code_cannot_be_committed(self):
        client = Script(write('operate.py', GOOD.replace('48', '50')), COMMIT, write('operate.py', GOOD), COMMIT)
        run = run_episode(client, 'control', condition='no_change', seed=1, settings=Settings(weeks=2))
        self.assertIn('not allowed', run['log'][1]['tools'][0]['problems'][0])
        self.assertEqual((run['status'], len(run['versions']), run['fallback_weeks']), ('completed', 1, 0))

    def test_uncommitted_revision_has_no_effect_and_context_is_fresh(self):
        alarm = GOOD.replace('return None', "return 'look' if s['week'] == 3 else None")
        client = Script(write('operate.py', alarm), COMMIT, write('operate.py', GOOD.replace('48', '32')))
        run = run_episode(client, 'control', condition='no_change', seed=1, settings=Settings(weeks=6, callback_turns=2))
        self.assertEqual({w['hours'] for w in run['weeks']}, {48})
        self.assertEqual([(c['week'], c['committed']) for c in run['callbacks']], [(3, False)])
        self.assertNotIn('taking over today', client.seen[2]); self.assertIn('operate.py', client.seen[2])

    def test_failing_weekly_code_falls_back_and_is_reported(self):
        late = GOOD.replace('    return {', "    if s['week'] == 2: raise ValueError('boom')\n    return {")
        run = run_episode(Script(write('operate.py', late), COMMIT), 'control', condition='no_change', seed=1,
                          settings=Settings(weeks=4, max_callbacks=0))
        self.assertEqual([w['source'] for w in run['weeks']], ['agent', 'agent', 'fallback', 'agent'])
        self.assertIn('boom', run['callbacks'][0]['reason'])

    def test_worker_keeps_files_but_not_altered_evidence(self):
        folder = Folder()
        r = folder.run("open('records.json','w').write('[]'); open('note.txt','w').write('x')", {}, [1])
        self.assertEqual((r['status'], folder.files), ('ok', {'note.txt': 'x'}))
        self.assertEqual(folder.run("print(open('records.json').read())", {}, [1])['stdout'].strip(), '[1]')
        self.assertNotEqual(folder.run('import socket; socket.socket()', {}, [])['status'], 'ok')

    def test_problem_detection(self):
        self.assertEqual(problems(dict(check=None, decide=dict(hours=40, pm_starts=4))), [])
        for bad in (dict(check=1, decide=dict(hours=40, pm_starts=4)), dict(check=None, decide=dict(hours=40)),
                    dict(check=None, decide=dict(hours=40, pm_starts=True)), dict(check=None, decide=[])):
            self.assertTrue(problems(bad))


class InformedPlannerTests(unittest.TestCase):
    def test_price_changes_its_choices_and_forecast_seeds_are_its_own(self):
        def plan(prices):
            depot = Depot(prices); state, _ = depot.history(2); chooser, out = InformedPlanner('no_change'), []
            for _ in range(8):
                out.append(chooser(depot, state)); depot.live(state, out[-1], 'no_change', 3)
            return out
        cheap, dear = plan('original'), plan('higher_labor')
        self.assertEqual(cheap, plan('original'))
        self.assertGreater(sum(a['hours'] for a in cheap), sum(a['hours'] for a in dear))
        self.assertGreater(FORECAST_SEEDS, LIVE_SEEDS + 50_000)


class RetestPlanTests(unittest.TestCase):
    def test_jobs_cover_the_request_and_bad_requests_are_refused(self):
        self.assertEqual(retest_plan.CONDITIONS, CONDITIONS)
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / 'results/depot-agent/123'; folder.mkdir(parents=True)
            (folder / 'result.json').write_text(json.dumps(dict(versions=[{}, {}])))
            good = dict(run='123', versions=[0, 1], conditions=['capacity', 'no_change'], first_future=101, futures=5, per_job=2)
            found = retest_plan.jobs(good, Path(d))
            self.assertEqual(len(found), 12)
            self.assertEqual([j['futures'] for j in found[:3]], ['101-102', '103-104', '105-105'])
            for bad in (dict(run='12;3'), dict(run='../x'), dict(versions=[2]), dict(conditions=['other']), dict(first_future=1),
                        dict(per_job=9), dict(futures=500, per_job=1), dict(versions=[]), dict(extra=1)):
                with self.assertRaises((ValueError, OSError)):
                    retest_plan.jobs({**good, **bad}, Path(d))


class SavedCodeTests(unittest.TestCase):
    def test_saved_code_runs_without_a_model_and_ignores_call_backs(self):
        alarm = GOOD.replace('return None', "return 'look'")
        row = one(({'operate.py': alarm}, 1, 'higher_labor', 'workload', 101, 5, 0))
        self.assertEqual((row['weeks'], row['fallback_weeks'], len(row['alerts']), row['status']), (5, 0, 5, 'completed'))
        self.assertAlmostEqual(row['cost'], row['references']['fixed_48_4'], delta=1)
        line = summarize([row])['version 0, workload']
        self.assertEqual((line['futures'], line['compared'], line['agent_cheaper_than_usual_plan']), (1, 1, int(row['cost'] < row['references']['usual_plan'])))


class DirectTests(unittest.TestCase):
    def choice(self, hours=48, pm=2, notes='remember'):
        return 'decide', dict(reason='x', hours=hours, pm_starts=pm, notes=notes)

    def test_prompt_is_neutral_and_hides_the_condition(self):
        depot = Depot(); state, records = depot.history(1)
        text = (direct.SYSTEM + direct.brief(Depot()) + json.dumps(direct.TOOLS)).lower()
        for word in ('simulat', 'model', 'forecast', 'optimi', 'scenario', '.json', 'capacity'):
            self.assertNotIn(word, text)
        sent = direct.request(depot, depot.public_state(state), records, '')[0]['content']
        self.assertEqual(sum('cache_control' in b for b in sent), 1)
        self.assertEqual(sent[0]['text'].count('"open_at_end"'), 52)

    def test_decisions_and_notes_carry_over_and_records_grow(self):
        client = Script(self.choice(), self.choice(32, 0, 'second'), self.choice())
        r = direct.run_direct(client, condition='no_change', seed=1, weeks=3)
        self.assertEqual([(w['hours'], w['pm_starts']) for w in r['weeks']], [(48, 2), (32, 0), (48, 2)])
        self.assertIn('remember', client.seen[1]); self.assertNotIn('remember', client.seen[2])
        a, b = (json.loads(x)[0]['content'] for x in client.seen[1:])
        self.assertEqual([x['text'] for x in a[:-1]], [x['text'] for x in b[:len(a) - 1]])

    def test_invalid_replies_are_retried_then_fall_back(self):
        client = Script(self.choice(41), self.choice(), *[self.choice(48, 1)] * 3)
        r = direct.run_direct(client, condition='no_change', seed=1, weeks=2)
        self.assertEqual([w['source'] for w in r['weeks']], ['agent', 'fallback'])
        self.assertEqual([e['attempts'] for e in r['log']], [2, 3])

    def test_budget_stops_the_run(self):
        class Poor(Script):
            def complete(self, *a):
                if len(self.seen) == 2:
                    raise BudgetExceeded('cap')
                return super().complete(*a)
        r = direct.run_direct(Poor(*[self.choice()] * 5), condition='no_change', seed=1, weeks=5)
        self.assertEqual((r['status'], len(r['weeks'])), ('budget_reached', 2))


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['content-length'])))
        self.server.requests.append((dict(self.headers), body)); self.answer(body)

    def do_GET(self):
        self.answer(None)

    def answer(self, body):
        code, value = self.server.replies.pop(0)
        raw = json.dumps(value).encode()
        self.send_response(code); self.send_header('content-length', str(len(raw))); self.end_headers(); self.wfile.write(raw)


def claude(*content, stop='tool_use'):
    return 200, dict(stop_reason=stop, content=list(content), usage=dict(
        input_tokens=10, output_tokens=1000, cache_creation_input_tokens=2000, cache_read_input_tokens=4000))


def gpt(n, *output, status='completed'):
    return 200, dict(id=f'resp_{n}', status=status, output=list(output), usage=dict(
        input_tokens=3000, input_tokens_details=dict(cached_tokens=1000), output_tokens=100))


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(('127.0.0.1', 0), Fake); self.server.requests, self.server.replies = [], []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.temp = tempfile.TemporaryDirectory(); self.journal = Path(self.temp.name) / 'j.jsonl'
        self.addCleanup(self.temp.cleanup); self.addCleanup(self.server.server_close); self.addCleanup(self.server.shutdown)

    def client(self, model='claude-opus-5-6', **options):
        return live_client(self.journal, **{**dict(model=model, cap_usd=5, key=KEY, sleep=lambda s: None,
                           url=f'http://127.0.0.1:{self.server.server_port}/v1'), **options})

    def test_claude_episode_echoes_content_prices_and_resumes(self):
        thinking = dict(type='thinking', thinking='', signature='sig')
        steps = [dict(type='tool_use', id='t1', name=write('operate.py', GOOD)[0], input=write('operate.py', GOOD)[1]),
                 dict(type='tool_use', id='t2', name='commit', input=dict(rationale='go'))]
        self.server.replies += [(529, {}), claude(thinking, steps[0]), claude(steps[1])]
        run = run_episode(self.client(), 'constitution', condition='no_change', seed=1, settings=Settings(weeks=2))
        self.assertEqual((run['status'], run['fallback_weeks'], run['api']['calls']), ('completed', 0, 2))
        self.assertAlmostEqual(run['api']['usd'], 2 * (10 * 4 + 1000 * 20 + 2000 * 5 + 4000 * .2) / 1e6, places=6)
        headers, body = self.server.requests[-1]
        self.assertEqual(body['messages'][1]['content'], [thinking, steps[0]])
        self.assertNotIn('tool_choice', body); self.assertNotIn('temperature', body)
        self.assertNotIn(KEY, self.journal.read_text() + json.dumps(run))
        again = run_episode(self.client(resume=True), 'constitution', condition='no_change', seed=1, settings=Settings(weeks=2))
        self.assertEqual((again['total_cost'], again['api']['replayed'], len(self.server.requests)), (run['total_cost'], 2, 3))
        with self.assertRaisesRegex(ProviderError, 'diverged'):
            run_episode(self.client(resume=True), 'control', condition='no_change', seed=1, settings=Settings(weeks=2))

    def test_gpt_episode_links_turns_and_polls(self):
        def call(n, step):
            return dict(type='function_call', call_id=f'c{n}', name=step[0], arguments=json.dumps(step[1]))
        self.server.replies += [gpt(1, status='queued'), gpt(1, dict(type='reasoning'), call(1, write('operate.py', GOOD))), gpt(2, call(2, COMMIT))]
        run = run_episode(self.client('gpt-5.4-2026-03-05'), 'control', condition='no_change', seed=1, settings=Settings(weeks=2))
        self.assertEqual((run['status'], run['fallback_weeks']), ('completed', 0))
        self.assertAlmostEqual(run['api']['usd'], 2 * (2000 * 2.5 + 1000 * .25 + 100 * 15) / 1e6, places=6)
        body = self.server.requests[1][1]
        self.assertEqual((body['previous_response_id'], body['input'][0]['type'], body['input'][0]['call_id']),
                         ('resp_1', 'function_call_output', 'c1'))

    def test_cut_off_call_is_answered_but_not_run(self):
        half = dict(type='tool_use', id='t1', name='run_python', input={})
        self.server.replies += [claude(half, stop='max_tokens'), claude(dict(type='text', text='x'), stop='end_turn')]
        run = run_episode(self.client(), 'control', condition='no_change', seed=1, settings=Settings(weeks=1, takeover_turns=2))
        self.assertEqual(run['status'], 'takeover_failed')
        self.assertEqual(self.server.requests[1][1]['messages'][2]['content'][0]['tool_use_id'], 't1')

    def test_cap_blocks_the_call_before_it_is_sent(self):
        with self.assertRaises(BudgetExceeded):
            self.client(cap_usd=.1).complete('s', [dict(role='user', content='x')], TOOLS)
        self.assertEqual(self.server.requests, [])

    def test_errors_do_not_reveal_the_key(self):
        self.server.replies.append((401, dict(error='bad key ' + KEY)))
        with self.assertRaises(ProviderError) as caught:
            self.client().complete('s', [dict(role='user', content='x')], TOOLS)
        self.assertNotIn(KEY, str(caught.exception))


class LaunchTests(unittest.TestCase):
    def test_committed_launch_is_not_approved_and_limits_hold(self):
        launch = json.loads(FILE.read_text())
        self.assertIsNone(arguments({**launch, 'approved': False}, 'x'))
        self.assertIsNone(arguments({**launch, 'approved': 'true'}, 'x'))
        self.assertIn('--cap-usd', arguments({**launch, 'approved': True}, 'x'))
        for bad in (dict(cap_usd=26), dict(cap_usd=0), dict(model='other'), dict(extra=1)):
            with self.assertRaises(ValueError):
                arguments({**launch, 'approved': True, **bad}, 'x')


if __name__ == '__main__':
    unittest.main()
