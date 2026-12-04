"""Declared controls for the navigation experiment.

The three ordinary controllers make choices from the public packet only. They
all use the runtime's paid actions and the same A* implementation as the LLM.
The current-state and hindsight controls are explicitly privileged references.
No controller selects a rule by case name, change time, or scenario label.
"""

from __future__ import annotations

from collections import deque
import copy

from . import navigation_agent as agent
from .navigation_cases import validate_case
from .navigation_world import DIRECTIONS, actual_grid, actual_rotation, direction_delta, move, rotate_direction


STRATEGIES = ("fixed_models_replan", "map_repair_only", "joint_adaptive",
              "current_state_reference", "hindsight_optimal")
LABELS = {
    "fixed_models_replan": "Fixed models, explicit replanning",
    "map_repair_only": "Scan and repair the map only",
    "joint_adaptive": "Joint adaptive rule with paid diagnostics",
    "current_state_reference": "Privileged current-state reference",
    "hindsight_optimal": "Privileged future-aware shortest-arrival reference",
}
INFORMATION_SCOPES = {
    "fixed_models_replan": "Public initial models, exact position, goal, installed route and movement receipts. No true occupancy or actuator mapping; no scans or probes.",
    "map_repair_only": "Public initial models, exact position, goal, installed route, movement receipts and paid local scans. Only scanned occupancy can change; execution belief remains zero rotation.",
    "joint_adaptive": "Public initial models, exact position, goal, installed route, movement receipts, paid local scans and paid probes. Endpoint hypotheses use the owned map only; no private case fields or future information.",
    "current_state_reference": "Privileged free access to complete actual occupancy and actuator rotation at every current boundary. No future information. Model revision and plan budgets still apply.",
    "hindsight_optimal": "Privileged complete future occupancy and actuator schedule. Time-expanded BFS chooses the globally earliest arrival within the horizon, followed by separate physical replay. Not an ordinary controller or a matched-computation baseline.",
}

ASSUMPTIONS = {
    "fixed_models_replan": ["Initial models stay fixed; a route mismatch triggers another plan from the observed pose."],
    "map_repair_only": ["Exact world-coordinate localization and local scans are reliable.",
                        "The command mapping is held at zero rotation even after contrary movement evidence."],
    "joint_adaptive": [
        "Exact world-coordinate localization and local scans are reliable.",
        "One successful cardinal displacement identifies the current member of the four-rotation family.",
        "A fresh scan is used to interpret a preceding stationary failure; this assumes local occupancy remains stable between that failure and scan. Inconsistent evidence resets the candidate family and is logged.",
        "Unscanned cells retain the owned map's current assumptions. Probe predictions use that owned map, never physical truth.",
        "A new discrepancy starts a new candidate family; pre-change successes are not permanent constraints.",
        "If the present rotation remains compatible with a failed move after map repair, retain it. Otherwise maximize distinct predicted probe endpoints; ties use N,E,S,W.",
        "An ambiguous family never authorizes an arbitrary rotation change. No model or route repair bypasses a depleted budget.",
    ],
    "current_state_reference": ["Free current-state reads are privileged and are not diagnostic actions.",
                      "Privileged facts are submitted as provisional model proposals with empty public evidence citations; explicit replanning is still required."],
    "hindsight_optimal": ["Every move or WAIT costs one tick; goal arrival ends the episode.",
                          "The search state is (position, tick). Neighbor order is N,E,S,W,WAIT, with first-discovered equal-time parents retained.",
                          "Search transitions use cached future truth; physical replay calls the world separately and checks every endpoint."],
}


def _done(state):
    return state["success"] or state["clock"] >= state["horizon"]


def _act(state, action, rationale, **fields):
    request = agent.packet(state)
    decision = {"packet_id": request["packet_id"], "action": action,
                "rationale": rationale, **fields}
    return agent.apply_decision(state, decision)[0]


def _route_problem(request):
    plan = request["installed_route"]
    index = plan["route_cursor"]
    return plan["exhausted"] or request["position"] != plan["world_path"][index]


def _changes(grid, cells):
    return [copy.deepcopy(cell) for cell in cells
            if (grid[cell["y"]][cell["x"]] == "#") != cell["blocked"]]


