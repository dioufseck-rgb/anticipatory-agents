"""The simulation-knowledge experiment: cells, starting files, takeover-only runs and the batch request."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from studies.depot_agent import retest_plan, takeover_plan
from studies.depot_agent.episode import Settings, run_episode
from studies.depot_agent.evidence import ARMS, CELLS, FORMALISM, KERNEL, METHODOLOGY, NEUTRAL_A, NEUTRAL_B, starting_files, system_prompt
from studies.depot_agent.llm import MODELS
from studies.depot_agent.native_depot import PRICES

ROOT = Path(__file__).resolve().parents[2]
USES_KERNEL = '''from devs import INF, Atomic, simulate
class Bell(Atomic):
    def __init__(self):
        super().__init__('bell'); self.left = 3
    def time_advance(self):
        return 1 if self.left else INF
    def output(self):
        return {'ring': self.left}
    def internal(self):
        self.left -= 1
def decide(s, r):
    return {'hours': 40 if len(simulate(Bell())) == 3 else 32, 'pm_starts': 2}
def check(s, r):
    return None
'''


class Script:
    def __init__(self, *steps):
        self.steps = list(steps)

    def complete(self, system, messages, tools):
        name, given = self.steps.pop(0) if self.steps else (None, None)
        content = [dict(type='tool_use', id=f'c{len(self.steps)}', name=name, input=given)] if name else [dict(type='text', text='hello')]
        return dict(stop_reason='tool_use' if name else 'end_turn', content=content, usage={}, usd=0.)

    def accounting(self):
        return {}


def takeover(arm, code, weeks=0):
    client = Script(('run_python', dict(code=f'open("operate.py", "w").write({code!r})')), ('commit', dict(rationale='test')))
    return run_episode(client, arm, condition='no_change', seed=1, prices='higher_labor', settings=Settings(weeks=weeks))


class CellTests(unittest.TestCase):
    def test_earlier_arms_are_word_for_word_what_the_saved_runs_used(self):
        digest = {arm: sha256(system_prompt(arm).encode()).hexdigest()[:16] for arm in ('control', 'constitution')}
        self.assertEqual(digest, {'control': 'e4a9937aa32e5bbf', 'constitution': 'e8958b21381f13c9'})

    def test_each_cell_has_two_sections_and_the_same_amount_of_text(self):
        self.assertEqual(ARMS, ('control', 'constitution', 'neutral', 'methodology', 'formalism', 'both'))
        self.assertEqual(CELLS, dict(neutral=(NEUTRAL_A, NEUTRAL_B), methodology=(METHODOLOGY, NEUTRAL_B),
                                     formalism=(NEUTRAL_A, FORMALISM), both=(METHODOLOGY, FORMALISM)))
        words = {arm: len(system_prompt(arm).split()) for arm in CELLS}
        self.assertLess(max(words.values()) / min(words.values()), 1.03)
        for arm, sections in CELLS.items():
            self.assertEqual(system_prompt(arm), system_prompt('control') + '\n\n' + '\n\n'.join(sections))

    def test_briefs_state_general_method_and_never_this_depot(self):
        for text in (METHODOLOGY, FORMALISM):
            for word in ('depot', 'repair', 'preventive', 'technician', 'breakdown', 'incident', 'maintenance', 'overtime',
                         'week', 'hour', 'monday', 'arrival', 'backlog', 'season', 'four'):
                self.assertNotIn(word, text.lower())
        for text in (NEUTRAL_A, NEUTRAL_B):
            for word in ('simulat', 'model', 'forecast', 'predict', 'assum', 'valid', 'random', 'sampl', 'uncertain', 'test', 'devs'):
                self.assertNotIn(word, text.lower())

    def test_only_formalism_cells_start_with_the_kernel(self):
        self.assertEqual({arm: sorted(starting_files(arm)) for arm in ARMS},
                         dict(control=[], constitution=[], neutral=[], methodology=[], formalism=['devs.py'], both=['devs.py']))
        self.assertEqual(starting_files('both')['devs.py'], KERNEL.read_text())
        for name in ('Atomic', 'Coupled', 'simulate', 'time_advance', 'output', 'internal', 'external'):
            self.assertIn(name, FORMALISM)
            self.assertIn(name, KERNEL.read_text())
        with self.assertRaises(ValueError):
            starting_files('direct')


class TakeoverOnlyTests(unittest.TestCase):
    def test_run_stops_after_the_takeover_and_keeps_the_code(self):
        run = takeover('neutral', "def decide(s, r):\n    return {'hours': 48, 'pm_starts': 4}\ndef check(s, r):\n    return None\n")
        self.assertEqual((run['status'], run['weeks'], run['total_cost'], len(run['versions'])), ('completed', [], 0, 1))
        self.assertEqual(sorted(run['versions'][0]['files']), ['operate.py'])

    def test_agent_code_can_import_the_kernel_in_the_worker(self):
        run = takeover('both', USES_KERNEL, weeks=1)
        self.assertEqual(sorted(run['versions'][0]['files']), ['devs.py', 'operate.py'])
        self.assertEqual((run['fallback_weeks'], run['weeks'][0]['hours'], run['weeks'][0]['source']), (0, 40, 'agent'))

    def test_without_the_kernel_the_same_code_cannot_be_committed(self):
        run = takeover('methodology', USES_KERNEL)
        self.assertEqual((run['status'], run['versions']), ('takeover_failed', []))


class BatchRequestTests(unittest.TestCase):
    def test_lists_match_the_harness(self):
        self.assertEqual((takeover_plan.ARMS, takeover_plan.MODELS, takeover_plan.PRICES), (ARMS, tuple(MODELS), tuple(PRICES)))

    def test_committed_request_is_not_approved_and_limits_hold(self):
        request = json.loads(takeover_plan.FILE.read_text())
        self.assertEqual(takeover_plan.jobs({**request, 'approved': False}), [])
        self.assertEqual(takeover_plan.jobs({**request, 'approved': 'true'}), [])
        found = takeover_plan.jobs({**request, 'approved': True})
        self.assertEqual(len(found), len(request['arms']) * len(request['pasts']))
        self.assertLessEqual(sum(j['cap'] for j in found), request['total_usd'])
        self.assertEqual({(j['arm'], j['past']) for j in found}, {(a, p) for a in request['arms'] for p in request['pasts']})
        for bad in (dict(cap_usd=6), dict(cap_usd=0), dict(total_usd=61), dict(total_usd=10), dict(arms=['other']), dict(arms=[]),
                    dict(arms=['both', 'both']), dict(pasts=[0]), dict(pasts=[100]), dict(pasts=[1, 1]), dict(pasts=['1']),
                    dict(mode='real'), dict(model='other'), dict(effort='most'), dict(prices='free'), dict(extra=1),
                    dict(pasts=list(range(1, 42)), cap_usd=1, arms=['both'])):
            with self.assertRaises(ValueError):
                takeover_plan.jobs({**request, 'approved': True, **bad})

    def test_saving_a_batch_names_each_run_and_refuses_odd_names(self):
        script = ROOT / 'studies/depot_agent/save_takeovers.sh'
        with tempfile.TemporaryDirectory() as d:
            for name, manifest in (('a', dict(arm='both', seed=3)), ('b', dict(arm='neutral', seed=12))):
                (Path(d) / name).mkdir(); (Path(d) / name / 'manifest.json').write_text(json.dumps(manifest))
            done = subprocess.run(['bash', str(script), d, '777', 'rehearsal'], capture_output=True, text=True, cwd=d)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn('would save results/depot-agent/777-both-p3', done.stdout)
            self.assertIn('would save results/depot-agent/777-neutral-p12', done.stdout)
            self.assertIn('2 takeovers', done.stdout)
            self.assertNotEqual(subprocess.run(['bash', str(script), d, '77x', 'rehearsal'], capture_output=True, cwd=d).returncode, 0)
            (Path(d) / 'a' / 'manifest.json').write_text(json.dumps(dict(arm='../x', seed=3)))
            self.assertNotEqual(subprocess.run(['bash', str(script), d, '777', 'rehearsal'], capture_output=True, cwd=d).returncode, 0)
            (Path(d) / 'a' / 'manifest.json').write_text(json.dumps(dict(arm='both', seed=3)))
            (Path(d) / 'b' / 'journal.jsonl').write_text('sk-ant-' + 'a' * 30)
            self.assertNotEqual(subprocess.run(['bash', str(script), d, '777', 'rehearsal'], capture_output=True, cwd=d).returncode, 0)

    def test_one_retest_request_can_cover_a_batch(self):
        with tempfile.TemporaryDirectory() as d:
            names = ['123', '456-both-p3', '456-neutral-p12']
            for name, versions in zip(names, (3, 1, 2)):
                folder = Path(d) / 'results/depot-agent' / name; folder.mkdir(parents=True)
                (folder / 'result.json').write_text(json.dumps(dict(versions=[{}] * versions)))
            good = dict(run=names, versions=[0], conditions=['capacity', 'no_change'], first_future=101, futures=8, per_job=4)
            found = retest_plan.jobs(good, Path(d))
            self.assertEqual(len(found), 3 * 2 * 2)
            self.assertEqual(sorted({j['run'] for j in found}), sorted(names))
            self.assertEqual(len(retest_plan.jobs({**good, 'run': '456-both-p3'}, Path(d))), 4)
            for bad in (dict(run=[]), dict(run=['123', '123']), dict(run=['456-Both-p3']), dict(run=['456-both']), dict(run=['../123']),
                        dict(run=['123', 'missing-run-p1']), dict(versions=[1]), dict(run=names * 30)):
                with self.assertRaises((ValueError, OSError)):
                    retest_plan.jobs({**good, **bad}, Path(d))


if __name__ == '__main__':
    unittest.main()
