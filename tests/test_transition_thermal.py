"""Synthetic checks for trajectory scoring and autonomous event ordering."""
import copy
import unittest

from studies.transition_thermal import ACTIONS, DEFAULT_SELF, DEFAULT_WORLD, project, simulate


class ThermalTransitions(unittest.TestCase):
    def test_fast_capability_and_slow_capability_choose_different_actions(self):
        for delay, expected_action, expected_losses in [
            (3, "COOL_NORMAL", {"WAIT": 20, "COOL_NORMAL": 1, "COOL_FAST": 4}),
            (12, "COOL_FAST", {"WAIT": 20, "COOL_NORMAL": 21, "COOL_FAST": 4}),
        ]:
            actor = dict(DEFAULT_SELF, normal_delay=delay)
            rows = [project(DEFAULT_WORLD, actor, action) for action in ACTIONS]
            self.assertEqual({row["action"]: row["total_loss"] for row in rows}, expected_losses)
            self.assertEqual(min(rows, key=lambda row: row["total_loss"])["action"], expected_action)
            for row in rows:
                self.assertEqual(row, simulate(DEFAULT_WORLD, actor, row["action"]))

    def test_late_cooling_has_safe_endpoint_but_already_caused_harm(self):
        actor = dict(DEFAULT_SELF, normal_delay=12)
        for function in (project, simulate):
            receipt = function(DEFAULT_WORLD, actor, "COOL_NORMAL")
            self.assertEqual(receipt["completion_time"], 14)
            self.assertEqual(receipt["final_temperature"], 75)
            self.assertEqual(receipt["peak_temperature"], 85)
            self.assertTrue(receipt["unsafe"])
            self.assertEqual(receipt["total_loss"], 21)
            self.assertEqual([(e["time"], e["temperature"]) for e in receipt["events"]],
                             [(0, 70), (2, 70), (10, 85), (14, 75), (15, 75)])

    def test_simultaneous_heat_precedes_cooling(self):
        actor = dict(DEFAULT_SELF, normal_delay=8)
        for function in (project, simulate):
            receipt = function(DEFAULT_WORLD, actor, "COOL_NORMAL")
            at_ten = [event for event in receipt["events"] if event["time"] == 10]
            self.assertEqual([event["event"] for event in at_ten], ["heat_pulse", "cooling_complete"])
            self.assertEqual([event["temperature"] for event in at_ten], [85, 75])
            self.assertTrue(receipt["unsafe"])

    def test_heat_can_arrive_while_planning(self):
        actor = dict(DEFAULT_SELF, decision_latency=11)
        for function in (project, simulate):
            receipt = function(DEFAULT_WORLD, actor, "COOL_FAST")
            self.assertEqual([(e["time"], e["event"]) for e in receipt["events"]],
                             [(0, "planning_start"), (10, "heat_pulse"),
                              (11, "command_issued"), (12, "cooling_complete"), (15, "horizon")])
            self.assertTrue(receipt["unsafe"])
            self.assertEqual(receipt["total_loss"], 24)

    def test_threshold_is_strict_and_pure_functions_do_not_mutate_models(self):
        world = dict(DEFAULT_WORLD, heat_delta=10)
        actor = copy.deepcopy(DEFAULT_SELF)
        before = copy.deepcopy((world, actor))
        for function in (project, simulate):
            receipt = function(world, actor, "WAIT")
            self.assertEqual(receipt["peak_temperature"], 80)
            self.assertFalse(receipt["unsafe"])
            self.assertEqual(receipt["total_loss"], 0)
            self.assertEqual((world, actor), before)


if __name__ == "__main__":
    unittest.main()
