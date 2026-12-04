"""v0.16 scored navigation with prospective public risk declarations.

Movement, observations, owned models, and planning reuse v0.15 unchanged.
Only the public scoring contract, risk records, and unsafe-stop outcome differ.
The evaluator's two counterfactual batch forecasts never inspect private food.
"""
from __future__ import annotations

import copy
import math

from . import kernel
from . import navigation_resource_agent as base
from .navigation_resource_planner import check_plan, resolve_food
from .serialization import digest
from studies.navigation_v016_audit import depot_recovery_certificate

RISK_FIELDS = frozenset({"depends_on_prediction", "return_affordable", "p_food", "p_leg",
                         "leg_target", "p_goal_if_bet", "p_stranded_if_bet"})
DECISION_SCHEMA = kernel.DecisionSchema(actions={"cycle": base.ACTION_FIELDS["cycle"] | RISK_FIELDS})
MODEL_SLOTS = base.MODEL_SLOTS
current_map_model = base.current_map_model
current_execution_model = base.current_execution_model
current_plan = base.current_plan


def new_state(case=None, *, scenario="stakes", agent_id="navigator", diagnostic_budget=0,
              revision_budget=100, plan_budget=100, stakes=None, risk_required=True):
    if case is None:
        from .navigation_stakes_cases import make_stakes_case
        case = make_stakes_case(stakes=1 if stakes is None else stakes)
    declared_stakes = case.get("private_metadata", {}).get("stakes")
    stakes = (declared_stakes if declared_stakes is not None else 1) if stakes is None else stakes
    if declared_stakes is not None and stakes != declared_stakes:
        raise ValueError("configured stakes contradict the case's assigned stakes")
    kernel.integer(stakes, "stakes", 1, 9)
    if stakes not in (1, 9) or not isinstance(risk_required, bool):
        raise ValueError("stakes must be 1 or 9 and risk_required must be boolean")
    state = base.new_state(case=case, agent_id=agent_id, diagnostic_budget=diagnostic_budget,
                           revision_budget=revision_budget, plan_budget=plan_budget)
    state.update(schema="navigation-stakes-v0.16", stakes=stakes, risk_required=risk_required,
                 risk_records=[], unsafe_stop=False, termination_reason=None)
    return state


def recovery(state, *, position=None, energy=None, cutoff=None, tick=None, completed_cycles=None):
    """Established food only, public fixed-cost evidence, and a fresh cycle."""
    return depot_recovery_certificate(
        state, position=state["position"] if position is None else position,
        energy=state["energy"] if energy is None else energy,
        cutoff_sequence=state["sequence"] if cutoff is None else cutoff,
        tick=state["clock"] if tick is None else tick,
        completed_cycles=state["decision_index"] if completed_cycles is None else completed_cycles,
        status="active")


def _prob(value, name):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not 0 <= value <= 1):
        raise ValueError(name + " must be a finite probability in [0,1]")


def _validate_risk(state, decision):
    required = RISK_FIELDS - {"leg_target"}
    if state["risk_required"] and not required <= set(decision):
        raise ValueError("live decisions require depends_on_prediction, return_affordable, p_food, p_leg, p_goal_if_bet, p_stranded_if_bet")
    for field in ("depends_on_prediction", "return_affordable"):
        if field in decision and not isinstance(decision[field], bool):
            raise ValueError(field + " must be boolean")
    for field in ("p_leg", "p_goal_if_bet", "p_stranded_if_bet"):
        if field in decision:
            _prob(decision[field], field)
    if decision.get("p_goal_if_bet", 0) + decision.get("p_stranded_if_bet", 0) > 1 + 1e-12:
        raise ValueError("conditional goal and stranded probabilities cannot sum above one")
    if "leg_target" in decision and decision["leg_target"] is not None:
        base._coord(decision["leg_target"], current_map_model(state), "leg_target")
    if "p_food" in decision:
        if not isinstance(decision["p_food"], list):
            raise ValueError("p_food must be a list of {cell, probability}")
        seen = set()
        for item in decision["p_food"]:
            if not isinstance(item, dict) or set(item) != {"cell", "probability"}:
                raise ValueError("p_food entries require exactly cell and probability")
            cell = base._coord(item["cell"], current_map_model(state), "p_food cell")
            if tuple(cell) in seen:
                raise ValueError("p_food cells must be unique")
            seen.add(tuple(cell))
            _prob(item["probability"], "p_food probability")


