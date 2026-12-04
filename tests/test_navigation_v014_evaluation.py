"""Focused checks for ordering, historical prediction scores, and repairs."""
import copy
import unittest

from studies.navigation_v014_evaluation import evaluate


def observation(identifier, decision, cells, tick=0):
    return {
        "id": identifier, "created_at_decision": decision, "returned_at_tick": tick,
        "cells": [{"x": x, "y": y, "blocked": blocked} for x, y, blocked in cells],
    }


def forecast(identifier, decision, x=2, y=1, blocked=False, projection="projection-0"):
    return {
        "id": identifier, "projection_id": projection, "pattern_id": "pattern-0",
        "x": x, "y": y, "blocked": blocked,
        "created_at_decision": decision, "created_at_tick": 0,
        "source_evidence_ids": ["observation-0"],
    }


def state():
    return {
        "case": {"grid": ["#####", "#.#.#", "#...#", "#####"]},
        "observations": [observation("observation-0", -1, [(1, 2, False)])],
        "forecasts": [], "forecast_resolutions": [],
        "map_models": [
            {"id": "map-0", "width": 5, "height": 4, "observed": {}, "patterns": [],
             "projections": [{"id": "projection-0", "pattern_id": "pattern-0",
                              "active": True, "cells": []}]}
        ],
        "active_map_model_id": "map-0", "plans": [], "events": [],
    }


def resolve(s, claim, receipt, blocked, active=True):
    s["forecast_resolutions"].append({
        "forecast_id": claim["id"], "observation_id": receipt["id"],
        "observed_blocked": blocked, "correct": claim["blocked"] == blocked,
        "returned_at_tick": receipt["returned_at_tick"],
        "created_at_decision": receipt["created_at_decision"],
        "projection_active_at_disclosure": active,
    })


def event(index, action, before_map, after_map, tick=5,
          before_plan="plan-0", after_plan="plan-0", kind=None):
    decision = {"action": action}
    if kind:
        decision["operation"] = {"kind": kind}
    common = {"tick": tick, "position": [1, 2], "route_cursor": 0}
    return {
        "decision_index": index, "decision": decision,
        "before": {**common, "map_model_id": before_map, "plan_id": before_plan},
        "after": {**common, "map_model_id": after_map, "plan_id": after_plan},
        "result": {"accepted": True},
    }


