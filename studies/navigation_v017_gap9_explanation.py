"""Post hoc description of retained gap-9 exception traces; no engine runs.

This module imports no simulator, planner, controller, or replay runner. It
reads the delivered v0.16 records, checks their receipt arithmetic, and exports
the existing decision trajectories and a trace-grounded explanation.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/v017"
SOURCES = {
    "live": "results/v016/navigation-v0.16-gap9.json",
    "projector_traces": "results/v016/navigation-v0.16-projector-traces.json",
    "projector_summaries": "results/v016/navigation-v0.16-projectors.json",
    "fee_sweep": "results/v016/navigation-v0.16-fee-gap.json",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads((ROOT / path).read_text())


def first_disclosure(observations, target):
    for observation in observations:
        for cell in observation["cells"]:
            if [cell["x"], cell["y"]] == list(target):
                return observation, cell["food"]
    return None, None


def trace_record(trace_id, source, pointer, observations, events, plans,
                 execution_models, map_models, metrics, *, session=None,
                 packets=None, boundaries=None):
    by_observation = {o["id"]: o for o in observations}
    by_plan = {p["id"]: p for p in plans}
    assert [e["decision_index"] for e in events] == list(range(len(events)))
    assert [oid for e in events for oid in e["result"]["observation_ids"]] == [
        o["id"] for o in observations if o["command"] is not None]
    assert len(events) == metrics["accepted_decisions"]
    assert len(observations) - 1 == metrics["elapsed_ticks"]
    assert sum(o["movement_cost"] for o in observations) == metrics["movement_cost"]
    assert sum(o["meal_gain"] for o in observations) == metrics["meal_gain"]
    assert sum(e["decision_fee"] for e in events) == metrics["decision_cost"]
    assert 1000 + metrics["meal_gain"] - metrics["movement_cost"] - metrics["decision_cost"] == metrics["energy"]

    seen = {(c["x"], c["y"]) for c in observations[0]["cells"]}
    rows = []
    for index, event in enumerate(events):
        before, after, decision, result = event["before"], event["after"], event["decision"], event["result"]
        receipts = [by_observation[oid] for oid in result["observation_ids"]]
        reserve = before["energy"] - event["decision_fee"]
        new_food = []
        for receipt in receipts:
            assert receipt["energy_before"] == reserve
            reserve = reserve - receipt["movement_cost"] + receipt["meal_gain"]
            assert receipt["energy_after"] == reserve
            for cell in receipt["cells"]:
                key = (cell["x"], cell["y"])
                if key not in seen and cell["food"]:
                    new_food.append({"cell": list(key), "observation_id": receipt["id"],
                                     "physical_disclosure_tick": receipt["returned_at_tick"],
                                     "controller_receives_at_tick": after["tick"]})
                seen.add(key)
        assert reserve == after["energy"]
        plan = by_plan[result["plan_id"]]
        rows.append({
            "trace_id": trace_id, "decision_index": index,
            "tick_start": before["tick"], "position_start": before["position"],
            "reserve_start": before["energy"], "decision_fee": event["decision_fee"],
            "commands": [o["command"] for o in receipts],
            "requested_commands": result["requested_commands"],
            "executed_commands": result["executed_commands"],
            "tick_end": after["tick"], "position_end": after["position"],
            "reserve_end": after["energy"], "status_end": after["status"],
            "plan_id": plan["id"], "plan_target": plan["target"],
            "plan_mode": plan["mode"], "preparation": plan["preparation"],
            "plan_required_food": plan["required_food"],
            "stored_shadow_reachable": plan.get("shadow", {}).get("reachable"),
            "projection_influenced_feasibility": plan.get("projection_influenced_feasibility"),
            "projection_influenced_path": plan.get("projection_influenced_path"),
            "before_map_id": before["map_model_id"], "after_map_id": after["map_model_id"],
            "before_execution_model_id": before["execution_model_id"],
            "after_execution_model_id": after["execution_model_id"],
            "updates": decision.get("updates", {}), "rationale": decision["rationale"],
            "anticipation": decision["anticipation"], "newly_disclosed_food": new_food,
            "receipt_ids": result["observation_ids"],
            "source": {"file": source, "json_pointer": pointer + f"/events/{index}"},
        })

    critical, absent = first_disclosure(observations, (23, 1))
    alternate, present = first_disclosure(observations, (21, 3))
    assert absent is False and present is True and critical["id"] == alternate["id"]
    assert critical["to"] == [21, 1]
    critical_index = critical["created_at_decision"]
    controlling_event = events[critical_index]
    last_refill = [o for o in observations if o["ate"] and o["to"] == [14, 1]
                   and o["returned_at_tick"] < critical["returned_at_tick"]][-1]
    departure_receipts = [o for o in observations
                          if last_refill["returned_at_tick"] < o["returned_at_tick"] <= critical["returned_at_tick"]]
    assert len(departure_receipts) == 7 and all(o["command"] == "E" for o in departure_receipts)
    after_refill_fees = [e for e in events
                        if e["before"]["tick"] >= last_refill["returned_at_tick"]
                        and e["decision_index"] <= critical_index]
    movement = sum(o["movement_cost"] for o in departure_receipts)
    fees = sum(e["decision_fee"] for e in after_refill_fees)
    assert movement == 750 and last_refill["energy_after"] - movement - fees == critical["energy_after"]
    first_meal = next(o for o in observations if o["ate"] and o["to"] == [5, 1])
    shared_anchor = next(r for r in rows if r["position_start"] == [12, 1])
    assert shared_anchor["reserve_start"] == 230 and shared_anchor["decision_index"] == 4
    # The revealed branch is two known plain cells followed by an in-cycle
    # EAT. This is public receipt arithmetic, not a simulated intervention.
    branch_cost = 20 + 2 * 100
    control_at_entry = controlling_event["after"]["tick"] == critical["returned_at_tick"]
    critical_fact = {
        "observation_id": critical["id"], "observation_sequence": critical["sequence"],
        "physical_disclosure_tick": critical["returned_at_tick"],
        "position": critical["to"], "reserve_at_physical_disclosure": critical["energy_after"],
        "reveals": [{"cell": [23, 1], "food": False}, {"cell": [21, 3], "food": True}],
        "decision_index": critical_index, "paid_cycles_through_disclosure": critical_index + 1,
        "control_returns_at_entry": control_at_entry,
        "controller_receives_at_tick": controlling_event["after"]["tick"],
        "control_boundary_position": controlling_event["after"]["position"],
        "control_boundary_reserve": controlling_event["after"]["energy"],
        "newly_disclosed_branch_commands": ["S", "S", "EAT"],
        "newly_disclosed_branch_cost_from_entry_including_fresh_fee": branch_cost,
        "branch_margin_at_entry_if_control_returned": critical["energy_after"] - branch_cost,
        "branch_margin_is_actual_control_boundary": control_at_entry,
        "source": {"file": source, "json_pointer": pointer + f"/observations/{observations.index(critical)}"},
        "last_refill": {"observation_id": last_refill["id"], "tick": last_refill["returned_at_tick"],
                        "decision_index": last_refill["created_at_decision"], "reserve_before": last_refill["energy_before"],
                        "reserve_after": last_refill["energy_after"], "meal_gain": last_refill["meal_gain"]},
        "since_last_refill": {"commands": [o["command"] for o in departure_receipts],
                              "receipt_ids": [o["id"] for o in departure_receipts],
                              "movement_cost": movement, "decision_fees": fees,
                              "fee_decision_indices": [e["decision_index"] for e in after_refill_fees]},
    }
    later_food = {}
    for target in ((28, 3), (30, 3)):
        observation, food = first_disclosure(observations, target)
        if observation:
            event = events[observation["created_at_decision"]]
            later_food[','.join(map(str, target))] = {
                "food": food, "observation_id": observation["id"],
                "physical_disclosure_tick": observation["returned_at_tick"],
                "controller_receives_at_tick": event["after"]["tick"],
                "controller_position": event["after"]["position"],
                "controller_reserve": event["after"]["energy"],
            }
    result = {
        "trace_id": trace_id, "session": session, "source": {"file": source, "json_pointer": pointer},
        "metrics": {k: metrics[k] for k in ("outcome", "elapsed_ticks", "accepted_decisions", "movement_cost",
                                             "decision_cost", "meal_gain", "meals", "energy", "successful_moves", "failed_moves")},
        "receipt_arithmetic_verified": True, "decisions": rows,
        "first_station_meal": {"tick": first_meal["returned_at_tick"], "receipt_id": first_meal["id"],
                               "energy_before": first_meal["energy_before"], "energy_after": first_meal["energy_after"],
                               "paid_cycles": first_meal["created_at_decision"] + 1},
        "shared_premeal_anchor": {k: shared_anchor[k] for k in ("decision_index", "tick_start", "position_start", "reserve_start")},
        "critical_sensor": critical_fact, "later_food_disclosures": later_food,
        "meals": [{k: o[k] for k in ("id", "returned_at_tick", "created_at_decision", "to", "energy_before", "energy_after", "meal_gain")}
                  for o in observations if o["ate"]],
        "cost_models": [{"id": m["id"], "created_at_decision": m["created_at_decision"], "costs": m["costs"]}
                        for m in execution_models],
        "food_model_records": [{
            **{key: model[key] for key in ("id", "created_at_decision", "created_at_tick", "sequence", "reason", "patterns", "projections")},
            "observed_food_cells": {cell: claim for cell, claim in model["observed"].items() if claim["food"]},
            "critical_observed_claims": {cell: model["observed"][cell] for cell in ("23,1", "21,3", "28,3", "30,3", "32,1") if cell in model["observed"]},
            "source": {"file": source, "json_pointer": pointer + f"/{'model_history' if session else 'map_models'}/{index}"},
        } for index, model in enumerate(map_models)],
    }
    if boundaries:
        result["retained_recovery_boundaries"] = [{
            **{key: boundary[key] for key in ("boundary_index", "decision_index", "tick", "position", "reserve", "status", "terminal", "established_recovery_margin", "established_recovery_destination", "established_recovery_required_energy")},
            "source": {"file": source, "json_pointer": pointer + f"/control_boundaries/{index}"},
        } for index, boundary in enumerate(boundaries)]
    if packets:
        result["remaining_route_after_short_arrival"] = {
            "packet_boundary": 5, "tick": packets[5]["tick"],
            "status": packets[5]["route_validity"]["status"],
            "reasons": packets[5]["route_validity"]["reasons"],
            "first_invalid_command_index": packets[5]["route_validity"]["first_invalid_command_index"],
            "source": {"file": source, "json_pointer": pointer + "/public_packets/5/route_validity"},
        }
    return result


def build():
    hashes_before = {key: sha(ROOT / path) for key, path in SOURCES.items()}
    live, traces, projectors, sweep = (read(SOURCES[key]) for key in ("live", "projector_traces", "projector_summaries", "fee_sweep"))
    results = []
    for index, run in enumerate(live["runs"]):
        if run["condition"] != "gap9_exception":
            continue
        results.append(trace_record(
            f"live_exception_{run['replicate']}", SOURCES["live"], f"/runs/{index}",
            run["observations"], run["events"], run["plans"], run["self_model_history"], run["model_history"], run["metrics"],
            session=run["session"], packets=run["public_packets"], boundaries=run["control_boundaries"]))
    for index, trace in enumerate(traces["traces"]):
        if trace["gap"] != 9 or not trace["exception"]:
            continue
        state = trace["state"]
        summary = next(r for r in projectors["rows"] if r["gap"] == 9 and r["exception"] and r["policy"] == trace["policy"])
        assert trace["original_summary_exactly_reproduced"] is True
        results.append(trace_record(trace["policy"], SOURCES["projector_traces"], f"/traces/{index}/state",
                                    state["observations"], state["events"], state["plans"], state["execution_models"], state["map_models"], summary))
    assert len(results) == 5 and len({r["trace_id"] for r in results}) == 5
    assert all(r["cost_models"][1]["created_at_decision"] == 1 and r["cost_models"][1]["costs"]["rough"] == 125 for r in results)
    assert all(r["critical_sensor"]["reserve_at_physical_disclosure"] == (230 if r["trace_id"].startswith("live") else 210) for r in results)
    oracle = next(row for row in sweep["rows"] if row["gap"] == 9 and row["exception"]
                  and row["decision_fee"] == 20 and row["policy"] == "oracle")
    document = {
        "study": "navigation-v0.17-gap9-explanation", "analysis_status": "post_hoc_descriptive",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "method": "Read and reconcile retained v0.16 receipts, decisions, models, plans, shadows and public packets. No simulator, planner, controller, replay runner, rollout or intervention is executed.",
        "source_files": {key: {"path": path, "sha256": hashes_before[key]} for key, path in SOURCES.items()},
        "energy_units": "Integer hundredths; 100 subunits = 1 energy unit.",
        "population": {"live_exception_episodes": 3, "retained_projector_traces": 2, "decisions": sum(len(r["decisions"]) for r in results), "new_runs": 0},
        "reference_summary": {key: oracle[key] for key in ("outcome", "elapsed_ticks", "accepted_decisions", "movement_cost", "decision_cost", "meals", "energy")},
        "matched_checkpoint_comparison": {
            "checkpoint": [21, 1], "live_command_tick": 23, "projector_physical_command_tick": 29,
            "live_paid_cycles": 7, "projector_paid_cycles": 8,
            "command_difference": 6, "bootstrap_extra_projector_commands": 4,
            "phase_detour_extra_projector_commands": 2,
            "bootstrap_extra_movement_cost_erased_by_first_refill": 425,
            "phase_detour_extra_movement_cost": 225,
            "last_refill_to_checkpoint_movement_cost_both": 750,
            "live_postrefill_fee": 20, "projector_postrefill_fees": 40,
            "live_reserve": 230, "projector_reserve": 210, "newly_seen_refill_cost": 220,
            "live_refill_margin": 10, "projector_refill_margin": -10,
            "qualification": "Commit passes this physical checkpoint inside a batch and cannot act on its receipt then. Look returns control there. The branch margin is newly disclosed onward refill feasibility, not guaranteed retreat to previously established food before the approach.",
        },
        "claims": [
            {"claim": "All five traces learn rough cost 125 at decision 1; differential cost learning does not explain the outcome gap.", "status": "recorded"},
            {"claim": "The early four-command bootstrap detour costs 425 extra but its energy effect is erased by the common refill at [5,1].", "status": "receipt_arithmetic"},
            {"claim": "The three live controllers explicitly stop a batch after the [14,1] meal, then replace the invalidated fee schedule and refill after the next fee.", "status": "recorded_decisions_and_packets"},
            {"claim": "At the exception disclosure, look obtains the right observation with too little energy; commit does not return control before attempting the false station meal.", "status": "recorded"},
            {"claim": "After the exception, every live controller eventually projects food at [30,3]; that projection is false, while actual food at [28,3] is disclosed in time to support completion.", "status": "recorded"},
            {"claim": "Stored projection-removal shadows support influence on particular preparations, not episode-level necessity or calibrated forecasting.", "status": "scope_limit"},
        ],
        "traces": results,
    }
    hashes_after = {key: sha(ROOT / path) for key, path in SOURCES.items()}
    assert hashes_before == hashes_after
    document["source_bytes_unchanged"] = True
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "navigation-v0.17-gap9-explanation.json"
    target.write_text(json.dumps(document, indent=2, allow_nan=False) + "\n")
    rows = [row for trace in results for row in trace["decisions"]]
    fields = ["trace_id", "decision_index", "tick_start", "position_start", "reserve_start", "decision_fee",
              "commands", "requested_commands", "executed_commands", "tick_end", "position_end", "reserve_end", "status_end",
              "plan_id", "plan_target", "plan_mode", "preparation", "before_map_id", "after_map_id",
              "after_execution_model_id", "stored_shadow_reachable", "projection_influenced_feasibility",
              "updates", "newly_disclosed_food", "receipt_ids", "rationale", "anticipation", "source"]
    with (OUT / "navigation-v0.17-gap9-explanation.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, separators=(",", ":")) if isinstance(value, (dict, list)) else value
                             for key, value in row.items()})
    return {"output": str(target), "trace_count": len(results), "decision_rows": len(rows), "new_runs": 0,
            "source_bytes_unchanged": True, "all_receipt_arithmetic_verified": True}


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