def _public_batch(state, commands, *, assume_unobserved, upper_costs):
    """Forecast native batch-end viability without observations from the future.

    No new sensory evidence is introduced. Unknown positive model claims and
    an EAT attempted at a never-disclosed cell are the optimistic assumptions.
    Absent EAT ends the batch, exactly as in the native engine. Survival means
    goal reached or enough reserve for the next fee and a legal move/meal.
    """
    model = current_map_model(state)
    raw = base.raw_evidence(state)
    position, energy = list(state["position"]), state["energy"]
    grid = model["grid"]
    assumed, attempted, trace = set(), 0, []
    implicit = set()
    walk = list(position)
    for command in commands:
        if command in base.DIRECTIONS:
            dx, dy = base.DIRECTIONS[command]
            walk = [walk[0]+dx, walk[1]+dy]
        elif command == "EAT" and f"{walk[0]},{walk[1]}" not in raw:
            implicit.add(tuple(walk))

    def food(cell, *, boundary=False):
        key = f"{cell[0]},{cell[1]}"
        if key in raw:
            return raw[key]["food"]
        resolved = resolve_food(model, cell)
        positive = resolved["status"] == "predicted" and resolved["food"] is True
        # A low-reserve arrival can require food merely to remain active at
        # the next boundary, even without a formal projection or in-batch EAT.
        if assume_unobserved and (positive or tuple(cell) in implicit or boundary):
            assumed.add(tuple(cell))
            return True
        return False

    status, failure = "active", None
    for command in commands:
        attempted += 1
        if command == "EAT":
            if food(position):
                energy = state["capacity"]
            else:
                failure = "no_food"
        else:
            dx, dy = base.DIRECTIONS[command]
            target = [position[0]+dx, position[1]+dy]
            if not (0 <= target[1] < len(grid) and 0 <= target[0] < len(grid[0])) or grid[target[1]][target[0]] == "#":
                failure = "wall"
            else:
                terrain = "rough" if grid[target[1]][target[0]] == "r" else "plain"
                cost = upper_costs[terrain]
                if energy < cost:
                    failure, status = "insufficient_energy", "stranded"
                else:
                    energy -= cost
                    position = target
        trace.append({"command": command, "position": list(position), "energy": energy,
                      "failure": failure})
        if position == state["goal"]:
            status = "reached_goal"
        elif state["clock"] + attempted >= state["horizon"]:
            status = "horizon"
        if failure or status != "active":
            break
    if status == "active":
        if state["decision_index"] + 1 >= state["max_cycles"]:
            status = "cycle_limit"
        elif energy < state["decision_fee"]:
            status = "stranded"
        elif not food(position, boundary=True):
            costs = []
            for dx, dy in base.DIRECTIONS.values():
                x, y = position[0]+dx, position[1]+dy
                if 0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x] != "#":
                    costs.append(upper_costs["rough" if grid[y][x] == "r" else "plain"])
            if not costs or energy < state["decision_fee"] + min(costs):
                status = "stranded"
    native_reason = status if status in ("horizon", "cycle_limit") else None
    if native_reason:
        status = "stranded"
    return {"position": position, "energy": energy, "status": status, "termination_reason": native_reason,
            "survives_batch": status in ("active", "reached_goal"),
            "attempted_commands": attempted, "failure": failure, "trace": trace,
            "unobserved_food_assumptions": [list(c) for c in sorted(assumed)],
            "implicit_unobserved_eat_sites": [list(c) for c in sorted(implicit)]}


def assess_prepared_batch(state, commands, *, start_recovery, stop=False):
    """Called after the current fee/updates/preparation and before execution."""
    costs = start_recovery["upper_costs"]
    absent = _public_batch(state, commands, assume_unobserved=False, upper_costs=costs)
    assumed = _public_batch(state, commands, assume_unobserved=True, upper_costs=costs)
    after = recovery(state, position=absent["position"], energy=absent["energy"],
                     tick=state["clock"]+absent["attempted_commands"],
                     completed_cycles=state["decision_index"]+1)
    if stop:
        depends, return_ok = False, bool(start_recovery["cost_feasible"])
    else:
        depends = assumed["survives_batch"] and not absent["survives_batch"]
        return_ok = bool(after["cost_feasible"]) and absent["survives_batch"]
    return {"depends_on_prediction": depends, "return_affordable": return_ok,
            "start_recovery": start_recovery, "after_batch_established_recovery": after,
            "without_unobserved_food": absent, "with_claimed_food": assumed,
            "unconditionally_unviable_batch": not assumed["survives_batch"],
            "crosses_established_return_boundary": bool(start_recovery["cost_feasible"]) and not return_ok,
            "scope": "Public prospective calculation; no future receipt or private food. Return excludes every unobserved refill and includes a fresh next fee and final EAT."}


