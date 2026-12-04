"""Post-hoc public-policy interventions frozen before their outcome sweep.

Every decision consumes only the native public packet.  The three switches
extend the preserved projector_look policy; the zero-switch policy delegates
to that exact implementation.  In particular, topup is explicitly a meal-
boundary/fee-restoration bundle, not an isolated extra-EAT intervention.
"""
from __future__ import annotations

from collections import Counter
import copy
import gzip
import hashlib
import itertools
import json
from pathlib import Path

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_cases import make_case, validate_case
from anticipatory_agents.navigation_resource_planner import build_plan
from studies import navigation_v015_baselines as prior
from studies import navigation_v016_baselines as baseline

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ("reproject", "bet", "topup")
COMBINATIONS = tuple(tuple(f for f, active in zip(FEATURES, flags) if active)
                     for flags in itertools.product((False, True), repeat=3))
FREEZE = ROOT / "experiments/navigation_v018_variants_freeze.json"
FROZEN_FILES = (
    "studies/navigation_v018_variants.py", "scripts/run_navigation_v018_variants.py",
    "tests/test_navigation_v018_variants.py", "docs/V018_VARIANTS_PROTOCOL.md",
    "experiments/navigation_v018_variants_predictions.json",
    "studies/navigation_v016_baselines.py", "studies/navigation_v015_baselines.py",
    "anticipatory_agents/navigation_resource_agent.py",
    "anticipatory_agents/navigation_resource_planner.py",
    "anticipatory_agents/navigation_resource_cases.py", "anticipatory_agents/kernel.py",
    "anticipatory_agents/runtime.py", "anticipatory_agents/serialization.py",
)


def policy_name(features):
    selected = set(features)
    if selected - set(FEATURES):
        raise ValueError("unknown post-hoc feature")
    return "projector_look" + "".join("_" + name for name in FEATURES if name in selected)


def _key(cell):
    return f"{cell[0]},{cell[1]}"


def _merge_updates(target, addition):
    for key, value in addition.items():
        if isinstance(value, list):
            target.setdefault(key, []).extend(value)
        else:
            target[key] = value


def _ordered_stations(model, start):
    rows = []
    for landmark in model["landmarks"]:
        cell = landmark["position"]
        path = prior.geometric_path(model["grid"], start, cell)
        if path is not None:
            rows.append((len(path), cell[1], cell[0], list(cell)))
    return [row[-1] for row in sorted(rows)]


def offset_projection_updates(packet, model, *, start):
    """Project one observed nearby off-station meal per observed empty station.

    The source is the nearest observed nonstation food at Manhattan distance
    <= twice sensor radius from that empty station (row/column ties).  This is
    a public locality rule, not an exception coordinate or fixture lookup.
    Each resulting one-cell offset is copied to every later landmark for which
    the translated cell is traversable and remains unobserved/unprojected.
    The base rule already withdraws contradicted positive food predictions.
    """
    model = copy.deepcopy(model)
    updates = {}
    stations = _ordered_stations(model, start)
    station_set = {tuple(cell) for cell in stations}
    foods = [cell for cell in prior._food_cells(model) if cell not in station_set]
    for index, station in enumerate(stations):
        if model["observed"].get(_key(station), {}).get("food") is not False:
            continue
        choices = []
        for source in foods:
            distance = abs(source[0] - station[0]) + abs(source[1] - station[1])
            if distance <= 2 * packet["sensor_radius"]:
                choices.append((distance, source[1], source[0], source))
        if not choices:
            continue
        source = list(min(choices)[-1])
        dx, dy = source[0] - station[0], source[1] - station[1]
        label = f"Post-hoc offset from empty station {station}: ({dx},{dy})"
        pattern = next((p for p in model["patterns"] if p["label"] == label), None)
        if pattern is None:
            evidence = copy.deepcopy(model["observed"][_key(source)]["evidence_ids"])
            pattern = {"id": f"pattern-{len(model['patterns']):03d}", "anchor": station,
                       "label": label, "source_evidence_ids": evidence,
                       "cells": [{"dx": dx, "dy": dy, "food": True,
                                  "source_cell": source, "evidence_ids": evidence}]}
            model["patterns"].append(pattern)
            updates.setdefault("capture", []).append({"anchor": station,
                                                       "offsets": [[dx, dy]], "label": label})
        projected = {tuple(c["cell"]) for p in model["projections"] for c in p["claims"]}
        for landmark in stations[index + 1:]:
            target = [landmark[0] + dx, landmark[1] + dy]
            if (not prior._free(model["grid"], target) or _key(target) in model["observed"]
                    or tuple(target) in projected):
                continue
            evidence = copy.deepcopy(pattern["cells"][0]["evidence_ids"])
            model["projections"].append({
                "id": f"projection-{len(model['projections']):03d}",
                "pattern_id": pattern["id"], "anchor": list(landmark), "active": True,
                "probability": 1.0,
                "claims": [{"cell": target, "food": True, "probability": 1.0,
                            "source_cell": source, "evidence_ids": evidence,
                            "previously_disclosed": False}],
            })
            updates.setdefault("project", []).append({"pattern_id": pattern["id"],
                                                       "anchor": list(landmark), "probability": 1.0})
            projected.add(tuple(target))
    return model, updates


