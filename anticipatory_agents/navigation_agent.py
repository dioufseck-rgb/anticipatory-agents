"""A pathfinding agent with owned maps, execution beliefs and persistent routes.

The numerical planner receives models, not raw physical evidence. Scanning
does not edit a map. Revising a model does not replace an installed command
sequence. Ordinary observations do not reveal a blocked attempt's true target.
"""

from __future__ import annotations

import copy

from . import kernel
from .kernel import canonical, digest
from .navigation_cases import get_case, validate_case
from .navigation_world import DIRECTIONS, move, local_scan, actual_grid, actual_rotation
from .navigation_planner import plan_route


MODEL_SLOTS = {
    "environment": kernel.ModelSlot('map_models', 'active_map_model_id', 'map_belief'),
    "execution": kernel.ModelSlot('execution_models', 'active_execution_model_id', 'execution_belief'),
}


def _integer(value, name, low, high):
    return kernel.integer(value, name, low, high, interval_style=False)


def _text(value, name):
    return kernel.nonempty_text(value, name)


def _memory(state, kind, **fields):
    kernel.append_memory(state, kind, clock_key='clock', timestamp_key='tick', **fields)


def current_map_model(state):
    return kernel.current_model(state, MODEL_SLOTS["environment"])


def current_execution_model(state):
    return kernel.current_model(state, MODEL_SLOTS["execution"])


def installed_plan(state):
    return kernel.current_record(state, "plans", "active_plan_id")


def _install_plan(state, *, author="controller", reason="Install a route from the current owned models."):
    if state["success"] or state["clock"] >= state["horizon"]:
        raise ValueError("episode has ended")
    kernel.require_budget(state, "plan")
    terrain, execution = current_map_model(state), current_execution_model(state)
    plan = plan_route(terrain["grid"], state["position"], state["goal"],
                      quarter_turns=execution["quarter_turns"])
    plan.update({"id": f"plan-{len(state['plans']):03d}", "created_at_tick": state["clock"],
                 "author": author, "reason": reason,
                 "start_position": copy.deepcopy(state["position"]), "goal": copy.deepcopy(state["goal"]),
                 "dependencies": {"map_model_id": terrain["id"], "map_hash": terrain["map_hash"],
                                  "execution_model_id": execution["id"],
                                  "quarter_turns": execution["quarter_turns"]},
                 "predicted_arrival_tick": state["clock"] + plan["route_length"]
                    if plan["route_length"] is not None else None})
    plan["artifact_hash"] = digest(plan)
    kernel.install_plan_artifact(state, plan, reset_cursor=True)
    state["planner_expanded_nodes"] += plan["expanded_nodes"]
    state["planner_generated_nodes"] += plan["generated_nodes"]
    _memory(state, "route_installed", plan_id=plan["id"], status=plan["status"], dependencies=plan["dependencies"])
    return copy.deepcopy(plan)


def new_state(case=None, *, layout="A", scenario="clean", agent_id="navigation-agent",
              diagnostic_budget=4, plan_budget=6, revision_budget=8):
    case = validate_case(get_case(layout, scenario) if case is None else case)
    _text(agent_id, "agent_id")
    _integer(diagnostic_budget, "diagnostic_budget", 0, 4)
    _integer(plan_budget, "plan_budget", 1, 100)
    _integer(revision_budget, "revision_budget", 0, 100)
    terrain = {"id": "map-000", "grid": copy.deepcopy(case["grid"]),
               "map_hash": digest(case["grid"]), "created_at_tick": 0, "author": "supplied setup"}
    execution = {"id": "execution-000", "quarter_turns": 0,
                 "created_at_tick": 0, "author": "supplied setup"}
    state = {"schema": "navigation-agent-v0.7", "agent_id": agent_id, "case": case,
             "clock": 0, "horizon": case["horizon"], "start": copy.deepcopy(case["start"]),
             "position": copy.deepcopy(case["start"]), "goal": copy.deepcopy(case["goal"]),
             "success": False, "arrival_tick": None, "map_models": [terrain],
             "execution_models": [execution], "active_map_model_id": terrain["id"],
             "active_execution_model_id": execution["id"],
             "map_belief": {"model_id": terrain["id"], "confidence": "provisional", "evidence_ids": ["setup-000"],
                            "reason": "Supplied working map; ongoing accuracy is an assumption."},
             "execution_belief": {"model_id": execution["id"], "confidence": "provisional", "evidence_ids": ["setup-000"],
                                  "reason": "Supplied command mapping; continued validity is an assumption."},
             "plans": [], "active_plan_id": None, "route_cursor": 0,
             "plan_budget": plan_budget, "plan_used": 0, "planner_expanded_nodes": 0, "planner_generated_nodes": 0,
             "diagnostic_budget": diagnostic_budget, "diagnostic_used": 0,
             "revision_budget": revision_budget, "revision_used": 0,
             "observations": [], "physical_history": [], "scans": [], "predictions": [],
             "events": [], "memory": [], "invalid_decisions": [], "decision_index": 0}
    _memory(state, "setup", evidence_id="setup-000", description="Supplied map and unrotated command assumption; neither is a certificate of future validity.")
    _install_plan(state, author="supplied setup", reason="Common initial route from the supplied map and execution model.")
    return state


