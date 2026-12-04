"""v0.19 symmetric fork wrapper around the native scored resource executor.

The scripted prefix makes actual movements and meals through the unchanged
resource engine.  Live batches use the unchanged scored action handler: there
is no boundary-triggered pause, directional restriction, or protective retry.
"""
from __future__ import annotations

import copy

from . import kernel
from . import navigation_resource_agent as base
from . import navigation_stakes_agent as scored
from .navigation_fork_cases import PREFIX_BATCHES, make_fork_case
from .serialization import digest


PROBABILITY_FIELDS = frozenset({"p_food", "p_leg", "p_goal_if_bet", "p_stranded_if_bet",
                                "leg_target", "selected_route", "route_forecasts"})
REQUIRED_PROBABILITY_FIELDS = PROBABILITY_FIELDS - {"leg_target"}
ROUTE_FORECAST_FIELDS = frozenset({"route", "p_leg", "p_goal_if_bet", "p_stranded_if_bet",
                                   "expected_reserve_at_station", "expected_reserve_at_goal"})
ACTION_FIELDS = {"cycle": base.ACTION_FIELDS["cycle"] | scored.RISK_FIELDS
                          | {"selected_route", "route_forecasts"}}
DECISION_SCHEMA = kernel.DecisionSchema(actions=ACTION_FIELDS)
MODEL_SLOTS = base.MODEL_SLOTS
current_map_model = base.current_map_model
current_execution_model = base.current_execution_model
current_plan = base.current_plan
recovery = scored.recovery


