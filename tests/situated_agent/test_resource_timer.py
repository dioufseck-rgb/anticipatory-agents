from copy import deepcopy
import inspect
from random import Random
import unittest

from studies.experiment_design_ed1.run import cases
from studies.situated_agent import resource_timer
from studies.situated_agent.resource_timer import resource_alarm
from studies.situated_agent.workshop_clock import next_useful_time
from studies.workshop_b2 import oracle
from studies.workshop_b2.spec import initial


def job(**changes):
    return {**dict(release=0, setup=2, process=3, inspect=2, rework=4,
                   due=20, weight=1), **changes}


def busy(job_id, phase, end=None, inspections=0):
    return dict(job=job_id, phase=phase, end=end, inspections=inspections)


class ResourceTimerTests(unittest.TestCase):
    def assert_native(self, state, observed, delay, expected):
        before = deepcopy((state, observed))
        self.assertEqual(resource_alarm(state, observed, delay), expected)
        self.assertEqual(next_useful_time(state, observed, delay, skip_unchanged=True), expected)
        self.assertEqual((state, observed), before)

    def test_ready_job_waits_for_technician_not_just_its_machine(self):
        state = initial({'A': job(), 'B': job()})
        state['machines'] = [busy('A', 'process', 3), busy('B', 'setup', 5)]
        # A is physically ready at3, but shared technician stays busy until5.
        self.assert_native(state, {}, 1, 4)

    def test_setup_requires_both_setup_and_processing_before_inspection(self):
        state = initial({'A': job()})
        state['machines'][0] = busy('A', 'setup', 2)
        # The unused second machine cannot start an already committed job.
        self.assert_native(state, {}, 1, 4)

    def test_unstarted_job_waits_for_release_machine_and_technician(self):
        state = initial({'A': job(), 'B': job(), 'C': job(release=6)})
        state['machines'] = [busy('A', 'inspect', 4, inspections=1), busy('B', 'process', 10)]
        # Known second inspection frees a machine at4; C releases at6.
        self.assert_native(state, {'A': 'fail'}, 1, 5)

    def test_unknown_first_inspection_is_a_barrier_without_delay_subtraction(self):
        state = initial({'A': job(), 'B': job(), 'C': job(release=1)})
        state['machines'] = [busy('A', 'inspect', 5), busy('B', 'process', 2)]
        self.assert_native(state, {}, 3, 5)

    def test_known_failure_and_second_inspection_are_different_mechanisms(self):
        state = initial({'A': job()})
        state['machines'][0] = busy('A', 'inspect', 2)
        # Conditional known first failure starts four units of rework at2.
        self.assert_native(state, {'A': 'fail'}, 1, 5)
        state['machines'][0]['inspections'] = 1
        # Second success ends all autonomous events: wait disappears at2.
        self.assert_native(state, {'A': 'fail'}, 1, 1)

    def test_already_legal_action_not_repeated_but_new_release_counts(self):
        state = initial({'A': job(), 'B': job(release=4)})
        self.assert_native(state, {}, 1, 3)
        state['jobs']['B']['release'] = 0
        self.assert_native(state, {}, 1, None)

    def test_wait_disappearance_counts_without_new_operational_opportunity(self):
        state = initial({'A': job(), 'B': job(), 'C': job(release=4)})
        state['machines'] = [busy('A', 'await_inspection'), busy('B', 'await_inspection')]
        # Both inspection actions are already legal. C cannot start because no
        # machine is free, but its release removes the last reason for wait.
        self.assert_native(state, {}, 1, 3)

    def test_expired_alarm_is_returned_for_shared_caller_recovery(self):
        state = initial({'A': job(), 'B': job(release=1)})
        self.assert_native(state, {}, 2, -1)

    def test_invalid_delay_and_outcome_rejected(self):
        state = initial({'A': job()})
        for delay in (-1, float('inf'), True):
            with self.assertRaises(ValueError):
                resource_alarm(state, {}, delay)
        with self.assertRaises(ValueError):
            resource_alarm(state, {'A': 'maybe'}, 0)

    def test_algebraic_module_has_no_simulator_or_transition_dependency(self):
        source = inspect.getsource(resource_timer)
        self.assertNotIn('from studies.', source)
        self.assertNotIn('import pypdevs', source)
        self.assertNotIn('advance(', source)

    def test_generated_reachable_snapshots_match_native_legal_set_timer(self):
        rng = Random(981740)
        comparisons = 0
        # Different test seeds from all tuning/development streams. Trajectories
        # come from the independent calendar oracle and random legal actions.
        for case_index, state in enumerate(cases(981000, 24)):
            truth = {j: rng.choice(('pass', 'fail')) for j in state['jobs']}
            observed = {}
            for step in range(50):
                for delay in (0, .5, 2):
                    with self.subTest(case=case_index, step=step, delay=delay):
                        before = deepcopy((state, observed))
                        self.assertEqual(resource_alarm(state, observed, delay),
                                         next_useful_time(state, observed, delay, skip_unchanged=True))
                        self.assertEqual((state, observed), before)
                        comparisons += 1
                legal = oracle.legal(state)
                # Start/inspect when possible, with occasional deliberate wait.
                if legal and (rng.random() < .8 or not any(m['end'] is not None for m in state['machines'])):
                    state = oracle.advance(state, rng.choice(legal), state['now'], truth)
                    continue
                times = [m['end'] for m in state['machines'] if m['end'] is not None]
                occupied = set(state['done']) | {m['job'] for m in state['machines']}
                times += [p['release'] for j, p in state['jobs'].items()
                          if j not in occupied and p['release'] > state['now']]
                if not times:
                    break
                event = min(times)
                # Deliberation can end between physical events. Such snapshots
                # retain the same commitments but have a different current time.
                middle = oracle.advance(state, None, (state['now'] + event) / 2, truth)
                for delay in (0, .5, 2):
                    with self.subTest(case=case_index, step=step, intermediate=True, delay=delay):
                        self.assertEqual(resource_alarm(middle, observed, delay),
                                         next_useful_time(middle, observed, delay, skip_unchanged=True))
                        comparisons += 1
                observed.update({m['job']: truth[m['job']] for m in state['machines']
                                 if m['phase'] == 'inspect' and not m['inspections'] and m['end'] == event})
                state = oracle.advance(state, None, event, truth)
        self.assertGreater(comparisons, 3500)


if __name__ == '__main__':
    unittest.main()