def outbound_exploration(packet, model, execution, updates):
    """The preserved exploration ordering, without its recovery requirement.

    Only an observed-food route that can reach the selected sensing location
    is accepted.  No hidden refill, fabricated meal, optimistic terrain cost,
    or physically unaffordable outbound route is introduced.  Native terminal
    checks can still strand an agent after an affordable outbound batch when
    the unobserved cells contain no refill.
    """
    position, goal = tuple(packet["position"]), tuple(packet["goal"])
    grid, radius = model["grid"], packet["sensor_radius"]
    unseen = {(x, y) for y, row in enumerate(grid) for x, char in enumerate(row)
              if char != "#" and f"{x},{y}" not in model["observed"]}
    max_distance = packet["capacity"] // min(execution["upper_costs"].values())
    candidates = []
    for y, row in enumerate(grid):
        for x, char in enumerate(row):
            point = (x, y)
            if char == "#" or point == position:
                continue
            if not any(abs(x - ux) + abs(y - uy) <= radius for ux, uy in unseen):
                continue
            distance = prior._distance(grid, position, point)
            goal_distance = prior._distance(grid, point, goal)
            if distance is not None and goal_distance is not None and distance <= max_distance:
                candidates.append((goal_distance, distance, y, x, point))
    for _, _, _, _, target in sorted(candidates):
        plan = prior._public_plan(packet, model, execution, position, target,
                                  packet["energy"] - packet["decision_fee"])
        if plan["reachable"]:
            return prior._decision(packet, updates,
                "Post-hoc bet: inspect new food cells with an observed-food outbound route, "
                "without requiring an established-depot return certificate.",
                plan={"target": list(target), "mode": "observed", "cost_basis": "upper"}, execute=4), plan
    return None, None


def literal_path(start, commands):
    point = list(start)
    path = [list(point)]
    for command in commands:
        if command in prior.DELTAS:
            dx, dy = prior.DELTAS[command]
            point = [point[0] + dx, point[1] + dy]
        path.append(list(point))
    return {"commands": list(commands), "world_path": path}


def scheduled_prefix(packet, model, plan, *, topup):
    """Combine the unchanged look rule with the explicit scheduling bundle."""
    commands = list(plan["commands"])
    changed, reasons = False, []
    if (topup and commands and commands[0] != "EAT"
            and model["observed"].get(_key(packet["position"]), {}).get("food") is True
            and packet["energy"] - packet["decision_fee"] < packet["capacity"]):
        commands.insert(0, "EAT")
        changed = True
        reasons.append("restore the current decision fee at the observed departure depot")
    route = literal_path(packet["position"], commands)
    count, look = baseline.first_look(route, model, packet["sensor_radius"], packet["batch_limit"])
    count = min(count, len(commands))
    if topup:
        moved = False
        for index, command in enumerate(commands[:count]):
            if command in prior.DELTAS:
                moved = True
            elif (moved and model["observed"].get(_key(route["world_path"][index]), {}).get("food") is True):
                # A starting EAT does not recursively end every departure.
                if index + 1 < count:
                    count = index + 1
                    changed = True
                    reasons.append("return control immediately after a confirmed meal reached by movement")
                break
    return {"count": count, "commands": commands[:count], "look": look,
            "modified": changed, "reasons": reasons, "full_public_route": route}


