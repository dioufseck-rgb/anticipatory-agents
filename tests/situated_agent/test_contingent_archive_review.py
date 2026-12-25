"""Review regressions for the C2-WORKSHOP-2 freeze and evidence verifier."""
from copy import deepcopy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import audit_workshop_contingent_archive as audit
from studies.situated_agent import workshop_contingent_experiment as experiment


def synthetic_records():
    rows = []
    for notify, gates, delay in experiment.SETTINGS:
        for policy in experiment.POLICIES:
            for prepare, lead, b in experiment.arms(policy, delay):
                arm = experiment.arm_id(prepare, lead, b)
                for i in range(3):
                    # Different zero-delay clocks expose a wrongly shared zero baseline.
                    operating = 30. + i + experiment.POLICIES.index(policy) + delay * (i + 1)
                    operating += (2. if prepare == 'likely' else -3. if prepare == 'conditional' else 0.)
                    extra = 2 if prepare == 'conditional' else 0
                    rows.append(dict(split='development', case_index=i, notify=notify, gate_report=gates,
                                     delay=delay, policy=policy, arm=arm, operating_cost=operating,
                                     wakeups=4, total_cost=operating + 4,
                                     attention_metrics=dict(extra_branches=extra)))
    return rows


class ContingentArchiveReviewTests(unittest.TestCase):
    def test_main_refuses_dirty_source_before_creating_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'main'
            with patch.object(experiment.subprocess, 'run', return_value=SimpleNamespace(stdout=' M changed.py')):
                with self.assertRaisesRegex(RuntimeError, 'clean committed'):
                    experiment.run(out)
            self.assertFalse(out.exists())

    def test_smoke_cannot_inspect_reserved_main_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'smoke'
            with self.assertRaisesRegex(ValueError, 'overlaps'):
                experiment.run(out, sizes=dict(tuning=1, development=1), seeds=dict(experiment.SEEDS))
            self.assertFalse(out.exists())

    def test_complete_independent_analysis_matches_and_detects_corruption(self):
        rows = synthetic_records()
        cells = {}
        for r in rows:
            key = (audit.label(r['notify'], r['gate_report'], r['delay']), r['policy'], r['arm'])
            cells.setdefault(key, {})[r['case_index']] = r
        # A shorter draw count qualifies implementation equality only; main remains10,000.
        with patch.dict(experiment.BOOTSTRAP, draws=200), patch.dict(audit.BOOTSTRAP, draws=200):
            expected = audit.expected_contrasts(cells, audit.SETTINGS)
            actual = experiment.analyze(rows)
        self.assertEqual(len(expected), 225)
        self.assertEqual(sum(r['primary'] for r in expected), 18)
        audit.verify_contrasts(actual, expected)
        for mode in ('missing', 'duplicate', 'endpoint', 'relative', 'ties', 'recovery', 'support'):
            broken = deepcopy(actual)
            if mode == 'missing':
                broken.pop()
            elif mode == 'duplicate':
                broken[-1] = deepcopy(broken[0])
            else:
                row = broken[0]
                key = {'endpoint': 'high', 'relative': 'relative', 'ties': 'ties',
                       'recovery': 'delay_loss_recovered', 'support': 'supported'}[mode]
                row[key] = not row[key] if mode == 'support' else (row[key] or 0) + 1
            with self.subTest(mode), self.assertRaises(AssertionError):
                audit.verify_contrasts(broken, expected)

    def test_contrasts_require_equal_nonempty_pairs(self):
        with self.assertRaises(ValueError):
            experiment.contrast('x', [], [])
        with self.assertRaises(ValueError):
            experiment.contrast('x', [{}], [])

    def test_manifest_cannot_relabel_a_subset_as_main(self):
        # The frozen design checks precede files/physics and reject false scope.
        manifest = dict(protocol='C2-WORKSHOP-2-v0.2', smoke=False, periods=audit.PERIODS,
                        branch_prices=audit.BRANCH_PRICES, bootstrap=audit.BOOTSTRAP, margin=audit.MARGIN,
                        horizon=100, unfinished_penalty=100, api_calls=0,
                        arms={p: {f'{d:g}': audit.arm_labels(p, d) for d in [0., *audit.DELAYS]}
                              for p in audit.POLICIES}, settings=audit.SETTINGS[:1],
                        inputs={'tuning': [None], 'development': [None]}, sizes={'tuning': 1, 'development': 1},
                        seeds=audit.SEEDS, outcomes_EVALUATOR_ONLY={'tuning': [{}], 'development': [{}]},
                        worktree_clean=True)
        with self.assertRaisesRegex(AssertionError, 'clean frozen design'):
            audit.validate_manifest(manifest)


if __name__ == '__main__':
    unittest.main()
