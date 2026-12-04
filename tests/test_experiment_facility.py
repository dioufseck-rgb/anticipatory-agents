"""Synthetic verification of evaluator-only local branches and score ordering."""

from datetime import datetime, timedelta
import copy
import unittest

from anticipatory_agents.facility_agent import new_state, packet, apply_decision, summary
from anticipatory_agents.experiment_facility import local_plan_branches, compare_scores, METRICS


def fixture():
    origin = datetime(2020, 1, 1)
    return [{"timestamp": (origin + timedelta(hours=i)).isoformat(), "demand_kwh": .4}
            for i in range(528)]


def act(state, action, **fields):
    return apply_decision(state, {"packet_id": packet(state)["packet_id"], "action": action,
                                  "rationale": "Synthetic evaluator validation.", **fields})[0]


class FacilityEvaluatorTests(unittest.TestCase):
    def test_local_actual_branch_matches_original_physical_interval(self):
        initial = new_state(fixture(), scenario="delay", start_origin=504)
        state = act(initial, "advance", hours=4)
        state = act(state, "replan")
        state = act(state, "advance", hours=3)
        state = act(state, "revise_models", delay_hours=1, world_expression="mean7 + 0.2",
                    confidence="provisional", evidence_ids=["observation-006"])
        state = act(state, "replan")
        state = act(state, "advance", hours=4)
        at_boundary = summary(state)
        state = act(state, "replan")
        while state["clock"] < 24:
            state = act(state, "advance", hours=min(4, 24 - state["clock"]))
        original = copy.deepcopy(initial)
        records = local_plan_branches(initial, state["events"])
        self.assertEqual(initial, original)
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual((record["interval_start_hour"], record["interval_end_hour"]), (7, 11))
        self.assertEqual(set(record["changed_plan_dependencies"]), {"world_model_id", "execution_model_id"})
        actual = record["branches"]["actual_replan"]
        for name in METRICS:
            self.assertAlmostEqual(actual["metrics_at_interval_end"][name], at_boundary[name], places=10)
        old = record["branches"]["replan_with_prior_models"]["plan_dependencies"]
        self.assertEqual(old["world_model_id"], "world-000")
        self.assertEqual(old["execution_model_id"], "execution-000")
        self.assertNotEqual(record["branches"]["retain_installed_plan"]["plan_id"], actual["plan_id"])

    def test_score_preserves_service_priority_and_ignores_tiny_lp_residue(self):
        better_service = dict(zip(METRICS, [0, 0, 0, 0, 100]))
        cheaper_with_miss = dict(zip(METRICS, [0, .1, 0, 0, 1]))
        self.assertEqual(compare_scores(better_service, cheaper_with_miss), -1)
        noisy = {**better_service, "deadline_shortfall_kwh": 1e-8}
        self.assertEqual(compare_scores(better_service, noisy), 0)
        self.assertEqual(compare_scores(cheaper_with_miss, better_service), 1)

    def test_superseded_revision_is_not_credited_to_a_later_plan(self):
        state = new_state(fixture(), start_origin=504)
        for delay in (1, 0):
            state = act(state, "revise_models", delay_hours=delay,
                        confidence="provisional", evidence_ids=[])
        state = act(state, "replan")
        records = summary(state, evaluator=True)["model_revision_plan_repair"]
        self.assertEqual(len(records), 2)
        self.assertFalse(records[0]["revision_dependencies_installed"])
        self.assertTrue(records[1]["revision_dependencies_installed"])
        self.assertTrue(all(r["timing_metadata_only"] for r in records))


if __name__ == "__main__":
    unittest.main()
