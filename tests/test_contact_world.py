"""Independent contact-equation checks using fixtures, not benchmark episodes."""

import copy
import unittest

from anticipatory_agents.contact_cases import validate_case
from anticipatory_agents.contact_world import (
    GAITS, actual_bias, actual_heights, compile_command, execute_step,
    proprioceptive_probe, scan_heights, stride_duration, validate_command,
)


def fixture(scenario="clean"):
    return validate_case({
        "id": "unit-fixture", "scenario": scenario,
        "grid": ["...", "...", "..."],
        "heights_mm": [[0, 0, 0], [0, 0, 8], [0, 0, 0]],
        "start": [1, 1], "goal": [2, 2],
        "terrain_cells": [[2, 1]], "terrain_offset_mm": -8,
        "body_change_move_index": 2, "body_bias_mm": 8, "horizon_ms": 10_000,
    })


class ContactWorldTests(unittest.TestCase):
    def test_compile_is_model_only_inverse_actuation_and_gradient_duration(self):
        command = compile_command([2, 1], 8, bias_mm=3)
        self.assertEqual(command, {
            "target": [2, 1], "expected_delta_mm": 8, "target_delta_mm": 5,
            "gait": "fast", "expected_contact_ms": 300,
            "descent_speed_mm_per_ms": 0.2, "stride_duration_ms": 412,
        })
        self.assertEqual(stride_duration(-8), 432)
        self.assertEqual(stride_duration(8, "cautious"), 732)
        self.assertEqual(stride_duration(0), 400)
        self.assertEqual(stride_duration(40), 1200)

    def test_equivalent_physical_commands_have_parameterization_invariant_cost(self):
        # Different owned terrain/body decompositions give the same issued
        # target. The plant must not charge a different time for that action.
        a = compile_command([2, 1], 8, bias_mm=3)
        b = compile_command([2, 1], 18, bias_mm=13)
        physical_fields = ("target", "target_delta_mm", "gait", "expected_contact_ms",
                           "descent_speed_mm_per_ms", "stride_duration_ms")
        self.assertEqual({k: a[k] for k in physical_fields}, {k: b[k] for k in physical_fields})
        first = execute_step(fixture(), [1, 1], a, 0)
        second = execute_step(fixture(), [1, 1], b, 0)
        for key in ("actual_contact_ms", "contact_error_ms", "elapsed_ms", "recovery_required", "to"):
            self.assertEqual(first[key], second[key])

    def test_correct_prediction_prepares_contact_and_has_no_recovery(self):
        receipt = execute_step(fixture(), [1, 1], compile_command([2, 1], 8), 0)
        self.assertEqual(receipt["actual_contact_ms"], 300)
        self.assertEqual(receipt["contact_error_ms"], 0)
        self.assertEqual(receipt["contact_direction"], "on_time")
        self.assertEqual(receipt["outcome"], "landed")
        self.assertEqual(receipt["elapsed_ms"], 432)
        self.assertFalse(receipt["recovery_required"])
        self.assertTrue(receipt["moved"])
        self.assertEqual(receipt["to"], [2, 1])

    def test_ground_and_body_errors_have_the_same_ordinary_contact_signature(self):
        command = compile_command([2, 1], 8)
        ground = execute_step(fixture("terrain"), [1, 1], command, 2)
        body = execute_step(fixture("body"), [1, 1], command, 2)
        fields = ("from", "to", "expected_contact_ms", "actual_contact_ms", "contact_error_ms",
                  "contact_direction", "recovery_required", "elapsed_ms", "outcome")
        self.assertEqual({k: ground[k] for k in fields}, {k: body[k] for k in fields})
        self.assertEqual(ground["contact_error_ms"], 40)
        self.assertEqual(ground["elapsed_ms"], 1032)
        self.assertEqual((ground["true_delta_mm"], ground["true_bias_mm"]), (0, 0))
        self.assertEqual((body["true_delta_mm"], body["true_bias_mm"]), (8, 8))
        both = execute_step(fixture("both"), [1, 1], command, 2)
        self.assertEqual(both["contact_error_ms"], 80)

    def test_unexpected_higher_surface_is_early_contact_not_a_toe_catch(self):
        case = fixture()
        case["heights_mm"][1][2] = 16
        receipt = execute_step(case, [1, 1], compile_command([2, 1], 8), 0)
        self.assertEqual(receipt["contact_error_ms"], -40)
        self.assertEqual(receipt["actual_contact_ms"], 260)
        self.assertEqual(receipt["contact_direction"], "early")
        self.assertTrue(receipt["real_contact_before_nominal"])
        self.assertEqual(receipt["outcome"], "recovered_contact")
        self.assertTrue(receipt["moved"])

    def test_cautious_window_changes_preparation_without_changing_mean_prediction(self):
        case = fixture("both")
        fast = execute_step(case, [1, 1], compile_command([2, 1], 8), 2)
        slow = execute_step(case, [1, 1], compile_command([2, 1], 8, gait="cautious"), 2)
        self.assertEqual(fast["actual_contact_ms"], slow["actual_contact_ms"])
        self.assertEqual(fast["contact_error_ms"], slow["contact_error_ms"])
        self.assertEqual(fast["expected_delta_mm"], slow["expected_delta_mm"])
        self.assertTrue(fast["recovery_required"])
        self.assertFalse(slow["recovery_required"])
        self.assertEqual((fast["elapsed_ms"], slow["elapsed_ms"]), (1032, 732))

    def test_support_window_boundary_is_inclusive(self):
        case = fixture()
        case["heights_mm"][1][2] = 0
        on_edge = execute_step(case, [1, 1], compile_command([2, 1], 4), 0)
        beyond = execute_step(case, [1, 1], compile_command([2, 1], 4.2), 0)
        self.assertEqual(on_edge["contact_error_ms"], GAITS["fast"]["support_window_ms"])
        self.assertFalse(on_edge["recovery_required"])
        self.assertTrue(beyond["recovery_required"])

    def test_correcting_both_owned_values_removes_additive_prediction_error(self):
        case = fixture("both")
        old = execute_step(case, [1, 1], compile_command([2, 1], 8), 2)
        repaired = execute_step(case, [1, 1], compile_command([2, 1], 0, bias_mm=8), 2)
        self.assertEqual(old["contact_error_ms"], 80)
        self.assertEqual(repaired["contact_error_ms"], 0)
        self.assertEqual(repaired["outcome"], "landed")

    def test_body_change_occurs_on_attempt_boundary_and_diagnostics_are_distinct(self):
        case = fixture("both")
        self.assertEqual([actual_bias(case, i) for i in (0, 1, 2, 3)], [0, 0, 8, 8])
        self.assertEqual(proprioceptive_probe(case, 1), {"vertical_bias_mm": 0})
        self.assertEqual(proprioceptive_probe(case, 2), {"vertical_bias_mm": 8})
        cells = scan_heights(case, [1, 1])
        self.assertEqual(len(cells), 5)
        target = next(cell for cell in cells if (cell["x"], cell["y"]) == (2, 1))
        self.assertEqual(target, {"x": 2, "y": 1, "blocked": False, "height_mm": 0})
        self.assertTrue(all(set(c) == {"x", "y", "blocked", "height_mm"} for c in cells))
        self.assertEqual(cells, sorted(cells, key=lambda c: (c["y"], c["x"])))

    def test_scan_handles_boundary_and_wall_cells(self):
        case = fixture()
        case["grid"][0] = "#.."
        case["heights_mm"][0][0] = None
        cells = scan_heights(case, [1, 0])
        self.assertEqual(len(cells), 4)
        self.assertEqual(cells[0], {"x": 0, "y": 0, "blocked": True, "height_mm": None})
        self.assertTrue(all(cell["x"] >= 0 and cell["y"] >= 0 for cell in cells))

    def test_wall_or_boundary_attempt_is_stationary_without_fabricated_contact(self):
        case = fixture()
        case["grid"][0] = ".#."
        case["heights_mm"][0][1] = None
        for position, target in (([1, 1], [1, 0]), ([0, 1], [-1, 1])):
            with self.subTest(target=target):
                receipt = execute_step(case, position, compile_command(target, 0), 0)
                self.assertEqual(receipt["to"], position)
                self.assertTrue(receipt["blocked"])
                self.assertFalse(receipt["moved"])
                self.assertEqual(receipt["outcome"], "blocked")
                self.assertIsNone(receipt["actual_contact_ms"])
                self.assertIsNone(receipt["contact_error_ms"])
                self.assertFalse(receipt["recovery_required"])
                self.assertEqual(receipt["elapsed_ms"], 400)

    def test_outside_modeled_stroke_is_a_paid_observable_failed_attempt(self):
        case = fixture()
        for height, extrapolated in ((80, -100), (-80, 700)):
            case["heights_mm"][1][2] = height
            receipt = execute_step(case, [1, 1], compile_command([2, 1], 0), 0)
            self.assertEqual(receipt["outcome"], "outside_modeled_stroke")
            self.assertEqual(receipt["to"], [1, 1])
            self.assertFalse(receipt["moved"])
            self.assertFalse(receipt["blocked"])
            self.assertTrue(receipt["recovery_required"])
            self.assertEqual(receipt["elapsed_ms"], 1000)
            self.assertIsNone(receipt["actual_contact_ms"])
            self.assertIsNone(receipt["contact_error_ms"])
            self.assertEqual(receipt["extrapolated_contact_ms"], extrapolated)

    def test_inputs_outputs_and_private_truth_are_detached(self):
        case, position, command = fixture("both"), [1, 1], compile_command([2, 1], 8)
        original = copy.deepcopy((case, position, command))
        first = execute_step(case, position, command, 2)
        second = execute_step(case, position, command, 2)
        self.assertEqual(first, second)
        first["from"][0] = 999
        first["command"]["target"][0] = 999
        scan_heights(case, position)[0]["height_mm"] = 999
        actual_heights(case)[1][2] = 999
        self.assertEqual((case, position, command), original)
        self.assertEqual(second["from"], [1, 1])
        self.assertEqual(second["command"]["target"], [2, 1])

    def test_invalid_inputs_and_cost_overrides_reject_before_physics(self):
        case = fixture()
        good = compile_command([2, 1], 8)
        for key, value in (("target", [True, 1]), ("target", [2.0, 1]),
                           ("target", [1]), ("expected_delta_mm", float("nan")),
                           ("target_delta_mm", float("inf")), ("expected_delta_mm", True),
                           ("gait", "unknown"), ("gait", []),
                           ("stride_duration_ms", 1), ("stride_duration_ms", True),
                           ("expected_contact_ms", 200), ("descent_speed_mm_per_ms", 0.1)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                execute_step(case, [1, 1], {**good, key: value}, 0)
        for index in (-1, True, 0.0, None):
            with self.assertRaises(ValueError):
                execute_step(case, [1, 1], good, index)
        for target in ([1, 1], [0, 0], [3, 1]):
            with self.assertRaises(ValueError):
                execute_step(case, [1, 1], compile_command(target, 0), 0)
        for value in (True, float("nan"), float("inf"), 10 ** 1000):
            with self.assertRaises(ValueError):
                compile_command([2, 1], value)
        minimal = {key: good[key] for key in ("target", "expected_delta_mm", "target_delta_mm", "gait")}
        self.assertEqual(validate_command(minimal), good)


if __name__ == "__main__":
    unittest.main()
