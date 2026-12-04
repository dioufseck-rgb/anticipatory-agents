from pathlib import Path
import hashlib
import json
import unittest

from anticipatory_agents.navigation_resource_cases import make_case
from studies import navigation_v017

ROOT = Path(__file__).resolve().parents[1]


class AblationProtocolIdentity(unittest.TestCase):
    def test_only_declared_paragraph_and_runner_name_change(self):
        source = (ROOT / 'docs/V015_CONTROLLER.txt').read_text()
        change = json.loads((ROOT / 'experiments/navigation_v017_ablation_instruction_diff.json').read_text())
        paragraphs = source.split('\n\n')
        self.assertEqual(paragraphs[1], change['removed_paragraph'])
        expected = '\n\n'.join(paragraphs[:1] + paragraphs[2:]).replace('studies.navigation_v015', 'studies.navigation_v017')
        actual = (ROOT / 'docs/V017_ABLATION_CONTROLLER.txt').read_text()
        self.assertEqual(actual, expected)
        self.assertEqual(hashlib.sha256(actual.encode()).hexdigest(), change['target_sha256'])
        self.assertIn('project:[{pattern_id:', actual)
        self.assertNotIn('Construct useful food', actual)

    def test_six_assignments_match_original_worlds(self):
        spec = json.loads((ROOT / 'experiments/navigation_v017_ablation_spec.json').read_text())
        self.assertEqual(len(spec['population']), 6)
        self.assertEqual({(r['condition'], r['replicate']) for r in spec['population']},
                         {(c, r) for c in ('gap8_regular', 'gap8_exception') for r in range(1, 4)})
        for row in spec['population']:
            self.assertEqual(row['config']['initialization']['case'], make_case(gap=8, exception=row['condition'].endswith('exception')))

    def test_new_runner_cannot_reinitialize_a_prior_study(self):
        with self.assertRaises(ValueError):
            navigation_v017.paths('stakes')
        self.assertEqual(navigation_v017.paths('ablation')[2], ROOT / 'runs/v017/ablation')


if __name__ == '__main__':
    unittest.main()
