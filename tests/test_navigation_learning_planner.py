"""Representation and planning invariants for constructive navigation."""

import copy
import unittest

from anticipatory_agents.navigation_learning_planner import (
    build_plan, check_plan, grid_views, resolve_map,
)


def model(rows, identifier="environment-000"):
    return {"id": identifier, "width": len(rows[0]), "height": len(rows),
            "observed": {f"{x},{y}": {"blocked": char == "#", "evidence_ids": ["scan-000"]}
                         for y, row in enumerate(rows) for x, char in enumerate(row) if char in ".#"},
            "patterns": [], "projections": []}


def projection(identifier, cells, *, pattern="motif-000", active=True):
    return {"id": identifier, "pattern_id": pattern, "active": active,
            "cells": [{"x": x, "y": y, "blocked": blocked, "source_evidence_ids": ["scan-source"]}
                      for x, y, blocked in cells]}


EXECUTION = {"id": "execution-000", "quarter_turns": 0}


class ResolutionTests(unittest.TestCase):
    def test_observation_precedence_conflict_and_unknown(self):
        m = model([".???"])
        m["projections"] = [projection("a", [(0, 0, True), (1, 0, False), (2, 0, True)]),
                            projection("b", [(1, 0, False), (2, 0, False)], pattern="motif-001")]
        before = copy.deepcopy(m)
        r = resolve_map(m)
        self.assertEqual(len(r), 4)
        self.assertEqual((r["0,0"]["status"], r["0,0"]["blocked"]), ("observed", False))
        self.assertEqual(r["0,0"]["projection_ids"], [])
        self.assertEqual(r["1,0"]["projection_ids"], ["a", "b"])
        self.assertEqual(r["1,0"]["status"], "predicted")
        self.assertEqual((r["2,0"]["status"], r["2,0"]["blocked"]), ("conflict", None))
        self.assertEqual((r["3,0"]["status"], r["3,0"]["blocked"]), ("unknown", None))
        self.assertEqual(m, before)

    def test_inactive_projection_has_no_effect_and_order_does_not_choose_winner(self):
        m = model([".?"])
        m["projections"] = [projection("a", [(1, 0, False)]), projection("b", [(1, 0, True)])]
        first = resolve_map(m)
        m["projections"].reverse()
        self.assertEqual(resolve_map(m), first)
        m["projections"][0]["active"] = False
        self.assertEqual(resolve_map(m)["1,0"]["blocked"], False)
        m["projections"][1]["active"] = False
        self.assertEqual(resolve_map(m)["1,0"]["status"], "unknown")

    def test_grid_views_preserve_epistemic_categories(self):
        m = model([".#???"])
        m["projections"] = [projection("a", [(2, 0, False), (3, 0, False)]),
                            projection("b", [(3, 0, True)])]
        views = grid_views(m)
        self.assertEqual(views["observed"], [".#???"])
        self.assertEqual(views["effective"], [".#.??"])
        self.assertEqual(views["status"], ["OOPC?"])
        self.assertEqual([views["counts"][s] for s in ("observed", "predicted", "conflict", "unknown")], [2, 1, 1, 1])
        self.assertEqual(views["counts"]["observed_free"], 1)
        self.assertEqual(views["counts"]["observed_blocked"], 1)

    def test_malformed_coordinates_and_boolean_types_reject(self):
        m = model([".?"])
        m["observed"]["01,0"] = {"blocked": False, "evidence_ids": []}
        with self.assertRaises(ValueError): resolve_map(m)
        m = model([".?"])
        m["projections"] = [projection("a", [(True, 0, False)])]
        with self.assertRaises(ValueError): resolve_map(m)
        m = model([".?"])
        m["observed"]["0,0"]["blocked"] = 0
        with self.assertRaises(ValueError): resolve_map(m)