class NavigationV014EvaluationTests(unittest.TestCase):
    def test_passive_prior_disclosure_disqualifies_even_without_integration(self):
        s = state()
        s["observations"].append(observation("passive", 0, [(2, 1, True)]))
        s["forecasts"].append(forecast("forecast-0", 1, blocked=True))
        self.assertEqual(s["map_models"][0]["observed"], {})
        result = evaluate(s)
        self.assertEqual(result["forecast_population"]["eligible_prospective_instances"], 0)
        self.assertEqual(result["forecast_population"]["ineligible_forecast_ids"], ["forecast-0"])
        self.assertFalse(result["invariant_audit"]["passed"])
        self.assertEqual(
            result["retrospective_private_scoring"]["all_committed_forecast_instances"]["correct"], 1
        )
        self.assertEqual(
            result["retrospective_private_scoring"]["eligible_forecast_instances"]["scorable"], 0
        )

    def test_withdrawn_forecasts_remain_in_historical_and_observed_scores(self):
        s = state()
        f = forecast("forecast-0", 0, blocked=False)
        s["forecasts"].append(f)
        s["map_models"][0]["projections"][0]["active"] = False
        seen = observation("observation-1", 2, [(2, 1, True)], tick=3)
        s["observations"].append(seen)
        resolve(s, f, seen, True, active=False)
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"])
        score = result["retrospective_private_scoring"]["eligible_forecast_instances"]
        self.assertEqual((score["scorable"], score["correct"]), (1, 0))
        tested = result["observed_testing"]["eligible_forecast_instances"]
        self.assertEqual((tested["scorable"], tested["correct"]), (1, 0))
        self.assertEqual(result["observed_testing"]["projection_status_at_disclosure"]["inactive"], 1)

    def test_repeated_claims_separate_instances_from_first_cell_forecast(self):
        s = state()
        first = forecast("forecast-0", 0, blocked=False)
        later = forecast("forecast-1", 1, blocked=True)
        s["forecasts"] = [first, later]
        seen = observation("observation-1", 2, [(2, 1, True)])
        s["observations"].append(seen)
        for claim in s["forecasts"]:
            resolve(s, claim, seen, True)
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"])
        all_scores = result["retrospective_private_scoring"]["eligible_forecast_instances"]
        first_scores = result["retrospective_private_scoring"]["first_eligible_forecast_per_cell"]
        self.assertEqual((all_scores["scorable"], all_scores["correct"]), (2, 1))
        self.assertEqual((first_scores["scorable"], first_scores["correct"]), (1, 0))
        latest = result["observed_testing"]["last_eligible_forecast_before_first_disclosure"]
        self.assertEqual((latest["scorable"], latest["correct"]), (1, 1))

    def test_free_and_blocked_breakdowns_expose_both_error_types(self):
        s = state()
        s["forecasts"] = [
            forecast("f0", 0, x=1, blocked=False),
            forecast("f1", 1, x=2, blocked=False),
            forecast("f2", 2, x=3, blocked=True),
            forecast("f3", 3, x=4, blocked=True),
        ]
        result = evaluate(s)
        score = result["retrospective_private_scoring"]["eligible_forecast_instances"]
        self.assertEqual(score["scorable"], 4)
        self.assertEqual(score["correct"], 2)
        self.assertEqual(set(score["confusion"].values()), {1})
        self.assertEqual(score["actual_free"], {"total": 2, "correct": 1, "accuracy": .5})
        self.assertEqual(score["actual_blocked"], {"total": 2, "correct": 1, "accuracy": .5})
        self.assertEqual(result["forecast_population"]["eligible_instances_unresolved_by_observation"], 4)

    def test_same_tick_order_uses_decision_index(self):
        s = state()
        earlier = forecast("before", 1, blocked=True)
        earlier["created_at_tick"] = 4
        later = forecast("after", 3, blocked=True)
        later["created_at_tick"] = 4
        seen = observation("observation-1", 2, [(2, 1, True)], tick=4)
        s["observations"].append(seen)
        s["forecasts"] = [earlier, later]
        resolve(s, earlier, seen, True)
        result = evaluate(s)
        self.assertEqual(result["forecast_population"]["eligible_prospective_instances"], 1)
        self.assertEqual(result["forecast_population"]["ineligible_forecast_ids"], ["after"])
        self.assertEqual(result["observed_testing"]["eligible_forecast_instances"]["correct"], 1)

    def test_resolution_is_recomputed_and_checked(self):
        s = state()
        f = forecast("f0", 0, blocked=False)
        seen = observation("observation-1", 1, [(2, 1, True)])
        s["forecasts"] = [f]
        s["observations"].append(seen)
        resolve(s, f, seen, True)
        s["forecast_resolutions"][0]["correct"] = True
        result = evaluate(s)
        self.assertEqual(result["observed_testing"]["eligible_forecast_instances"]["correct"], 0)
        self.assertIn("resolution_correctness_mismatch", [
            issue["kind"] for issue in result["invariant_audit"]["issues"]
        ])

    def test_unknown_or_future_source_evidence_is_audited(self):
        s = state()
        f = forecast("f0", 0)
        f["source_evidence_ids"] = ["missing", "future"]
        s["forecasts"].append(f)
        s["observations"].append(observation("future", 1, [(3, 2, False)]))
        result = evaluate(s)
        kinds = {i["kind"] for i in result["invariant_audit"]["issues"]}
        self.assertIn("unknown_forecast_source_evidence", kinds)
        self.assertIn("future_forecast_source_evidence", kinds)

    def test_public_occupied_start_fact_is_valid_source_provenance(self):
        s = state()
        s["start"] = [1, 2]
        s["map_models"][0]["observed"] = {
            "1,2": {"blocked": False, "evidence_ids": ["setup-000"]}
        }
        f = forecast("f0", 0)
        f["source_evidence_ids"] = ["setup-000"]
        s["forecasts"] = [f]
        self.assertTrue(evaluate(s)["invariant_audit"]["passed"])

    def test_shadow_paths_and_predicted_cell_use_are_separate(self):
        s = state()
        s["plans"] = [
            {"id": "p0", "mode": "explore", "world_path": [[1, 2], [2, 2]],
             "planning_cost": 1,
             "assumptions": [{"position": [2, 2], "status": "predicted",
                              "projection_ids": ["projection-0"]}],
             "shadow": {"world_path": [[1, 2], [1, 1]], "planning_cost": 3},
             "shadow_path_differs": True},
            {"id": "p1", "mode": "explore", "world_path": [[1, 2], [2, 2]],
             "planning_cost": 1,
             "assumptions": [{"position": [2, 2], "status": "predicted_free",
                              "projection_ids": ["projection-0"]}],
             "shadow": {"world_path": [[1, 2], [2, 2]], "planning_cost": 3},
             "shadow_path_differs": False},
        ]
        result = evaluate(s)
        p = result["planning_influence"]
        self.assertEqual(p["plans_using_predicted_cells"], 2)
        self.assertEqual(p["plans_differing_from_shadow"], 1)
        self.assertEqual(p["plans_with_changed_estimated_cost"], 2)
        self.assertTrue(result["invariant_audit"]["passed"])
        s["plans"][1]["shadow_path_differs"] = True
        self.assertFalse(evaluate(s)["invariant_audit"]["passed"])

    def test_no_route_can_retain_a_nonempty_world_path(self):
        s = state()
        s["plans"] = [
            {"id": "p0", "status": "route", "world_path": [[1, 2], [2, 2]],
             "assumptions": [],
             "shadow": {"status": "no_route", "world_path": [[1, 2]], "planning_cost": None},
             "shadow_path_differs": True, "shadow_reachability_differs": True}
        ]
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"])
        self.assertEqual(result["planning_influence"]["plans_with_changed_reachability"], 1)

    def test_zero_tick_repairs_retain_distinct_decision_lags(self):
        s = state()
        f = forecast("f0", 0, blocked=False)
        seen = observation("observation-1", 2, [(2, 1, True)], tick=5)
        s["forecasts"] = [f]
        s["observations"].append(seen)
        resolve(s, f, seen, True)
        map1 = copy.deepcopy(s["map_models"][0])
        map1["id"] = "map-1"
        map1["observed"] = {"2,1": {"blocked": True, "evidence_ids": ["observation-1"]}}
        map2 = copy.deepcopy(map1)
        map2["id"] = "map-2"
        map2["projections"][0]["active"] = False
        s["map_models"] += [map1, map2]
        s["active_map_model_id"] = "map-2"
        s["plans"] = [
            {"id": "plan-0", "assumptions": [
                {"position": [2, 1], "status": "predicted", "projection_ids": ["projection-0"]}
            ]},
            {"id": "plan-1", "assumptions": []},
        ]
        s["events"] = [
            event(2, "advance", "map-0", "map-0"),
            event(3, "revise_models", "map-0", "map-1", kind="integrate"),
            event(4, "revise_models", "map-1", "map-2", kind="withdraw"),
            event(5, "replan", "map-2", "map-2", after_plan="plan-1"),
        ]
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"])
        repair = result["contradiction_repairs"]["details"][0]
        self.assertTrue(repair["installed_plan_depended_on_cell"])
        self.assertEqual(repair["first_integration"]["decisions_after_disclosure"], 1)
        self.assertEqual(repair["first_projection_withdrawal"]["decisions_after_disclosure"], 2)
        self.assertEqual(repair["first_replan_after_integration"]["decisions_after_disclosure"], 3)
        self.assertEqual(repair["first_integration"]["physical_ticks_after_disclosure"], 0)

    def test_disclosure_inside_batch_does_not_imply_avoidable_delay(self):
        s = state()
        f = forecast("f0", 0, blocked=False)
        seen = observation("observation-1", 2, [(2, 1, True)], tick=5)
        s["forecasts"] = [f]
        s["observations"].append(seen)
        resolve(s, f, seen, True)
        map1 = copy.deepcopy(s["map_models"][0])
        map1["id"] = "map-1"
        map1["observed"] = {"2,1": {"blocked": True, "evidence_ids": ["observation-1"]}}
        s["map_models"].append(map1)
        s["active_map_model_id"] = "map-1"
        s["events"] = [
            event(2, "advance", "map-0", "map-0", tick=7),
            event(3, "revise_models", "map-0", "map-1", tick=7, kind="integrate"),
        ]
        repair = evaluate(s)["contradiction_repairs"]["details"][0]
        self.assertEqual(repair["ticks_remaining_in_disclosing_action"], 2)
        self.assertEqual(repair["first_integration"]["physical_ticks_after_disclosure"], 2)
        self.assertEqual(repair["first_integration"]["physical_ticks_after_control_return"], 0)

    def test_hidden_map_changes_only_private_scores_and_truth_audit(self):
        s = state()
        s["forecasts"] = [forecast("f0", 0, blocked=False)]
        s["plans"] = [
            {"id": "p0", "world_path": [[1, 2], [2, 2]], "assumptions": [],
             "shadow": {"world_path": [[1, 2], [2, 2]]}, "shadow_path_differs": False}
        ]
        other = copy.deepcopy(s)
        other["case"]["grid"][1] = "#...#"
        left, right = evaluate(s), evaluate(other)
        self.assertEqual(left["planning_influence"], right["planning_influence"])
        self.assertEqual(left["observed_testing"], right["observed_testing"])
        self.assertEqual(left["contradiction_repairs"], right["contradiction_repairs"])
        self.assertNotEqual(left["retrospective_private_scoring"], right["retrospective_private_scoring"])

    def test_evaluation_is_pure_and_empty_denominators_are_explicit(self):
        s = state()
        before = copy.deepcopy(s)
        result = evaluate(s)
        self.assertEqual(s, before)
        self.assertTrue(result["invariant_audit"]["passed"])
        score = result["retrospective_private_scoring"]["eligible_forecast_instances"]
        self.assertEqual(score["scorable"], 0)
        self.assertIsNone(score["accuracy"])


if __name__ == "__main__":
    unittest.main()