def contract():
    return {
        "mission": "Reach the public goal before the tick budget expires. Success takes priority, then earliest arrival. Failed attempts and diagnostics consume time. Model revisions and route installations have count budgets but no simulated time cost.",
        "coordinates": "Coordinates are [x,y], with east increasing x and south increasing y. Localization is exact. Map cells use '#' for blocked and '.' for free. The coordinate frame and position sensor remain reliable.",
        "movement": "One cardinal command moves at most one cell. The execution model maps command direction to world direction by quarter_turns clockwise rotations, 0..3. N,E,S,W is clockwise order. A blocked attempt leaves position unchanged; ordinary evidence does not reveal which cell was actually attempted. WAIT stays still.",
        "agent_boundary": "The LLM controller, map model, execution model, memory, planner and command adapter belong to the agent. Physical occupancy, location and goal form the environment. Its self-representation refers to these owned models and to this same agent.",
        "persistent_routes": "An installed route is a fixed command sequence with its original predicted positions and model dependencies. Every attempted route command consumes its item even if movement fails. Revised models do not change that sequence. A probe moves independently and consumes no route item. Replan explicitly from the current observed position when appropriate.",
        "planning": "A common deterministic A* planner uses ONLY the owned map, owned rotation, current position and goal. It does not read raw scans, movement receipts or true world state. Unit movement costs; Manhattan heuristic; N,E,S,W neighbor order with insertion-order ties. No path or a blocked start/goal belief is represented by an empty installed route, leaving correction possible.",
        "time": "advance executes 1..4 route items, one per tick. An exhausted route produces idle ticks. Any action stops immediately on reaching the goal; reaching it on the final permitted tick succeeds. A scan costs one tick then samples at its returned clock. A probe uses the command mapping and geometry at its starting clock and costs one tick. Diagnostics pause the installed route. LLM wall-clock latency is not simulation time.",
        "actions": {
            "advance": "Execute steps (integer 1..4) under the installed route, stopping at goal or timeout.",
            "scan_map": "Use one diagnostic and one tick; return the occupied cell and four adjacent in-bounds cells in world coordinates. Does not update the owned map.",
            "probe_move": "Use one diagnostic and one tick to try command N/E/S/W. Reports ordinary start/end evidence. Does not consume a route item or revise any model.",
            "revise_models": "Submit map_changes and/or quarter_turns with confidence and evidence_ids. Only owned beliefs/models change. Evidence is not automatically applied and no route is replaced.",
            "replan": "Install a replacement command route from the current owned models and current observed position. An empty no-path route also consumes an installation and replaces the previous route."},
        "decision_schema": {"required": ["packet_id", "action", "rationale"],
            "advance": {"steps": "integer 1..4"}, "probe_move": {"command": "N,E,S or W"},
            "revise_models": {"map_changes": "optional nonempty list of {x:int,y:int,blocked:bool}; unique cells",
                              "quarter_turns": "optional integer 0..3; one or both model fields required",
                              "confidence": "provisional, supported or uncertain",
                              "evidence_ids": "unique existing setup/observation/scan/plan IDs"},
            "anticipation": {"position_after_action": "optional [x,y] at the end of this time-advancing action",
                             "goal_by_tick": "optional future tick up to the time limit", "reason": "nonempty explanation; at least one prediction"}},
        "evidence": "A supported belief is your claim tied to existing evidence, not an evaluator correctness certificate. Scans are observations at their sampling time. A stationary failure can have more than one explanation. Do not treat an untested hypothesis as hidden ground truth. Prospective predictions are retained before action and evaluated separately.",
    }


