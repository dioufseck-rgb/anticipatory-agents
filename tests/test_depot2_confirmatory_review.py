"""Independent requirements checks for accounting and paired-seed inference."""
import copy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studies.depot2_confirmatory import experiment
from studies.depot2_confirmatory.design import ARMS, CONDITIONS, EVALUATION_SEEDS
from studies.depot2_confirmatory.policies import FixedPolicy


def analytical_rows():
    rows = []
    for ci, condition in enumerate(CONDITIONS):
        for si, seed in enumerate(EVALUATION_SEEDS):
            for arm in ARMS:
                cost = 1000. + 3 * si + ci
                if arm == 'planner_frozen':
                    cost += 10 * si + ci
                elif arm == 'planner_refit':
                    cost += 2 * si - ci
                rows.append(dict(condition=condition, seed=seed, arm=arm, cost=cost,
                    cost_is_lower_bound=False, failure=None, horizon_complete=True,
                    completed_weeks=104, end_work=0., wall_seconds=0., cpu_seconds=0.))
    return rows


class ConfirmatoryIndependentReview(unittest.TestCase):
    def test_worker_fault_recovers_known_full_result_accounting(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            name = 'no_change-1170000-fixed'
            row = experiment.run_episode(1170000, 'no_change', FixedPolicy((48, 4)), weeks=1)
            row['arm'] = 'fixed'
            row['model_tuning'] = [dict(simulated_weeks=77, wall_seconds=.3, cpu_seconds=.2)]
            (root / (name + '.json')).write_text(json.dumps(row))
            recovered = experiment.recover_worker_failure(
                ('unused', directory, 'no_change', 1170000, 'fixed', {}), RuntimeError('injected transport fault'))
        self.assertEqual(recovered['completed_weeks'], 1)
        self.assertEqual(recovered['cost'], row['cost'])
        self.assertEqual(recovered['model_tuning_weeks'], 77)
        self.assertEqual(recovered['recovery'], 'complete_episode_result')
        self.assertIsNotNone(recovered['wall_seconds'])
        self.assertIn('injected transport fault', recovered['failure'])

    def test_worker_fault_recovers_trace_prefix_and_blocks_unknown_inference(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            name = 'no_change-1170000-fixed'
            path = root / (name + '.jsonl.gz')
            original = experiment.run_episode(1170000, 'no_change', FixedPolicy((48, 4)), weeks=1, path=path)
            with gzip.open(path, 'rt') as stream:
                complete_line = stream.read()
            with gzip.open(path, 'wt') as stream:
                stream.write(complete_line + '{truncated JSON')
            recovered = experiment.recover_worker_failure(
                ('unused', directory, 'no_change', 1170000, 'fixed', {}), RuntimeError('injected worker fault'))
            self.assertTrue((root / (name + '.interrupted.jsonl.gz')).exists())
            with gzip.open(path, 'rt') as stream:
                self.assertEqual(len([json.loads(line) for line in stream]), 1)
        self.assertEqual(recovered['completed_weeks'], 1)
        self.assertEqual(recovered['cost'], original['cost'])
        self.assertEqual(recovered['cost_components'], original['cost_components'])
        self.assertFalse(recovered['compute_accounting_complete'])
        self.assertTrue(recovered['native_weeks_is_lower_bound'])
        self.assertIsNone(recovered['wall_seconds'])
        with self.assertRaisesRegex(RuntimeError, 'unknown work'):
            experiment.summarize([recovered])

    def test_observation_failure_retains_completed_native_week_and_trace(self):
        class BrokenObserver:
            def __call__(self, public_state):
                self.seen_keys = set(public_state)
                return (48, 4), {}

            def observe(self, record):
                raise ValueError('injected observer failure')

        with TemporaryDirectory() as directory:
            trace = Path(directory) / 'native.jsonl.gz'
            policy = BrokenObserver()
            row = experiment.run_episode(1170000, 'no_change', policy, weeks=2, path=trace)
            with gzip.open(trace, 'rt') as stream:
                transitions = [json.loads(line) for line in stream]
        self.assertEqual(row['completed_weeks'], 1)
        self.assertEqual(len(transitions), 1)
        self.assertIn('injected observer failure', row['failure'])
        self.assertFalse(row['horizon_complete'])
        self.assertTrue(row['cost_is_lower_bound'])
        self.assertEqual(row['cost'], transitions[0]['after']['cost'])
        self.assertAlmostEqual(row['cost'], sum(row['cost_components'].values()))
        self.assertEqual(policy.seen_keys, {'week', 'jobs', 'active', 'cost'})

    def test_primary_units_are_equal_condition_seed_means(self):
        summary = experiment.summarize(analytical_rows())
        frozen = summary['primary']['planner_frozen minus rule_real_frozen']
        refit = summary['primary']['planner_refit minus rule_real_refit']
        self.assertEqual(frozen['n'], 32)
        self.assertEqual(frozen['paired_equal_condition_means'], [10 * i + 2 for i in range(32)])
        self.assertEqual(refit['paired_equal_condition_means'], [2 * i - 2 for i in range(32)])
        self.assertEqual(frozen['level'], .975)
        self.assertEqual(frozen['paired_seeds'], list(EVALUATION_SEEDS))
        self.assertEqual(summary['secondary']['no_change']['planner_frozen minus rule_real_frozen']['level'], .95)

    def test_incomplete_seed_is_conditional_but_failure_and_prefix_remain(self):
        rows = analytical_rows()
        failed = next(r for r in rows if r['condition'] == CONDITIONS[0]
            and r['seed'] == EVALUATION_SEEDS[0] and r['arm'] == 'planner_frozen')
        failed.update(failure='injected cap', horizon_complete=False, cost_is_lower_bound=True,
            completed_weeks=10, cost=7.)
        summary = experiment.summarize(rows)
        primary = summary['primary']['planner_frozen minus rule_real_frozen']
        self.assertEqual(primary['n'], 31)
        self.assertEqual(primary['omitted_seed_count'], 1)
        self.assertNotIn(EVALUATION_SEEDS[0], primary['paired_seeds'])
        self.assertEqual(summary['primary']['planner_refit minus rule_real_refit']['n'], 32)
        table = summary['tables'][CONDITIONS[0]]['planner_frozen']
        self.assertEqual(table['n'], 32)
        self.assertEqual(table['failure_count'], 1)
        self.assertEqual(table['truncated_count'], 1)
        self.assertTrue(table['includes_lower_bounds'])
        self.assertAlmostEqual(table['mean_accrued_cost_or_bound'],
            sum(r['cost'] for r in rows if r['condition'] == CONDITIONS[0]
                and r['arm'] == 'planner_frozen') / 32)
        self.assertEqual(summary['native_weeks'], (len(rows) - 1) * 104 + 10)

    def test_missing_or_duplicate_attempt_blocks_inference(self):
        rows = analytical_rows()
        with self.assertRaisesRegex(RuntimeError, 'Missing or duplicated'):
            experiment.summarize(rows[:-1])
        with self.assertRaisesRegex(RuntimeError, 'Missing or duplicated'):
            experiment.summarize(rows + [copy.deepcopy(rows[0])])


if __name__ == '__main__':
    unittest.main()