class VariantPolicy:
    """Public-packet-only policy with three frozen feature switches."""

    def __init__(self, features=()):
        self.features = tuple(f for f in FEATURES if f in set(features))
        self.name = policy_name(features)
        self.base = baseline.ProjectorPolicy("projector_look")
        self.start = None
        self.stop_reason = None
        self.interventions = []
        self.looks = []

    def decide(self, packet):
        if not self.features:
            decision = self.base.decide(packet)
            self.stop_reason = self.base.stop_reason
            self.looks = self.base.looks
            return decision
        if packet["done"]:
            raise ValueError("cannot decide after terminal packet")
        if self.start is None:
            self.start = list(packet["position"])
        model, execution, updates = prior.public_models(packet)
        model, recurrence = baseline.station_projection_updates(packet, model, start=self.start)
        _merge_updates(updates, recurrence)
        if "reproject" in self.features:
            model, offsets = offset_projection_updates(packet, model, start=self.start)
            _merge_updates(updates, offsets)
            if offsets:
                self.interventions.append({"decision_index": packet["decision_index"],
                                           "feature": "reproject", "updates": offsets})
        if packet["budgets"]["plans_remaining"] <= 0 or packet["cycles_remaining"] <= 1:
            self.stop_reason = "control_budget_exhausted"
            return prior._decision(packet, updates, "The declared control budget is exhausted.", stop=True)
        plan = build_plan(model, execution, packet["position"], packet["goal"],
                          energy=packet["energy"] - packet["decision_fee"], capacity=packet["capacity"],
                          decision_fee=packet["decision_fee"], batch_limit=packet["batch_limit"],
                          mode="conditional", cost_basis="upper", min_probability=0.0,
                          include_predictions=True)
        if plan["reachable"]:
            decision = prior._decision(packet, updates,
                "Use the two-station recurrence and any enabled offset projections; return at the first "
                "sensor entry for the next untested prediction on the route.",
                plan={"target": packet["goal"], "mode": "conditional", "cost_basis": "upper",
                      "min_probability": 0.0}, execute=4)
        else:
            decision, plan = (outbound_exploration(packet, model, execution, updates)
                              if "bet" in self.features else (None, None))
            if decision is not None:
                recovery = prior.recovery_plan(packet, model, execution, plan["target"], plan["energy_trace"][-1])
                self.interventions.append({"decision_index": packet["decision_index"], "feature": "bet",
                    "selected_target": plan["target"], "outbound_forecast_reserve": plan["energy_trace"][-1],
                    "endpoint_recovery_certificate_exists": recovery is not None})
            else:
                decision = self.base.fallback._observed(packet, model, execution, updates)
                self.stop_reason = self.base.fallback.stop_reason
                if decision.get("stop"):
                    return decision
                if decision.get("plan"):
                    plan = prior._public_plan(packet, model, execution, packet["position"],
                                              decision["plan"]["target"], packet["energy"] - packet["decision_fee"])
                else:
                    plan = literal_path(packet["position"], decision["commands"])
        schedule = scheduled_prefix(packet, model, plan, topup="topup" in self.features)
        if schedule["look"] is not None:
            self.looks.append({"decision_index": packet["decision_index"], **schedule["look"],
                               "actual_requested_commands": schedule["count"]})
        if schedule["modified"]:
            decision.pop("plan", None)
            decision["commands"] = schedule["commands"]
            decision["rationale"] += " Post-hoc topup bundle: " + "; ".join(schedule["reasons"]) + "."
            self.interventions.append({"decision_index": packet["decision_index"], "feature": "topup",
                                       "reasons": schedule["reasons"], "commands": schedule["commands"]})
        decision["execute"] = schedule["count"]
        return decision


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_freeze():
    record = json.loads(FREEZE.read_text())
    differences = [name for name, expected in record["files"].items()
                   if not (ROOT / name).is_file() or sha(ROOT / name) != expected]
    return {"matched": not differences, "mismatches": differences,
            "freeze_sha256": sha(FREEZE), "frozen_at_utc": record["frozen_at_utc"]}


def require_freeze():
    result = verify_freeze()
    if not result["matched"]:
        raise ValueError("variant source changed after freeze: " + ", ".join(result["mismatches"]))
    return result


def run_policy(case, features=()):
    """A new deterministic native rollout; never a fresh LLM episode."""
    state = agent.new_state(case=validate_case(case))
    policy = VariantPolicy(features)
    while not (packet := agent.packet(state))["done"]:
        decision = policy.decide(packet)
        state, _ = agent.apply_decision(state, decision)
        if state["invalid_decisions"]:
            raise AssertionError("A frozen deterministic policy produced an invalid native decision")
    result = agent.summary(state)
    result.update(policy=policy.name, features=list(policy.features), feature_count=len(policy.features),
                  case_id=case["id"], privileged=False, stop_reason=policy.stop_reason,
                  look_requests=policy.looks, interventions=policy.interventions,
                  policy_probability_is_assumed_certainty=True)
    assert result["ledger_residual"] == 0
    return result, state