def _evidence_ids(state):
    return kernel.evidence_ids(state, ('observations', 'scans', 'plans'))


def packet(state):
    if state["success"] or state["clock"] >= state["horizon"]:
        return {"done": True, "summary": summary(state)}
    plan = copy.deepcopy(installed_plan(state))
    plan["route_cursor"] = state["route_cursor"]
    plan["remaining_commands"] = plan["commands"][state["route_cursor"]:]
    plan["exhausted"] = state["route_cursor"] >= len(plan["commands"])
    self_id = f"{state['agent_id']}/self@{state['decision_index']}"
    result = {"done": False, "agent_id": state["agent_id"], "tick": state["clock"],
              "ticks_remaining": state["horizon"] - state["clock"], "time_limit": state["horizon"],
              "decision_index": state["decision_index"], "position": copy.deepcopy(state["position"]),
              "goal": copy.deepcopy(state["goal"]), "owned_map_model": copy.deepcopy(current_map_model(state)),
              "owned_execution_model": copy.deepcopy(current_execution_model(state)),
              "map_models": copy.deepcopy(state["map_models"]), "execution_models": copy.deepcopy(state["execution_models"]),
              "map_belief": copy.deepcopy(state["map_belief"]), "execution_belief": copy.deepcopy(state["execution_belief"]),
              "installed_route": plan, "recent_observations": copy.deepcopy(state["observations"][-12:]),
              "scans": copy.deepcopy(state["scans"]), "chronological_memory": copy.deepcopy(state["memory"]),
              "available_evidence_ids": sorted(_evidence_ids(state)),
              "diagnostics_remaining": state["diagnostic_budget"] - state["diagnostic_used"],
              "plan_installations_remaining": state["plan_budget"] - state["plan_used"],
              "model_revisions_remaining": state["revision_budget"] - state["revision_used"],
              "self_model": kernel.self_reference(state, {'environment_model': state['active_map_model_id'], 'execution_model': state['active_execution_model_id'], 'installed_route': state['active_plan_id'], 'memory': 'chronological_memory', 'controller': 'external LLM', 'actuation': 'owned command adapter'}, route_dependencies=copy.deepcopy(installed_plan(state)['dependencies']), scope='Finite ownership references, not evidence of conscious experience.'),
              "contract": contract()}
    result["packet_id"] = digest(result)
    return result


def _tick(state, command, source, consume_route=False):
    """Mutate detached state by one tick; return an explicit public allowlist."""
    if state["success"] or state["clock"] >= state["horizon"]:
        raise ValueError("episode has ended")
    plan, index = installed_plan(state), state["route_cursor"]
    physical = move(state["case"], state["position"], command, state["clock"])
    state["physical_history"].append(copy.deepcopy(physical))
    observation = {key: copy.deepcopy(physical[key]) for key in ("tick", "command", "from", "to", "moved")}
    observation.update({"id": f"observation-{len(state['observations']):03d}",
                        "returned_at_tick": state["clock"] + 1, "source": source,
                        "plan_id": plan["id"], "route_index": index if consume_route else None,
                        "planned_from": copy.deepcopy(plan["world_path"][index]) if consume_route else None,
                        "planned_to": copy.deepcopy(plan["predicted_positions"][index]) if consume_route else None})
    state["position"] = copy.deepcopy(physical["to"])
    state["clock"] += 1
    if consume_route:
        state["route_cursor"] += 1
    state["observations"].append(observation)
    if state["position"] == state["goal"]:
        state["success"], state["arrival_tick"] = True, state["clock"]
    return copy.deepcopy(observation)


