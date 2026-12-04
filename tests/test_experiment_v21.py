"""Integration checks for the acceptance/precaution causal comparison.

The controlled examples are declared protocol fixtures, not a search for cases
on which a policy wins. These tests run only the focal pair and short examples;
the release validation separately replays the complete experiment.
"""

import unittest

from anticipatory_agents.experiment_v2 import (
    run_episode as run_v2_episode,
    v2_policies,
)
from anticipatory_agents.experiment_v21 import (
    case_inventory,
    comparison_policies,
    matched_evidence,
    paired_diagnostics,
    run_episode,
)
from anticipatory_agents.provisional import ProvisionalPolicy
from anticipatory_agents.v2_cases import learning_battery, observation_sequences
from anticipatory_agents.v21_cases import paired_battery
from anticipatory_agents.world import Action, Scenario


ESTIMATOR_KEYS = (
    "estimate", "pending_value", "pending_count", "updates", "observations",
    "censored", "violations", "supported", "confirmations", "lower", "upper",
    "initial_cost", "base_cost",
)


def estimator_state(snapshot):
    return {key: snapshot[key] for key in ESTIMATOR_KEYS}


class FocalInterventionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.specs = tuple(s for s in paired_battery() if s.pair_id == "e8_on2_off7")
        cls.episodes = []
        cls.index = {}
        for spec in cls.specs:
            for policy in comparison_policies(spec.scenario.model):
                episode = run_episode(
                    spec.scenario, policy, "paired_intervention", spec.forced_prefix,
                    spec.pair_id, spec.condition,
                )
                cls.episodes.append(episode)
                cls.index[spec.condition, policy.name] = episode

    def test_free_decision_counts_exclude_forced_precaution_but_pending_age_includes_it(self):
        for condition in ("persistent", "resolved"):
            with self.subTest(condition=condition):
                episode = self.index[condition, "provisional_reserve"]
                rows = episode["trace"]
                summary = episode["summary"]
                self.assertEqual(summary["forced_steps"], 6)
                self.assertEqual(summary["selected_steps"], 9)
                # Pending evidence begins after the forced WORK at t=0.
                self.assertEqual(rows[0]["evaluation"]["pending_age_steps_before_action"], None)
                self.assertEqual(rows[1]["evaluation"]["pending_age_steps_before_action"], 1)
                self.assertEqual(rows[6]["evaluation"]["pending_age_steps_before_action"], 6)
                self.assertEqual(summary["maximum_pending_age_steps"], 14)
                self.assertEqual(sum(r["evaluation"]["precaution_active"] for r in rows[:6]), 5)
                self.assertEqual(summary["precaution_decisions"], 9)
                self.assertEqual(summary["decisions_with_pending_evidence"], 9)
                self.assertEqual(summary["work_decisions_under_precaution"], 0)
                self.assertEqual(summary["nonwork_decisions_under_precaution"], 9)
                self.assertEqual(summary["tasks"], 1)
                self.assertEqual(summary["policy_selected_tasks"], 0)
                self.assertEqual(summary["final_work_cost_estimate"], 3)
                self.assertEqual(summary["final_pending_value"], 5)
                self.assertEqual(summary["final_pending_count"], 1)
                self.assertTrue(summary["pending_at_end"])

    def test_same_observation_and_estimator_state_can_produce_a_different_free_action(self):
        for spec in self.specs:
            with self.subTest(condition=spec.condition):
                old = self.index[spec.condition, "confirmed_reserve"]["trace"][spec.intervention_t]
                new = self.index[spec.condition, "provisional_reserve"]["trace"][spec.intervention_t]
                self.assertEqual(old["observation"], new["observation"])
                self.assertEqual(old["observation"]["energy"], 8)
                self.assertEqual(old["observation"]["forecast_supply"], (1, 1) + (0,) * 7)
                self.assertEqual(estimator_state(old["model_before"]), estimator_state(new["model_before"]))
                self.assertEqual(new["model_before"]["estimate"], 3)
                self.assertEqual(new["model_before"]["pending_value"], 5)
                self.assertEqual(new["model_before"]["pending_count"], 1)
                self.assertFalse(old["forced_action"])
                self.assertFalse(new["forced_action"])
                self.assertEqual(old["decision"]["action"], "work")
                self.assertEqual(new["decision"]["action"], "charge")
                self.assertEqual(old["evaluation"]["planning_work_cost"], 3)
                self.assertEqual(new["evaluation"]["planning_work_cost"], 5)

    def test_hidden_recovery_does_not_change_the_public_prefix(self):
        prefix_length = self.specs[0].intervention_t
        for policy in ("frozen_reserve", "instant_reserve", "confirmed_reserve", "provisional_reserve"):
            with self.subTest(policy=policy):
                persistent = self.index["persistent", policy]["trace"]
                resolved = self.index["resolved", policy]["trace"]
                public = lambda rows: [(r["observation"], r["receipt"]) for r in rows[:prefix_length]]
                self.assertEqual(public(persistent), public(resolved))
                self.assertEqual(persistent[prefix_length]["observation"], resolved[prefix_length]["observation"])
                # The evaluator can see a difference on CHARGE at t=1 that the
                # actual public result cannot reveal.
                self.assertEqual(persistent[1]["outcome"]["work_cost"], 5)
                self.assertEqual(resolved[1]["outcome"]["work_cost"], 3)
                self.assertEqual(persistent[1]["receipt"], resolved[1]["receipt"])

        flag = "actual_cost_at_or_below_accepted"
        for condition, expected in (("persistent", False), ("resolved", True)):
            episode = self.index[condition, "provisional_reserve"]
            for row in episode["trace"][prefix_length:]:
                self.assertIs(row["evaluation"][flag], expected)
                self.assertNotIn(flag, row["observation"])
                self.assertNotIn(flag, row["receipt"])
                self.assertNotIn(flag, row["decision"]["model_snapshot"])
            self.assertEqual(
                episode["summary"]["precaution_decisions_with_actual_cost_at_or_below_accepted"],
                9 if expected else 0,
            )

    def test_pair_diagnostics_preserve_both_sides_of_the_tradeoff(self):
        diagnostics = paired_diagnostics(self.episodes, self.specs)
        self.assertEqual(len(diagnostics["conditions"]), 2)
        self.assertEqual(len(diagnostics["pairs"]), 1)
        self.assertTrue(diagnostics["pairs"][0]["public_histories_match_in_both_worlds"])
        self.assertTrue(all(r["same_actions_and_outcomes"] for r in diagnostics["immediate_behavior_check"]))
        by_condition = {r["condition"]: r for r in diagnostics["conditions"]}
        for row in by_condition.values():
            self.assertTrue(row["same_prefix_receipts"])
            self.assertTrue(row["same_intervention_observation"])
            self.assertTrue(row["same_accepted_and_pending_state"])
            self.assertEqual(row["confirmed_free_work"], 1)
            self.assertEqual(row["provisional_free_work"], 0)
            self.assertTrue(row["provisional_survived"])
            self.assertEqual(row["provisional_final_accepted"], 3)
            self.assertEqual(row["provisional_final_pending"], 5)
        self.assertFalse(by_condition["persistent"]["confirmed_survived"])
        self.assertTrue(by_condition["resolved"]["confirmed_survived"])


