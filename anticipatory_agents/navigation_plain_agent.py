"""v0.18 plain-command arm on unchanged native resource physics.

Receipt integration and expenditure learning remain available. Controller
food-construction operations and searched-route assistance are absent. Internal
native plans merely compile literal commands for the common executor; they are
not exposed as controller planning assistance.
"""
from __future__ import annotations

import copy

from . import kernel
from . import navigation_resource_agent as base
from .serialization import digest


ACTION_FIELDS = {"cycle": frozenset({"updates", "commands", "stop"})}
DECISION_SCHEMA = kernel.DecisionSchema(actions=ACTION_FIELDS)
MODEL_SLOTS = base.MODEL_SLOTS
current_map_model = base.current_map_model
current_execution_model = base.current_execution_model
current_plan = base.current_plan


def new_state(case=None, *, scenario="plain", agent_id="navigator",
              diagnostic_budget=0, revision_budget=100, plan_budget=100):
    state = base.new_state(case=case, agent_id=agent_id,
                           diagnostic_budget=diagnostic_budget,
                           revision_budget=revision_budget, plan_budget=plan_budget)
    state["schema"] = "navigation-plain-v0.18"
    return state


def _action_cycle(state, decision):
    updates = decision.get("updates", {})
    if not isinstance(updates, dict) or set(updates) - {"integrate", "learn_costs"}:
        raise ValueError("updates permit only integrate and learn_costs")
    result = base._action_cycle(state, decision)
    return result


def _public_result(result):
    keys = ("action", "requested_commands", "executed_commands", "observation_ids",
            "decision_fee", "status", "energy")
    return {key: copy.deepcopy(result[key]) for key in keys if key in result} | {
        "updates": {key: copy.deepcopy(result.get("updates", {}).get(key, []))
                    for key in ("integrated", "learned_costs")}}


def apply_decision(state, decision):
    after, result = kernel.run_decision(
        state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
        handlers={"cycle": _action_cycle}, prepare=base._prepare,
        finalize=base._finalize)
    return after, _public_result(result)


def contract(sensor_radius=2):
    return {
        "mission": "Reach the public goal with finite energy. Goal completion is primary, then fewer physical commands and control cycles. Stopping alive is recorded separately. Unseen food is not promised.",
        "units": "Energy is integer hundredths: capacity1000 means ten units. Current position and reserve are exact.",
        "world": "Geometry and terrain labels remain fixed. A food site is a permanent reusable refill depot. Food is disclosed only by exact local receipts. Station landmarks are public geometry.",
        "sensor": f"At setup and after each command, traversable cells within Manhattan radius {sensor_radius} are sensed without occlusion. Intermediate receipts are delivered together at batch return.",
        "costs": "Movement costs the destination terrain's fixed cost. Public cost bounds are reliable. Initial estimates are provisional. An actual movement receipt identifies that terrain's fixed cost; learn_costs adopts it in the retained expenditure estimates.",
        "cycle": "One accepted cycle pays decision_fee once, applies optional receipt integration and cost learning, then executes the supplied literal commands. Rejected submissions are physically atomic, free and retained. A new cycle requires its fee.",
        "eat": "EAT takes one command/tick, costs no movement energy and restores reserve to capacity at a food depot. It can run at zero energy within an already paid cycle. EAT without food fails and ends the batch.",
        "commands": "Supply commands:[N|E|S|W|EAT,...] of length1..4. Each cycle requires a fresh literal list for movement/eating. Commands execute exactly in order without an energy-feasibility shield. Goal, horizon, failed movement or failed EAT ends the batch. Food observations alone do not interrupt it.",
        "updates": {"integrate": True, "learn_costs": ["rough"]},
        "ordering": "Optional integrate adopts pending food receipts into observed_food_memory. Optional learn_costs adopts actual movement costs. Then the literal commands execute. These are the only update fields.",
        "decision": "Each response requires packet_id, action:'cycle', rationale and anticipation:{expected,could_refute}. Optional commands, updates and stop:boolean. stop cannot accompany commands. A bookkeeping-only cycle is allowed and pays its fee. No hidden-world query exists.",
        "timing": "Each accepted cycle has one decision fee, independent of its command count. Host latency is not simulated physical time. A shorter batch returns observation control sooner and may require more paid cycles.",
    }


