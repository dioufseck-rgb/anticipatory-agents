"""Synthetic model checks, not live-controller evidence."""
import copy
import unittest

from studies.transition_diagnosis import (
    ACTIONS, HYPOTHESES, calibration_outcome, conditional_forecasts, probe_forecasts, project,
)


class DiagnosticProjectionChecks(unittest.TestCase):
    def test_calibration_surprise_does_not_identify_the_cause(self):
        self.assertEqual(calibration_outcome(7, {"inflow": 4, "capacity": 4}), 7)
        self.assertEqual([calibration_outcome(7, h) for h in HYPOTHESES], [9, 9])
        unchanged = conditional_forecasts(9, HYPOTHESES,
                                         {"probe": "CHECK_QUEUE", "observed_value": 9})
        self.assertEqual([h["prior"] for h in unchanged["posterior"]], [0.5, 0.5])

    def test_costly_information_can_improve_the_control_policy(self):
        forecasts = {row["option"]: row for row in probe_forecasts(9)}
        self.assertEqual(forecasts["CHECK_ARRIVALS"]["expected_loss"], 5)
        self.assertEqual(forecasts["SURGE"]["expected_loss"], 6)
        self.assertEqual(forecasts["CHECK_QUEUE"]["expected_loss"], 7)
        self.assertEqual(forecasts["CONTINUE"]["expected_loss"], 21)
        self.assertEqual(forecasts["REPAIR"]["expected_loss"], 12)
        plans = {o["observed_value"]: (o["probability"], o["best_action"], o["best_control_loss"])
                 for o in forecasts["CHECK_ARRIVALS"]["outcomes"]}
        self.assertEqual(plans, {4: (0.5, "REPAIR", 2), 6: (0.5, "SURGE", 6)})

    def test_receipts_separate_hypotheses_and_change_the_control(self):
        for observed, identity, action, loss in [(6, "world_change", "SURGE", 6),
                                                (4, "capacity_change", "REPAIR", 2)]:
            result = conditional_forecasts(9, HYPOTHESES,
                                          {"probe": "CHECK_ARRIVALS", "observed_value": observed})
            self.assertEqual([(h["id"], h["prior"]) for h in result["posterior"]], [(identity, 1.0)])
            self.assertEqual((result["best_action"], result["best_control_loss"]), (action, loss))
        with self.assertRaisesRegex(ValueError, "contradicts"):
            conditional_forecasts(9, HYPOTHESES, {"probe": "CHECK_ARRIVALS", "observed_value": 5})

    def test_control_endpoints_and_strict_threshold(self):
        world, capacity = HYPOTHESES
        self.assertEqual([project(9, h, "SURGE")["q_after"] for h in HYPOTHESES], [7, 7])
        self.assertEqual(project(9, world, "REPAIR")["q_after"], 11)
        self.assertEqual(project(9, world, "REPAIR")["total_loss"], 22)
        self.assertEqual(project(9, capacity, "REPAIR")["q_after"], 9)
        self.assertEqual(project(9, capacity, "REPAIR")["total_loss"], 2)
        self.assertFalse(project(8, world, "CONTINUE")["overloaded"])
        self.assertEqual(project(0, {"inflow": 0, "capacity": 4}, "SURGE")["q_after"], 0)

    def test_grouping_uses_posterior_weights_and_does_not_mutate_inputs(self):
        supplied = copy.deepcopy(HYPOTHESES)
        supplied[0]["prior"], supplied[1]["prior"] = 1, 3
        before = copy.deepcopy(supplied)
        result = {row["option"]: row for row in probe_forecasts(9, supplied)}
        self.assertEqual(result["CHECK_ARRIVALS"]["expected_loss"], 4)
        self.assertEqual(result["REPAIR"]["expected_loss"], 7)
        for h in supplied:
            for action in ACTIONS:
                project(9, h, action)
        self.assertEqual(supplied, before)


if __name__ == "__main__":
    unittest.main()