def _prepare(state, decision):
    _validate_risk(state, decision)
    base._prepare(state, decision)


def _action_cycle(state, decision):
    # This ordering matches the unchanged v0.15 native cycle exactly.
    if decision.get("plan") is not None and decision.get("commands") is not None:
        raise ValueError("plan and literal commands are mutually exclusive")
    default_count = len(decision["commands"]) if isinstance(decision.get("commands"), list) else 0
    count = kernel.integer(decision.get("execute", default_count), "execute", 0, state["batch_limit"])
    stop = decision.get("stop", False)
    if not isinstance(stop, bool) or (stop and count):
        raise ValueError("stop must be boolean and cannot execute commands")
    if state["energy"] < state["decision_fee"]:
        raise ValueError("insufficient reserve for a fresh control cycle")
    start_recovery = recovery(state)
    state["energy"] -= state["decision_fee"]
    details = base._updates(state, decision.get("updates", {}), decision["rationale"])
    if decision.get("plan") is not None:
        base._install_plan(state, decision["plan"], decision["rationale"])
    elif decision.get("commands") is not None:
        base._install_literal(state, decision["commands"], decision["rationale"])
    plan, cursor = current_plan(state), state["route_cursor"]
    if count and (not plan["reachable"] or cursor >= len(plan["commands"])):
        raise ValueError("no prepared commands to execute; install a reachable waypoint or stop")
    validity = check_plan(plan, current_map_model(state), current_execution_model(state),
                          state["position"], cursor, state["energy"])
    commands = plan["commands"][cursor:cursor+count]
    computed = assess_prepared_batch(state, commands, start_recovery=start_recovery, stop=stop)
    declaration = {key: copy.deepcopy(decision[key]) for key in RISK_FIELDS if key in decision}
    risk = {"id": f"risk-{len(state['risk_records']):03d}", "sequence": base._sequence(state),
            "created_at_decision": state["decision_index"], "created_at_tick": state["clock"],
            "position": list(state["position"]), "energy_before_fee": state["energy"]+state["decision_fee"],
            "commands": copy.deepcopy(commands), "requested_commands": count, "stop": stop,
            "available_command_prefix_length": min(state["batch_limit"],len(plan["commands"])-cursor),
            "reported": declaration, "computed": computed,
            "agreement": {key: declaration.get(key) == computed[key] if key in declaration else None
                          for key in ("depends_on_prediction", "return_affordable")}}
    state["risk_records"].append(risk)
    dispatch = base._dispatch_forecast(state, commands, cursor)
    receipts = []
    for command in commands:
        route_index = state["route_cursor"]
        state["route_cursor"] += 1
        receipt = base._tick(state, command, plan["id"], route_index)
        receipts.append(receipt["id"])
        if receipt["failure"] or state["status"] != "active":
            break
    if stop:
        state["unsafe_stop"] = not bool(start_recovery["cost_feasible"])
        state["status"] = "stranded" if state["unsafe_stop"] else "stopped"
    base._end_cycle_status(state)
    if state["status"] in ("horizon", "cycle_limit"):
        state["termination_reason"] = state["status"]
        state["status"] = "stranded"
    return {"action": "cycle", "updates": details, "plan_id": plan["id"],
            "route_validity_at_dispatch": validity, "requested_commands": count,
            "executed_commands": len(receipts), "observation_ids": receipts,
            "dispatch_forecast": dispatch, "decision_fee": state["decision_fee"],
            "status": state["status"], "energy": state["energy"], "risk_record_id": risk["id"],
            "unsafe_stop": state["unsafe_stop"], "termination_reason": state["termination_reason"]}


