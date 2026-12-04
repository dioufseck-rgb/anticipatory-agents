"""Validate the predeclared design structurally, without executing policies."""

import copy
import unittest

from anticipatory_agents.contact_cases import get_case, list_cases, validate_case, SCENARIOS


class ContactCasesTests(unittest.TestCase):
    def test_fixed_conditions_have_the_same_initial_task_and_owned_models(self):
        cases = list_cases()
        self.assertEqual([case["scenario"] for case in cases], list(SCENARIOS))
        self.assertEqual(len({case["id"] for case in cases}), 4)
        common = [{k: v for k, v in case.items() if k not in ("scenario", "id")} for case in cases]
        self.assertTrue(all(case == common[0] for case in common))
        case = cases[0]
        self.assertEqual(case["start"], [1, 3])
        self.assertEqual(case["goal"], [9, 3])
        self.assertEqual(case["horizon_ms"], 20_000)
        self.assertEqual(case["terrain_cells"], [[4, 3], [4, 5]])
        self.assertEqual((case["terrain_offset_mm"], case["body_bias_mm"], case["body_change_move_index"]), (-8, 8, 4))

    def test_grid_heights_and_route_branches_are_well_formed(self):
        case = get_case()
        self.assertEqual((len(case["grid"]), len(case["grid"][0])), (7, 11))
        self.assertEqual(case["heights_mm"][3][1:10], [0, 0, 40, 80, 120, 160, 160, 160, 160])
        self.assertEqual(case["heights_mm"][5][1:10], [0, 16, 32, 48, 64, 80, 96, 112, 128])
        self.assertEqual((case["heights_mm"][4][1], case["heights_mm"][4][9]), (0, 144))
        for y, row in enumerate(case["grid"]):
            self.assertEqual(len(row), 11)
            for x, cell in enumerate(row):
                self.assertEqual(case["heights_mm"][y][x] is None, cell == "#")
        # Geometry check only: one 8-edge corridor, one 12-edge alternative.
        direct = [[x, 3] for x in range(1, 10)]
        ramp = [[1, 3], [1, 4]] + [[x, 5] for x in range(1, 10)] + [[9, 4], [9, 3]]
        self.assertEqual((len(direct) - 1, len(ramp) - 1), (8, 12))
        for path in (direct, ramp):
            self.assertTrue(all(case["grid"][y][x] == "." for x, y in path))
            self.assertTrue(all(abs(a[0]-b[0]) + abs(a[1]-b[1]) == 1 for a, b in zip(path, path[1:])))

    def test_detached_results_and_extra_metadata(self):
        case, unchanged = get_case(), get_case()
        case["heights_mm"][3][1] = 999
        case["terrain_cells"][0][0] = 999
        self.assertEqual(get_case(), unchanged)
        original = {**unchanged, "metadata": {"audit": [1]}, "start": (1, 3)}
        checked = validate_case(original)
        checked["metadata"]["audit"].append(2)
        self.assertEqual(original["metadata"]["audit"], [1])
        self.assertEqual(checked["start"], [1, 3])

    def test_malformed_geometry_parameters_and_nonfinite_values_reject(self):
        original = get_case()
        changes = [
            {"scenario": "unknown"}, {"id": ""}, {"grid": []},
            {"grid": ["..", "."]}, {"heights_mm": [[0]]},
            {"start": [0, 0]}, {"start": [True, 3]}, {"start": [1.0, 3]},
            {"goal": [1, 3]}, {"terrain_cells": [[4, 3], [4, 3]]},
            {"terrain_cells": [[0, 0]]}, {"terrain_offset_mm": float("nan")},
            {"body_bias_mm": float("inf")}, {"body_change_move_index": True},
            {"body_change_move_index": -1}, {"horizon_ms": 0},
        ]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_case({**copy.deepcopy(original), **change})
        for height in (True, None, float("nan"), float("inf"), 10 ** 1000):
            case = copy.deepcopy(original)
            case["heights_mm"][3][2] = height
            with self.subTest(height=str(height)[:20]), self.assertRaises(ValueError):
                validate_case(case)
        case = copy.deepcopy(original)
        case["heights_mm"][0][0] = 0
        with self.assertRaises(ValueError):
            validate_case(case)
        for scenario in (None, [], "CLEAN", True):
            with self.assertRaises(ValueError):
                get_case(scenario)
        with self.assertRaises(ValueError):
            validate_case({})


if __name__ == "__main__":
    unittest.main()