def _endpoint(grid, position, command, turns):
    dx, dy = direction_delta(rotate_direction(command, turns))
    x, y = position[0] + dx, position[1] + dy
    if 0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x] == ".":
        return [x, y]
    return list(position)


def _rotation_from_displacement(observation):
    delta = tuple(b - a for a, b in zip(observation["from"], observation["to"]))
    direction = next((d for d in DIRECTIONS if direction_delta(d) == delta), None)
    if observation["command"] not in DIRECTIONS or direction is None:
        return None
    return (DIRECTIONS.index(direction) - DIRECTIONS.index(observation["command"])) % 4


def _compatible(grid, observation, candidates, work):
    result = []
    for turns in candidates:
        work["candidate_endpoint_predictions"] += 1
        if _endpoint(grid, observation["from"], observation["command"], turns) == observation["to"]:
            result.append(turns)
    return result


def _probe_choice(grid, position, candidates, work):
    alternatives = []
    for command in DIRECTIONS:
        predictions = []
        for turns in candidates:
            work["candidate_endpoint_predictions"] += 1
            predictions.append({"quarter_turns": turns,
                                "position": _endpoint(grid, position, command, turns)})
        alternatives.append({"command": command, "predicted_endpoints": predictions,
                             "distinct_endpoints": len({tuple(p["position"]) for p in predictions})})
    # max returns the first item on a tie, preserving the declared N,E,S,W order.
    chosen = max(alternatives, key=lambda a: a["distinct_endpoints"])
    return chosen, alternatives


def _scan_and_repair(state, log):
    request = agent.packet(state)
    if not request["diagnostics_remaining"] or not request["model_revisions_remaining"]:
        return state, None
    state = _act(state, "scan_map", "Measure local occupancy after a route discrepancy.")
    scan = state["scans"][-1]
    changes = _changes(agent.current_map_model(state)["grid"], scan["cells"])
    log.append({"kind": "scan_received", "tick": state["clock"], "scan_id": scan["id"],
                "position": copy.deepcopy(scan["position"]), "scanned_changes": copy.deepcopy(changes)})
    if changes and not _done(state):
        state = _act(state, "revise_models", "Adopt only occupancy facts returned by this local scan.",
                     map_changes=changes, confidence="supported", evidence_ids=[scan["id"]])
    return state, scan


