"""Planner checks use independently searched synthetic maps only."""

import copy
from collections import deque
import hashlib
import json
import random
import unittest

from anticipatory_agents.navigation_planner import plan_route


def bfs_distance(grid, start, goal):
    """Independent shortest-distance check with a different neighbor order."""
    if grid[start[1]][start[0]] == "#" or grid[goal[1]][goal[0]] == "#":
        return None
    frontier = deque([(tuple(start), 0)])
    seen = {tuple(start)}
    while frontier:
        (x, y), distance = frontier.popleft()
        if [x, y] == list(goal):
            return distance
        for dx, dy in ((0, 1), (-1, 0), (0, -1), (1, 0)):
            nx, ny = x + dx, y + dy
            if (0 <= nx < len(grid[0]) and 0 <= ny < len(grid) and grid[ny][nx] == "."
                    and (nx, ny) not in seen):
                seen.add((nx, ny))
                frontier.append(((nx, ny), distance + 1))
    return None


class NavigationPlannerTests(unittest.TestCase):
    def assert_path_valid(self, grid, start, goal, plan, rotation):
        expected = bfs_distance(grid, start, goal)
        self.assertEqual(plan["route_length"], expected)
        if expected is None:
            self.assertEqual(plan["commands"], [])
            self.assertEqual(plan["predicted_positions"], [])
            self.assertEqual(plan["world_path"], [list(start)])
            return
        self.assertEqual(plan["world_path"][0], list(start))
        self.assertEqual(plan["world_path"][-1], list(goal))
        self.assertEqual(len(plan["commands"]), expected)
        self.assertEqual(plan["predicted_positions"], plan["world_path"][1:])
        # Independent integer rotation of command vectors: (dx,dy) -> (-dy,dx)
        # is clockwise in screen/world coordinates with y increasing south.
        vectors = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
        current = list(start)
        for command, predicted in zip(plan["commands"], plan["predicted_positions"]):
            dx, dy = vectors[command]
            for _ in range(rotation):
                dx, dy = -dy, dx
            current = [current[0] + dx, current[1] + dy]
            self.assertEqual(current, predicted)
            self.assertEqual(grid[current[1]][current[0]], ".")
        self.assertEqual(current, list(goal))

    def test_all_rotations_predict_valid_shortest_routes(self):
        grid = ["#######", "#.....#", "#.###.#", "#...#.#", "###.#.#", "#.....#", "#######"]
        original_path = None
        for rotation in range(4):
            plan = plan_route(grid, [1, 1], [5, 5], quarter_turns=rotation)
            self.assertEqual(plan["status"], "route")
            self.assert_path_valid(grid, [1, 1], [5, 5], plan, rotation)
            if original_path is None:
                original_path = plan["world_path"]
            self.assertEqual(plan["world_path"], original_path)

    def test_a_star_matches_bfs_on_fixed_random_synthetic_maps(self):
        # A fixed synthetic development ensemble, independent of benchmark maps.
        generator = random.Random(73419)
        for case in range(80):
            width, height = generator.randrange(3, 11), generator.randrange(3, 10)
            grid = ["".join("#" if generator.random() < .31 else "." for _ in range(width))
                    for _ in range(height)]
            grid[0] = "." + grid[0][1:]
            grid[-1] = grid[-1][:-1] + "."
            rotation = case % 4
            plan = plan_route(grid, [0, 0], [width - 1, height - 1], quarter_turns=rotation)
            self.assert_path_valid(grid, [0, 0], [width - 1, height - 1], plan, rotation)
            expected = bfs_distance(grid, [0, 0], [width - 1, height - 1])
            self.assertEqual(plan["status"], "route" if expected is not None else "no_route")
            self.assertLessEqual(plan["expanded_nodes"], sum(row.count(".") for row in grid))
            self.assertGreaterEqual(plan["generated_nodes"], plan["expanded_nodes"])

    def test_open_map_ties_follow_north_east_south_west_insertion_order(self):
        grid = ["...", "...", "..."]
        plan = plan_route(grid, [1, 1], [2, 0])
        self.assertEqual(plan["commands"], ["N", "E"])
        self.assertEqual(plan["world_path"], [[1, 1], [1, 0], [2, 0]])
        self.assertEqual(plan, plan_route(grid, [1, 1], [2, 0]))

    def test_work_counts_include_start_and_goal(self):
        line = plan_route(["...."], [0, 0], [3, 0])
        self.assertEqual((line["expanded_nodes"], line["generated_nodes"]), (4, 4))
        at_goal = plan_route(["."], [0, 0], [0, 0], quarter_turns=3)
        self.assertEqual(at_goal["status"], "at_goal")
        self.assertEqual(at_goal["route_length"], 0)
        self.assertEqual(at_goal["commands"], [])
        self.assertEqual(at_goal["world_path"], [[0, 0]])
        self.assertEqual((at_goal["expanded_nodes"], at_goal["generated_nodes"]), (1, 1))

    def test_no_route_is_recoverable_and_does_not_invent_a_command(self):
        plan = plan_route(["..#..", "..#.."], [0, 0], [4, 1])
        self.assertEqual(plan["status"], "no_route")
        self.assertIsNone(plan["route_length"])
        self.assertEqual(plan["commands"], [])
        self.assertEqual(plan["predicted_positions"], [])
        self.assertEqual(plan["world_path"], [[0, 0]])
        self.assertEqual((plan["expanded_nodes"], plan["generated_nodes"]), (4, 4))

    def test_blocked_start_or_goal_is_a_model_inconsistency_without_search(self):
        for start, goal in (([0, 0], [1, 0]), ([1, 0], [0, 0]), ([0, 0], [0, 0])):
            plan = plan_route(["#."], start, goal)
            self.assertEqual(plan["status"], "inconsistent_map")
            self.assertIsNone(plan["route_length"])
            self.assertEqual(plan["world_path"], [start])
            self.assertEqual(plan["commands"], [])
            self.assertEqual((plan["expanded_nodes"], plan["generated_nodes"]), (0, 0))

    def test_inputs_and_returned_artifacts_are_detached(self):
        grid, position, goal = ["...", ".#.", "..."], [0, 0], [2, 2]
        original = copy.deepcopy((grid, position, goal))
        plan = plan_route(grid, position, goal)
        saved = copy.deepcopy(plan)
        self.assertEqual((grid, position, goal), original)
        position[0] = 2
        goal[0] = 0
        grid[0] = "###"
        self.assertEqual(plan, saved)
        plan["world_path"][1][0] = -100
        plan["policy_identity"]["neighbor_order"][0] = "CHANGED"
        self.assertEqual(plan["predicted_positions"], saved["predicted_positions"])
        repeated = plan_route(*original)
        self.assertEqual(repeated, saved)

    def test_hashes_bind_only_supplied_inputs_and_fixed_policy(self):
        grid = ["....", "...."]
        a = plan_route(grid, [0, 0], [3, 0])
        b = plan_route(grid, [0, 0], [3, 0], quarter_turns=1)
        c = plan_route(["....", "#..."], [0, 0], [3, 0])
        self.assertEqual(a["policy_hash"], b["policy_hash"])
        self.assertEqual(a["policy_hash"], c["policy_hash"])
        self.assertEqual(len(a["input_hash"]), 64)
        self.assertNotEqual(a["input_hash"], b["input_hash"])
        self.assertNotEqual(a["input_hash"], c["input_hash"])
        expected = hashlib.sha256(json.dumps(a["policy_identity"], sort_keys=True,
                                             separators=(",", ":"), allow_nan=False).encode()).hexdigest()
        self.assertEqual(a["policy_hash"], expected)

    def test_single_row_and_single_column_boundaries(self):
        for grid, start, goal in ((["...."], [3, 0], [0, 0]),
                                  ([".", ".", ".", "."], [0, 3], [0, 0])):
            for rotation in range(4):
                plan = plan_route(grid, start, goal, quarter_turns=rotation)
                self.assert_path_valid(grid, start, goal, plan, rotation)

    def test_malformed_maps_are_rejected(self):
        for grid in (None, True, "...", [], [""], ["..", "."], [".S"], [". "], ["..", 3], [["."]]):
            with self.subTest(grid=grid), self.assertRaises(ValueError):
                plan_route(grid, [0, 0], [0, 0])

    def test_coordinate_types_and_bounds_are_strict(self):
        bad = (None, "0,0", [], [0], [0, 0, 0], [True, 0], [0, False],
               [0.0, 0], [0, float("nan")], [-1, 0], [0, -1], [2, 0], [0, 2])
        for value in bad:
            with self.subTest(position=value), self.assertRaises(ValueError):
                plan_route(["..", ".."], value, [1, 1])
            with self.subTest(goal=value), self.assertRaises(ValueError):
                plan_route(["..", ".."], [0, 0], value)

    def test_rotation_types_and_values_are_strict(self):
        for rotation in (None, True, False, -1, 4, 1.0, "1", float("nan"), float("inf")):
            with self.subTest(rotation=rotation), self.assertRaises(ValueError):
                plan_route([".."], [0, 0], [1, 0], quarter_turns=rotation)


if __name__ == "__main__":
    unittest.main()
