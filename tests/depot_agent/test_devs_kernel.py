"""The DEVS kernel handed to agents in the formalism cells, against hand-computed cases."""
import ast
from pathlib import Path
import unittest

from studies.depot_agent.devs_kernel import INF, Atomic, Coupled, simulate


class Source(Atomic):
    """Emits job numbers 1, 2, ... at fixed intervals, `count` times."""
    def __init__(self, name, every, count):
        super().__init__(name)
        self.every, self.left, self.n = every, count, 0

    def time_advance(self):
        return self.every if self.left else INF

    def output(self):
        return {'job': self.n + 1}

    def internal(self):
        self.n += 1
        self.left -= 1


class Server(Atomic):
    def __init__(self, name, service):
        super().__init__(name)
        self.service, self.queue, self.left, self.calls = service, [], INF, []

    def time_advance(self):
        return self.left

    def output(self):
        return {'done': self.queue[0]}

    def internal(self):
        self.calls.append('internal')
        self.queue.pop(0)
        self.left = self.service if self.queue else INF

    def external(self, elapsed, inputs):
        self.calls.append('external')
        if self.queue:
            self.left -= elapsed
        self.queue += inputs['job']
        if self.left == INF:
            self.left = self.service

    def confluent(self, inputs):
        self.calls.append('confluent')
        Atomic.confluent(self, inputs)
        del self.calls[-2:]


def shop(every, service, count=4):
    source, server = Source('source', every, count), Server('server', service)
    return Coupled('shop', [source, server], [(source, 'job', server, 'job'), (server, 'done', None, 'done')]), server


class KernelTest(unittest.TestCase):
    def test_single_server_queue(self):
        # Arrivals at 2, 4, 6, 8 and 3 units of service: departures at 5, 8, 11, 14.
        model, _ = shop(2, 3)
        self.assertEqual(simulate(model), [(5, 'done', 1), (8, 'done', 2), (11, 'done', 3), (14, 'done', 4)])

    def test_until_is_inclusive_and_stops_the_run(self):
        model, _ = shop(2, 3)
        self.assertEqual(simulate(model, until=8), [(5, 'done', 1), (8, 'done', 2)])

    def test_arrival_at_a_departure_is_a_confluent_transition(self):
        # Arrivals at 3, 6, 9 and service 3: each arrival after the first meets a departure.
        model, server = shop(3, 3, count=3)
        self.assertEqual(simulate(model), [(6, 'done', 1), (9, 'done', 2), (12, 'done', 3)])
        self.assertEqual(server.calls, ['external', 'confluent', 'confluent', 'internal'])

    def test_a_coupled_model_behaves_as_a_component(self):
        flat, _ = shop(2, 3)
        source, server = Source('source', 2, 4), Server('server', 3)
        cell = Coupled('cell', [server], [(None, 'in', server, 'job'), (server, 'done', None, 'out')])
        line = Coupled('line', [cell], [(None, 'job', cell, 'in'), (cell, 'out', None, 'finished')])
        nested = Coupled('plant', [source, line], [(source, 'job', line, 'job'), (line, 'finished', None, 'done')])
        self.assertEqual(simulate(nested), simulate(flat))

    def test_inputs_to_the_model_itself(self):
        server = Server('server', 3)
        self.assertEqual(simulate(server, inputs=[(1, 'job', 'a'), (2, 'job', 'b')]), [(4, 'done', 'a'), (7, 'done', 'b')])
        server = Server('server', 3)
        cell = Coupled('cell', [server], [(None, 'in', server, 'job'), (server, 'done', None, 'out')])
        self.assertEqual(simulate(cell, inputs=[(2, 'in', 'b'), (1, 'in', 'a')]), [(4, 'out', 'a'), (7, 'out', 'b')])

    def test_one_output_can_feed_several_models_and_arrives_as_a_bag(self):
        class Join(Atomic):
            def __init__(self, name):
                super().__init__(name); self.seen = []
            def external(self, elapsed, inputs):
                self.seen.append((elapsed, {k: sorted(v) for k, v in inputs.items()}))
        a, b, join = Source('a', 5, 1), Source('b', 5, 1), Join('join')
        both = Coupled('both', [a, b, join], [(a, 'job', join, 'x'), (b, 'job', join, 'x'), (a, 'job', None, 'copy')])
        self.assertEqual(simulate(both), [(5, 'copy', 1)])
        self.assertEqual(join.seen, [(5.0, {'x': [1, 1]})])

    def test_trace_lists_every_atomic_output(self):
        model, _ = shop(2, 3, count=1)
        trace = []
        simulate(model, trace=trace)
        self.assertEqual(trace, [(2, 'source', 'job', 1), (5, 'server', 'done', 1)])

    def test_mistakes_are_reported(self):
        class Bad(Atomic):
            def time_advance(self):
                return -1
        class Loop(Atomic):
            def time_advance(self):
                return 0
        with self.assertRaisesRegex(ValueError, 'not a time'):
            simulate(Bad('bad'))
        with self.assertRaisesRegex(RuntimeError, 'looping'):
            simulate(Loop('loop'), max_steps=100)
        a = Source('a', 1, 1)
        with self.assertRaisesRegex(ValueError, 'not a component'):
            Coupled('c', [a], [(Source('other', 1, 1), 'job', a, 'job')])
        with self.assertRaisesRegex(ValueError, 'names must differ'):
            Coupled('c', [Source('a', 1, 1), Source('a', 1, 1)])
        with self.assertRaisesRegex(ValueError, 'before time 0'):
            simulate(Server('s', 1), inputs=[(-1, 'job', 1)])

    def test_standard_library_only_and_the_documented_example_runs(self):
        source = Path(__file__).resolve().parents[2] / 'studies/depot_agent/devs_kernel.py'
        tree = ast.parse(source.read_text())
        self.assertEqual([n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))], [])
        doc = ast.get_docstring(tree)
        example = doc[doc.index('    class Server'):doc.index('The kernel knows')]
        code = '\n'.join(line[4:] for line in example.splitlines())
        scope = dict(Atomic=Atomic, Coupled=Coupled, simulate=simulate, INF=INF, source=Source('source', 2, 4))
        exec(code.replace('shop = Coupled', "server = Server('server', 3)\nshop = Coupled"), scope)
        self.assertEqual(scope['outputs'], [(5, 'done', 1), (8, 'done', 2), (11, 'done', 3), (14, 'done', 4)])


if __name__ == '__main__':
    unittest.main()