def _joint_repair(state, trigger, log, work):
    request = agent.packet(state)
    if not request["model_revisions_remaining"]:
        log.append({"kind": "revision_budget_exhausted", "tick": request["tick"]})
        return state
    # A successful displacement directly distinguishes the four rotations.
    inferred = _rotation_from_displacement(trigger) if trigger else None
    if inferred is not None:
        log.append({"kind": "rotation_from_displacement", "tick": request["tick"],
                    "evidence_id": trigger["id"], "candidates": [inferred]})
        if inferred != request["owned_execution_model"]["quarter_turns"]:
            state = _act(state, "revise_models", "Infer the command rotation from an observed cardinal displacement.",
                         quarter_turns=inferred, confidence="supported", evidence_ids=[trigger["id"]])
        return state

    state, scan = _scan_and_repair(state, log)
    if _done(state) or scan is None or not trigger or trigger["command"] not in DIRECTIONS:
        return state
    request = agent.packet(state)
    grid = request["owned_map_model"]["grid"]
    current_turns = request["owned_execution_model"]["quarter_turns"]
    candidates = _compatible(grid, trigger, list(range(4)), work)
    evidence = [trigger["id"], scan["id"]]
    log.append({"kind": "candidate_reset", "tick": request["tick"],
                "previous_quarter_turns": current_turns, "initial_candidates": list(range(4)),
                "compatible_candidates": candidates[:], "evidence_ids": evidence[:]})
    if current_turns in candidates:
        log.append({"kind": "retain_current_rotation", "tick": request["tick"],
                    "quarter_turns": current_turns, "candidates": candidates[:],
                    "reason": "The observed stationary result is compatible with this rotation under the owned, locally scanned map."})
        return state
    if not candidates:
        candidates = list(range(4))
        log.append({"kind": "inconsistent_evidence_reset", "tick": request["tick"],
                    "candidates": candidates[:], "reason": "The preceding receipt and current owned map have no compatible rotation."})

    while len(candidates) > 1 and not _done(state):
        request = agent.packet(state)
        if not request["diagnostics_remaining"] or not request["model_revisions_remaining"]:
            break
        grid = request["owned_map_model"]["grid"]
        chosen, alternatives = _probe_choice(grid, request["position"], candidates, work)
        if chosen["distinct_endpoints"] <= 1:
            log.append({"kind": "no_informative_probe", "tick": request["tick"],
                        "candidates": candidates[:], "alternatives": alternatives})
            break
        state = _act(state, "probe_move", "Choose the cardinal probe with the most distinct predicted endpoints across compatible rotations; ties use N,E,S,W.",
                     command=chosen["command"])
        observation = state["observations"][-1]
        before = candidates[:]
        inferred = _rotation_from_displacement(observation)
        candidates = ([inferred] if inferred is not None
                      else _compatible(grid, observation, candidates, work))
        evidence.append(observation["id"])
        log.append({"kind": "probe_result", "tick": state["clock"],
                    "evidence_id": observation["id"], "candidates_before": before,
                    "alternatives": alternatives, "selected_command": chosen["command"],
                    "observed_position": copy.deepcopy(observation["to"]),
                    "candidates_after": candidates[:]})
        if not candidates:
            candidates = list(range(4))
            log.append({"kind": "inconsistent_evidence_reset", "tick": state["clock"],
                        "candidates": candidates[:], "reason": "A new probe contradicted the current candidate family."})

    if _done(state):
        return state
    request = agent.packet(state)
    if len(candidates) == 1 and request["model_revisions_remaining"]:
        if candidates[0] != request["owned_execution_model"]["quarter_turns"]:
            state = _act(state, "revise_models", "Select the unique rotation compatible with the new scan and movement evidence.",
                         quarter_turns=candidates[0], confidence="supported", evidence_ids=evidence)
    else:
        log.append({"kind": "rotation_unresolved", "tick": request["tick"],
                    "candidates": candidates[:], "retained_quarter_turns": request["owned_execution_model"]["quarter_turns"]})
    return state


def _empty_work():
    return {"llm_calls": 0, "candidate_endpoint_predictions": 0,
            "current_state_information_reads": 0, "future_grid_reads": 0,
            "future_rotation_reads": 0, "bfs_expanded_nodes": 0,
            "bfs_generated_nodes": 0, "search_transition_evaluations": 0,
            "independent_replay_steps": 0}


def _record(strategy, result, episode, work, log, budgets):
    work.update({"planner_invocations": result["plan_installations"],
                 "planner_expanded_nodes": result["planner_expanded_nodes"],
                 "planner_generated_nodes": result["planner_generated_nodes"],
                 "diagnostics_used": result["diagnostics_used"],
                 "map_scans": result["map_scans"], "probes": result["probes"],
                 "model_revision_operations": result["model_revision_operations"]})
    return {"strategy": strategy, "label": LABELS[strategy], "summary": result,
            "episode": episode, "workcounts": work,
            "information_scope": INFORMATION_SCOPES[strategy],
            "algorithm_assumptions": copy.deepcopy(ASSUMPTIONS[strategy]),
            "controller_log": log, "budgets": budgets}


def _run_ordinary(case, strategy, *, diagnostic_budget, plan_budget, revision_budget):
    state = agent.new_state(case, agent_id=f"baseline-{strategy}",
                            diagnostic_budget=diagnostic_budget,
                            plan_budget=plan_budget, revision_budget=revision_budget)
    log, work = [], _empty_work()
    trigger = None
    while not _done(state):
        request = agent.packet(state)
        if _route_problem(request) and request["plan_installations_remaining"]:
            log.append({"kind": "route_discrepancy", "tick": request["tick"],
                        "position": copy.deepcopy(request["position"]),
                        "evidence_id": trigger["id"] if trigger else None,
                        "exhausted": request["installed_route"]["exhausted"]})
            if strategy == "map_repair_only":
                state, _ = _scan_and_repair(state, log)
            elif strategy == "joint_adaptive":
                state = _joint_repair(state, trigger, log, work)
            if not _done(state):
                state = _act(state, "replan", "Install a replacement route explicitly from the current observed pose and owned models.")
        if not _done(state):
            state = _act(state, "advance", "Execute one installed route item, then compare observed and predicted pose.", steps=1)
            trigger = state["observations"][-1]
    result = agent.summary(state, evaluator=True)
    budgets = {"diagnostics": diagnostic_budget, "plan_installations": plan_budget,
               "model_revision_operations": revision_budget}
    return _record(strategy, result, agent.public_episode(state), work, log, budgets)