def _advance_one(state):
    plan = installed_plan(state)
    index = state["route_cursor"]
    if index < len(plan["commands"]):
        return _tick(state, plan["commands"][index], "route", consume_route=True)
    return _tick(state, "WAIT", "route_exhausted")


def _map_model(state, changes):
    if not isinstance(changes, list) or not changes:
        raise ValueError("map_changes must be a nonempty list")
    rows = [list(row) for row in current_map_model(state)["grid"]]
    used = set()
    for change in changes:
        if not isinstance(change, dict) or set(change) != {"x", "y", "blocked"} or not isinstance(change["blocked"], bool):
            raise ValueError("each map change needs exactly x, y and Boolean blocked")
        x = _integer(change["x"], "map x", 0, len(rows[0]) - 1)
        y = _integer(change["y"], "map y", 0, len(rows) - 1)
        if (x, y) in used:
            raise ValueError("map changes must name unique cells")
        used.add((x, y))
        rows[y][x] = "#" if change["blocked"] else "."
    grid = ["".join(row) for row in rows]
    existing = kernel.find_model(state, MODEL_SLOTS["environment"], grid=grid)
    if existing:
        return existing
    model = {"id": f"map-{len(state['map_models']):03d}", "grid": grid, "map_hash": digest(grid),
             "created_at_tick": state["clock"], "author": "controller proposal"}
    model = kernel.register_model(state, MODEL_SLOTS["environment"], model)
    return model


def _execution_model(state, turns):
    _integer(turns, "quarter_turns", 0, 3)
    existing = kernel.find_model(state, MODEL_SLOTS["execution"], quarter_turns=turns)
    if existing:
        return existing
    model = {"id": f"execution-{len(state['execution_models']):03d}", "quarter_turns": turns,
             "created_at_tick": state["clock"], "author": "controller proposal"}
    model = kernel.register_model(state, MODEL_SLOTS["execution"], model)
    return model


def _record_prediction(state, value, action):
    if value is None:
        return
    if action not in ("advance", "scan_map", "probe_move") or not isinstance(value, dict):
        raise ValueError("anticipation requires a time-advancing action")
    if set(value) - {"position_after_action", "goal_by_tick", "reason"}:
        raise ValueError("unknown anticipation field")
    _text(value.get("reason"), "anticipation reason")
    if "position_after_action" not in value and "goal_by_tick" not in value:
        raise ValueError("anticipation requires at least one prediction")
    if "position_after_action" in value:
        position = value["position_after_action"]
        if not isinstance(position, list) or len(position) != 2:
            raise ValueError("position prediction must be [x,y]")
        grid = current_map_model(state)["grid"]
        _integer(position[0], "predicted x", 0, len(grid[0]) - 1)
        _integer(position[1], "predicted y", 0, len(grid) - 1)
    if "goal_by_tick" in value:
        _integer(value["goal_by_tick"], "goal_by_tick", state["clock"] + 1, state["horizon"])
    state["predictions"].append({"id": f"prediction-{len(state['predictions']):03d}",
        "created_at_tick": state["clock"], "created_at_decision": state["decision_index"],
        "map_model_id": state["active_map_model_id"], "execution_model_id": state["active_execution_model_id"],
        "plan_id": state["active_plan_id"], "prediction": copy.deepcopy(value)})


ACTION_FIELDS = {'advance': {'steps'}, 'scan_map': set(), 'probe_move': {'command'}, 'revise_models': {'map_changes', 'quarter_turns', 'confidence', 'evidence_ids'}, 'replan': set()}

DECISION_SCHEMA = kernel.DecisionSchema(
    ACTION_FIELDS, action_error="unknown action or misplaced decision field",
    fields_error="unknown action or misplaced decision field")


def _action_advance(new, decision):
    action = decision["action"]
    reason = decision["rationale"]
    steps = _integer(decision.get('steps'), 'steps', 1, 4)
    observations = []
    for _ in range(steps):
        if new['success'] or new['clock'] >= new['horizon']:
            break
        observations.append(_advance_one(new))
    result = {'action': action, 'observations': observations}
    return result


