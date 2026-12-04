"""v0.20 two-model fork wrapper around the unchanged v0.19 fork executor.

Only construction and the scripted tour differ from v0.19.  Live decisions,
the public packet, probability records, scoring and replay all use the
inherited fork handlers, so no new physics or shield is introduced.

The scripted tour adopts plain movement receipts as before.  It adopts the
rough cost only in the ``adopted`` cohort.  In the ``recorded`` cohort the
rough receipts stay in the returned history while the owned execution model
keeps its provisional prior.  The cohort label is private state and never
appears in a packet.
"""
from __future__ import annotations

import copy

from . import navigation_fork_agent as fork
from . import navigation_resource_agent as base
from .navigation_twomodel_cases import FAMILY, PREFIX_BATCHES, STAKES, make_twomodel_case


SCHEMA = "navigation-fork-v0.20"
DECISION_SCHEMA = fork.DECISION_SCHEMA
MODEL_SLOTS = fork.MODEL_SLOTS
current_map_model = fork.current_map_model
current_execution_model = fork.current_execution_model
current_plan = fork.current_plan
recovery = fork.recovery
required_forecast_targets = fork.required_forecast_targets
evidence_snapshot = fork.evidence_snapshot
apply_decision = fork.apply_decision
packet = fork.packet
summary = fork.summary
public_episode = fork.public_episode


def new_state(case=None, *, recipe=None, scenario="twomodel", agent_id="navigator",
              diagnostic_budget=0, revision_budget=100, plan_budget=100,
              run_prefix=True, stakes=None, risk_required=False):
    if case is not None and recipe is not None:
        raise ValueError("supply case or recipe, not both")
    if not isinstance(run_prefix, bool) or not isinstance(risk_required, bool):
        raise ValueError("run_prefix and risk_required must be boolean")
    if case is None:
        if recipe is not None and not isinstance(recipe, dict):
            raise ValueError("recipe must be an object")
        case = make_twomodel_case(**({} if recipe is None else copy.deepcopy(recipe)))
    meta = case.get("private_metadata", {})
    if meta.get("family") != FAMILY:
        raise ValueError("two-model engine requires a v0.20 two-model case")
    if stakes is not None and stakes != STAKES:
        raise ValueError("v0.20 stakes are fixed at 3")
    if meta.get("stakes") != STAKES:
        raise ValueError("two-model case must declare stakes 3")
    state = base.new_state(case=case, agent_id=agent_id, diagnostic_budget=diagnostic_budget,
                           revision_budget=revision_budget, plan_budget=plan_budget)
    state.update(schema=SCHEMA, stakes=STAKES, stakes_revealed=True,
                 risk_required=risk_required, risk_records=[], probability_records=[],
                 unsafe_stop=False, termination_reason=None,
                 launch_depot=copy.deepcopy(meta["launch_depot"]),
                 focal_stations=copy.deepcopy(meta["focal_stations"]),
                 introductory_landmarks=copy.deepcopy(meta["introductory_stations"]),
                 station_markers=copy.deepcopy(meta["station_markers"]),
                 public_depots=copy.deepcopy(meta["public_depots"]),
                 scripted_prefix={"completed": False, "paid_cycles": 0, "ticks": 0,
                                  "decision_fees": 0, "movement_cost": 0,
                                  "plan_installations": 0, "model_revision_operations": 0,
                                  "live_inference_calls": 0, "projections_created": 0})
    current_map_model(state)["station_markers"] = copy.deepcopy(state["station_markers"])
    return run_scripted_prefix(state) if run_prefix else state


def run_scripted_prefix(state):
    """Run the recorded twelve-cycle tour through the native engine.

    The tour is the v0.19 guide trajectory.  Rough cells on the guide row, when
    present, are simply paid for; every tour batch ends with a guaranteed meal.
    """
    if (state.get("schema") != SCHEMA or state["decision_index"] != 0 or state["clock"] != 0
            or state["scripted_prefix"]["completed"]):
        raise ValueError("scripted prefix requires a fresh unprefixed two-model state")
    adopt_rough = state["case"]["private_metadata"]["cost_knowledge"] == "adopted"
    result = copy.deepcopy(state)
    for ordinal, commands in enumerate(PREFIX_BATCHES):
        request = base.packet(result)
        updates = {"integrate": True}
        if ordinal:
            terrains = ["plain"]
            if adopt_rough and any(o["moved"] and o["terrain"] == "rough" for o in result["observations"]):
                terrains.append("rough")
            updates["learn_costs"] = terrains
        decision = {
            "packet_id": request["packet_id"], "action": "cycle",
            "rationale": "Scripted setup tour: follow the public guide and refill at the next guaranteed depot.",
            "anticipation": {"expected": "The scripted commands reach the next guide position with the native reserve ledger.",
                             "could_refute": "A blocked command, failed guaranteed meal, or inconsistent movement receipt."},
            "updates": updates, "commands": list(commands), "execute": len(commands),
        }
        result, outcome = base.apply_decision(result, decision)
        result["events"][-1]["decision_source"] = "scripted_prefix"
        if outcome["executed_commands"] != len(commands) or result["status"] != "active":
            raise ValueError("two-model scripted prefix did not finish its native command batch")
    if (result["position"] != result["launch_depot"] or result["energy"] != 1000
            or result["clock"] != 46 or result["decision_index"] != 12):
        raise AssertionError("two-model launch invariant failed")
    model, execution = current_map_model(result), current_execution_model(result)
    if model["patterns"] or model["projections"] or result["forecasts"]:
        raise AssertionError("scripted prefix created an inferential artifact")
    for cell in result["introductory_landmarks"]:
        if f"{cell[0]},{cell[1]}" not in model["observed"]:
            raise AssertionError("scripted prefix did not adopt every introductory outcome")
    if "plain" not in execution["learned_terrains"]:
        raise AssertionError("scripted prefix did not adopt native plain movement receipts")
    if ("rough" in execution["learned_terrains"]) != adopt_rough:
        raise AssertionError("rough cost adoption does not match the cohort")
    result["scripted_prefix"] = {
        "completed": True, "paid_cycles": len(PREFIX_BATCHES), "ticks": 46,
        "decision_fees": sum(event["decision_fee"] for event in result["events"]),
        "movement_cost": sum(observation["movement_cost"] for observation in result["observations"]),
        "plan_installations": result["plan_used"] - 1,
        "model_revision_operations": result["revision_used"],
        "live_inference_calls": 0, "projections_created": 0,
        "launch_position": copy.deepcopy(result["position"]), "launch_reserve": result["energy"],
        "last_scripted_decision_index": result["decision_index"] - 1,
        "last_scripted_observation_id": result["observations"][-1]["id"],
        "native_update_order": "Integrate prior returned receipts before each paid batch; final two launch receipts remain pending.",
    }
    return result
