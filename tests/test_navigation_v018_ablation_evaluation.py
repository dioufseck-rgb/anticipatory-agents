"""Cross-arm sensor-entry denominator does not require formal predictions."""
from __future__ import annotations

import unittest

from anticipatory_agents import navigation_plain_agent as plain
from anticipatory_agents import navigation_resource_agent as base
from anticipatory_agents.navigation_resource_cases import make_case
from studies.navigation_v018_ablation_evaluation import decision_measure, evaluate


def run(api, commands):
    before = api.new_state(make_case(gap=9))
    decision = {"packet_id": api.packet(before)["packet_id"], "action": "cycle",
                "rationale": "Approach the next public station.",
                "anticipation": {"expected": "A new food receipt.", "could_refute": "An empty station."},
                "commands": commands}
    after, _ = api.apply_decision(before, decision)
    return after, decision_measure(before, after, decision)


class CommonEntryTests(unittest.TestCase):
    def test_same_literal_approach_has_same_denominator_across_arms(self):
        n, nm = run(base, ["E", "E"])
        p, pm = run(plain, ["E", "E"])
        self.assertEqual(nm["untested_station_entries"], pm["untested_station_entries"])
        self.assertEqual(len(pm["untested_station_entries"]), 1)
        self.assertTrue(pm["untested_station_entries"][0]["short_actual_aligned"])
        result = evaluate(p, [pm], arm="P")
        self.assertEqual(result["station_entry_opportunities"], 1)
        self.assertEqual(result["formal_model_measures"]["sensor_entry_opportunities"], 0)

    def test_full_batch_overshoot_remains_in_denominator(self):
        state, row = run(plain, ["E"] * 4)
        entry = row["untested_station_entries"][0]
        self.assertEqual(entry["first_entry_command_count"], 2)
        self.assertTrue(entry["passed_entry_in_actual_batch"])
        self.assertFalse(entry["actual_endpoint_aligned"])

    def test_short_batch_before_entry_is_not_an_observed_entry(self):
        state, row = run(plain, ["E"])
        result = evaluate(state, [row], arm="P")
        self.assertEqual(result["station_entry_opportunities"], 0)
        self.assertIsNone(result["informal_food_expectations"])
        self.assertEqual(result["formal_model_measures"]["short_requests_all"], 1)


if __name__ == "__main__":
    unittest.main()