class ProspectiveMetricTests(unittest.TestCase):
    def test_accepted_prediction_and_precautionary_plan_are_scored_before_feedback(self):
        scenario = Scenario("short_cost_probe", "diagnostic", 10, (1,) * 3, (1,) * 3, (5,) * 3)
        episode = run_episode(
            scenario, ProvisionalPolicy(scenario.model), "diagnostic",
            forced_prefix=(Action.WORK, Action.CHARGE),
        )
        row = episode["trace"][2]
        self.assertEqual(row["observation"]["energy"], 8)
        self.assertEqual(row["decision"]["action"], "work")
        self.assertEqual(row["model_before"]["estimate"], 3)
        self.assertEqual(row["decision"]["predicted_energy_after"], 4)
        self.assertEqual(row["decision"]["planning_predicted_energy_after"], 2)
        self.assertEqual(row["decision"]["plan"][0]["energy_after"], 2)
        self.assertEqual(row["outcome"]["energy_after"], 2)
        self.assertEqual(row["model_after"]["estimate"], 5)
        summary = episode["summary"]
        # Both WORK samples count, including the first forced exposure.
        self.assertEqual(summary["valid_work_observations"], 2)
        self.assertEqual(summary["work_cost_prediction_error_sum"], 4)
        self.assertEqual(summary["work_cost_prediction_mae"], 2)
        self.assertEqual(summary["planning_work_cost_discrepancy_sum"], 2)
        self.assertEqual(summary["planning_work_cost_discrepancy_mae"], 1)
        self.assertAlmostEqual(summary["one_step_energy_mae"], 4 / 3)
        self.assertAlmostEqual(summary["planning_energy_discrepancy_mae"], 2 / 3)
        self.assertEqual(summary["precaution_decisions"], 1)

    def test_censored_work_is_not_an_exact_planning_cost_sample(self):
        scenario = Scenario("censored_probe", "diagnostic", 4, (1,), (1,), (5,))
        episode = run_episode(
            scenario, ProvisionalPolicy(scenario.model), "diagnostic",
            forced_prefix=(Action.WORK,),
        )
        summary = episode["summary"]
        self.assertFalse(summary["survived"])
        self.assertEqual(summary["valid_work_observations"], 0)
        self.assertEqual(summary["censored_work_observations"], 1)
        self.assertIsNone(summary["work_cost_prediction_mae"])
        self.assertIsNone(summary["planning_work_cost_discrepancy_mae"])
        self.assertEqual(summary["planning_work_cost_discrepancy_sum"], 0)
        self.assertEqual(summary["revisions"], 0)