def _run_current_state(case, *, diagnostic_budget, plan_budget, revision_budget):
    state = agent.new_state(case, agent_id="baseline-current-state",
                            diagnostic_budget=diagnostic_budget,
                            plan_budget=plan_budget, revision_budget=revision_budget)
    log, work = [], _empty_work()
    while not _done(state):
        request = agent.packet(state)
        grid = actual_grid(case, request["tick"])
        turns = actual_rotation(case, request["tick"])
        work["current_state_information_reads"] += 1
        changes = _changes(request["owned_map_model"]["grid"],
                           [{"x": x, "y": y, "blocked": cell == "#"}
                            for y, row in enumerate(grid) for x, cell in enumerate(row)])
        rotation_changed = turns != request["owned_execution_model"]["quarter_turns"]
        fields = {}
        if changes:
            fields["map_changes"] = changes
        if rotation_changed:
            fields["quarter_turns"] = turns
        log.append({"kind": "privileged_current_read", "tick": request["tick"],
                    "map_changes": copy.deepcopy(changes), "quarter_turns": turns,
                    "charged_diagnostics": 0})
        revised = False
        if fields and request["model_revisions_remaining"] and request["plan_installations_remaining"]:
            state = _act(state, "revise_models", "Install privileged current-state facts; these free reads are not public evidence.",
                         confidence="provisional", evidence_ids=[], **fields)
            revised = True
        request = agent.packet(state)
        if (revised or _route_problem(request)) and request["plan_installations_remaining"]:
            state = _act(state, "replan", "Explicitly plan from the current pose after a privileged current-state update or route discrepancy.")
        state = _act(state, "advance", "Execute one route item before the next free current-state read.", steps=1)
    result = agent.summary(state, evaluator=True)
    budgets = {"diagnostics": diagnostic_budget, "plan_installations": plan_budget,
               "model_revision_operations": revision_budget}
    return _record("current_state_reference", result, agent.public_episode(state), work, log, budgets)