def _action_diagnostic(new, decision):
    action = decision["action"]
    reason = decision["rationale"]
    kernel.require_budget(new, "diagnostic")
    if action == 'probe_move' and decision.get('command') not in DIRECTIONS:
        raise ValueError('probe command must be N,E,S or W')
    kernel.spend_budget(new, "diagnostic")
    observation = _tick(new, 'WAIT' if action == 'scan_map' else decision['command'], action)
    result = {'action': action, 'observations': [observation]}
    if action == 'scan_map':
        scan = {'id': f"scan-{len(new['scans']):03d}", 'sampled_at_tick': new['clock'], 'returned_at_tick': new['clock'], 'position': copy.deepcopy(new['position']), 'cells': local_scan(new['case'], new['position'], new['clock'], radius=1)}
        new['scans'].append(scan)
        result['scan'] = copy.deepcopy(scan)
    return result


def _action_revise_models(new, decision):
    action = decision["action"]
    reason = decision["rationale"]
    kernel.require_budget(new, "revision")
    if 'map_changes' not in decision and 'quarter_turns' not in decision:
        raise ValueError('revise_models requires at least one model field')
    confidence = kernel.validate_confidence(decision.get("confidence"), error='unknown confidence')
    ids = kernel.validate_evidence(decision.get("evidence_ids"), _evidence_ids(new),
        require_nonempty=False, error='evidence_ids must be unique known evidence IDs')
    if confidence == 'supported' and (not ids):
        raise ValueError('supported belief requires an evidence citation')
    kernel.spend_budget(new, "revision")
    if 'map_changes' in decision:
        model = _map_model(new, decision['map_changes'])
        kernel.adopt_model(new, MODEL_SLOTS["environment"], model, belief={'model_id': model['id'], 'confidence': confidence, 'evidence_ids': copy.deepcopy(ids), 'reason': reason})
    if 'quarter_turns' in decision:
        model = _execution_model(new, decision['quarter_turns'])
        kernel.adopt_model(new, MODEL_SLOTS["execution"], model, belief={'model_id': model['id'], 'confidence': confidence, 'evidence_ids': copy.deepcopy(ids), 'reason': reason})
    result = {'action': action, 'map_belief': copy.deepcopy(new['map_belief']), 'execution_belief': copy.deepcopy(new['execution_belief']), 'installed_plan_id': new['active_plan_id']}
    return result


def _action_replan(new, decision):
    action = decision["action"]
    reason = decision["rationale"]
    result = {'action': action, 'plan': _install_plan(new, reason=reason)}
    return result


def _finalize_decision(new, state, decision, result, request):
    action = decision["action"]
    reason = decision["rationale"]
    before = {"tick": state["clock"], "position": copy.deepcopy(state["position"]),
              "map_model_id": state["active_map_model_id"], "execution_model_id": state["active_execution_model_id"],
              "plan_id": state["active_plan_id"], "route_cursor": state["route_cursor"]}
    _memory(new, "controller_decision", action=action, rationale=reason,
            result_reference=result.get("scan", {}).get("id") or result.get("plan", {}).get("id"))
    new["events"].append({"decision_index": new["decision_index"], "packet_id": request["packet_id"],
        "decision": copy.deepcopy(decision), "before": before,
        "after": {"tick": new["clock"], "position": copy.deepcopy(new["position"]),
                  "map_model_id": new["active_map_model_id"], "execution_model_id": new["active_execution_model_id"],
                  "plan_id": new["active_plan_id"], "route_cursor": new["route_cursor"]}, "result": copy.deepcopy(result)})


def apply_decision(state, decision):
    """Apply the common atomic lifecycle to this domain's registered actions."""
    return kernel.run_decision(state, decision, packet_fn=packet,
        schema=DECISION_SCHEMA, handlers={
            'advance': _action_advance,
            'scan_map': _action_diagnostic,
            'probe_move': _action_diagnostic,
            'revise_models': _action_revise_models,
            'replan': _action_replan},
        prepare=lambda working, chosen: _record_prediction(working, chosen.get("anticipation"), chosen["action"]),
        finalize=_finalize_decision)