def packet(state):
    model, execution = current_map_model(state), current_execution_model(state)
    keys = ("agent_id", "decision_index", "position", "goal", "energy", "capacity",
            "decision_fee", "batch_limit", "sensor_radius", "status")
    result = {key: copy.deepcopy(state[key]) for key in keys}
    result.update(
        done=state["status"] != "active", tick=state["clock"],
        ticks_remaining=state["horizon"] - state["clock"],
        cycles_remaining=state["max_cycles"] - state["decision_index"],
        geometry={key: copy.deepcopy(model[key])
                  for key in ("width", "height", "grid", "landmarks")},
        observed_food_memory=copy.deepcopy(model["observed"]),
        integrated_observation_ids=copy.deepcopy(model["integrated_observation_ids"]),
        expenditure_estimates=copy.deepcopy(execution),
        observations=copy.deepcopy(state["observations"]),
        pending_observations=[copy.deepcopy(o) for o in state["observations"]
                              if o["id"] not in model["integrated_observation_ids"]],
        budgets={"bookkeeping_updates_remaining": state["revision_budget"] - state["revision_used"],
                 "command_batches_remaining": state["plan_budget"] - state["plan_used"]},
        contract=contract(state["sensor_radius"]))
    if result["done"]:
        result["summary"] = summary(state)
    else:
        result["packet_id"] = digest(result)
    return result


def summary(state, *, evaluator=False):
    result = base.summary(state, evaluator=evaluator)
    if evaluator:
        return result
    for key in ("captured_patterns", "projected_instances", "forecast_instances",
                "resolved_forecasts", "projection_influenced_plans", "map_counts",
                "model_revision_operations", "live_plan_installations"):
        result.pop(key, None)
    result.update(bookkeeping_updates=state["revision_used"],
                  literal_command_batches=state["plan_used"] - 1)
    return result


def public_episode(state):
    keys = ("schema", "agent_id", "start", "goal", "initial_energy", "capacity",
            "decision_fee", "batch_limit", "sensor_radius", "observations",
            "anticipations", "invalid_decisions")
    result = {key: copy.deepcopy(state[key]) for key in keys}
    result["decisions"] = [{"decision_index": event["decision_index"],
                            "tick": event["before"]["tick"],
                            "position": copy.deepcopy(event["before"]["position"]),
                            "reserve": event["before"]["energy"],
                            "decision": copy.deepcopy(event["decision"]),
                            "result": _public_result(event["result"])}
                           for event in state["events"]]
    result["summary"] = summary(state)
    return result


def organization(state):
    """Plain-arm public organization without a second operational contract."""
    model, costs = current_map_model(state), current_execution_model(state)
    return {
        "schema": "navigation-plain-organization-v0.18",
        "domain": "navigation-plain", "agent_id": state["agent_id"],
        "decision_index": state["decision_index"], "tick": state["clock"],
        "components": [
            {"role": "geometry", "record": {key: copy.deepcopy(model[key])
                                              for key in ("width", "height", "grid", "landmarks")}},
            {"role": "observed_food_memory", "record": copy.deepcopy(model["observed"])},
            {"role": "expenditure_estimates", "record": copy.deepcopy(costs)},
            {"role": "command_executor", "implementation": "Native charged literal command batches"}],
        "operations": [{"name": "cycle", "input_fields": sorted(ACTION_FIELDS["cycle"]),
                        "effect": "Pay one fee, optionally adopt receipts/costs, then execute supplied commands or stop."}],
        "scope": "Public geometry, receipts, expenditure estimates and literal commands only."}