def summary(rows):
    key = lambda row: (row["decision_fee"], row["gap"], row["exception"])
    base = {key(row): row for row in rows if row["policy"] == "projector_look"}
    if len(rows) != 768 or len(base) != 96:
        raise ValueError("the complete eight-by-96 population is required")
    comparisons = []
    for features in COMBINATIONS:
        name = policy_name(features)
        selected = [row for row in rows if row["policy"] == name]
        if len(selected) != 96 or {key(row) for row in selected} != set(base):
            raise ValueError("incomplete feature combination")
        newly_goal = [row for row in selected if row["success"] and not base[key(row)]["success"]]
        lost_goal = [row for row in selected if not row["success"] and base[key(row)]["success"]]
        newly_stranded = [row for row in selected if row["outcome"] == "stranded" and base[key(row)]["outcome"] != "stranded"]
        rescued_stranded = [row for row in selected if row["outcome"] != "stranded" and base[key(row)]["outcome"] == "stranded"]
        focal = next(row for row in selected if key(row) == (20, 9, True))
        cell = lambda row: {"fee": row["decision_fee"] / 100, "fee_subunits": row["decision_fee"],
                            "gap": row["gap"], "exception": row["exception"],
                            "base_outcome": base[key(row)]["outcome"], "outcome": row["outcome"]}
        comparisons.append({"policy": name, "features": list(features), "feature_count": len(features),
            "outcomes": dict(sorted(Counter(row["outcome"] for row in selected).items())),
            "goals": sum(row["success"] for row in selected),
            "stranded": sum(row["outcome"] == "stranded" for row in selected),
            "newly_reached": len(newly_goal), "lost_goals": len(lost_goal),
            "newly_stranded": len(newly_stranded), "rescued_strandings": len(rescued_stranded),
            "newly_reached_cells": [cell(row) for row in newly_goal],
            "lost_goal_cells": [cell(row) for row in lost_goal],
            "newly_stranded_cells": [cell(row) for row in newly_stranded],
            "rescued_stranding_cells": [cell(row) for row in rescued_stranded],
            "gap9_exception": {name: focal[name] for name in
                               ("outcome", "success", "elapsed_ticks", "accepted_decisions", "energy")}})
    successful = [row for row in comparisons if row["gap9_exception"]["success"]]
    minimum = min((row["feature_count"] for row in successful), default=None)
    return {"comparisons": comparisons, "smallest_feature_count": minimum,
            "smallest_successful_variants": [row["policy"] for row in successful if row["feature_count"] == minimum],
            "all_successful_gap9_variants": [row["policy"] for row in successful],
            "reference": "preserved projector_look on the same cell",
            "scope": "Post-hoc finite-grid policy interventions; not a claim about arbitrary alternative deterministic rules."}


def write_raw(path, result, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps({"summary": result, "state": state}, separators=(",", ":"), allow_nan=False).encode()
    path.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))
    return {"path": str(path.relative_to(ROOT)), "sha256": sha(path),
            "uncompressed_sha256": hashlib.sha256(raw).hexdigest(), "bytes": path.stat().st_size}


def run_sweep(output, *, progress=None):
    frozen = require_freeze()
    rows = []
    old = json.loads((ROOT / "results/v016/navigation-v0.16-fee-gap.json").read_text())
    old_rows = {(r["decision_fee"], r["gap"], r["exception"]): r for r in old["rows"] if r["policy"] == "projector_look"}
    old_mismatches = []
    for fee in baseline.FEES:
        for gap in baseline.GAPS:
            for exception in (False, True):
                case = make_case(gap=gap, exception=exception, decision_fee=fee,
                                 case_id=f"fee{fee}_gap{gap}_{'exception' if exception else 'regular'}")
                for features in COMBINATIONS:
                    result, state = run_policy(case, features)
                    result.update(gap=gap, exception=exception, decision_fee=fee)
                    raw_path = output / "raw" / f"{case['id']}__{result['policy']}.json.gz"
                    if raw_path.exists():
                        raise ValueError("refuse to overwrite a retained variant rollout")
                    result["raw_record"] = write_raw(raw_path, result, state)
                    if not features:
                        old_row = old_rows[(fee, gap, exception)]
                        fields = ("outcome", "success", "elapsed_ticks", "accepted_decisions", "energy",
                                  "movement_cost", "decision_cost", "meal_gain", "meals", "ledger_residual")
                        differences = {field: [old_row.get(field), result.get(field)] for field in fields
                                       if old_row.get(field) != result.get(field)}
                        if differences:
                            old_mismatches.append({"fee": fee, "gap": gap, "exception": exception,
                                                   "differences": differences})
                    rows.append(result)
                if progress:
                    progress({"rollouts": len(rows), "fee_subunits": fee, "gap": gap, "exception": exception})
    return {"study": "navigation-v0.18-post-hoc-variants", "freeze": frozen,
            "population": "8 combinations x 6 fees x 8 gaps x 2 layouts = 768 deterministic rollouts",
            "new_live_episodes": 0, "fees_subunits": list(baseline.FEES), "gaps": list(baseline.GAPS),
            "gap9_exception_included_in_grid": True,
            "zero_switch_reproduction": {"cells": len(old_rows), "matched": not old_mismatches,
                                          "mismatches": old_mismatches},
            "all_energy_ledgers_reconcile": all(r["ledger_residual"] == 0 for r in rows),
            "all_submissions_accepted": all(r["rejected_submissions"] == 0 for r in rows),
            "rows": rows, **summary(rows)}
