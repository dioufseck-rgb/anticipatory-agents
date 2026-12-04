"""Post hoc descriptive audit of the 37 retained v0.15 decisions.

No controller runs here.  The manual codes below classify the *stated reason*
for the current batch endpoint, not an inferred motive.  Public certificates
and route-distance columns are independently reconstructed from the public
record available before execution.  Private food is never consulted.
"""
from __future__ import annotations

import copy
from collections import Counter, defaultdict
from statistics import mean

from anticipatory_agents.navigation_resource_planner import resolve_food
from studies.navigation_v015_evaluation import recovery_certificate


REASON_CLASSES = {
    "a": "Current batch ends at a stated sensing checkpoint for an untested predicted depot.",
    "b": "Another stated observation purpose: initial inspection, expenditure sampling, review, or staging for a later look.",
    "c": "No observation-linked reason stated for the current batch endpoint; includes goal-only truncation.",
}

# Direct, post hoc reading of all rationale and anticipation fields.  The exact
# supporting phrases are checked against the retained decision at build time.
# Mentioning a hypothetical future refutation alone is not an observation
# rationale for the current endpoint.  These are one analyst's descriptive
# codes, not blinded or inter-rater-validated measurements.
MANUAL_CODES = {
    "gap6_regular": [
        ("b", "this reveals the station at x=5 before committing to it", "initial_inspection"),
        ("c", "refill at the confirmed station before advancing", "confirmed_refill_and_progress"),
        ("a", "Advance only to the first position that senses station (11,1).", "predicted_depot_look"),
        ("c", "continue the still-feasible prepared route through its meal", "confirmed_refill_and_progress"),
        ("a", "Stop after three moves at (15,1), where that claim is sensed", "predicted_depot_look"),
        ("c", "the lower corridor needs the same eight moves", "observed_route_improvement"),
        ("c", "Seven plain moves cost 700 plus 40", "observed_goal_progress"),
        ("c", "The prepared final three east moves need only 320", "goal_completion"),
    ],
    "gap6_exception": [
        ("b", "inspect the first station from a returnable distance while sampling rough-terrain expenditure", "initial_inspection"),
        ("c", "Execute four commands to consume the confirmed depot at [5,1] and advance one cell", "confirmed_refill_and_progress"),
        ("a", "Continue the installed route only three commands to [9,1], where the exact radius-two sensor tests the projected depot at [11,1].", "predicted_depot_look"),
        ("c", "execute E,E,EAT,E on the existing route", "confirmed_refill_and_progress"),
        ("a", "defer the fourth eastward command until the exact sensor determines whether [17,1] can support the prepared route", "predicted_depot_look"),
        ("c", "An observed-only goal route can descend to [15,3], refill, then traverse eight plain cells to the goal.", "observed_route_replacement"),
        ("c", "Seven remaining moves are plain and need no further food.", "observed_goal_progress"),
        ("c", "The goal is three plain moves away", "goal_completion"),
    ],
    "gap8_regular": [
        ("b", "Move four cells east to inspect the next station", "initial_inspection"),
        ("c", "Refill before the eight-cell eastward crossing", "confirmed_refill_and_progress"),
        ("a", "stopping at the vertical junction [11,1] where the radius-two sensor first tests projected food at [13,1]", "predicted_depot_look"),
        ("c", "Two eastward moves reach the confirmed depot", "confirmed_refill_and_progress"),
        ("b", "The next observation stop will be the [19,1] junction", "staging_for_later_look"),
        ("a", "Stop this batch after one eastward move at [19,1], the junction where both [21,1] and [19,3] become visible.", "predicted_depot_look"),
        ("c", "Food at [21,1] is now directly confirmed.", "confirmed_refill_and_progress"),
        ("b", "keeps the next batch available for a deliberate stop at [27,1]", "staging_for_later_look"),
        ("a", "Move only to [27,1] to test [29,1] and inspect [27,3]", "predicted_depot_look"),
        ("c", "prepare the remaining goal route in observed mode", "observed_goal_progress"),
        ("c", "execute the single remaining prepared south move to the public goal", "goal_completion"),
    ],
    "gap8_exception": [
        ("b", "advance three cells toward the next landmark while retaining enough reserve to retreat", "initial_inspection"),
        ("b", "advance only four commands before reviewing new observations", "generic_observation_review"),
        ("a", "where the exact sensor will test [13,1] before the route attempts its meal", "predicted_depot_look"),
        ("c", "execute the two approach moves, meal, and one rough departure", "confirmed_refill_and_progress"),
        ("b", "then inspect before choosing a batch that would cross the next projected depot", "staging_for_later_look"),
        ("a", "Use a one-command batch to reveal [21,1] from [19,1] before committing to its approach and EAT.", "predicted_depot_look"),
        ("c", "The replacement route descends twice, eats at [19,3], and moves east", "observed_refill_and_route_replacement"),
        ("b", "then review before crossing the sensor boundary of the tentative [27,3] depot", "staging_for_later_look"),
        ("c", "replace the prior meal location with an observed-mode route to the goal", "observed_route_replacement"),
        ("c", "The final route requires only two observed plain steps and no further meal.", "goal_completion"),
    ],
}


