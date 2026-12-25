from dataclasses import asdict, replace
import unittest

from pypdevs.simulator import Simulator
from studies.situated_agent.clock_case import ClockCase, ClockWorld, generated_cases, run_case
from studies.situated_agent.clock_oracle import assert_matches, reference


class ClockCaseTests(unittest.TestCase):
    def test_native_world_and_independent_reference_across_boundaries(self):
        for r in (6.0, 6.5, 8.0):
            for announced in (False, True):
                for delay in (0.0, 0.5, 2.0):
                    case = ClockCase('boundary', r, 2, 0, 4, announced, .1, delay)
                    for policy in ('reactive', 'periodic', 'model_timed', 'rule_timer'):
                        for period in ((.25, 1, 4) if policy == 'periodic' else (None,)):
                            with self.subTest(r=r, announced=announced, delay=delay,
                                              policy=policy, period=period):
                                actual = run_case(case, policy, period=period)
                                assert_matches(actual, reference(asdict(case), policy, period))

    def test_world_changes_during_deliberation_and_commitment_finishes(self):
        case = ClockCase('delay', 6.5, 3, 0, 4, True, .1, 2)
        row = run_case(case, 'model_timed', retain_trace=True)
        starts = [x['time'] for x in row['agent_trace'] if x['event'] == 'decision_start']
        self.assertEqual(starts, [0.0, 4.5])
        self.assertEqual(row['started_at'], 6.5)
        self.assertEqual(row['completion'], 9.5)
        self.assertEqual(row['rejected_actions'], 0)

    def test_native_world_rejects_early_and_duplicate_actions(self):
        case = ClockCase('admission', 6, 2, 0, 1)
        world = ClockWorld(case)
        world.intTransition()  # initial report phase
        world.elapsed = 1
        early = {'action': 'start', 'observation_version': 1}
        world.extTransition({world.actions_in: [early]})
        self.assertEqual(world.state['rejections'][0]['reason'], 'not_ready_or_already_committed')
        self.assertEqual(world.state['phase'], 'preparing')
        world.intTransition()  # native preparation completion
        world.elapsed = 0
        world.extTransition({world.actions_in: [early, early]})
        self.assertEqual(world.state['phase'], 'working')
        self.assertEqual(world.state['started_at'], 6)
        self.assertEqual(len(world.state['rejections']), 2)
        world.intTransition()
        self.assertEqual(world.state['completion'], 8)

    def test_tuning_and_development_cases_disjoint(self):
        tuning = generated_cases(731000, 32)
        development = generated_cases(732000, 64)
        self.assertFalse({c.case_id for c in tuning} & {c.case_id for c in development})
        self.assertEqual(tuning, generated_cases(731000, 32))
        self.assertTrue(all(6 <= c.ready_at <= 14 for c in tuning + development))

    def test_failure_is_retained_as_failure_and_charged(self):
        case = ClockCase('silent', 7, 2, 0, 1, False, 1, .5)
        result = run_case(case, 'reactive')
        self.assertEqual(result['status'], 'unfinished')
        self.assertIsNone(result['completion'])
        self.assertEqual(result['wakeups'], 1)
        self.assertEqual(result['total_cost'], (32 - 9) + 20 + 1)


if __name__ == '__main__':
    unittest.main()
