"""Structural verification of the declared synthetic task family."""

from collections import deque
import copy
import unittest

from anticipatory_agents.navigation_cases import get_case, list_cases, validate_case, SCENARIOS
from anticipatory_agents.navigation_world import actual_grid


def reachable_distance(grid, start, goal):
    start, goal = tuple(start), tuple(goal)
    pending = deque([(start, 0)])
    seen = {start}
    while pending:
        (x, y), distance = pending.popleft()
        if (x, y) == goal:
            return distance
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            point = (x + dx, y + dy)
            a, b = point
            if 0 <= b < len(grid) and 0 <= a < len(grid[0]) and grid[b][a] == "." and point not in seen:
                seen.add(point)
                pending.append((point, distance + 1))
    return None


class NavigationCaseTests(unittest.TestCase):
    def test_exact_case_order_parameters_and_coordinates(self):
        cases = list_cases()
        self.assertEqual([(c["layout"], c["scenario"]) for c in cases],
                         [(layout, scenario) for layout in ("A", "B") for scenario in SCENARIOS])
        self.assertEqual(len({c["id"] for c in cases}), 8)
        for case in cases:
            self.assertEqual(case["start"], [1, 1])
            self.assertEqual(case["goal"], [11, 1] if case["layout"] == "A" else [13, 5])
            self.assertEqual(case["door_cell"], [6, 1])
            self.assertEqual((case["change_tick"], case["horizon"]), (4, 64))

    def test_rectangular_normalized_geometry_and_closed_boundaries(self):
        for case in list_cases():
            grid = case["grid"]
            self.assertEqual(len(grid), 7)
            self.assertEqual({len(row) for row in grid}, {13 if case["layout"] == "A" else 15})
            self.assertTrue(all(set(row) <= {"#", "."} for row in grid))
            self.assertEqual(set(grid[0] + grid[-1]), {"#"})
            self.assertTrue(all(row[0] == row[-1] == "#" for row in grid))
            self.assertTrue(all(grid[y][x] == "." for x, y in (case["start"], case["goal"], case["door_cell"])))

    def test_declared_routes_exist_before_and_after_closure(self):
        # This is task-geometry validation, not a controller comparison.
        for layout, initial_length in (("A", 10), ("B", 16)):
            case = get_case(layout, "closure")
            before = reachable_distance(actual_grid(case, 3), case["start"], case["goal"])
            after = reachable_distance(actual_grid(case, 4), case["start"], case["goal"])
            self.assertEqual(before, initial_length)
            self.assertIsNotNone(after)
            self.assertGreater(after, before)
            self.assertLess(after, case["horizon"])
            self.assertGreater(sum(abs(a-b) for a, b in zip(case["start"], case["door_cell"])), case["change_tick"])

    def test_same_layout_has_identical_initial_map_and_task_in_all_scenarios(self):
        for layout in ("A", "B"):
            cases = [get_case(layout, scenario) for scenario in SCENARIOS]
            common = [{k: v for k, v in c.items() if k not in ("id", "scenario")} for c in cases]
            self.assertTrue(all(value == common[0] for value in common))

    def test_case_results_are_detached(self):
        first = get_case()
        untouched = get_case()
        first["grid"][1] = "#" * len(first["grid"][1])
        first["start"][0] = 99
        first["door_cell"][0] = 99
        self.assertEqual(get_case(), untouched)
        values = list_cases()
        values[0]["goal"][0] = 99
        self.assertEqual(values[1]["goal"], [11, 1])

    def test_validation_detaches_extra_metadata_and_coordinate_tuples(self):
        original = get_case()
        original.update({"start": (1, 1), "metadata": {"synthetic": [True]}})
        result = validate_case(original)
        self.assertEqual(result["start"], [1, 1])
        result["metadata"]["synthetic"].append(False)
        self.assertEqual(original["metadata"], {"synthetic": [True]})

    def test_unknown_cases_and_malformed_payloads_are_rejected(self):
        for layout, scenario in (("C", "clean"), ("a", "clean"), ("A", "unknown"), (None, "clean"), ("A", [])):
            with self.assertRaises(ValueError):
                get_case(layout, scenario)
        original = get_case()
        changes = ({"scenario": "unknown"}, {"grid": []}, {"grid": ["..", "."]},
                   {"grid": ["S.", ".G"]}, {"start": [0, 0]}, {"goal": [1, 1]},
                   {"door_cell": [1, 1]}, {"start": [True, 1]}, {"start": [1.0, 1]},
                   {"change_tick": -1}, {"change_tick": 64}, {"change_tick": True},
                   {"horizon": 0}, {"horizon": True}, {"id": ""}, {"layout": None})
        for change in changes:
            candidate = {**copy.deepcopy(original), **change}
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_case(candidate)
        with self.assertRaises(ValueError):
            validate_case({})


if __name__ == "__main__":
    unittest.main()