class SearchTests(unittest.TestCase):
    def test_planning_modes_and_unknown_cost(self):
        m = model([".?."])
        self.assertEqual(build_plan(m, EXECUTION, [0, 0], [2, 0], "observed")["status"], "no_route")
        self.assertEqual(build_plan(m, EXECUTION, [0, 0], [2, 0], "predicted")["status"], "no_route")
        exploratory = build_plan(m, EXECUTION, [0, 0], [2, 0], "explore")
        self.assertEqual((exploratory["route_length"], exploratory["planning_cost"]), (2, 4))
        self.assertEqual(exploratory["assumptions"][1]["status"], "unknown")
        m["projections"] = [projection("a", [(1, 0, False)])]
        predicted = build_plan(m, EXECUTION, [0, 0], [2, 0], "predicted")
        self.assertEqual((predicted["route_length"], predicted["planning_cost"]), (2, 2))
        self.assertEqual(predicted["assumptions"][1]["projection_ids"], ["a"])
        self.assertEqual(build_plan(m, EXECUTION, [0, 0], [2, 0], "observed")["status"], "no_route")

    def test_weighted_detour_and_prediction_change_choice(self):
        m = model([".....", ".???.", "#####"])
        route = build_plan(m, EXECUTION, [0, 1], [4, 1], "explore")
        self.assertEqual((route["route_length"], route["planning_cost"]), (6, 6))
        self.assertEqual(route["world_path"][1], [0, 0])
        m["projections"] = [projection("a", [(x, 1, False) for x in (1, 2, 3)])]
        predicted = build_plan(m, EXECUTION, [0, 1], [4, 1], "explore")
        self.assertEqual((predicted["route_length"], predicted["planning_cost"]), (4, 4))
        self.assertEqual(predicted["world_path"], [[x, 1] for x in range(5)])

    def test_conflict_is_explorable_but_resolved_blockage_is_not(self):
        m = model([".?."])
        m["projections"] = [projection("a", [(1, 0, True)])]
        for mode in ("observed", "predicted", "explore"):
            self.assertEqual(build_plan(m, EXECUTION, [0, 0], [2, 0], mode)["status"], "no_route")
        m["projections"].append(projection("b", [(1, 0, False)]))
        self.assertEqual(build_plan(m, EXECUTION, [0, 0], [2, 0], "explore")["planning_cost"], 4)
        self.assertEqual(build_plan(m, EXECUTION, [0, 0], [2, 0], "predicted")["status"], "no_route")

    def test_rotation_ties_and_source_immutability(self):
        m = model(["...", "...", "..."])
        before = copy.deepcopy(m)
        route = build_plan(m, EXECUTION, [1, 1], [2, 0], "observed")
        self.assertEqual(route["world_path"], [[1, 1], [1, 0], [2, 0]])
        self.assertEqual(route["commands"], ["N", "E"])
        rotated = build_plan(m, {"id": "e1", "quarter_turns": 1}, [1, 1], [2, 0], "observed")
        self.assertEqual(rotated["world_path"], route["world_path"])
        self.assertEqual(rotated["commands"], ["W", "N"])
        self.assertEqual(m, before)
        self.assertEqual(build_plan(m, EXECUTION, [1, 1], [2, 0], "observed"), route)

    def test_zero_route_and_bad_mode(self):
        m = model(["."])
        plan = build_plan(m, EXECUTION, [0, 0], [0, 0], "observed")
        self.assertEqual((plan["status"], plan["route_length"], plan["planning_cost"]), ("at_target", 0, 0))
        with self.assertRaises(ValueError): build_plan(m, EXECUTION, [0, 0], [0, 0], "silent_guess")
        with self.assertRaises(ValueError): build_plan(m, {"id": "e", "quarter_turns": True}, [0, 0], [0, 0], "observed")


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.m = model([".??."])
        self.m["projections"] = [projection("a", [(1, 0, False), (2, 0, False)])]
        self.plan = build_plan(self.m, EXECUTION, [0, 0], [3, 0], "predicted")

    def test_observation_confirms_prediction_without_recompiling(self):
        original_plan = copy.deepcopy(self.plan)
        newer = copy.deepcopy(self.m); newer["id"] = "environment-001"
        newer["observed"]["1,0"] = {"blocked": False, "evidence_ids": ["observation-001"]}
        check = check_plan(self.plan, newer, EXECUTION, [1, 0], 1)
        self.assertEqual(check["status"], "valid")
        self.assertTrue(check["snapshot_changed"])
        self.assertEqual(check["compatible_refinements"][0]["to_status"], "observed")
        self.assertEqual(self.plan, original_plan)

    def test_new_blockage_withdrawal_and_conflict_invalidate(self):
        newer = copy.deepcopy(self.m)
        newer["observed"]["2,0"] = {"blocked": True, "evidence_ids": ["scan-001"]}
        self.assertEqual(check_plan(self.plan, newer, EXECUTION, [0, 0], 0)["status"], "invalid")
        newer = copy.deepcopy(self.m); newer["projections"][0]["active"] = False
        self.assertEqual(check_plan(self.plan, newer, EXECUTION, [0, 0], 0)["status"], "invalid")
        newer = copy.deepcopy(self.m); newer["projections"].append(projection("b", [(2, 0, True)]))
        self.assertEqual(check_plan(self.plan, newer, EXECUTION, [0, 0], 0)["status"], "invalid")

    def test_alternative_active_support_is_compatible(self):
        newer = copy.deepcopy(self.m); newer["projections"][0]["active"] = False
        newer["projections"].append(projection("b", [(1, 0, False), (2, 0, False)], pattern="motif-new"))
        check = check_plan(self.plan, newer, EXECUTION, [0, 0], 0)
        self.assertEqual(check["status"], "valid")
        self.assertEqual(len(check["compatible_refinements"]), 2)

    def test_exploration_permission_does_not_hide_withdrawn_prediction(self):
        plan = build_plan(self.m, EXECUTION, [0, 0], [3, 0], "explore")
        initial = check_plan(plan, self.m, EXECUTION, [0, 0], 0)
        self.assertEqual(initial["status"], "valid")
        self.assertFalse(initial["snapshot_changed"])
        newer = copy.deepcopy(self.m); newer["projections"][0]["active"] = False
        # Unknown cells are legal when compiling a NEW explore-mode route, but
        # the old route explicitly depended on a positive pattern prediction.
        self.assertEqual(build_plan(newer, EXECUTION, [0, 0], [3, 0], "explore")["status"], "route")
        self.assertEqual(check_plan(plan, newer, EXECUTION, [0, 0], 0)["status"], "invalid")

    def test_change_behind_cursor_and_off_route_do_not_invalidate(self):
        m = model([".?..", "????"])
        m["projections"] = [projection("a", [(1, 0, False)]), projection("off", [(1, 1, True)])]
        plan = build_plan(m, EXECUTION, [0, 0], [3, 0], "predicted")
        newer = copy.deepcopy(m)
        newer["projections"][0]["active"] = False
        newer["projections"][1]["active"] = False
        self.assertEqual(check_plan(plan, newer, EXECUTION, [2, 0], 2)["status"], "valid")
        self.assertEqual(check_plan(plan, newer, EXECUTION, [0, 0], 0)["status"], "invalid")

    def test_origin_and_execution_mapping_are_consequential(self):
        self.assertEqual(check_plan(self.plan, self.m, EXECUTION, [1, 0], 0)["status"], "invalid")
        changed = {"id": "execution-001", "quarter_turns": 1}
        self.assertEqual(check_plan(self.plan, self.m, changed, [0, 0], 0)["status"], "invalid")
        renamed = {"id": "execution-001", "quarter_turns": 0}
        check = check_plan(self.plan, self.m, renamed, [0, 0], 0)
        self.assertEqual(check["status"], "valid")
        self.assertTrue(check["snapshot_changed"])

    def test_exploration_refinement_and_terminal_states(self):
        m = model([".?."])
        plan = build_plan(m, EXECUTION, [0, 0], [2, 0], "explore")
        new = copy.deepcopy(m); new["observed"]["1,0"] = {"blocked": False, "evidence_ids": ["o"]}
        check = check_plan(plan, new, EXECUTION, [0, 0], 0)
        self.assertEqual(check["status"], "valid")
        self.assertEqual(check["compatible_refinements"][0]["from_status"], "unknown")
        self.assertEqual(check_plan(plan, new, EXECUTION, [2, 0], 2)["status"], "exhausted")
        no_route = build_plan(m, EXECUTION, [0, 0], [2, 0], "observed")
        self.assertEqual(check_plan(no_route, new, EXECUTION, [0, 0], 0)["status"], "no_route")
        with self.assertRaises(ValueError): check_plan(plan, new, EXECUTION, [2, 0], 3)


if __name__ == "__main__":
    unittest.main()