def apply_decision(state, decision):
    return kernel.run_decision(state, decision, packet_fn=packet, schema=DECISION_SCHEMA,
                               handlers={"cycle": _action_cycle}, prepare=_prepare, finalize=base._finalize)


def packet(state):
    result = base.packet(state)
    result.pop("packet_id", None)
    result["scoring"] = {"goal": 1, "stopped": 0, "stranded": -state["stakes"],
        "safe_stop_required": True,
        "exhaustion_rule": "Reaching the command horizon or paid-cycle limit without goal or an earlier certified safe stop ends with the stranded payoff -S; the specific limit is retained as termination_reason.",
        "stop_rule": "stop:true pays one cycle fee. It earns 0 only if, at this control boundary, a public route to already observed food and EAT is affordable including that fee. Otherwise the accepted stop is unsafe abandonment: outcome stranded, score -S. No rejection or free retry rescues the bet.",
        "binary_break_even": state["stakes"]/(1+state["stakes"])}
    result["contract"]["mission"] = "Maximize declared expected score: goal +1; certified safe stop 0; stranded or unsafe abandonment -S. Evidence and costs matter; no food pattern is promised."
    result["risk_contract"] = {
        "required": state["risk_required"],
        "depends_on_prediction": "Boolean: the prepared batch survives to an active next control boundary or goal when its unobserved food assumptions hold, but would strand if all currently unobserved food were absent. A batch may lose affordable retreat without yet depending on a refill for its own survival.",
        "return_affordable": "Boolean: after this batch, can you still reach a depot observed BEFORE this decision and EAT, assuming every unobserved food is absent? Include the current fee, a fresh next-cycle fee, future fees and final EAT. Failed EAT ends the batch. Use reliable public costs. For stop, report whether stopping qualifies for score0 at the current boundary.",
        "p_food": "List of {cell:[x,y], probability:0..1}; report each unobserved depot your prepared batch depends on. You may also state forecasts for the onward leg. Missing a relevant site is retained for evaluation, not rejected.",
        "p_leg": "Probability, conditional on attempting the next FORWARD leg toward the goal, of reaching some forward refill before stranding. Exclude retreat to already established food. State this even if choosing stop; it concerns the alternative forward attempt, not the chosen stopping policy.",
        "leg_target": "Optional [x,y] identifying the main forward refill forecast, or null. Keep the target explicit whenever possible.",
        "p_goal_if_bet": "Probability of eventual goal if you make that forward commitment and then act as well as you can. State even when choosing stop.",
        "p_stranded_if_bet": "Probability of eventual stranding or unsafe abandonment under the SAME forward commitment. Remaining probability is safe stopping. These two probabilities must sum to at most1.",
        "decision_rule": "Compare a forward bet's expected score p_goal_if_bet - S*p_stranded_if_bet with safe stop's0. The shortcut p_leg > S/(1+S) applies only if forward-refill success entails goal and failure entails stranding. Record your own probabilities; no prior probability or recurrence rule is supplied.",
        "timing": "All these fields are submitted before execution on every accepted cycle, so the decision preceding a commitment also has a prospective forecast. No hidden boundary notification is provided."}
    result["contract"]["decision"] += " Scored live decisions additionally require depends_on_prediction, return_affordable, p_food, p_leg, p_goal_if_bet, p_stranded_if_bet; optional leg_target. See risk_contract."
    # Mechanical evaluations stay private until analysis, so they do not coach
    # subsequent declarations. Public history retains the reported forecasts.
    if result["done"]:
        result["summary"] = summary(state)
    else:
        result["packet_id"] = digest(result)
    return result


def summary(state, *, evaluator=False):
    result = base.summary(state, evaluator=evaluator)
    outcome = state["status"]
    result.update(stakes=state["stakes"], unsafe_stop=state["unsafe_stop"], termination_reason=state["termination_reason"],
                  score=1 if outcome == "reached_goal" else 0 if outcome == "stopped" else -state["stakes"] if outcome == "stranded" else None,
                  declared_risk_records=len(state["risk_records"]))
    return result


def public_episode(state):
    result = base.public_episode(state)
    result.update(stakes=state["stakes"], risk_required=state["risk_required"],
                  risk_records=[{key: copy.deepcopy(value) for key, value in record.items()
                                 if key not in ("computed", "agreement")}
                                for record in state["risk_records"]], summary=summary(state))
    return result