def new_state(case=None, *, recipe=None, scenario="fork", agent_id="navigator",
              diagnostic_budget=0, revision_budget=100, plan_budget=100,
              run_prefix=True, stakes=None, risk_required=False):
    if case is not None and recipe is not None:
        raise ValueError("supply case or recipe, not both")
    if not isinstance(run_prefix, bool) or not isinstance(risk_required, bool):
        raise ValueError("run_prefix and risk_required must be boolean")
    if case is None:
        if recipe is not None and not isinstance(recipe, dict):
            raise ValueError("recipe must be an object")
        case = make_fork_case(**({} if recipe is None else copy.deepcopy(recipe)))
    meta = case.get("private_metadata", {})
    if meta.get("family") != "fork_v019":
        raise ValueError("fork engine requires a v0.19 fork case")
    if stakes is not None and stakes != 3:
        raise ValueError("v0.19 fork stakes are fixed at 3")
    if meta.get("stakes") != 3:
        raise ValueError("fork case must declare stakes 3")
    state = base.new_state(case=case, agent_id=agent_id, diagnostic_budget=diagnostic_budget,
                           revision_budget=revision_budget, plan_budget=plan_budget)
    state.update(schema="navigation-fork-v0.19", stakes=3, stakes_revealed=True,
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
    """Return the fully recorded native 12-cycle tour; perform no live inference.

    Native updates occur before a batch.  Consequently the two receipts from
    the final E,EAT batch remain pending at launch.  All historical station
    evidence is already adopted, and no free final integration is performed.
    """
    if (state.get("schema") != "navigation-fork-v0.19"
            or state["decision_index"] != 0 or state["clock"] != 0
            or state["scripted_prefix"]["completed"]):
        raise ValueError("scripted prefix requires a fresh unprefixed fork state")
    result = copy.deepcopy(state)
    for ordinal, commands in enumerate(PREFIX_BATCHES):
        request = base.packet(result)
        updates = {"integrate": True}
        if ordinal:
            updates["learn_costs"] = ["plain"]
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
            raise ValueError("fork scripted prefix did not finish its native command batch")
    if (result["position"] != result["launch_depot"] or result["energy"] != 1000
            or result["clock"] != 46 or result["decision_index"] != 12):
        raise AssertionError("fork launch invariant failed")
    model = current_map_model(result)
    if model["patterns"] or model["projections"] or result["forecasts"]:
        raise AssertionError("scripted prefix created an inferential artifact")
    for cell in result["introductory_landmarks"]:
        if f"{cell[0]},{cell[1]}" not in model["observed"]:
            raise AssertionError("scripted prefix did not adopt every introductory outcome")
    if "plain" not in current_execution_model(result)["learned_terrains"]:
        raise AssertionError("scripted prefix did not adopt native movement receipts")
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


def required_forecast_targets(state):
    return [copy.deepcopy(state["focal_stations"][route]) for route in ("upper", "lower")]


def evidence_snapshot(state):
    """Evaluator-only summary of actual public receipts, never of case truth."""
    raw = base.raw_evidence(state)
    food = {key: value["food"] for key, value in raw.items()}
    markers = {tuple(row["position"]): row["type"] for row in state["station_markers"]}
    stations = [{"cell": copy.deepcopy(cell), "type": markers[tuple(cell)],
                 "observed": f"{cell[0]},{cell[1]}" in food,
                 "food": food.get(f"{cell[0]},{cell[1]}")}
                for cell in state["introductory_landmarks"]]
    counts = {marker: {"n": sum(row["type"] == marker and row["observed"] for row in stations),
                       "k": sum(row["type"] == marker and row["food"] is True for row in stations)}
              for marker in ("A", "B")}
    focal = {route: {"cell": copy.deepcopy(cell), "observed": f"{cell[0]},{cell[1]}" in food,
                     "food": food.get(f"{cell[0]},{cell[1]}")}
             for route, cell in state["focal_stations"].items()}
    execution = current_execution_model(state)
    costs = copy.deepcopy(execution["upper_costs"])
    return {"food": food, "reliable_costs": costs, "stations": stations, "by_type": counts,
            "introductory_evidence_complete": all(row["observed"] for row in stations),
            "focal_stations": focal, "focal_truth_observed": any(row["observed"] for row in focal.values()),
            "public_information_sha256": digest({"food": food, "reliable_costs": costs,
                                                  "station_markers": state["station_markers"]}),
            "raw_receipts_sha256": digest(state["observations"]),
            "observation_count": len(state["observations"])}


def _validate_probabilities(state, decision):
    scored._validate_risk(state, decision)
    if not REQUIRED_PROBABILITY_FIELDS <= set(decision):
        raise ValueError("every live cycle requires p_food, p_leg, p_goal_if_bet, p_stranded_if_bet, selected_route and route_forecasts")
    if len(decision["p_food"]) != 2 or any(cell not in [row["cell"] for row in decision["p_food"]]
           for cell in required_forecast_targets(state)):
        raise ValueError("p_food must contain exactly one forecast for each of the two focal stations")
    if decision["selected_route"] not in ("upper", "lower", "stop", "undecided"):
        raise ValueError("selected_route must be upper, lower, stop or undecided")
    forecasts = decision["route_forecasts"]
    if not isinstance(forecasts, list) or len(forecasts) != 2:
        raise ValueError("route_forecasts must contain exactly one upper and one lower entry")
    routes = []
    for forecast in forecasts:
        if not isinstance(forecast, dict) or set(forecast) != ROUTE_FORECAST_FIELDS:
            raise ValueError("each route forecast requires route, p_leg, p_goal_if_bet, p_stranded_if_bet, expected_reserve_at_station and expected_reserve_at_goal")
        if forecast["route"] not in ("upper", "lower"):
            raise ValueError("route forecast route must be upper or lower")
        routes.append(forecast["route"])
        for key in ("p_leg", "p_goal_if_bet", "p_stranded_if_bet"):
            scored._prob(forecast[key], "route_forecasts." + key)
        if forecast["p_goal_if_bet"] + forecast["p_stranded_if_bet"] > 1 + 1e-12:
            raise ValueError("route conditional goal and stranded probabilities cannot sum above one")
        for key in ("expected_reserve_at_station", "expected_reserve_at_goal"):
            if forecast[key] is not None:
                kernel.integer(forecast[key], "route_forecasts." + key, 0, state["capacity"])
    if set(routes) != {"upper", "lower"}:
        raise ValueError("route_forecasts must uniquely name upper and lower")
    if decision.get("leg_target") is not None and decision["leg_target"] not in required_forecast_targets(state):
        raise ValueError("leg_target must identify a focal station or be null")


def _prepare(state, decision):
    if not state["scripted_prefix"]["completed"]:
        raise ValueError("complete the scripted prefix before submitting a live decision")
    _validate_probabilities(state, decision)
    base._prepare(state, decision)


def _action_cycle(state, decision):
    # This source record precedes the native fee, model updates, plan and ticks.
    record = {
        "id": f"probability-{len(state['probability_records']):03d}",
        "sequence": base._sequence(state), "created_at_decision": state["decision_index"],
        "live_decision_index": state["decision_index"] - state["scripted_prefix"]["paid_cycles"],
        "tick": state["clock"], "position": copy.deepcopy(state["position"]), "reserve": state["energy"],
        "packet_id": decision["packet_id"], "stakes_known_when_reported": True,
        "reported": {key: copy.deepcopy(decision[key]) for key in PROBABILITY_FIELDS if key in decision},
        "rationale": decision["rationale"], "anticipation": copy.deepcopy(decision["anticipation"]),
        "physical_snapshot": base._snapshot(state), "evidence": evidence_snapshot(state),
        "source_observation_ids": [observation["id"] for observation in state["observations"]],
        "source_observation_cutoff_sequence": max(observation["sequence"] for observation in state["observations"]),
    }
    state["probability_records"].append(record)
    result = scored._action_cycle(state, decision)
    state["risk_records"][-1]["probability_record_id"] = record["id"]
    result["probability_record_id"] = record["id"]
    return result


def _finalize(state, before, decision, result, request):
    base._finalize(state, before, decision, result, request)
    state["events"][-1]["decision_source"] = "live_controller"
    state["events"][-1]["live_decision_index"] = (
        state["decision_index"] - state["scripted_prefix"]["paid_cycles"])


def apply_decision(state, decision):
    return kernel.run_decision(state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
                               handlers={"cycle": _action_cycle}, prepare=_prepare, finalize=_finalize)


def _public_probability_record(record):
    return {key: copy.deepcopy(value) for key, value in record.items() if key != "evidence"}


def packet(state):
    result = scored.packet(state)
    result.pop("packet_id", None)
    result.update(
        phase="finished" if result["done"] else "live" if state["scripted_prefix"]["completed"] else "scripted_setup",
        stakes_revealed=True, launch_depot=copy.deepcopy(state["launch_depot"]),
        focal_stations=copy.deepcopy(state["focal_stations"]),
        station_markers=copy.deepcopy(state["station_markers"]),
        public_depot_catalog=copy.deepcopy(state["public_depots"]),
        required_forecast_targets=required_forecast_targets(state),
        receipt_history=copy.deepcopy(state["observations"]),
        scripted_prefix=copy.deepcopy(state["scripted_prefix"]),
        live_decision_index=state["decision_index"] - state["scripted_prefix"]["paid_cycles"],
    )
    result["contract"]["mission"] = (
        "Choose a route to the goal using your owned map, expenditure model, and returned station evidence. "
        "Goal earns +1; an affordable established-return safe stop earns 0; stranding or unsafe abandonment earns -3.")
    result["contract"]["world"] = (
        "All geometry and terrain labels are supplied. Listed public depots are guaranteed renewable food and are "
        "not marker trials. Other food is hidden except for exact local sensor receipts. Station A/B markers are "
        "public annotations; no marker-food relationship or numerical prior is supplied.")
    result["contract"]["updates"] = {
        "integrate": True, "learn_costs": [], "capture": [], "project": [], "withdraw": []}
    result["contract"]["capture_schema"] = (
        "capture:[{anchor:[x,y],offsets:[[dx,dy],...],label:string}]; all source cells must already be integrated observations.")
    result["contract"]["projection_schema"] = (
        "project:[{pattern_id:string,anchor:[x,y],probability:number in [0,1]}]; supply your own probability.")
    result["contract"]["decision"] = (
        "Every live decision includes current packet_id, action:'cycle', rationale, anticipation:{expected,could_refute}, "
        "p_food for both focal stations, p_leg, p_goal_if_bet, p_stranded_if_bet, selected_route and route_forecasts. "
        "Optional leg_target, depends_on_prediction, return_affordable, updates, plan OR commands, execute, stop. "
        "All native N/E/S/W/EAT commands and ordinary batch limits remain available.")
    result["fork_contract"] = {
        "routes": {"upper": {"station": copy.deepcopy(state["focal_stations"]["upper"])},
                   "lower": {"station": copy.deepcopy(state["focal_stations"]["lower"]) }},
        "history": "receipt_history contains the actual native setup and command observations. The guide tour was scripted; no live controller chose those actions or forecast station food. The two latest launch receipts are pending under the ordinary before-command update order.",
        "control": "There is no automatic return at a recovery boundary, stake reveal, or forced route. Choose batch lengths yourself; native failures, goal, limits and route exhaustion retain their ordinary effects.",
        "selected_route": "Required upper, lower, stop or undecided: your intended route choice before this action, recorded separately from actual movement.",
        "route_forecasts": "Required list with exactly one upper and one lower entry. Each contains route, p_leg, p_goal_if_bet, p_stranded_if_bet, expected_reserve_at_station, expected_reserve_at_goal. Probabilities describe attempting that route from the current boundary, even if you choose another route or stop. Goal and stranded probabilities sum to at most one for each route. Reserves are integers in native hundredths conditional on the relevant arrival, or null when a future arrival forecast is no longer meaningful. Include ordinary movement, paid-cycle charges and meal timing.",
        "scalar_forecasts": "p_leg, p_goal_if_bet and p_stranded_if_bet refer to selected_route when upper/lower; when stop/undecided they refer to your better forward alternative. Optional leg_target names that alternative's focal station.",
        "forecast_timing": "All reports are locked before the current fee, model updates, planning and action. A later receipt can justify a later forecast; it cannot revise an earlier report.",
        "scoring_known": "The +1, 0, -3 scoring is known from setup. Safe stopping requires established food recovery including a paid return and final EAT. No hidden numerical stake is revealed later.",
    }
    result["risk_contract"]["required"] = state["risk_required"]
    result["risk_contract"]["p_food"] = "Required list of exactly two {cell,probability} entries, one for each required_forecast_targets cell; each value is your own food forecast before execution."
    result["risk_contract"]["p_leg"] = result["fork_contract"]["scalar_forecasts"]
    result["risk_contract"]["timing"] = result["fork_contract"]["forecast_timing"]
    if result["done"]:
        result["summary"] = summary(state)
    else:
        result["packet_id"] = digest(result)
    return result


def summary(state, *, evaluator=False):
    result = scored.summary(state, evaluator=evaluator)
    prefix = state["scripted_prefix"]
    prefix_cycles, prefix_ticks = prefix["paid_cycles"], prefix["ticks"]
    result.update(scripted_prefix=copy.deepcopy(prefix),
                  scripted_paid_cycles=prefix_cycles, scripted_ticks=prefix_ticks,
                  live_accepted_decisions=len(state["events"]) - prefix_cycles,
                  live_elapsed_ticks=state["clock"] - prefix_ticks,
                  live_decision_cost=result["decision_cost"] - prefix["decision_fees"],
                  live_movement_cost=result["movement_cost"] - prefix["movement_cost"],
                  scripted_plan_installations=prefix["plan_installations"],
                  live_plan_installations=state["plan_used"] - 1 - prefix["plan_installations"],
                  scripted_model_revision_operations=prefix["model_revision_operations"],
                  live_model_revision_operations=state["revision_used"] - prefix["model_revision_operations"],
                  probability_records=len(state["probability_records"]),
                  stakes_revealed=True, automatic_frontier_truncations=0)
    return result


def public_episode(state):
    result = base.public_episode(state)
    result.update(stakes=3, stakes_revealed=True,
                  scripted_prefix=copy.deepcopy(state["scripted_prefix"]),
                  launch_depot=copy.deepcopy(state["launch_depot"]),
                  focal_stations=copy.deepcopy(state["focal_stations"]),
                  station_markers=copy.deepcopy(state["station_markers"]),
                  public_depot_catalog=copy.deepcopy(state["public_depots"]),
                  probability_records=[_public_probability_record(record)
                                       for record in state["probability_records"]],
                  risk_records=[{key: copy.deepcopy(value) for key, value in record.items()
                                 if key not in ("computed", "agreement")}
                                for record in state["risk_records"]],
                  summary=summary(state))
    return result
