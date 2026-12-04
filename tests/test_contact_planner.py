"""Planner checks use synthetic fixtures, never prospective benchmark outcomes."""

import copy
import random
import unittest

from anticipatory_agents.contact_planner import plan_route


def independent_minimum(grid, heights, start, goal, gait):
    """Bellman-Ford reference, with no command compiler or priority queue."""
    cells = [(x, y) for y, row in enumerate(grid) for x, cell in enumerate(row) if cell == "."]
    if tuple(start) not in cells or tuple(goal) not in cells:
        return None
    costs = {cell: float("inf") for cell in cells}
    costs[tuple(start)] = 0
    for _ in range(max(0, len(cells) - 1)):
        changed = False
        for x, y in reversed(cells):
            for nx, ny in cells:
                if abs(nx - x) + abs(ny - y) != 1:
                    continue
                base = 400 if gait == "fast" else 700
                candidate = costs[(x, y)] + base + round((heights[ny][nx] - heights[y][x]) ** 2 / 2)
                if candidate < costs[(nx, ny)]:
                    costs[(nx, ny)] = candidate
                    changed = True
        if not changed:
            break
    answer = costs[tuple(goal)]
    return None if answer == float("inf") else answer


class ContactPlannerTests(unittest.TestCase):
    def test_grade_changes_route_and_duration_matches_independent_cost(self):
        grid = ["...", ".#.", "..."]
        heights = [[0, 50, 0], [0, None, 0], [0, 0, 0]]
        grade = plan_route(grid, heights, [0, 0], [2, 0])
        geometric = plan_route(grid, heights, [0, 0], [2, 0], objective="distance")
        self.assertEqual((grade["route_length"], grade["predicted_duration_ms"]), (6, 2400))
        self.assertEqual((geometric["route_length"], geometric["predicted_duration_ms"]), (2, 3300))
        self.assertEqual(grade["predicted_duration_ms"], independent_minimum(grid, heights, [0, 0], [2, 0], "fast"))

    def test_gait_can_change_preferred_route(self):
        grid = ["...", ".#.", "..."]
        heights = [[0, 50, 0], [0, None, 0], [0, 0, 0]]
        plan = plan_route(grid, heights, [0, 0], [2, 0], gait="cautious")
        self.assertEqual((plan["route_length"], plan["predicted_duration_ms"]), (2, 3900))
        self.assertTrue(all(c["gait"] == "cautious" for c in plan["commands"]))

    def test_inverse_bias_compiles_action_and_costs_the_physical_command(self):
        terrain = [[0, 15, 5]]
        ordinary = plan_route(["..."], terrain, [0, 0], [2, 0])
        compensated = plan_route(["..."], terrain, [0, 0], [2, 0], bias_mm=7)
        self.assertEqual(compensated["world_path"], ordinary["world_path"])
        self.assertEqual(compensated["predicted_duration_ms"], 800 + round(8 ** 2 / 2) + round((-17) ** 2 / 2))
        self.assertEqual([c["expected_delta_mm"] for c in compensated["commands"]], [15, -10])
        self.assertEqual([c["target_delta_mm"] for c in compensated["commands"]], [8, -17])
        self.assertEqual([c["expected_gradient"] for c in compensated["commands"]], [0.06, -0.04])
        self.assertTrue(all(c["expected_contact_ms"] == 300 for c in compensated["commands"]))
        self.assertTrue(all(c["descent_speed_mm_per_ms"] == 0.2 for c in compensated["commands"]))
        self.assertTrue(all(c["horizontal_distance_mm"] == 250 for c in compensated["commands"]))

    def test_input_mutation_cannot_retroactively_change_a_plan(self):
        grid, heights = ["..."], [[0, 2, 3]]
        before = copy.deepcopy((grid, heights))
        plan = plan_route(grid, heights, [0, 0], [2, 0])
        self.assertEqual((grid, heights), before)
        heights[0][1] = 30
        grid[0] = ".#."
        self.assertEqual([c["expected_delta_mm"] for c in plan["commands"]], [2, 1])
        self.assertEqual(plan["world_path"], [[0, 0], [1, 0], [2, 0]])

    def test_equal_cost_ties_follow_north_east_south_west_insertion_order(self):
        plan = plan_route(["...", "...", "..."], [[0] * 3 for _ in range(3)], [1, 1], [2, 0])
        self.assertEqual(plan["world_path"], [[1, 1], [1, 0], [2, 0]])
        self.assertEqual(plan, plan_route(["...", "...", "..."], [[0] * 3 for _ in range(3)], [1, 1], [2, 0]))

    def test_unreachable_and_blocked_endpoints_are_recoverable_empty_plans(self):
        fixtures = [([".#."], [[0, None, 0]], [0, 0], [2, 0]),
                    (["#.."], [[None, 0, 0]], [0, 0], [2, 0]),
                    (["..#"], [[0, 0, None]], [0, 0], [2, 0])]
        for grid, heights, start, goal in fixtures:
            with self.subTest(grid=grid):
                plan = plan_route(grid, heights, start, goal)
                self.assertEqual(plan["status"], "no_path")
                self.assertEqual(plan["world_path"], [start])
                self.assertEqual(plan["commands"], [])
                self.assertIsNone(plan["route_length"])
                self.assertIsNone(plan["predicted_duration_ms"])

    def test_at_goal_is_zero_cost_planned_route(self):
        plan = plan_route(["."], [[0]], [0, 0], [0, 0])
        self.assertEqual(plan["status"], "planned")
        self.assertEqual((plan["route_length"], plan["predicted_duration_ms"]), (0, 0))
        self.assertEqual((plan["expanded_nodes"], plan["generated_nodes"]), (1, 1))

    def test_small_synthetic_terrain_ensemble_matches_bellman_ford(self):
        rng = random.Random(81372)
        for i in range(24):
            grid = ["".join("#" if rng.random() < 0.18 else "." for _ in range(4)) for _ in range(3)]
            grid[0] = "." + grid[0][1:]
            grid[2] = grid[2][:-1] + "."
            heights = [[rng.randrange(-30, 31) if cell == "." else None for cell in row] for row in grid]
            gait = "cautious" if i % 2 else "fast"
            plan = plan_route(grid, heights, [0, 0], [3, 2], gait=gait)
            expected = independent_minimum(grid, heights, [0, 0], [3, 2], gait)
            with self.subTest(i=i):
                self.assertEqual(plan["predicted_duration_ms"], expected)
                self.assertLessEqual(plan["expanded_nodes"], sum(row.count(".") for row in grid))
                self.assertGreaterEqual(plan["generated_nodes"], plan["expanded_nodes"])
                for source, command in zip(plan["world_path"], plan["commands"]):
                    target = command["target"]
                    self.assertEqual(abs(source[0] - target[0]) + abs(source[1] - target[1]), 1)
                    self.assertEqual(grid[target[1]][target[0]], ".")

    def test_rejects_invalid_parameters_and_noninteger_heights(self):
        for invalid in (True, 1.5, float("nan"), float("inf"), None, "2", 501, -501):
            with self.subTest(height=invalid), self.assertRaises(ValueError):
                plan_route([".."], [[0, invalid]], [0, 0], [1, 0])
        for invalid in (True, 0.5, float("nan"), 41, -41):
            with self.subTest(bias=invalid), self.assertRaises(ValueError):
                plan_route([".."], [[0, 0]], [0, 0], [1, 0], bias_mm=invalid)
        for kwargs in ({"gait": "run"}, {"objective": "truth"}, {"gait": None}, {"objective": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                plan_route([".."], [[0, 0]], [0, 0], [1, 0], **kwargs)

    def test_rejects_malformed_models_and_coordinates(self):
        for grid, heights in (([], []), (["..", "."], [[0, 0], [0]]),
                              ([".x"], [[0, 0]]), ([".."], [[0]]),
                              ([".#"], [[0, 0]]), ([".."], [[0, None]])):
            with self.subTest(grid=grid), self.assertRaises(ValueError):
                plan_route(grid, heights, [0, 0], [0, 0])
        for point in ([True, 0], [-1, 0], [2, 0], [0], None, [0, 0.0]):
            with self.subTest(point=point), self.assertRaises(ValueError):
                plan_route([".."], [[0, 0]], point, [1, 0])


if __name__ == "__main__":
    unittest.main()