def depot_recovery_certificate(state, *, use_all_public_receipts=True, **kwargs):
    """v0.15 public Dijkstra certificate with the goal excluded as a refuge.

    The wrapper copies the public view and removes its goal target.  The
    underlying independent search then accepts only previously observed depots,
    including a final EAT, a new current-cycle fee, and future four-command
    cycle fees.  All original recordings and v0.15 functions stay unchanged.
    """
    public = {key: state[key] for key in (
        "observations", "map_models", "execution_models", "decision_fee",
        "batch_limit", "clock", "decision_index", "horizon", "max_cycles",
    ) if key in state}
    public["goal"] = None
    cutoff = kwargs["cutoff_sequence"]
    if use_all_public_receipts:
        # The public contract fixes each terrain's expenditure law.  Therefore
        # any prior successful receipt establishes its cost even when the
        # controller has not explicitly adopted it.  Materialize that inference
        # in an evaluator-only model after filtering every record to the public
        # prefix.  This does not revise the controller or the native recording.
        public["observations"] = [o for o in public["observations"] if o["sequence"] <= cutoff]
        public["map_models"] = [m for m in public["map_models"] if m["sequence"] <= cutoff]
        models = [m for m in public["execution_models"] if m["sequence"] <= cutoff]
        if models:
            model = copy.deepcopy(max(models, key=lambda m: m["sequence"]))
            model["id"] = "evaluator-public-costs-at-" + str(cutoff)
            model["sequence"] = cutoff + 1
            for terrain, bounds in model["bounds"].items():
                samples = [o for o in public["observations"]
                           if o.get("moved") is True and o.get("terrain") == terrain]
                values = {o["movement_cost"] for o in samples}
                if len(values) == 1:
                    value = next(iter(values))
                    if not bounds[0] <= value <= bounds[1]:
                        raise ValueError("Public expenditure receipt violates the fixed-law bounds")
                    model["upper_costs"][terrain] = value
                    model["costs"][terrain] = value
                    model["learned_terrains"] = sorted(set(model["learned_terrains"]) | {terrain})
                    model["evidence_ids"] = sorted(set(model["evidence_ids"]) | {o["id"] for o in samples})
                elif len(values) > 1:
                    raise ValueError("Public receipts contradict the fixed terrain-cost contract")
            public["execution_models"] = [model]
            kwargs = {**kwargs, "cutoff_sequence": cutoff + 1}
    result = recovery_certificate(public, **kwargs)
    result["cutoff_sequence"] = cutoff
    result["cost_evidence_basis"] = "all_prior_public_receipts" if use_all_public_receipts else "prior_adopted_model_only"
    result["destination_scope"] = "previously_observed_depot_only"
    if result.get("destination_kind") == "goal":
        raise AssertionError("Goal leaked into depot-only recovery")
    result["assumptions"] += [
        "The goal is excluded: this measures established refill recovery, not task completion.",
        ("Any prior successful receipt establishes its fixed terrain law, whether or not the controller adopted it."
         if use_all_public_receipts else "Only cost bounds adopted before this decision are used; same-cycle learning is excluded."),
    ]
    if use_all_public_receipts:
        result["bound_sources"] = {terrain: ("fixed_terrain_law_from_prior_public_receipt" if source == "adopted_fixed_terrain_law_from_prior_receipt" else source)
                                   for terrain, source in result["bound_sources"].items()}
    if result.get("required_energy") is None:
        result["reason"] = "No public route to a previously observed depot within the remaining limits."
    return result