def _run_hindsight(case):
    case = validate_case(case)
    horizon, goal = case["horizon"], tuple(case["goal"])
    grids = [actual_grid(case, tick) for tick in range(horizon + 1)]
    rotations = [actual_rotation(case, tick) for tick in range(horizon)]
    work = _empty_work()
    work.update({"future_grid_reads": len(grids), "future_rotation_reads": len(rotations)})
    start = (*case["start"], 0)
    pending, parents = deque([start]), {start: None}
    found = None
    work["bfs_generated_nodes"] = 1
    while pending:
        node = pending.popleft()
        x, y, tick = node
        work["bfs_expanded_nodes"] += 1
        if (x, y) == goal:
            found = node
            break
        if tick == horizon:
            continue
        for command in (*DIRECTIONS, "WAIT"):
            work["search_transition_evaluations"] += 1
            target = _endpoint(grids[tick], [x, y], command, rotations[tick])
            nx, ny = target
            # A state must still be physically occupiable at its next boundary.
            # The declared benchmark's changing cell cannot be occupied when it closes.
            if grids[tick + 1][ny][nx] == "#":
                continue
            child = (nx, ny, tick + 1)
            if child not in parents:
                parents[child] = (node, command)
                pending.append(child)
                work["bfs_generated_nodes"] += 1
    commands, world_path = [], []
    cursor = found
    while cursor is not None:
        world_path.append(list(cursor[:2]))
        parent = parents[cursor]
        if parent is None:
            break
        cursor, command = parent
        commands.append(command)
    commands.reverse()
    world_path.reverse()
    if found is None:
        commands = ["WAIT"] * horizon
        world_path = [case["start"][:] for _ in range(horizon + 1)]
    position, observations = case["start"][:], []
    arrival = None
    for tick, command in enumerate(commands):
        receipt = move(case, position, command, tick)
        work["independent_replay_steps"] += 1
        if receipt["to"] != world_path[tick + 1]:
            raise AssertionError("hindsight search and independent world replay disagree")
        observation = {k: copy.deepcopy(receipt[k]) for k in ("tick", "command", "from", "to", "moved")}
        observation.update({"id": f"observation-{tick:03d}", "returned_at_tick": tick + 1,
                            "source": "hindsight_route" if found else "hindsight_unreachable_wait",
                            "plan_id": "hindsight-plan-000", "route_index": tick,
                            "planned_from": world_path[tick][:], "planned_to": world_path[tick + 1][:]})
        observations.append(observation)
        position = receipt["to"][:]
        if position == case["goal"]:
            arrival = tick + 1
            break
    success, elapsed = arrival is not None, len(observations)
    result = {"completed": success or elapsed == horizon, "success": success,
              "elapsed_ticks": elapsed, "arrival_tick": arrival, "time_limit": horizon,
              "final_position": position, "goal": case["goal"][:],
              "successful_moves": sum(o["moved"] for o in observations),
              "failed_moves": sum(o["command"] in DIRECTIONS and not o["moved"] for o in observations),
              "idle_ticks": sum(o["command"] == "WAIT" for o in observations),
              "route_exhausted_ticks": 0, "map_scans": 0, "probes": 0, "diagnostics_used": 0,
              "plan_installations": 1, "model_revision_operations": 0,
              "planner_expanded_nodes": work["bfs_expanded_nodes"],
              "planner_generated_nodes": work["bfs_generated_nodes"],
              "map_model_changes": 0, "execution_model_changes": 0,
              "final_map_belief": None, "final_execution_belief": None,
              "accepted_decisions": 0, "invalid_decisions": 0, "predictions_submitted": 0,
              "score_vector": [0 if success else 1, elapsed],
              "case_id": case["id"], "layout": case["layout"], "scenario": case["scenario"],
              "final_map_wrong_cells": None, "final_execution_model_correct": None,
              "outcome_predictions": [], "prediction_check_statuses": {},
              "optimal_arrival_tick": found[2] if found else None,
              "independent_replay_matched": True}
    plan = {"id": "hindsight-plan-000", "created_at_tick": 0,
            "planner": "time_expanded_bfs", "status": "route" if found else "no_route",
            "start_position": case["start"][:], "goal": case["goal"][:],
            "commands": commands, "world_path": world_path,
            "predicted_positions": world_path[1:],
            "route_length": len(commands) if found else None,
            "expanded_nodes": work["bfs_expanded_nodes"],
            "generated_nodes": work["bfs_generated_nodes"],
            "dependencies": {"information_scope": "complete future world and actuator schedule"}}
    episode = {"schema": "navigation-hindsight-reference-v0.7", "agent_id": "baseline-hindsight-optimal",
               "start": case["start"][:], "goal": case["goal"][:],
               "map_models": [], "execution_models": [], "plans": [plan],
               "observations": observations, "scans": [], "predictions": [],
               "events": [], "invalid_decisions": [], "summary": copy.deepcopy(result)}
    log = [{"kind": "time_expanded_search", "search_status": "found" if found else "unreachable_within_horizon",
            "optimal_arrival_tick": found[2] if found else None,
            "command_order": [*DIRECTIONS, "WAIT"], "independent_replay_matched": True}]
    return _record("hindsight_optimal", result, episode, work, log,
                   {"diagnostics": None, "plan_installations": None,
                    "model_revision_operations": None,
                    "scope": "Single future-aware search; not matched to ordinary computation budgets."})


def run_baseline(case, strategy, *, diagnostic_budget=4, plan_budget=6, revision_budget=8):
    """Run one declared control; optional lower budgets support synthetic tests."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown navigation baseline: {strategy!r}")
    if strategy == "hindsight_optimal":
        return _run_hindsight(case)
    budgets = {"diagnostic_budget": diagnostic_budget, "plan_budget": plan_budget,
               "revision_budget": revision_budget}
    if strategy == "current_state_reference":
        return _run_current_state(case, **budgets)
    return _run_ordinary(case, strategy, **budgets)


def run_baselines(case):
    """Return all five controls in the frozen declaration order."""
    return [run_baseline(case, strategy) for strategy in STRATEGIES]
