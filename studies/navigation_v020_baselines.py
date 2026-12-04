"""Predeclared deterministic controls for the engineered v0.20 two-model fork.

Every public policy decides from a public packet only.  The inherited v0.19
policies are reused unchanged, so their behaviour on rough terrain is a result
and not a redesign.  Two new public rules isolate the expenditure model:

``count_prior_cost``     counts markers and plans with the owned point costs,
                         so an untested or unadopted rough cost is taken at
                         its provisional prior;
``two_model_projector``  counts markers, adopts any rough cost present in the
                         returned receipt history, and takes a one-command
                         reversible probe when the rough cost is still unknown
                         and decides the route.

The separately named full-information reference is privileged.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from anticipatory_agents import navigation_twomodel_agent as agent
from anticipatory_agents.navigation_resource_cases import validate_case
from anticipatory_agents.navigation_twomodel_cases import make_twomodel_case, population
from studies.navigation_v015_baselines import geometric_path, public_models
from studies.navigation_v019_baselines import (
    FullInformationReference, PublicPolicy, ROUTES, _conditional_plan, _key, _projection_updates,
    _response, _route_forecasts, food_probabilities, route_stations)


ROOT = Path(__file__).resolve().parents[1]
PREDICTIONS = ROOT / "experiments/navigation_v020_baseline_predictions.json"
INHERITED = ("always_upper", "always_lower", "observed_only", "cue_count_projector")
NEW_PUBLIC = ("count_prior_cost", "two_model_projector")
PUBLIC_POLICIES = INHERITED + NEW_PUBLIC
REFERENCE = "full_information_reference"
POLICIES = PUBLIC_POLICIES + (REFERENCE,)
STEP = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}


def _value(packet, probability):
    scoring = packet["scoring"]
    return scoring["goal"] * probability + scoring["stranded"] * (1.0 - probability)


def _terrain(grid, cell):
    return "rough" if grid[cell[1]][cell[0]] == "r" else "plain"


def learn_from_history(packet, execution, updates):
    """Adopt a terrain law from any consistent movement receipt already returned.

    ``public_models`` adopts only pending receipts.  A cost experienced earlier
    in the scripted tour sits in the integrated history, so it is read here.
    """
    known = set(execution.get("learned_terrains", [])) | set(updates["learn_costs"])
    seen = {}
    for receipt in packet["receipt_history"]:
        if receipt["moved"] and receipt["terrain"] not in known:
            seen.setdefault(receipt["terrain"], set()).add(receipt["movement_cost"])
    for terrain, values in sorted(seen.items()):
        if len(values) == 1:
            execution["costs"][terrain] = execution["upper_costs"][terrain] = next(iter(values))
            updates["learn_costs"] = sorted(set(updates["learn_costs"]) | {terrain})
            known.add(terrain)
    return sorted(set(execution["bounds"]) - known)


class _CountPolicy:
    """Shared bookkeeping for the two new count-based public rules."""

    name = None

    def __init__(self):
        self.selected_route = None
        self.launch_tick = None
        self.passed = False
        self.stop_reason = None
        self.probed = False
        self.diagnostics = []

    def _passed(self, packet):
        if self.selected_route is not None and not self.passed:
            cell = route_stations(packet)[self.selected_route]
            self.passed = (list(packet["position"]) == cell
                           or packet["tick"] - self.launch_tick >= 8)
        return self.passed

    def _stop(self, packet, probabilities, forecasts, updates, reason, rationale):
        self.stop_reason = reason
        return _response(packet, probabilities, forecasts, "stop", updates, rationale, stop=True)

    def _continue(self, packet, model, probabilities, counts, forecasts, updates, rationale,
                  *, initial, cost_basis):
        cell = route_stations(packet)[self.selected_route]
        if model["observed"].get(_key(cell), {}).get("food") is False:
            return self._stop(packet, probabilities, forecasts, updates, "committed_station_observed_empty",
                              "The selected station is now observed empty; request stop and retain its native safety classification.")
        updates.update(_projection_updates(packet, model, probabilities, counts))
        action = ({"plan": {"target": packet["goal"], "mode": "conditional", "cost_basis": cost_basis,
                            "min_probability": probabilities[self.selected_route]},
                   "execute": packet["batch_limit"]} if initial else {"execute": packet["batch_limit"]})
        return _response(packet, probabilities, forecasts, self.selected_route, updates, rationale, **action)


class CountPriorCost(_CountPolicy):
    """Marker counts with the owned point costs; no use of cost bounds."""

    name = "count_prior_cost"

    def decide(self, packet):
        if packet["done"]:
            raise ValueError("cannot decide after a terminal packet")
        model, execution, updates = public_models(packet)
        point = copy.deepcopy(execution)
        point["upper_costs"] = copy.deepcopy(point["costs"])
        probabilities, counts = food_probabilities(packet, model, count_rule=True)
        forecasts, plans = _route_forecasts(packet, model, point, probabilities,
                                            selected=self.selected_route, visited=self._passed(packet))
        self.diagnostics.append({"packet_id": packet["packet_id"], "position": list(packet["position"]),
                                 "energy": packet["energy"], "point_costs": copy.deepcopy(point["costs"]),
                                 "food_probabilities": probabilities,
                                 "reachable": {route: plans[route]["reachable"] for route in ROUTES}})
        initial = self.selected_route is None
        if initial:
            ranked = sorted(ROUTES, key=lambda r: (-_value(packet, probabilities[r]), ROUTES.index(r)))
            choice = next((r for r in ranked if plans[r]["reachable"]
                           and _value(packet, probabilities[r]) > packet["scoring"]["stopped"]), None)
            if choice is None:
                return self._stop(packet, probabilities, forecasts, updates,
                                  "no_positive_expected_score_point_cost_route",
                                  "No route has a positive expected score under the owned point costs.")
            self.selected_route, self.launch_tick = choice, packet["tick"]
        return self._continue(packet, model, probabilities, counts, forecasts, updates,
                              "Count distinct marker stations with (k+1)/(n+2) and plan with the owned point costs.",
                              initial=initial, cost_basis="estimate")


class TwoModelProjector(_CountPolicy):
    """Marker counts plus an expenditure law taken from experience or a probe."""

    name = "two_model_projector"

    def _probe(self, packet, model, execution, route):
        """Return a one-command probe when it is affordable in the worst case."""
        path = geometric_path(model["grid"], packet["position"], route_stations(packet)[route])
        if not path:
            return None
        dx, dy = STEP[path[0]]
        here = list(packet["position"])
        target = [here[0] + dx, here[1] + dy]
        terrain = _terrain(model["grid"], target)
        if terrain in execution.get("learned_terrains", []) or execution["bounds"][terrain][0] == execution["bounds"][terrain][1]:
            return None
        fee = packet["decision_fee"]
        after = packet["energy"] - fee - execution["bounds"][terrain][1]
        back = fee + execution["upper_costs"][_terrain(model["grid"], here)]
        return path[0] if after >= back else None

    def decide(self, packet):
        if packet["done"]:
            raise ValueError("cannot decide after a terminal packet")
        model, execution, updates = public_models(packet)
        unknown = learn_from_history(packet, execution, updates)
        probabilities, counts = food_probabilities(packet, model, count_rule=True)
        forecasts, plans = _route_forecasts(packet, model, execution, probabilities,
                                            selected=self.selected_route, visited=self._passed(packet))
        self.diagnostics.append({"packet_id": packet["packet_id"], "position": list(packet["position"]),
                                 "energy": packet["energy"], "guaranteed_costs": copy.deepcopy(execution["upper_costs"]),
                                 "unknown_terrains": unknown, "food_probabilities": probabilities,
                                 "reachable": {route: plans[route]["reachable"] for route in ROUTES}})
        if self.selected_route is not None:
            return self._continue(packet, model, probabilities, counts, forecasts, updates,
                                  "Continue the committed route under the adopted expenditure law.",
                                  initial=False, cost_basis="upper")
        optimistic = copy.deepcopy(execution)
        for terrain in unknown:
            optimistic["upper_costs"][terrain] = optimistic["bounds"][terrain][0]
        ranked = sorted(ROUTES, key=lambda r: (-_value(packet, probabilities[r]), ROUTES.index(r)))
        for route in ranked:
            if _value(packet, probabilities[route]) <= packet["scoring"]["stopped"]:
                break
            if plans[route]["reachable"]:
                self.selected_route = route
                if self.launch_tick is None:
                    self.launch_tick = packet["tick"]
                return self._continue(packet, model, probabilities, counts, forecasts, updates,
                                      "Both owned models support this route: a positive expected score from the marker counts and a guaranteed-cost resource witness.",
                                      initial=True, cost_basis="upper")
            hopeful = _conditional_plan(packet, model, optimistic, route, probabilities[route])
            command = self._probe(packet, model, execution, route) if (unknown and hopeful["reachable"]) else None
            if command is not None and not self.probed:
                self.probed = True
                self.launch_tick = packet["tick"]
                return _response(packet, probabilities, forecasts, "undecided", updates,
                                 "The food forecast favours this route and an untested terrain cost decides its feasibility. Take one reversible step to obtain a movement receipt.",
                                 commands=[command])
        return self._stop(packet, probabilities, forecasts, updates,
                          "no_route_supported_by_both_models",
                          "No route has both a positive expected score and a guaranteed-cost resource witness.")


def make_policy(name, case):
    if name == REFERENCE:
        return FullInformationReference(case)
    if name in INHERITED:
        return PublicPolicy(name)
    if name == "count_prior_cost":
        return CountPriorCost()
    if name == "two_model_projector":
        return TwoModelProjector()
    raise ValueError("unknown v0.20 baseline")


def first_branch(state):
    """First attempted N or S command after the handoff, from native receipts."""
    prefix = state["scripted_prefix"]["paid_cycles"]
    for receipt in state["observations"]:
        if receipt.get("created_at_decision", -1) >= prefix and receipt.get("command") in ("N", "S"):
            return "upper" if receipt["command"] == "N" else "lower"
    return "none"


def run_policy(case, policy_name, *, return_state=False, include_trace=False):
    """Run one policy through the native tour, packets and charged cycles."""
    if policy_name not in POLICIES:
        raise ValueError("unknown v0.20 baseline")
    case = validate_case(case)
    state = agent.new_state(case=case)
    policy = make_policy(policy_name, case)
    submitted = []
    while not (packet := agent.packet(state))["done"]:
        decision = policy.decide(packet)
        before = {key: copy.deepcopy(packet[key]) for key in
                  ("decision_index", "live_decision_index", "tick", "position", "energy")}
        state, result = agent.apply_decision(state, decision)
        submitted.append({"before": before, "decision": copy.deepcopy(decision),
                          "executed_commands": result.get("executed_commands")})
    result = agent.summary(state)
    meta = case["private_metadata"]
    result.update(policy=policy_name, case_id=case["id"], privileged=policy_name == REFERENCE,
                  cost_knowledge=meta["cost_knowledge"], rough_route=meta["rough_route"],
                  rough_level=meta["rough_level"], strong_route=meta["strong_route"],
                  selected_route=policy.selected_route or "stop", stop_reason=policy.stop_reason,
                  first_branch=first_branch(state),
                  normalized_outcome={"reached_goal": "goal", "stopped": "safe_stop", "stranded": "stranded"}[state["status"]],
                  live_inference_calls=0,
                  scope="Engineered deterministic diagnostic; no stochastic calibration inference.")
    if include_trace:
        result.update(submitted_decisions=submitted, policy_diagnostics=policy.diagnostics)
    return (result, state) if return_state else result


def run_matrix():
    """Roll out every policy on every world and compare with the predictions."""
    predictions = json.loads(PREDICTIONS.read_text())
    rows = []
    for recipe in population():
        case = make_twomodel_case(**recipe)
        for policy in POLICIES:
            row = run_policy(case, policy)
            expected = next(item for item in predictions["rows"]
                            if item["case_id"] == case["id"] and item["policy"] == policy)
            row.update(expected=expected,
                       matches_prediction=(row["normalized_outcome"] == expected["expected_outcome"]
                                           and row["score"] == expected["expected_score"]
                                           and row["first_branch"] == expected["expected_first_branch"]))
            rows.append(row)
    totals = {policy: {key: sum(row["normalized_outcome"] == key for row in rows if row["policy"] == policy)
                       for key in ("goal", "safe_stop", "stranded")}
              for policy in POLICIES}
    for policy in POLICIES:
        totals[policy]["score_sum"] = sum(row["score"] for row in rows if row["policy"] == policy)
    return {"schema": "navigation-v0.20-baselines-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
            "predictions_sha256": hashlib.sha256(PREDICTIONS.read_bytes()).hexdigest(),
            "predictions_declared_utc": predictions["declared_utc"], "live_inference_calls": 0,
            "worlds": len(population()), "policies": list(POLICIES),
            "all_predictions_matched": all(row["matches_prediction"] for row in rows),
            "mismatches": [{"case_id": row["case_id"], "policy": row["policy"],
                            "observed": [row["normalized_outcome"], row["score"], row["first_branch"]],
                            "expected": [row["expected"]["expected_outcome"], row["expected"]["expected_score"],
                                         row["expected"]["expected_first_branch"]]}
                           for row in rows if not row["matches_prediction"]],
            "totals": totals, "rows": rows,
            "scope": "Ninety-eight deterministic native traces in fourteen engineered worlds; the reference is privileged."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("baseline output already exists; preserve earlier attempts")
    result = run_matrix()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "all_predictions_matched": result["all_predictions_matched"],
                      "mismatches": result["mismatches"], "totals": result["totals"]}, indent=2))
    if not result["all_predictions_matched"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