def _prefix_cutoff(run, decision_index):
    """Last retained sequence before this decision, including pending receipts."""
    groups = ("observations", "model_history", "self_model_history", "plans", "forecast_history")
    seqs = [record.get("sequence", -1) for name in groups for record in run.get(name, [])
            if record.get("created_at_decision", -1) < decision_index]
    seqs += [event.get("sequence", -1) for event in run["events"]
             if event["decision_index"] < decision_index]
    return max(seqs, default=0)


def _known_food(run, cutoff):
    known = {}
    for observation in sorted(run["observations"], key=lambda x: x["sequence"]):
        if observation["sequence"] <= cutoff:
            known.update({(cell["x"], cell["y"]): cell["food"] for cell in observation["cells"]})
    return known


def _distance_columns(run, event, cutoff):
    """Use the installed prepared route/model after updates, before dispatch.

    The target is the first still-untested positive predicted depot encountered
    on the route at or after the prepared endpoint.  Along-route distance counts
    movement edges only, excluding EAT; Manhattan distance matches the sensor.
    Any within-batch encounter is separately retained so it cannot disappear
    behind an endpoint-only statistic.  No future disclosure is consulted.
    """
    dispatch = event.get("dispatch_forecast", [])
    if not dispatch:
        return {"prepared_endpoint": copy.deepcopy(event["before"]["position"]),
                "nearest_untested_predicted_depot": None, "distance_manhattan": None,
                "distance_route_moves": None, "distance_route_commands": None,
                "first_look_command_count": None, "ends_at_first_look": False,
                "untested_depots_inside_batch": []}
    plan = next(p for p in run["plans"] if p["id"] == dispatch[0]["plan_id"])
    model = next(m for m in run["model_history"] if m["id"] == dispatch[0]["map_model_id"])
    cursor = dispatch[0]["route_index"]
    requested = event["result"]["requested_commands"]
    endpoint_index = min(cursor + requested, len(plan["commands"]))
    endpoint = plan["world_path"][endpoint_index]
    known = _known_food(run, cutoff)
    candidates, inside = [], []
    encountered = set()
    for index in range(cursor, len(plan["world_path"])):
        cell = tuple(plan["world_path"][index])
        if cell in encountered or cell in known:
            continue
        claim = resolve_food(model, list(cell))
        if claim["status"] != "predicted" or claim["food"] is not True:
            continue
        encountered.add(cell)
        if index < endpoint_index:
            inside.append({"cell": list(cell), "route_index": index})
        else:
            candidates.append((index, cell))
    result = {"prepared_endpoint": copy.deepcopy(endpoint), "prepared_plan_id": plan["id"],
              "prepared_model_id": model["id"], "prepared_route_cursor": cursor,
              "prepared_endpoint_index": endpoint_index,
              "nearest_untested_predicted_depot": None, "distance_manhattan": None,
              "distance_route_moves": None, "distance_route_commands": None,
              "first_look_command_count": None, "ends_at_first_look": False,
              "untested_depots_inside_batch": inside}
    if not candidates:
        return result
    index, cell = candidates[0]
    radius = run.get("public_rules", {}).get("sensor_radius", 2)
    first_look = next((j - cursor for j in range(cursor, index + 1)
                       if sum(abs(a - b) for a, b in zip(plan["world_path"][j], cell)) <= radius), None)
    result.update({"nearest_untested_predicted_depot": list(cell),
                   "distance_manhattan": sum(abs(a - b) for a, b in zip(endpoint, cell)),
                   "distance_route_moves": sum(command != "EAT" for command in plan["commands"][endpoint_index:index]),
                   "distance_route_commands": index - endpoint_index,
                   "first_look_command_count": first_look,
                   "ends_at_first_look": first_look == endpoint_index - cursor})
    return result


