"""Declarative checks for the frozen intervention protocol; no policy runs."""

import json
import unittest
from collections import defaultdict
from dataclasses import FrozenInstanceError, asdict
from pathlib import Path

from anticipatory_agents.v21_cases import paired_battery
from anticipatory_agents.world import Action


ROOT = Path(__file__).resolve().parents[1]


def physical_payload(scenario):
    return (scenario.initial_energy, scenario.actual_supply, scenario.forecast_supply,
            scenario.actual_work_cost, scenario.model)


class PairedProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((ROOT / "experiment_plan_v021.json").read_text())
        cls.cases = paired_battery()

    def test_exact_payloads_and_prefixes_match_frozen_manifest(self):
        declared = self.plan["paired_intervention_battery"]["cases"]
        self.assertEqual((len(self.cases), len(declared)), (48, 48))
        for case, item in zip(self.cases, declared):
            with self.subTest(case=case.scenario.name):
                actual = json.loads(json.dumps(asdict(case)))
                expected = {key: item[key] for key in actual}
                self.assertEqual(actual, expected)
                self.assertEqual(case.intervention_t, item["intervention_t"])
                self.assertEqual(asdict(case.scenario.model), self.plan["nominal_model"])

    def test_intervention_identity_is_not_physical_world_identity(self):
        physical = {physical_payload(c.scenario) for c in self.cases}
        interventions = {(physical_payload(c.scenario), c.forced_prefix) for c in self.cases}
        self.assertEqual(len(physical), 30)
        self.assertEqual(len(interventions), 48)
        self.assertEqual(len({c.scenario.name for c in self.cases}), 48)
        groups = defaultdict(list)
        for case in self.cases:
            groups[physical_payload(case.scenario)].append(case.scenario.name)
        recorded = self.plan["paired_intervention_battery"]["physical_payload_groups_with_multiple_interventions"]
        self.assertEqual([names for names in groups.values() if len(names) > 1], recorded)

    def test_every_pair_preserves_public_prefix_inputs(self):
        groups = defaultdict(list)
        for case in self.cases:
            groups[case.pair_id].append(case)
        self.assertEqual(len(groups), 24)
        for pair_id, pair in groups.items():
            with self.subTest(pair=pair_id):
                self.assertEqual([c.condition for c in pair], ["persistent", "resolved"])
                persistent, resolved = pair
                self.assertEqual(persistent.forced_prefix, resolved.forced_prefix)
                self.assertEqual(persistent.intervention_t, resolved.intervention_t)
                self.assertEqual(persistent.scenario.initial_energy, resolved.scenario.initial_energy)
                self.assertEqual(persistent.scenario.horizon, resolved.scenario.horizon)
                self.assertEqual(persistent.scenario.actual_supply, resolved.scenario.actual_supply)
                self.assertEqual(persistent.scenario.forecast_supply, resolved.scenario.forecast_supply)
                # The only forced WORK is at time zero, where the two hidden
                # cost arrays agree. Later cost differences occur on non-WORK
                # prefix actions and therefore cannot affect their receipts.
                self.assertEqual(persistent.forced_prefix.count(Action.WORK), 1)
                self.assertIs(persistent.forced_prefix[0], Action.WORK)
                self.assertEqual(persistent.scenario.actual_work_cost[0], 5)
                self.assertEqual(resolved.scenario.actual_work_cost[0], 5)
                self.assertEqual(set(persistent.scenario.actual_work_cost), {5})
                self.assertEqual(set(resolved.scenario.actual_work_cost[1:]), {3})

    def test_matrix_and_remaining_supply_are_exact(self):
        matrix = {(c.decision_energy, c.powered_steps, c.outage_steps, c.condition)
                  for c in self.cases}
        expected = {(energy, powered, outage, condition)
                    for energy in (8, 9, 10, 11)
                    for powered in (1, 2)
                    for outage in (5, 7, 9)
                    for condition in ("persistent", "resolved")}
        self.assertEqual(matrix, expected)
        for case in self.cases:
            with self.subTest(case=case.scenario.name):
                self.assertEqual(case.scenario.initial_energy, 11)
                self.assertEqual(case.forced_prefix[:3], (Action.WORK, Action.CHARGE, Action.CHARGE))
                self.assertEqual(case.forced_prefix[3:], (Action.IDLE,) * (11 - case.decision_energy))
                self.assertEqual(case.scenario.actual_supply[:case.intervention_t], (1,) * case.intervention_t)
                self.assertEqual(case.scenario.actual_supply[case.intervention_t:],
                                 (1,) * case.powered_steps + (0,) * case.outage_steps)
                self.assertEqual(case.scenario.forecast_supply, case.scenario.actual_supply)
                self.assertEqual(case.scenario.horizon,
                                 case.intervention_t + case.powered_steps + case.outage_steps)

    def test_case_counts_and_scope_do_not_claim_independent_worlds(self):
        scope = self.plan["scope"]
        self.assertEqual(scope["previously_seen_natural_episodes"], 75 * 4)
        self.assertEqual(scope["paired_policy_episodes"], 48 * 4)
        self.assertEqual(scope["total_policy_episodes"], 492)
        self.assertEqual(scope["paired_physical_payloads"], 30)
        self.assertEqual(self.plan["previously_seen_coverage"]["cross_suite_physical_overlaps"], 4)
        self.assertEqual(self.plan["estimator_design"]["expiry"],
                         "None. Elapsed time and non-WORK actions do not expire or weaken evidence.")
        self.assertIn("H6", {h["id"] for h in self.plan["predeclared_hypotheses"]})

    def test_case_metadata_and_sequences_are_immutable(self):
        case = self.cases[0]
        self.assertIsInstance(self.cases, tuple)
        self.assertIsInstance(case.forced_prefix, tuple)
        with self.assertRaises(FrozenInstanceError):
            case.decision_energy = 11


if __name__ == "__main__":
    unittest.main()