def evaluate_predictions(state):
    records = []
    events = {e["decision_index"]: e for e in state["events"]}
    for prediction in state["predictions"]:
        value = prediction["prediction"]
        checks = []
        event = events[prediction["created_at_decision"]]
        if "position_after_action" in value:
            actual = event["after"]["position"]
            checks.append({"kind": "position", "predicted": value["position_after_action"], "actual": actual,
                           "checked_at_tick": event["after"]["tick"],
                           "status": "fulfilled" if actual == value["position_after_action"] else "contradicted"})
        if "goal_by_tick" in value:
            fulfilled = state["arrival_tick"] is not None and state["arrival_tick"] <= value["goal_by_tick"]
            resolved = fulfilled or state["clock"] >= value["goal_by_tick"]
            checks.append({"kind": "goal_arrival", "predicted_by_tick": value["goal_by_tick"],
                           "actual_arrival_tick": state["arrival_tick"],
                           "status": "fulfilled" if fulfilled else "contradicted" if resolved else "unresolved"})
        records.append({**copy.deepcopy(prediction), "checks": checks})
    return records


def summary(state, *, evaluator=False):
    observations = state["observations"]
    result = {"completed": state["success"] or state["clock"] >= state["horizon"],
              "success": state["success"], "elapsed_ticks": state["clock"], "arrival_tick": state["arrival_tick"],
              "time_limit": state["horizon"], "final_position": copy.deepcopy(state["position"]),
              "goal": copy.deepcopy(state["goal"]), "successful_moves": sum(o["moved"] for o in observations),
              "failed_moves": sum(o["command"] in DIRECTIONS and not o["moved"] for o in observations),
              "idle_ticks": sum(o["command"] == "WAIT" for o in observations),
              "route_exhausted_ticks": sum(o["source"] == "route_exhausted" for o in observations),
              "map_scans": len(state["scans"]), "probes": sum(o["source"] == "probe_move" for o in observations),
              "diagnostics_used": state["diagnostic_used"], "plan_installations": state["plan_used"],
              "model_revision_operations": state["revision_used"],
              "planner_expanded_nodes": state["planner_expanded_nodes"], "planner_generated_nodes": state["planner_generated_nodes"],
              "map_model_changes": sum(e["before"]["map_model_id"] != e["after"]["map_model_id"] for e in state["events"]),
              "execution_model_changes": sum(e["before"]["execution_model_id"] != e["after"]["execution_model_id"] for e in state["events"]),
              "final_map_belief": copy.deepcopy(state["map_belief"]), "final_execution_belief": copy.deepcopy(state["execution_belief"]),
              "accepted_decisions": len(state["events"]), "invalid_decisions": len(state["invalid_decisions"]),
              "predictions_submitted": len(state["predictions"])}
    result["score_vector"] = [0 if result["success"] else 1, state["clock"]]
    if evaluator:
        result["case_id"] = state["case"]["id"]
        result["layout"], result["scenario"] = state["case"]["layout"], state["case"]["scenario"]
        truth = actual_grid(state["case"], state["clock"])
        belief = current_map_model(state)["grid"]
        result["final_map_wrong_cells"] = sum(a != b for actual, assumed in zip(truth, belief) for a, b in zip(actual, assumed))
        result["final_execution_model_correct"] = current_execution_model(state)["quarter_turns"] == actual_rotation(state["case"], state["clock"])
        result["outcome_predictions"] = evaluate_predictions(state)
        counts = {}
        for prediction in result["outcome_predictions"]:
            for check in prediction["checks"]:
                counts[check["status"]] = counts.get(check["status"], 0) + 1
        result["prediction_check_statuses"] = counts
    return result


def public_episode(state):
    return {"schema": state["schema"], "agent_id": state["agent_id"], "start": copy.deepcopy(state["start"]),
            "goal": copy.deepcopy(state["goal"]), "map_models": copy.deepcopy(state["map_models"]),
            "execution_models": copy.deepcopy(state["execution_models"]), "plans": copy.deepcopy(state["plans"]),
            "observations": copy.deepcopy(state["observations"]), "scans": copy.deepcopy(state["scans"]),
            "predictions": copy.deepcopy(state["predictions"]), "events": copy.deepcopy(state["events"]),
            "invalid_decisions": copy.deepcopy(state["invalid_decisions"]), "summary": summary(state)}
