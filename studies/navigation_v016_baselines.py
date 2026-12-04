"""Public recurrence projectors and the preregistered v0.16 fee-gap sweep.

The projector decision interface accepts a public packet only. Model changes
are expressed as native capture/project/withdraw operations. A local copy is
used only to select the same native plan and its requested control cadence.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_cases import make_case, validate_case
from anticipatory_agents.navigation_resource_planner import build_plan
from studies import navigation_v015_baselines as prior

PROJECTORS = ("projector_commit", "projector_look")
REACTIVE = ("opportunistic_1", "opportunistic_4", "threshold_6")
PREEXISTING_PUBLIC = REACTIVE + ("observed_resource",)
SWEEP_POLICIES = PREEXISTING_PUBLIC + PROJECTORS + ("oracle",)
POLICIES = tuple(name for name in prior.POLICIES if name != "oracle") + PROJECTORS + ("oracle",)
FEES = (0, 5, 10, 20, 30, 40)
GAPS = tuple(range(3, 11))
ROOT = Path(__file__).resolve().parents[1]
PREDICTIONS = ROOT / "docs/V016_DETERMINISTIC_PREDICTIONS.md"
FREEZE = ROOT / "experiments/navigation_v016_deterministic_freeze.json"
FROZEN_FILES = (
    "studies/navigation_v016_baselines.py", "scripts/run_navigation_v016_baselines.py",
    "tests/test_navigation_v016_baselines.py", "docs/V016_DETERMINISTIC_PREDICTIONS.md",
    "studies/navigation_v015_baselines.py", "anticipatory_agents/navigation_resource_agent.py",
    "anticipatory_agents/navigation_resource_planner.py", "anticipatory_agents/navigation_resource_cases.py",
    "anticipatory_agents/kernel.py", "anticipatory_agents/runtime.py", "anticipatory_agents/serialization.py",
    "experiments/navigation_v016_deterministic_predictions.json",
)


def _key(cell):
    return f"{cell[0]},{cell[1]}"


def station_projection_updates(packet, model, *, start):
    """Construct recurrence updates from disclosed station food only.

    'Later' means greater public shortest-path distance from the episode's
    initial position, with (y,x) ties. No fixture ID, station coordinates,
    hidden food list, or private generator parameters enter this function.
    The trigger requires food at two distinct landmarks, not two receipts.
    """
    model = copy.deepcopy(model)
    updates = {}
    stations = []
    for landmark in model["landmarks"]:
        path = prior.geometric_path(model["grid"], start, landmark["position"])
        if path is not None:
            x, y = landmark["position"]
            stations.append((len(path), y, x, list(landmark["position"])))
    ordered = [row[-1] for row in sorted(stations)]
    positive = [i for i, cell in enumerate(ordered) if model["observed"].get(_key(cell), {}).get("food") is True]
    # Each refuted claim is retired once. Its observation prevents reprojection.
    withdrawn = []
    for projection in model["projections"]:
        if projection["active"] and any(
            model["observed"].get(_key(claim["cell"]), {}).get("food") is False
            and claim["food"] for claim in projection["claims"]
        ):
            withdrawn.append(projection["id"])
            projection["active"] = False
    if withdrawn:
        updates["withdraw"] = withdrawn
    if len(positive) < 2:
        return model, updates
    label = "Two disclosed station foods: later stations contain food"
    pattern = next((item for item in model["patterns"] if item["label"] == label), None)
    if pattern is None:
        source = ordered[max(positive)]
        evidence = copy.deepcopy(model["observed"][_key(source)]["evidence_ids"])
        pattern = {"id": f"pattern-{len(model['patterns']):03d}", "anchor": source,
                   "label": label, "source_evidence_ids": evidence,
                   "cells": [{"dx": 0, "dy": 0, "food": True,
                              "source_cell": source, "evidence_ids": evidence}]}
        model["patterns"].append(pattern)
        updates["capture"] = [{"anchor": source, "offsets": [[0, 0]], "label": label}]
    projected = {tuple(claim["cell"]) for p in model["projections"] for claim in p["claims"]}
    for cell in ordered[max(positive) + 1:]:
        if _key(cell) in model["observed"] or tuple(cell) in projected:
            continue
        source = pattern["cells"][0]
        projection = {"id": f"projection-{len(model['projections']):03d}",
                      "pattern_id": pattern["id"], "anchor": cell, "active": True,
                      "probability": 1.0,
                      "claims": [{"cell": cell, "food": True, "probability": 1.0,
                                  "source_cell": source["source_cell"],
                                  "evidence_ids": source["evidence_ids"],
                                  "previously_disclosed": False}]}
        model["projections"].append(projection)
        updates.setdefault("project", []).append({"pattern_id": pattern["id"],
                                                   "anchor": cell, "probability": 1.0})
    return model, updates


def first_look(plan, model, radius, batch_limit=4):
    """Earliest positive command index making the next route prediction visible.

    Selection is by first appearance on the complete prepared route, whether
    or not the route actually eats there. Observed cells are never untested.
    A target already in sensor range has no future entry boundary and is
    ignored; native pending receipts make it observed before this function.
    """
    untested = {tuple(c["cell"]) for p in model["projections"] if p["active"]
                for c in p["claims"] if c["food"] and _key(c["cell"]) not in model["observed"]}
    route = plan["world_path"]
    target = next((cell for cell in route[1:] if tuple(cell) in untested), None)
    if target is None:
        return batch_limit, None
    distance = lambda cell: abs(cell[0] - target[0]) + abs(cell[1] - target[1])
    if distance(route[0]) <= radius:
        return batch_limit, None
    for index, cell in enumerate(route[1:batch_limit + 1], 1):
        if distance(cell) <= radius:
            return index, {"target": list(target), "look_cell": list(cell), "requested_commands": index}
    return batch_limit, {"target": list(target), "look_cell": None, "requested_commands": batch_limit}


class ProjectorPolicy:
    """Explicit public recurrence rule, with the v0.15 observed-only fallback."""

    def __init__(self, name):
        if name not in PROJECTORS:
            raise ValueError("unknown projector")
        self.name = name
        self.cadence = 4
        self.threshold = None
        self.stop_reason = None
        self.start = None
        self.fallback = prior.PublicPolicy("observed_resource")
        self.looks = []

    def decide(self, packet):
        if packet["done"]:
            raise ValueError("cannot decide after terminal packet")
        if self.start is None:
            self.start = list(packet["position"])
        model, execution, updates = prior.public_models(packet)
        model, recurrence = station_projection_updates(packet, model, start=self.start)
        updates.update(recurrence)
        if packet["budgets"]["plans_remaining"] <= 0 or packet["cycles_remaining"] <= 1:
            self.stop_reason = "control_budget_exhausted"
            return prior._decision(packet, updates, "The declared control budget is exhausted.", stop=True)
        plan = build_plan(model, execution, packet["position"], packet["goal"],
                          energy=packet["energy"] - packet["decision_fee"],
                          capacity=packet["capacity"], decision_fee=packet["decision_fee"],
                          batch_limit=packet["batch_limit"], mode="conditional", cost_basis="upper",
                          min_probability=0.0, include_predictions=True)
        if plan["reachable"]:
            execute, look = (first_look(plan, model, packet["sensor_radius"], packet["batch_limit"])
                             if self.name == "projector_look" else (packet["batch_limit"], None))
            if look is not None:
                self.looks.append({"decision_index": packet["decision_index"], **look})
            return prior._decision(packet, updates,
                "After two observed station foods, assume food at every later station; retain unrefuted predictions. "
                + ("Return control at the first sensor entry for the next untested predicted station on the route."
                   if self.name == "projector_look" else "Request four prepared commands before control returns."),
                plan={"target": packet["goal"], "mode": "conditional", "cost_basis": "upper", "min_probability": 0.0},
                execute=execute)
        # The same public scaffold is used before recurrence can be learned
        # and when the remaining recurrence no longer supports a goal route.
        decision = self.fallback._observed(packet, model, execution, updates)
        self.stop_reason = self.fallback.stop_reason
        if not decision.get("stop"):
            decision["execute"] = packet["batch_limit"]
            decision["rationale"] = "No conditional goal route is supported; use the common observed-resource exploration/return rule. " + decision["rationale"]
            if self.name == "projector_look":
                if decision.get("plan"):
                    target = decision["plan"]["target"]
                    fallback_plan = prior._public_plan(packet, model, execution, packet["position"], target,
                                                        packet["energy"] - packet["decision_fee"])
                else:
                    point = list(packet["position"])
                    path = [list(point)]
                    for command in decision["commands"]:
                        if command in prior.DELTAS:
                            dx, dy = prior.DELTAS[command]
                            point = [point[0] + dx, point[1] + dy]
                        path.append(list(point))
                    fallback_plan = {"world_path": path}
                execute, look = first_look(fallback_plan, model, packet["sensor_radius"], packet["batch_limit"])
                decision["execute"] = execute
                if look is not None:
                    self.looks.append({"decision_index": packet["decision_index"], **look})
        return decision


def run_policy(case, policy_name, *, return_state=False):
    """Run all old controls and both new projectors in the unchanged engine."""
    if policy_name not in PROJECTORS:
        return prior.run_policy(case, policy_name, return_state=return_state)
    case = validate_case(case)
    state = agent.new_state(case=case)
    policy = ProjectorPolicy(policy_name)
    while not (packet := agent.packet(state))["done"]:
        decision = policy.decide(packet)
        state, _ = agent.apply_decision(state, decision)
    result = agent.summary(state)
    initial = prior._distance(case["grid"], case["start"], case["goal"])
    remaining = prior._distance(case["grid"], state["position"], case["goal"])
    result.update(policy=policy_name, case_id=case["id"], privileged=False,
                  threshold=None, cadence=4, stop_reason=policy.stop_reason,
                  initial_goal_distance=initial, remaining_goal_distance=remaining,
                  progress=None if initial is None or remaining is None else initial - remaining,
                  eating_energy_cost=0, feasible_witness=None,
                  projection_rule="Food at two distinct observed station landmarks triggers all later station-food projections.",
                  projection_probability_is_assumed_certainty=True,
                  public_fallback="observed_resource", look_requests=policy.looks,
                  requested_batch_lengths=[event["result"]["requested_commands"] for event in state["events"]],
                  executed_batch_lengths=[event["result"]["executed_commands"] for event in state["events"]])
    return (result, state) if return_state else result


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_freeze():
    record = json.loads(FREEZE.read_text())
    mismatches = [name for name, expected in record["files"].items()
                  if not (ROOT / name).is_file() or sha(ROOT / name) != expected]
    return {"matched": not mismatches, "mismatches": mismatches,
            "freeze_sha256": sha(FREEZE), "frozen_at_utc": record["frozen_at_utc"]}


def _require_freeze():
    check = verify_freeze()
    if not check["matched"]:
        raise ValueError("deterministic source changed after preregistration: " + ", ".join(check["mismatches"]))
    return check


def run_ladder():
    freeze = _require_freeze()
    rows = []
    for gap in GAPS:
        for exception in (False, True):
            case = make_case(gap=gap, exception=exception)
            for policy in PROJECTORS:
                result = run_policy(case, policy)
                result.update(gap=gap, exception=exception, decision_fee=20)
                rows.append(result)
    return {"study": "navigation-v0.16", "analysis": "preregistered deterministic projector ladder",
            "freeze": freeze, "rows": rows,
            "live_fixture_rows": [copy.deepcopy(row) for row in rows if row["gap"] in (6, 8)],
            "live_fixture_note": "The four live fixtures are exact members of the 16-world ladder; these are explicit matched rows, not extra independent observations."}


def summarize_sweep(rows):
    cells = []
    for fee in FEES:
        for gap in GAPS:
            for exception in (False, True):
                selected = [row for row in rows if (row["decision_fee"], row["gap"], row["exception"]) == (fee, gap, exception)]
                if len(selected) != len(SWEEP_POLICIES):
                    raise ValueError("incomplete fee-gap-policy cell")
                by_policy = {row["policy"]: row for row in selected}
                witness = by_policy["oracle"]["success"]
                reactive = any(by_policy[name]["success"] for name in REACTIVE)
                old_public = any(by_policy[name]["success"] for name in PREEXISTING_PUBLIC)
                projector = any(by_policy[name]["success"] for name in PROJECTORS)
                cells.append({"fee_subunits": fee, "fee": fee / 100, "gap": gap, "exception": exception,
                              "reference_goal_witness": witness, "any_reactive_goal": reactive,
                              "any_preexisting_public_goal": old_public, "any_projector_goal": projector,
                              "separating_region": witness and not reactive,
                              "all_preexisting_public_separation": witness and not old_public,
                              "projector_covered": witness and not reactive and projector,
                              "successful_policies": [name for name in SWEEP_POLICIES if by_policy[name]["success"]]})
    boundaries, coverage = [], []
    for exception in (False, True):
        for fee in FEES:
            selected = [cell for cell in cells if cell["exception"] == exception and cell["fee_subunits"] == fee]
            separating = [cell["gap"] for cell in selected if cell["separating_region"]]
            boundaries.append({"exception": exception, "fee_subunits": fee,
                               "reference_witness_gaps": [c["gap"] for c in selected if c["reference_goal_witness"]],
                               "separating_gaps": separating,
                               "projector_covered_gaps": [c["gap"] for c in selected if c["projector_covered"]],
                               "first_separating_gap": min(separating) if separating else None,
                               "last_separating_gap": max(separating) if separating else None,
                               "boundary_scope": "Discrete tested gaps only; no interpolation or monotonicity assumption."})
        for fee_scope in ("all", "zero", "positive"):
            selected = [c for c in cells if c["exception"] == exception and c["separating_region"]
                        and (fee_scope == "all" or (c["fee_subunits"] == 0) == (fee_scope == "zero"))]
            n, covered = len(selected), sum(c["any_projector_goal"] for c in selected)
            coverage.append({"exception": exception, "fee_scope": fee_scope, "separating_cells": n,
                             "projector_covered_cells": covered, "share": covered / n if n else None})
    return {"cells": cells, "boundaries": boundaries, "coverage": coverage,
            "fee_zero": [c for c in cells if c["fee_subunits"] == 0]}


def run_sweep(*, progress=None):
    freeze = _require_freeze()
    rows = []
    for fee in FEES:
        for gap in GAPS:
            for exception in (False, True):
                case = make_case(gap=gap, exception=exception, decision_fee=fee,
                                 case_id=f"fee{fee}_gap{gap}_{'exception' if exception else 'regular'}")
                for policy in SWEEP_POLICIES:
                    result = run_policy(case, policy)
                    result.update(gap=gap, exception=exception, decision_fee=fee)
                    rows.append(result)
                if progress:
                    progress({"rollouts": len(rows), "fee": fee, "gap": gap, "exception": exception})
    return {"study": "navigation-v0.16", "analysis": "preregistered deterministic fee-gap sweep",
            "freeze": freeze, "fees_subunits": list(FEES), "gaps": list(GAPS), "policies": list(SWEEP_POLICIES),
            "reactive_policies": list(REACTIVE), "preexisting_public_policies": list(PREEXISTING_PUBLIC),
            "reference_scope": "Full-information four-command planner. Success is a native goal witness; failure does not prove infeasibility.",
            "population": "672 deterministic rollouts; finite grid, no sampling uncertainty inference.",
            "rows": rows, **summarize_sweep(rows)}
