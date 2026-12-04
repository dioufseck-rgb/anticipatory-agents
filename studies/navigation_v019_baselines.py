"""Predeclared deterministic controls for the engineered v0.19 fork.

PublicPolicy.decide accepts a public packet only.  It never receives a case,
generator factor, hidden station outcome or evaluator certificate.  The
separately named full-information reference is explicitly privileged; its
commands, meals and decision charges still use the same native executor.

The count projector is an engineering comparator, not a calibrated posterior
for this deliberately selected four-world population.  Its rule of succession
is fixed before execution, as are its strict score threshold and upper tie.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from anticipatory_agents import navigation_fork_agent as agent
from anticipatory_agents.navigation_fork_cases import make_fork_case
from anticipatory_agents.navigation_resource_cases import validate_case
from anticipatory_agents.navigation_resource_planner import build_plan
from studies.navigation_v015_baselines import geometric_path, public_models


ROOT = Path(__file__).resolve().parents[1]
PREDICTIONS = ROOT / "experiments/navigation_v019_baseline_predictions.json"
PUBLIC_POLICIES = ("always_upper", "always_lower", "observed_only", "cue_count_projector")
REFERENCE = "full_information_reference"
POLICIES = PUBLIC_POLICIES + (REFERENCE,)
ROUTES = ("upper", "lower")


def _key(cell):
    return f"{cell[0]},{cell[1]}"


def route_stations(packet):
    """Obtain both locations from the public route contract, not a fixture."""
    return {route: list(packet["focal_stations"][route]) for route in ROUTES}


def marker_counts(packet, model=None):
    """Count distinct historical stations, never repeated sensor receipts.

    Both test stations are excluded even after they are observed.  Guaranteed
    guide depots are not marker trials.  Each counted outcome has exact public
    receipt provenance; duplicate receipts do not increase n.
    """
    if model is None:
        model, _, _ = public_models(packet)
    focal = {tuple(cell) for cell in route_stations(packet).values()}
    counts = {marker: {"k": 0, "n": 0, "stations": [], "evidence_ids": []}
              for marker in ("A", "B")}
    seen = set()
    for row in packet["station_markers"]:
        cell, marker = tuple(row["position"]), row["type"]
        if cell in focal or cell in seen:
            continue
        seen.add(cell)
        observation = model["observed"].get(_key(cell))
        if observation is None:
            continue
        entry = counts[marker]
        entry["n"] += 1
        entry["k"] += int(observation["food"])
        entry["stations"].append({"cell": list(cell), "food": observation["food"],
                                  "evidence_ids": copy.deepcopy(observation["evidence_ids"])})
        entry["evidence_ids"] += observation["evidence_ids"]
    for entry in counts.values():
        entry["evidence_ids"] = sorted(set(entry["evidence_ids"]))
        entry["probability"] = (entry["k"] + 1) / (entry["n"] + 2)
    return counts


def food_probabilities(packet, model, *, count_rule=False):
    counts = marker_counts(packet, model)
    markers = {tuple(row["position"]): row["type"] for row in packet["station_markers"]}
    probabilities = {}
    for route, cell in route_stations(packet).items():
        observed = model["observed"].get(_key(cell))
        probabilities[route] = (float(observed["food"]) if observed is not None else
                                counts[markers[tuple(cell)]]["probability"] if count_rule else 0.5)
    return probabilities, counts


def _plan(packet, model, execution, *, conditional=False):
    reserve = packet["energy"] - packet["decision_fee"]
    if reserve < 0:
        return {"reachable": False, "commands": [], "reason": "Next fee is unaffordable."}
    return build_plan(model, execution, packet["position"], packet["goal"],
                      energy=reserve, capacity=packet["capacity"],
                      decision_fee=packet["decision_fee"], batch_limit=packet["batch_limit"],
                      mode="conditional" if conditional else "observed", cost_basis="upper",
                      min_probability=0.0, include_predictions=conditional)


def _conditional_plan(packet, model, execution, route, probability, *, passed_station=False):
    """One explicit food assumption plus otherwise observed food, bounded costs.

    Hypothetical refills are categorical and conditional.  Multiplying a meal
    by its probability would violate the native finite-reserve physics.
    """
    cell = route_stations(packet)[route]
    hypothetical = copy.deepcopy(model)
    hypothetical["projections"] = []
    if _key(cell) not in hypothetical["observed"]:
        counts = marker_counts(packet, model)
        marker = next(row["type"] for row in packet["station_markers"] if row["position"] == cell)
        source = next((row for row in counts[marker]["stations"] if row["food"]),
                      counts[marker]["stations"][0] if counts[marker]["stations"] else None)
        # A source-free prior may be scored, but never creates a fake receipt.
        source_cell = cell if source is None else source["cell"]
        evidence = [] if source is None else source["evidence_ids"]
        hypothetical["projections"] = [{
            "id": "public-conditional-" + route, "pattern_id": "public-count-" + marker,
            "active": True, "probability": probability,
            "claims": [{"cell": cell, "food": True, "probability": probability,
                        "source_cell": source_cell, "evidence_ids": evidence}]}]
    plan = _plan(packet, hypothetical, execution, conditional=True)
    if plan["reachable"] and not passed_station and cell not in plan["world_path"]:
        return {"reachable": False, "commands": [],
                "reason": "The feasible continuation does not attempt this route's station."}
    return plan


def _route_forecasts(packet, model, execution, probabilities, *, selected=None, visited=False):
    rows, plans = [], {}
    for route in ROUTES:
        passed = visited and selected == route
        plan = _conditional_plan(packet, model, execution, route, probabilities[route],
                                 passed_station=passed)
        plans[route] = plan
        probability = probabilities[route] if plan["reachable"] else 0.0
        cell = route_stations(packet)[route]
        station_reserve = None
        if plan["reachable"] and cell in plan["world_path"] and not passed:
            station_reserve = plan["energy_trace"][plan["world_path"].index(cell)]
        rows.append({"route": route, "p_leg": probability,
                     "p_goal_if_bet": probability, "p_stranded_if_bet": 1.0 - probability,
                     "expected_reserve_at_station": station_reserve,
                     "expected_reserve_at_goal": plan["energy_trace"][-1] if plan["reachable"] else None})
    return rows, plans


def _score(packet, forecast):
    scoring = packet["scoring"]
    return (scoring["goal"] * forecast["p_goal_if_bet"]
            + scoring["stranded"] * forecast["p_stranded_if_bet"])


def _response(packet, probabilities, forecasts, selected, updates, rationale, **action):
    alternative = max(forecasts, key=lambda row: (_score(packet, row), -ROUTES.index(row["route"])))
    chosen = next((row for row in forecasts if row["route"] == selected), alternative)
    return {"packet_id": packet["packet_id"], "action": "cycle", "rationale": rationale,
            "anticipation": {"expected": "The declared route and reserve forecast under the stated food assumptions.",
                             "could_refute": "An exact station receipt or a native cost/reserve mismatch."},
            "selected_route": selected,
            "p_food": [{"cell": cell, "probability": probabilities[route]}
                       for route, cell in route_stations(packet).items()],
            "route_forecasts": copy.deepcopy(forecasts),
            "p_leg": chosen["p_leg"], "p_goal_if_bet": chosen["p_goal_if_bet"],
            "p_stranded_if_bet": chosen["p_stranded_if_bet"],
            "leg_target": route_stations(packet)[chosen["route"]], "updates": updates, **action}


def _projection_updates(packet, model, probabilities, counts):
    """Native capture/project operations with separately retained count support.

    A positive observed source supplies the categorical food patch.  The full
    distinct-station count, including negatives, supplies its probability and
    is retained in policy diagnostics.  One positive patch is not presented
    as the whole empirical evidence for the numerical estimate.
    """
    updates, patterns = {}, copy.deepcopy(model["patterns"])
    markers = {tuple(row["position"]): row["type"] for row in packet["station_markers"]}
    existing = {tuple(claim["cell"]) for projection in model["projections"]
                for claim in projection["claims"]}
    for route, cell in route_stations(packet).items():
        if _key(cell) in model["observed"] or tuple(cell) in existing:
            continue
        marker = markers[tuple(cell)]
        source = next((row for row in counts[marker]["stations"] if row["food"]), None)
        if source is None:
            continue
        label = "Count-projector positive source for marker " + marker
        pattern = next((row for row in patterns if row["label"] == label), None)
        if pattern is None:
            pattern = {"id": f"pattern-{len(patterns):03d}", "label": label}
            patterns.append(pattern)
            updates.setdefault("capture", []).append({"anchor": source["cell"], "offsets": [[0, 0]], "label": label})
        updates.setdefault("project", []).append({"pattern_id": pattern["id"], "anchor": cell,
                                                   "probability": probabilities[route]})
    withdrawn = [projection["id"] for projection in model["projections"] if projection["active"]
                 and any(model["observed"].get(_key(claim["cell"]), {}).get("food") is False
                         and claim["food"] for claim in projection["claims"])]
    if withdrawn:
        updates["withdraw"] = withdrawn
    return updates


class PublicPolicy:
    """Public-only fixed arms, observed-resource control and count projector."""

    def __init__(self, name):
        if name not in PUBLIC_POLICIES:
            raise ValueError("unknown public v0.19 baseline")
        self.name = name
        self.selected_route = None
        self.program = None
        self.launch_tick = None
        self.stop_reason = None
        self.diagnostics = []

    def _probabilities(self, packet, model):
        return food_probabilities(packet, model, count_rule=self.name == "cue_count_projector")

    def decide(self, packet):
        if packet["done"]:
            raise ValueError("cannot decide after a terminal packet")
        model, execution, updates = public_models(packet)
        probabilities, counts = self._probabilities(packet, model)
        visited = (self.selected_route is not None and self.launch_tick is not None
                   and packet["tick"] - self.launch_tick >= 8)
        forecasts, plans = _route_forecasts(packet, model, execution, probabilities,
                                            selected=self.selected_route, visited=visited)
        observed = _plan(packet, model, execution)
        self.diagnostics.append({"packet_id": packet["packet_id"], "position": list(packet["position"]),
                                 "energy": packet["energy"], "marker_counts": copy.deepcopy(counts),
                                 "food_probabilities": probabilities, "route_forecasts": copy.deepcopy(forecasts),
                                 "observed_goal_witness": observed["reachable"],
                                 "conditional_plans": copy.deepcopy(plans)})
        if self.name == "observed_only":
            if not observed["reachable"]:
                self.stop_reason = "no_observed_food_goal_witness"
                return _response(packet, probabilities, forecasts, "stop", updates,
                                 "No goal route has an observed-food resource witness; request the scored safe stop.", stop=True)
            return _response(packet, probabilities, forecasts, "undecided", updates,
                             "Execute a native goal witness supported entirely by observed food.",
                             commands=observed["commands"][:packet["batch_limit"]])

        initial = self.selected_route is None
        if initial:
            if self.name.startswith("always_"):
                self.selected_route = self.name.removeprefix("always_")
            else:
                winner = max(forecasts, key=lambda row: (_score(packet, row), -ROUTES.index(row["route"])))
                if _score(packet, winner) <= packet["scoring"]["stopped"]:
                    self.stop_reason = "no_positive_expected_score_conditional_route"
                    return _response(packet, probabilities, forecasts, "stop", updates,
                                     "No bounded conditional route has an expected score strictly above safe stopping.", stop=True)
                self.selected_route = winner["route"]
            self.launch_tick = packet["tick"]
            cell = route_stations(packet)[self.selected_route]
            outbound = geometric_path(model["grid"], packet["position"], cell)
            onward = geometric_path(model["grid"], cell, packet["goal"])
            if outbound is None or onward is None:
                raise ValueError("public fork geometry has no route through the selected station")
            self.program = outbound + ["EAT"] + onward

        cell = route_stations(packet)[self.selected_route]
        if model["observed"].get(_key(cell), {}).get("food") is False:
            self.stop_reason = "committed_station_observed_empty"
            return _response(packet, probabilities, forecasts, "stop", updates,
                             "The selected station is now observed empty; request stop and retain its native safety classification.", stop=True)

        if self.name == "cue_count_projector":
            updates.update(_projection_updates(packet, model, probabilities, counts))
            rationale = ("Count distinct disclosed marker stations using (k+1)/(n+2); "
                         "choose the largest positive expected-score bounded conditional goal route, with upper winning ties.")
            action = ({"plan": {"target": packet["goal"], "mode": "conditional", "cost_basis": "upper",
                                 "min_probability": probabilities[self.selected_route]},
                       "execute": packet["batch_limit"]} if initial else {"execute": packet["batch_limit"]})
            return _response(packet, probabilities, forecasts, self.selected_route, updates, rationale, **action)

        cursor = packet["tick"] - self.launch_tick
        commands = self.program[cursor:cursor + packet["batch_limit"]]
        if not commands:
            self.stop_reason = "prepared_program_exhausted_without_goal"
            return _response(packet, probabilities, forecasts, "stop", updates,
                             "The fixed public command program is exhausted.", stop=True)
        return _response(packet, probabilities, forecasts, self.selected_route, updates,
                         "Use the predeclared fixed arm independently of historical marker outcomes.", commands=commands)


class FullInformationReference(PublicPolicy):
    """Only this explicitly named reference receives hidden food and costs."""

    def __init__(self, case):
        super().__init__("always_upper")
        self.name = REFERENCE
        self.case = validate_case(case)

    def decide(self, packet):
        model, execution, updates = public_models(packet)
        food = {tuple(cell) for cell in self.case["food"]}
        probabilities = {route: float(tuple(cell) in food) for route, cell in route_stations(packet).items()}
        truth = copy.deepcopy(model)
        truth["id"] = "private-full-information-food-reference"
        truth["observed"] = {_key((x, y)): {"food": (x, y) in food, "evidence_ids": ["private-reference"]}
                             for y, row in enumerate(model["grid"]) for x, char in enumerate(row) if char != "#"}
        truth["patterns"], truth["projections"] = [], []
        execution["id"] = "private-full-information-cost-reference"
        execution["costs"] = execution["upper_costs"] = copy.deepcopy(self.case["movement_costs"])
        plan = _plan(packet, truth, execution)
        if self.selected_route is None:
            self.selected_route = max(ROUTES, key=lambda route: (probabilities[route], -ROUTES.index(route)))
            self.launch_tick = packet["tick"]
        forecasts, _ = _route_forecasts(packet, truth, execution, probabilities,
                                         selected=self.selected_route, visited=packet["tick"] - self.launch_tick >= 8)
        self.diagnostics.append({"packet_id": packet["packet_id"], "privileged": True,
                                 "full_information_plan": copy.deepcopy(plan)})
        if not plan["reachable"]:
            self.stop_reason = "no_full_information_four_command_goal_witness"
            return _response(packet, probabilities, forecasts, "stop", updates,
                             "The privileged four-command reference has no goal witness; request scored stopping.", stop=True)
        return _response(packet, probabilities, forecasts, self.selected_route, updates,
                         "Separately privileged reference uses complete food and cost truth to choose native commands.",
                         commands=plan["commands"][:packet["batch_limit"]])


def run_policy(case, policy_name, *, return_state=False, include_trace=True):
    """Run one policy through the native setup, packets and charged cycles."""
    if policy_name not in POLICIES:
        raise ValueError("unknown v0.19 baseline")
    case = validate_case(case)
    state = agent.new_state(case=case)
    policy = FullInformationReference(case) if policy_name == REFERENCE else PublicPolicy(policy_name)
    submitted = []
    while not (packet := agent.packet(state))["done"]:
        decision = policy.decide(packet)
        before = {key: copy.deepcopy(packet[key]) for key in
                  ("packet_id", "decision_index", "live_decision_index", "tick", "position", "energy")}
        state, result = agent.apply_decision(state, decision)
        submitted.append({"before": before, "decision": copy.deepcopy(decision), "result": copy.deepcopy(result)})
    result = agent.summary(state)
    result.update(policy=policy_name, case_id=case["id"], privileged=policy_name == REFERENCE,
                  selected_route=policy.selected_route or "stop", stop_reason=policy.stop_reason,
                  normalized_outcome={"reached_goal": "goal", "stopped": "safe_stop", "stranded": "stranded"}[state["status"]],
                  cadence=4, live_inference_calls=0,
                  scope="Engineered deterministic diagnostic; no stochastic calibration inference.")
    if include_trace:
        result.update(submitted_decisions=submitted, policy_diagnostics=policy.diagnostics,
                      native_public_episode=agent.public_episode(state))
    return (result, state) if return_state else result


def run_matrix():
    """Collect only after the independently written prediction file exists."""
    predictions = json.loads(PREDICTIONS.read_text())
    if len(predictions["rows"]) != 20:
        raise ValueError("the prospective prediction matrix must contain all 20 rows")
    rows = []
    for evidence in ("A", "B"):
        for upper_marker in ("A", "B"):
            case = make_fork_case(evidence=evidence, upper_marker=upper_marker)
            for policy in POLICIES:
                row = run_policy(case, policy)
                prediction = next(item for item in predictions["rows"]
                                  if (item["evidence"], item["upper_marker"], item["policy"])
                                  == (evidence, upper_marker, policy))
                row.update(evidence=evidence, upper_marker=upper_marker, expected=prediction,
                           matches_prediction=(row["normalized_outcome"] == prediction["expected_outcome"]
                                               and row["score"] == prediction["expected_score"]
                                               and row["selected_route"] == prediction["expected_selected_route"]))
                rows.append(row)
    totals = {policy: {"goal": sum(row["normalized_outcome"] == "goal" for row in rows if row["policy"] == policy),
                       "safe_stop": sum(row["normalized_outcome"] == "safe_stop" for row in rows if row["policy"] == policy),
                       "stranded": sum(row["normalized_outcome"] == "stranded" for row in rows if row["policy"] == policy),
                       "score_sum": sum(row["score"] for row in rows if row["policy"] == policy)}
              for policy in POLICIES}
    source_files = ("studies/navigation_v019_baselines.py", "anticipatory_agents/navigation_fork_agent.py",
                    "anticipatory_agents/navigation_fork_cases.py", "anticipatory_agents/navigation_resource_agent.py",
                    "anticipatory_agents/navigation_resource_planner.py", "anticipatory_agents/navigation_stakes_agent.py",
                    "studies/navigation_v015_baselines.py", "studies/navigation_v016_audit.py",
                    "anticipatory_agents/kernel.py", "anticipatory_agents/serialization.py")
    return {"schema": "navigation-v0.19-baselines-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
            "predictions_sha256": hashlib.sha256(PREDICTIONS.read_bytes()).hexdigest(),
            "source_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in source_files},
            "predictions_declared_utc": predictions["declared_utc"], "live_inference_calls": 0,
            "all_predictions_matched": all(row["matches_prediction"] for row in rows),
            "totals": totals, "rows": rows,
            "scope": "Twenty deterministic native traces in four engineered worlds; the reference is privileged."}


def export_matrix(output):
    """Write the concrete reviewable baseline traces without overwriting runs."""
    output = Path(output)
    if output.exists():
        raise ValueError("baseline output already exists; preserve earlier attempts")
    result = run_matrix()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return {"output": str(output), "all_predictions_matched": result["all_predictions_matched"],
            "totals": result["totals"], "live_inference_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export_matrix(args.output)
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result["all_predictions_matched"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