class EvidenceAndCoverageTests(unittest.TestCase):
    def test_same_evidence_keeps_acceptance_identical_while_planning_can_differ(self):
        result = matched_evidence()
        self.assertEqual(len(result["records"]), 24)
        indexed = {(r["fixture"], r["policy"]): r for r in result["records"]}
        expected_revisions = {"stable": 0, "persistent_rise": 1, "persistent_fall": 1,
                              "single_pulse": 0, "double_pulse": 2, "alternating": 0}
        for fixture, costs in observation_sequences().items():
            with self.subTest(fixture=fixture):
                confirmed = indexed[fixture, "confirmed_reserve"]
                provisional = indexed[fixture, "provisional_reserve"]
                self.assertEqual(confirmed["accepted_mae"], provisional["accepted_mae"])
                self.assertEqual(confirmed["accepted_revisions"], expected_revisions[fixture])
                self.assertEqual(provisional["accepted_revisions"], expected_revisions[fixture])
                self.assertEqual(confirmed["final_accepted"], provisional["final_accepted"])
                for actual_cost, old, new in zip(costs, confirmed["trace"], provisional["trace"]):
                    self.assertEqual(old["receipt"], new["receipt"])
                    self.assertEqual(old["event"], new["event"])
                    self.assertEqual(estimator_state(old["model_before"]), estimator_state(new["model_before"]))
                    self.assertEqual(estimator_state(old["model_after"]), estimator_state(new["model_after"]))
                    self.assertEqual(new["accepted_absolute_error"], abs(new["accepted_before"] - actual_cost))
        rise = indexed["persistent_rise", "provisional_reserve"]["trace"]
        self.assertEqual([r["accepted_before"] for r in rise], [3, 3, 3, 3, 5, 5])
        self.assertEqual([r["planning_before"] for r in rise], [3, 3, 3, 5, 5, 5])
        fall = indexed["persistent_fall", "provisional_reserve"]["trace"]
        self.assertEqual([r["planning_before"] for r in fall], [3, 3, 3, 3, 1, 1])

    def test_inventory_counts_interventions_separately_from_physical_worlds(self):
        inventory = case_inventory(paired_battery())
        self.assertEqual(inventory["previously_seen_v2_cases"], 48)
        self.assertEqual(inventory["previously_seen_v1_cases"], 27)
        self.assertEqual(inventory["original_suite_overlap"]["overlap_count"], 4)
        self.assertEqual(inventory["paired_condition_pairs"], 24)
        self.assertEqual(inventory["paired_intervention_conditions"], 48)
        self.assertEqual(inventory["paired_distinct_intervention_identities"], 48)
        self.assertEqual(inventory["paired_distinct_physical_worlds"], 30)

    def test_old_controllers_keep_original_traces_and_metrics_through_new_runner(self):
        names = {"nominal_e4_s0", "early_surprise_e8_s0", "rise_before_outage_e4_s12"}
        scenarios = [s for s in learning_battery() if s.name in names]
        self.assertEqual(len(scenarios), 3)
        for scenario in scenarios:
            originals = {p.name: p for p in v2_policies(scenario.model)}
            for policy in comparison_policies(scenario.model)[:3]:
                with self.subTest(scenario=scenario.name, policy=policy.name):
                    original = run_v2_episode(scenario, originals[policy.name], "v2_reuse")
                    current = run_episode(scenario, policy, "v2_reuse")
                    for key, value in original["summary"].items():
                        self.assertEqual(current["summary"][key], value)
                    self.assertEqual(current["cost_segments"], original["cost_segments"])
                    stripped = [{k: v for k, v in r.items() if k != "evaluation"} for r in current["trace"]]
                    self.assertEqual(stripped, original["trace"])


if __name__ == "__main__":
    unittest.main()