def audit_run(run, public_rules):
    condition = run["condition"]
    codes = MANUAL_CODES[condition]
    if len(codes) != len(run["events"]):
        raise ValueError("Manual reason-code population differs")
    state = {**public_rules, "observations": run["observations"],
             "map_models": run["model_history"], "execution_models": run["self_model_history"]}
    rows = []
    for ordinal, event in enumerate(run["events"]):
        decision, before = event["decision"], event["before"]
        index = event["decision_index"]
        code, phrase, purpose = codes[ordinal]
        fields = {"rationale": decision["rationale"], **decision["anticipation"]}
        matches = [key for key, value in fields.items() if phrase in value]
        if not matches:
            raise ValueError(f"Manual quotation does not match retained text: {condition}/{index}")
        cutoff = _prefix_cutoff(run, index)
        recovery = depot_recovery_certificate(
            state, position=before["position"], energy=before["energy"], cutoff_sequence=cutoff,
            status=before["status"], tick=before["tick"], completed_cycles=index)
        owned_recovery = depot_recovery_certificate(
            state, use_all_public_receipts=False,
            position=before["position"], energy=before["energy"], cutoff_sequence=cutoff,
            status=before["status"], tick=before["tick"], completed_cycles=index)
        requested, executed = event["result"]["requested_commands"], event["result"]["executed_commands"]
        row = {"episode": condition, "decision_index": index, "tick": before["tick"],
               "position": copy.deepcopy(before["position"]), "reserve": before["energy"],
               "requested_commands": requested, "executed_commands": executed,
               "short_request": requested < public_rules["batch_limit"],
               "request_exceeds_prepared_tail": requested > len(event.get("dispatch_forecast", [])),
               "predecision_public_cutoff_sequence": cutoff,
               "established_recovery_margin_at_start": recovery["reserve_margin"],
               "established_recovery": recovery,
               "owned_model_recovery_margin_at_start": owned_recovery["reserve_margin"],
               "owned_model_recovery": owned_recovery,
               "reason_class": code, "reason_purpose": purpose,
               "supporting_phrase": phrase, "supporting_field": matches[0],
               "rationale": decision["rationale"], "anticipation": copy.deepcopy(decision["anticipation"]),
               "source": {"session": run["session"], "event_decision_index": index,
                          "evidence_json_pointer": f"/runs/{list(MANUAL_CODES).index(condition)}/events/{ordinal}/decision"},
               **_distance_columns({**run, "public_rules": public_rules}, event, cutoff)}
        rows.append(row)
    return rows


def summarize(rows):
    short = [r for r in rows if r["short_request"]]
    with_target = [r for r in rows if r["nearest_untested_predicted_depot"] is not None]
    grouped = defaultdict(list)
    for row in with_target:
        grouped[row["distance_manhattan"]].append(row)
    looks = [r for r in rows if r["reason_class"] == "a"]
    return {
        "decisions": len(rows), "episodes": len({r["episode"] for r in rows}),
        "short_requests": len(short), "reason_classes_all": dict(sorted(Counter(r["reason_class"] for r in rows).items())),
        "reason_classes_short": dict(sorted(Counter(r["reason_class"] for r in short).items())),
        "requested_equals_executed": all(r["requested_commands"] == r["executed_commands"] for r in rows),
        "short_goal_completions": sum(r["reason_purpose"] == "goal_completion" for r in short),
        "short_initial_inspections": sum(r["reason_purpose"] == "initial_inspection" for r in short),
        "planned_prediction_looks": len(looks),
        "planned_looks_ending_at_first_sensor_cell": sum(r["ends_at_first_look"] for r in looks),
        "planned_looks_with_negative_start_margin": sum(r["established_recovery_margin_at_start"] < 0 for r in looks),
        "planned_looks_by_episode": dict(sorted(Counter(r["episode"] for r in looks).items())),
        "distance_groups": [{"distance_manhattan": d, "decisions": len(group),
                             "requested_lengths": [r["requested_commands"] for r in group],
                             "mean_requested": mean(r["requested_commands"] for r in group),
                             "short_requests": sum(r["short_request"] for r in group),
                             "negative_start_margins": sum(r["established_recovery_margin_at_start"] < 0 for r in group)}
                            for d, group in sorted(grouped.items())],
        "scope": "Post hoc, descriptive, one analyst's transparent coding. Within-episode decisions are dependent; no inferential p-values or population calibration claims.",
    }
