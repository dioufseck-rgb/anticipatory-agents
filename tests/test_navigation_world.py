"""Independent physical and observation-boundary checks on synthetic grids."""

import copy
import unittest

from anticipatory_agents.navigation_cases import get_case
from anticipatory_agents.navigation_world import (
    DIRECTIONS, actual_grid, actual_rotation, direction_delta, local_scan,
    move, rotate_direction,
)


class NavigationWorldTests(unittest.TestCase):
    def test_clockwise_mapping_and_coordinate_axes(self):
        self.assertEqual(DIRECTIONS, ("N", "E", "S", "W"))
        expected = (("N", "E", "S", "W"), ("E", "S", "W", "N"),
                    ("S", "W", "N", "E"), ("W", "N", "E", "S"))
        for turns, values in enumerate(expected):
            self.assertEqual(tuple(rotate_direction(c, turns) for c in DIRECTIONS), values)
            self.assertEqual(rotate_direction("WAIT", turns), "WAIT")
        self.assertEqual([direction_delta(c) for c in (*DIRECTIONS, "WAIT")],
                         [(0, -1), (1, 0), (0, 1), (-1, 0), (0, 0)])

    def test_interventions_begin_at_the_declared_boundary_and_remain_active(self):
        for scenario in ("clean", "closure", "rotation", "both"):
            case = get_case("A", scenario)
            for tick in (0, 3):
                self.assertEqual(actual_grid(case, tick), case["grid"])
                self.assertEqual(actual_rotation(case, tick), 0)
            for tick in (4, 5, 63, 64):
                expected_block = scenario in ("closure", "both")
                self.assertEqual(actual_grid(case, tick)[1][6] == "#", expected_block)
                self.assertEqual(actual_rotation(case, tick), int(scenario in ("rotation", "both")))

    def test_successful_move_is_one_cell_and_does_not_advance_time(self):
        receipt = move(get_case(), [1, 1], "E", 2)
        self.assertEqual(receipt, {"tick": 2, "command": "E", "from": [1, 1], "to": [2, 1],
                                   "moved": True, "attempted_direction": "E",
                                   "attempted_target": [2, 1], "blocked": False})

    def test_wall_collision_stays_put_and_retains_private_attempt(self):
        receipt = move(get_case(), [1, 1], "N", 0)
        self.assertEqual(receipt["to"], [1, 1])
        self.assertFalse(receipt["moved"])
        self.assertTrue(receipt["blocked"])
        self.assertEqual(receipt["attempted_target"], [1, 0])

    def test_out_of_bounds_attempt_is_blocked_even_without_an_outer_wall(self):
        case = get_case()
        case.update({"grid": ["...", "...", "..."], "start": [0, 0],
                     "goal": [2, 2], "door_cell": [1, 1]})
        for command, target in (("N", [0, -1]), ("W", [-1, 0])):
            receipt = move(case, [0, 0], command, 0)
            self.assertEqual(receipt["attempted_target"], target)
            self.assertEqual(receipt["to"], [0, 0])
            self.assertTrue(receipt["blocked"])

    def test_rotation_changes_a_successful_direction_not_only_collision_status(self):
        case = get_case("A", "rotation")
        before = move(case, [5, 1], "S", 3)
        after = move(case, [5, 1], "S", 4)
        self.assertFalse(before["moved"])
        self.assertEqual(after["attempted_direction"], "W")
        self.assertEqual(after["to"], [4, 1])
        self.assertTrue(after["moved"])

    def test_wait_is_not_a_failed_movement(self):
        for scenario in ("clean", "rotation", "both"):
            receipt = move(get_case("A", scenario), [5, 1], "WAIT", 4)
            self.assertEqual(receipt["from"], receipt["to"])
            self.assertFalse(receipt["moved"])
            self.assertFalse(receipt["blocked"])
            self.assertIsNone(receipt["attempted_direction"])
            self.assertIsNone(receipt["attempted_target"])

    def test_common_prefix_and_ambiguous_first_failed_movement(self):
        public_fields = ("tick", "command", "from", "to", "moved")
        for layout in ("A", "B"):
            streams, final_private = {}, {}
            for scenario in ("clean", "closure", "rotation", "both"):
                case, position, observations = get_case(layout, scenario), [1, 1], []
                for tick in range(5):
                    receipt = move(case, position, "E", tick)
                    position = receipt["to"]
                    observations.append({k: receipt[k] for k in public_fields})
                streams[scenario] = observations
                final_private[scenario] = receipt
            self.assertTrue(all(stream[:4] == streams["clean"][:4] for stream in streams.values()))
            self.assertEqual(streams["closure"][-1], streams["rotation"][-1])
            self.assertEqual(streams["closure"][-1], streams["both"][-1])
            self.assertFalse(streams["closure"][-1]["moved"])
            self.assertTrue(streams["clean"][-1]["moved"])
            self.assertEqual(final_private["closure"]["attempted_target"], [6, 1])
            self.assertEqual(final_private["rotation"]["attempted_target"], [5, 2])

    def test_scan_uses_world_coordinates_and_returns_only_local_cells(self):
        result = local_scan(get_case(), [5, 1], 0)
        self.assertEqual(result, [{"x": 5, "y": 0, "blocked": True},
                                  {"x": 4, "y": 1, "blocked": False},
                                  {"x": 5, "y": 1, "blocked": False},
                                  {"x": 6, "y": 1, "blocked": False},
                                  {"x": 5, "y": 2, "blocked": True}])
        self.assertTrue(all(set(cell) == {"x", "y", "blocked"} for cell in result))
        self.assertEqual(local_scan(get_case("A", "rotation"), [5, 1], 4), result)

    def test_paid_scan_can_distinguish_map_change_from_rotation_without_revealing_rotation(self):
        scanned = {scenario: local_scan(get_case("A", scenario), [5, 1], 5)
                   for scenario in ("clean", "closure", "rotation", "both")}
        self.assertEqual(scanned["clean"], scanned["rotation"])
        self.assertEqual(scanned["closure"], scanned["both"])
        differing = [(a, b) for a, b in zip(scanned["clean"], scanned["closure"]) if a != b]
        self.assertEqual(len(differing), 1)
        self.assertEqual(differing[0], ({"x": 6, "y": 1, "blocked": False},
                                        {"x": 6, "y": 1, "blocked": True}))

    def test_scan_boundary_timing_and_radius(self):
        case = get_case("A", "closure")
        before, after = local_scan(case, [5, 1], 3), local_scan(case, [5, 1], 4)
        self.assertFalse(next(c for c in before if c["x"] == 6)["blocked"])
        self.assertTrue(next(c for c in after if c["x"] == 6)["blocked"])
        self.assertEqual(local_scan(case, [5, 1], 4, radius=0), [{"x": 5, "y": 1, "blocked": False}])
        large = local_scan(case, [5, 1], 4, radius=2)
        self.assertTrue(all(abs(c["x"]-5)+abs(c["y"]-1) <= 2 for c in large))
        self.assertEqual(large, sorted(large, key=lambda c: (c["y"], c["x"])))
        self.assertTrue(all(c["x"] >= 0 and c["y"] >= 0 for c in large))

    def test_inputs_and_outputs_are_detached_and_deterministic(self):
        case, position = get_case("A", "both"), [5, 1]
        saved_case, saved_position = copy.deepcopy(case), list(position)
        first = move(case, position, "S", 4)
        second = move(case, position, "S", 4)
        self.assertEqual(first, second)
        first["from"][0] = 99
        first["to"][0] = 99
        first["attempted_target"][0] = 99
        grid = actual_grid(case, 4)
        grid[1] = "#" * len(grid[1])
        cells = local_scan(case, position, 4)
        cells[0]["blocked"] = False
        self.assertEqual(case, saved_case)
        self.assertEqual(position, saved_position)
        self.assertEqual(second["from"], [5, 1])
        self.assertEqual(second["to"], [4, 1])

    def test_invalid_directions_turns_ticks_positions_and_radii_reject(self):
        case = get_case()
        for command in ("", "north", "e", None, [], True):
            with self.assertRaises(ValueError):
                move(case, [1, 1], command, 0)
            with self.assertRaises(ValueError):
                direction_delta(command)
        for turns in (-1, 4, True, 1.0, None):
            with self.assertRaises(ValueError):
                rotate_direction("N", turns)
        for tick in (-1, True, 1.0, None):
            for function, arguments in ((move, (case, [1, 1], "E", tick)),
                                        (actual_grid, (case, tick)), (actual_rotation, (case, tick)),
                                        (local_scan, (case, [1, 1], tick))):
                with self.assertRaises(ValueError):
                    function(*arguments)
        for position in ([0, 0], [-1, 1], [99, 1], [True, 1], [1.0, 1], [1], None):
            with self.assertRaises(ValueError):
                move(case, position, "E", 0)
        for radius in (-1, True, 1.0, None):
            with self.assertRaises(ValueError):
                local_scan(case, [1, 1], 0, radius)
        with self.assertRaises(ValueError):
            move(get_case("A", "closure"), [6, 1], "WAIT", 4)


if __name__ == "__main__":
    unittest.main()
