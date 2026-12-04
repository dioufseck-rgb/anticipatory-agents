#!/usr/bin/env python3
"""Deterministic v0.20 information-boundary gates, before any live context.

Counterfactual twins are engineering witnesses, not additional scored worlds.
Public views must agree only while the corresponding native receipts agree.
The audit deliberately crosses the legitimate food/cost disclosure boundary
and checks that the difference first appears in an actual returned receipt.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from anticipatory_agents import navigation_twomodel_agent as agent
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_twomodel_cases import (
    COST_KNOWLEDGE, ROUGH_COSTS, construction_certificate, make_twomodel_case, population)
from anticipatory_agents.navigation_twomodel_registration import register
from anticipatory_agents.runtime import AgentRuntime
from anticipatory_agents.serialization import digest, read_json, write_json


FORBIDDEN_KEYS = frozenset({
    "private_metadata", "cost_knowledge", "rough_level", "rough_route", "strong_route",
    "food_route", "models_conflict_on_rough_arm", "study_family", "introductory_occupancy",
    "unscored_adversarial_truth_twin", "true_food", "computed", "agreement",
})
AUDITED_SOURCES = (
    "scripts/preflight_navigation_v020.py",
    "anticipatory_agents/navigation_twomodel_agent.py",
    "anticipatory_agents/navigation_twomodel_cases.py",
    "anticipatory_agents/navigation_twomodel_registration.py",
    "studies/navigation_v020_baselines.py",
    "anticipatory_agents/navigation_fork_agent.py",
    "anticipatory_agents/navigation_resource_agent.py",
    "anticipatory_agents/navigation_resource_planner.py",
    "anticipatory_agents/navigation_stakes_agent.py",
    "anticipatory_agents/navigation_v018_bridge.py",
    "anticipatory_agents/bridge.py",
    "anticipatory_agents/runtime.py",
    "anticipatory_agents/kernel.py",
    "anticipatory_agents/serialization.py",
    "studies/navigation_v015_evaluation.py",
    "studies/navigation_v016_audit.py",
    "studies/navigation_v019_baselines.py",
    "experiments/navigation_v020_baseline_predictions.json",
    "tests/test_navigation_v020_preflight.py",
)


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def config(case=None):
    return {"schema_version": 1, "domain": "navigation-twomodel", "scenario": {"name": "twomodel"},
            "agent": {"id": "navigator", "budgets": {
                "diagnostics": 0, "model_revisions": 100, "plan_installations": 100}},
            "initialization": {"case": make_twomodel_case() if case is None else case,
                               "run_prefix": True, "risk_required": False}}


def fixed_decision(packet, commands=None, *, route="undecided", **fields):
    """A fixed audit action; never use a scored policy or hidden case selector."""
    result = {
        "packet_id": packet["packet_id"], "action": "cycle",
        "rationale": "Fixed information-boundary engineering witness, not a live decision.",
        "anticipation": {"expected": "Only native receipts can reveal local food or movement expenditure.",
                         "could_refute": "A public view changes before its corresponding native receipt."},
        "p_food": [{"cell": list(cell), "probability": 0.5}
                   for cell in packet["required_forecast_targets"]],
        "p_leg": 0.5, "p_goal_if_bet": 0.5, "p_stranded_if_bet": 0.5,
        "selected_route": route,
        "route_forecasts": [{"route": r, "p_leg": 0.5, "p_goal_if_bet": 0.5,
                             "p_stranded_if_bet": 0.5,
                             "expected_reserve_at_station": None, "expected_reserve_at_goal": None}
                            for r in ("upper", "lower")],
        "updates": {"integrate": True},
    }
    if commands is not None:
        result.update(commands=list(commands), execute=len(commands))
    result.update(fields)
    return result


def model_decision(packet, *, withdraw=False):
    """Exercise native capture, projection, search, shadow plan and withdrawal."""
    if withdraw:
        return fixed_decision(packet, execute=0,
                              updates={"integrate": True, "withdraw": ["projection-000", "projection-001"]},
                              plan={"target": packet["goal"], "mode": "observed", "cost_basis": "upper"})
    # [1,6] is an actually observed source station. The selected probability
    # and projections are fixed audit inputs, not an estimator supplied to actors.
    return fixed_decision(packet, execute=0,
                          updates={"integrate": True,
                                   "capture": [{"anchor": [1, 6], "offsets": [[0, 0]],
                                                "label": "fixed observed source"}],
                                   "project": [{"pattern_id": "pattern-000", "anchor": list(cell),
                                                "probability": 0.7}
                                               for cell in packet["required_forecast_targets"]]},
                          plan={"target": packet["goal"], "mode": "conditional", "cost_basis": "estimate",
                                "min_probability": 0.5})


def truth_twin(case, mode):
    result = copy.deepcopy(case)
    focals = {tuple(cell) for cell in case["private_metadata"]["focal_stations"].values()}
    present = {tuple(cell) for cell in case["food"]} & focals
    additions = set() if mode == "empty" else focals if mode == "both" else focals - present
    result["food"] = [cell for cell in case["food"] if tuple(cell) not in focals]
    result["food"] += [list(cell) for cell in sorted(additions)]
    result["id"] = "private-twin-" + mode
    result["private_metadata"]["unscored_adversarial_truth_twin"] = mode
    return result


def all_keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from all_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from all_keys(item)


def assert_public(value):
    hidden = set(all_keys(value)) & FORBIDDEN_KEYS
    if hidden:
        raise AssertionError("private keys in public surface: " + ", ".join(sorted(hidden)))
    text = json.dumps(value, sort_keys=True)
    if "twomodel_" in text or "private-twin-" in text:
        raise AssertionError("private case identifier in public surface")


def public_surfaces(state, runtime):
    return {"request": agent.packet(state), "episode": agent.public_episode(state),
            "summary": agent.summary(state), "recovery": agent.recovery(state),
            "organization": runtime.organization(state)}


def compare_surfaces(states, runtime, *, label):
    views = [public_surfaces(state, runtime) for state in states]
    for view in views:
        assert_public(view)
    for index, twin in enumerate(views[1:], 1):
        for name, reference in views[0].items():
            if twin[name] != reference:
                raise AssertionError(f"{label}: twin {index} differs on {name} before lawful disclosure")
    return (len(views) - 1) * len(views[0])


def apply_same(states, decision):
    changed, results = [], []
    for state in states:
        after, result = agent.apply_decision(state, copy.deepcopy(decision))
        changed.append(after)
        results.append(result)
    if any(result != results[0] for result in results[1:]):
        raise AssertionError("native action feedback differs before lawful disclosure")
    return changed


def food_boundary_audit(recipe, route, runtime):
    case = make_twomodel_case(**recipe)
    cases = [case] + [truth_twin(case, mode) for mode in ("swap", "empty", "both")]
    initial = [agent.new_state(case=world) for world in cases]
    comparisons = compare_surfaces(initial, runtime, label="food twin launch")
    # A paid model-only cycle and its searched/shadow plans cannot access truth.
    models = apply_same(copy.deepcopy(initial), model_decision(agent.packet(initial[0])))
    comparisons += compare_surfaces(models, runtime, label="food twin projected search")
    models = apply_same(models, model_decision(agent.packet(models[0]), withdraw=True))
    comparisons += compare_surfaces(models, runtime, label="food twin withdrawal search")
    direction = "N" if route == "upper" else "S"
    schedules = {
        "four_then_single": [[direction] * 3 + ["E"], ["E"], ["E"]],
        "single_commands": [[direction], [direction], [direction], ["E"], ["E"], ["E"]],
    }
    disclosures = []
    for name, schedule in schedules.items():
        states = copy.deepcopy(initial)
        moved = 0
        for commands in schedule:
            comparisons += compare_surfaces(states, runtime, label=f"food twin {name} at move {moved}")
            d = fixed_decision(agent.packet(states[0]), commands, route=route)
            states = apply_same(states, d)
            moved += len(commands)
            if moved < 6:
                assert all(not agent.evidence_snapshot(s)["focal_truth_observed"] for s in states)
                comparisons += compare_surfaces(states, runtime, label=f"food twin returned move {moved}")
        assert moved == 6
        target = cases[0]["private_metadata"]["focal_stations"][route]
        observations = []
        for state, world in zip(states, cases):
            revealed = agent.evidence_snapshot(state)["focal_stations"][route]
            assert revealed["observed"] and revealed["food"] == (target in world["food"])
            receipt = next(o for o in state["observations"][47:]
                           if any([c["x"], c["y"]] == target for c in o["cells"]))
            assert receipt["returned_at_tick"] == 52
            assert_public(public_surfaces(state, runtime))
            observations.append({"tick": receipt["returned_at_tick"], "food": revealed["food"]})
        reference_food = target in cases[0]["food"]
        for world, state in zip(cases[1:], states[1:]):
            different = (target in world["food"]) != reference_food
            assert (agent.packet(state) != agent.packet(states[0])) == different
        disclosures.append({"schedule": name, "first_focal_receipt_at_move": 6,
                            "first_focal_receipt_tick": 52, "observations": observations})
    return {"case_id": case["id"], "traveled_route": route, "hidden_twins": 3,
            "surface_comparisons": comparisons, "reveal_checks": disclosures,
            "launch_public_sha256": digest(public_surfaces(initial[0], runtime))}


def cost_boundary_audit(route, runtime):
    cases = [make_twomodel_case("untested", route, level) for level in ("low", "high")]
    states = [agent.new_state(case=case) for case in cases]
    comparisons = compare_surfaces(states, runtime, label="untested cost twins launch")
    for factory in (model_decision, lambda p: model_decision(p, withdraw=True),
                    lambda p: fixed_decision(p, ["W", "E", "EAT"])):
        states = apply_same(states, factory(agent.packet(states[0])))
        comparisons += compare_surfaces(states, runtime, label="cost twins before rough experience")
    before = [digest(public_surfaces(state, runtime)) for state in states]
    direction = "N" if route == "upper" else "S"
    d = fixed_decision(agent.packet(states[0]), [direction])
    states = [agent.apply_decision(state, copy.deepcopy(d))[0] for state in states]
    receipts = [s["observations"][-1] for s in states]
    assert [r["movement_cost"] for r in receipts] == [105, 145]
    assert all(r["moved"] and r["terrain"] == "rough" for r in receipts)
    assert [s["energy"] for s in states] == [875, 835]
    assert agent.packet(states[0]) != agent.packet(states[1])
    for state in states:
        assert agent.current_execution_model(state)["costs"]["rough"] == 100
        assert "rough" not in agent.current_execution_model(state)["learned_terrains"]
        assert_public(public_surfaces(state, runtime))
    for index, state in enumerate(states):
        d = fixed_decision(agent.packet(state), execute=0,
                           updates={"integrate": True, "learn_costs": ["rough"]})
        states[index], _ = agent.apply_decision(state, d)
    assert [agent.current_execution_model(s)["costs"]["rough"] for s in states] == [105, 145]
    return {"rough_arm": route, "surface_comparisons": comparisons,
            "pre_receipt_public_sha256": before[0], "before_receipt_twins_equal": before[0] == before[1],
            "first_rough_receipt_costs": [105, 145], "explicit_adoption_costs": [105, 145],
            "reveal_rule": "Different native rough-movement receipts, never prior packet or searched plan."}


def differing_paths(left, right, prefix=""):
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict):
        return [p for key in sorted(set(left) | set(right))
                for p in differing_paths(left.get(key), right.get(key), prefix + "/" + str(key))]
    if isinstance(left, list):
        if len(left) != len(right):
            return [prefix]
        return [p for index, (a, b) in enumerate(zip(left, right))
                for p in differing_paths(a, b, prefix + "/" + str(index))]
    return [] if left == right else [prefix]


def known_cost_audit(cohort, route, runtime):
    states = [agent.new_state(case=make_twomodel_case(cohort, route, level)) for level in ("low", "high")]
    packets = [agent.packet(state) for state in states]
    allowed = [r"/packet_id", r"/scripted_prefix/movement_cost",
               r"/receipt_history/\d+/(movement_cost|energy_before|energy_after|meal_gain)"]
    if cohort == "adopted":
        allowed += [r"/owned_execution_model/(costs|upper_costs)/rough",
                    r"/model_history/execution/\d+/(costs|upper_costs)/rough"]
    differences = differing_paths(*packets)
    assert differences
    assert all(any(re.fullmatch(pattern, path) for pattern in allowed) for path in differences), differences
    for index, state in enumerate(states):
        assert_public(public_surfaces(state, runtime))
        receipts = [o["movement_cost"] for o in state["observations"]
                    if o["moved"] and o["terrain"] == "rough"]
        expected = (105, 145)[index]
        assert receipts == [expected, expected]
        owned = agent.current_execution_model(state)
        assert owned["costs"]["rough"] == (expected if cohort == "adopted" else 100)
        assert ("rough" in owned["learned_terrains"]) == (cohort == "adopted")
        # This inference is legitimate public evidence even when not adopted.
        assert agent.recovery(state)["upper_costs"]["rough"] == expected
    return {"cohort": cohort, "rough_arm": route, "allowed_packet_difference_paths": differences,
            "rough_receipts_per_world": 2, "private_labels_absent": True,
            "owned_costs": [agent.current_execution_model(s)["costs"]["rough"] for s in states],
            "recovery_uses_prior_public_receipts": True}


def bridge_surface(session):
    return {path.name: read_json(path) for path in sorted((Path(session) / "public").glob("*.json"))}


def bridge_pair_audit(left, right, *, kind):
    """Check serialized public files and retained rejection/acceptance feedback."""
    with tempfile.TemporaryDirectory(prefix="v020-public-preflight-") as directory:
        sessions = [Path(directory) / name for name in ("opaque-a", "opaque-b")]
        for session, case in zip(sessions, (left, right)):
            bridge.start(session, config=config(case), provider="deterministic_preflight")
        comparisons = 0

        def compare():
            nonlocal comparisons
            views = [bridge_surface(session) for session in sessions]
            for view in views:
                assert_public(view)
            assert views[0] == views[1], "serialized public files or last_result leak hidden truth"
            comparisons += len(views[0])

        compare()
        factories = (
            lambda p: b'{"malformed":',
            lambda p: {k: v for k, v in fixed_decision(p, execute=0).items() if k != "p_food"},
            lambda p: fixed_decision(p, execute=0, updates={"learn_costs": ["invalid_terrain"]}),
            model_decision,
            lambda p: fixed_decision(p, ["W", "E", "EAT"]),
        )
        errors = []
        for index, factory in enumerate(factories):
            p = read_json(sessions[0] / "public/request.json")
            value = factory(p)
            raw = value if isinstance(value, bytes) else json.dumps(value).encode()
            outcomes = []
            for session in sessions:
                response = session / "responses" / f"audit-{index}.json"
                response.write_bytes(raw)
                outcome = bridge.step(session, response, provider="deterministic_preflight")
                # The echoed session path is location, not hidden-world content.
                outcomes.append({k: v for k, v in outcome.items() if k != "public_request"})
            assert outcomes[0] == outcomes[1]
            assert outcomes[0]["accepted"] == (index >= 3)
            if not outcomes[0]["accepted"]:
                errors.append(outcomes[0]["error"])
            compare()
        if kind == "hidden_food":
            route = left["private_metadata"]["rough_route"]
            commands = ["N" if route == "upper" else "S"] * 3 + ["E"]
            raw = json.dumps(fixed_decision(read_json(sessions[0] / "public/request.json"), commands)).encode()
            for session in sessions:
                response = session / "responses/final-prefix.json"
                response.write_bytes(raw)
                assert bridge.step(session, response, provider="deterministic_preflight")["accepted"]
            compare()
        replays = [bridge.replay(session) for session in sessions]
        assert all(r["matched"] and not r["fresh_llm_inference"] for r in replays)
        assert all(r["rejected_decisions"] == 3 for r in replays)
        return {"kind": kind, "left_case": left["id"], "right_case": right["id"],
                "serialized_surface_comparisons": comparisons,
                "rejected_feedback": errors, "native_replays_matched": 2,
                "accepted_decisions_per_session": replays[0]["accepted_decisions"],
                "rejected_decisions_per_session": 3}


def run_preflight(*, include_baselines=True):
    if not __debug__:
        raise RuntimeError("Preflight requires Python assertions to be enabled")
    register()
    runtime = AgentRuntime.from_config(config())
    old_freeze = read_json(ROOT / "experiments/navigation_v019_fork_freeze.json")
    mismatches = [name for name, expected in old_freeze["files"].items()
                  if not (ROOT / name).is_file() or file_sha(ROOT / name) != expected]
    if mismatches:
        raise AssertionError("v0.19 frozen dependency changed: " + ", ".join(mismatches))
    worlds, food, cost, known, saved = [], [], [], [], []
    for recipe in population():
        case = make_twomodel_case(**recipe)
        state = agent.new_state(case=case)
        p = agent.packet(state)
        assert (p["position"], p["energy"], p["tick"], p["live_decision_index"]) == ([34, 6], 1000, 46, 0)
        assert len(p["pending_observations"]) == 2
        assert not agent.evidence_snapshot(state)["focal_truth_observed"]
        assert not p["owned_map_model"]["projections"] and not state["forecasts"]
        assert agent.summary(state)["ledger_residual"] == 0
        assert_public(public_surfaces(state, runtime))
        worlds.append({"case_id": case["id"], "launch_packet_sha256": digest(p),
                       "construction_certificate": construction_certificate(case)})
        for route in ("upper", "lower"):
            food.append(food_boundary_audit(recipe, route, runtime))
    for route in ("upper", "lower"):
        cost.append(cost_boundary_audit(route, runtime))
        for cohort in ("recorded", "adopted"):
            known.append(known_cost_audit(cohort, route, runtime))
        for cohort in COST_KNOWLEDGE:
            for level in ROUGH_COSTS:
                case = make_twomodel_case(cohort, route, level)
                saved.append(bridge_pair_audit(case, truth_twin(case, "swap"), kind="hidden_food"))
        saved.append(bridge_pair_audit(make_twomodel_case("untested", route, "low"),
                                      make_twomodel_case("untested", route, "high"), kind="unknown_cost"))
    recovery_checks = []
    for route in ("upper", "lower"):
        state = agent.new_state(case=make_twomodel_case("untested", route, "high"))
        direction = "N" if route == "upper" else "S"
        state, result = agent.apply_decision(state, fixed_decision(agent.packet(state), [direction] * 3 + ["E"]))
        certificate = agent.recovery(state)
        assert result["executed_commands"] == 4 and state["energy"] == 400
        assert certificate["required_energy"] == 575 and not certificate["cost_feasible"]
        recovery_checks.append({"rough_arm": route, "reserve": 400,
                                "return_to_J_without_EAT": 555, "native_return_and_EAT_cost": 575,
                                "no_automatic_frontier_pause": True})
    baseline = None
    if include_baselines:
        from studies.navigation_v020_baselines import run_matrix
        baseline = run_matrix()
        assert baseline["all_predictions_matched"] and len(baseline["rows"]) == 98
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(), "passed": True,
        "study": "navigation-v0.20-twomodel",
        "scope": "Deterministic engineering witnesses only; no live inference or scored extra worlds.",
        "boundary": "Cooperative public interface, not an operating-system security sandbox.",
        "source_sha256": {name: file_sha(ROOT / name) for name in AUDITED_SOURCES},
        "prior_v019_freeze": {"matched": True, "file_count": len(old_freeze["files"]),
                              "freeze_sha256": file_sha(ROOT / "experiments/navigation_v019_fork_freeze.json")},
        "worlds": worlds, "hidden_food_audits": food, "untested_cost_audits": cost,
        "legitimate_known_cost_differences": known, "file_bridge_audits": saved,
        "native_recovery_checks": recovery_checks,
        "counts": {"engineered_worlds": len(worlds), "hidden_food_route_audits": len(food),
                   "hidden_food_counterfactual_variants": 3 * len(food),
                   "public_surface_comparisons": sum(r["surface_comparisons"] for r in food + cost),
                   "serialized_public_surface_comparisons": sum(r["serialized_surface_comparisons"] for r in saved),
                   "native_bridge_replays": sum(r["native_replays_matched"] for r in saved)},
        "baseline": None if baseline is None else {
            "rows": len(baseline["rows"]), "all_predictions_matched": baseline["all_predictions_matched"],
            "totals": baseline["totals"], "matrix_sha256": digest(baseline),
            "predictions_file_sha256": file_sha(ROOT / "experiments/navigation_v020_baseline_predictions.json")},
        "live_population_started": False,
    }
    return result, baseline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v020/preflight.json")
    parser.add_argument("--baseline-output", type=Path, default=ROOT / "results/v020/baseline_preflight.json")
    args = parser.parse_args()
    if (ROOT / "experiments/navigation_v020_twomodel_freeze.json").exists() or (ROOT / "runs/v020/study.json").exists():
        raise ValueError("Do not replace a pre-live gate after the study is frozen or initialized")
    result, baseline = run_preflight()
    write_json(args.baseline_output, baseline)
    result["baseline"]["artifact_sha256"] = file_sha(args.baseline_output)
    result["baseline"]["artifact_path"] = str(args.baseline_output.relative_to(ROOT)) if args.baseline_output.is_relative_to(ROOT) else str(args.baseline_output)
    write_json(args.output, result)
    print(json.dumps({k: result[k] for k in ("passed", "scope", "counts", "prior_v019_freeze", "baseline")}, indent=2))


if __name__ == "__main__":
    main()
