"""Boundary tests for the post hoc public-prefix measurements."""
import copy
import json
import unittest
from pathlib import Path

from studies.navigation_v016_audit import audit_run, depot_recovery_certificate, summarize


ROOT = Path(__file__).resolve().parents[1]


def public_fixture():
    return {
        "goal": [3, 1], "decision_fee": 20, "batch_limit": 4,
        "horizon": 160, "max_cycles": 100,
        "map_models": [{"id": "map-0", "sequence": 0,
                        "grid": ["#####", "#.rr#", "#####"]}],
        "execution_models": [{"id": "execution-0", "sequence": 0,
                              "bounds": {"plain": [100, 100], "rough": [100, 150]},
                              "costs": {"plain": 100, "rough": 100},
                              "upper_costs": {"plain": 100, "rough": 150},
                              "learned_terrains": [], "evidence_ids": []}],
        "observations": [
            {"id": "initial", "sequence": 0, "cells": [{"x": 1, "y": 1, "food": True}]},
            {"id": "rough", "sequence": 1, "cells": [], "moved": True,
             "terrain": "rough", "movement_cost": 125},
        ],
    }


def certificate(state, **kwargs):
    return depot_recovery_certificate(state, position=[3, 1], energy=260,
                                      cutoff_sequence=2, tick=2, completed_cycles=1, **kwargs)


def test_goal_is_not_a_recovery_depot():
    result = certificate(public_fixture())
    assert result["destination"] == [1, 1]
    assert result["destination_kind"] == "food"
    assert result["commands"] == ["W", "W", "EAT"]
    assert result["required_energy"] == 245


def test_unadopted_public_fixed_law_establishes_primary_cost():
    state = public_fixture()
    original = copy.deepcopy(state)
    primary = certificate(state)
    owned = certificate(state, use_all_public_receipts=False)
    assert primary["reserve_margin"] == 15
    assert owned["reserve_margin"] == -10
    assert primary["upper_costs"]["rough"] == 125
    assert state == original


def test_future_receipts_and_private_truth_do_not_enter_certificate():
    state = public_fixture()
    expected = certificate(state)
    state["case"] = {"food": [[3, 1]], "movement_costs": {"plain": 1, "rough": 1}}
    state["observations"].append({"id": "future", "sequence": 10,
                                  "moved": True, "terrain": "rough", "movement_cost": 149,
                                  "cells": [{"x": 3, "y": 1, "food": True}]})
    assert certificate(state) == expected


def test_all_37_recorded_decisions_and_short_reason_counts():
    evidence = json.loads((ROOT / "results/v015/navigation-v0.15-evidence.json").read_text())
    rules = {"decision_fee": 20, "batch_limit": 4, "sensor_radius": 2, "horizon": 160, "max_cycles": 100}
    rows = [row for run in evidence["runs"] for row in audit_run(run, rules)]
    summary = summarize(rows)
    assert summary["decisions"] == 37
    assert summary["short_requests"] == 15
    assert summary["reason_classes_short"] == {"a": 8, "b": 3, "c": 4}
    assert summary["planned_prediction_looks"] == 9
    assert summary["planned_looks_ending_at_first_sensor_cell"] == 9
    assert summary["requested_equals_executed"]
    critical = next(r for r in rows if r["episode"] == "gap8_exception" and r["tick"] == 19)
    assert critical["reason_class"] == "a"
    assert critical["nearest_untested_predicted_depot"] == [21, 1]
    assert critical["prepared_endpoint"] == [19, 1]
    assert critical["distance_manhattan"] == critical["distance_route_moves"] == 2
    assert critical["established_recovery_margin_at_start"] == -160
    assert critical["established_recovery"]["destination"] == [13, 1]


def test_initial_unprojected_inspection_has_no_predicted_depot_distance():
    evidence = json.loads((ROOT / "results/v015/navigation-v0.15-evidence.json").read_text())
    rules = {"decision_fee": 20, "batch_limit": 4, "sensor_radius": 2, "horizon": 160, "max_cycles": 100}
    row = audit_run(evidence["runs"][0], rules)[0]
    assert row["reason_class"] == "b"
    assert row["nearest_untested_predicted_depot"] is None
    assert row["distance_manhattan"] is None


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(value)
                              for name, value in sorted(globals().items())
                              if name.startswith("test_") and callable(value))


if __name__ == "__main__":
    unittest.main()
