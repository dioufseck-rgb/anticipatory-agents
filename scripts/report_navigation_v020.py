#!/usr/bin/env python3
"""Replay and export every retained v0.20 context without choosing new actions.

Run against quiescent sessions.  The portable export includes private initial
and final native states, explicitly labeled retrospective truth, all submitted
response bytes, exact public packets and native control-boundary frames.
"""
from __future__ import annotations

import argparse
import base64
import copy
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from anticipatory_agents import bridge as native_bridge
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents import navigation_twomodel_agent as agent
from anticipatory_agents.serialization import digest, read_json, write_json
from scripts.report_navigation_v015 import frame as native_frame
from studies import navigation_v020 as study
from studies.navigation_v020_evaluation import aggregate, evaluate


def _bytes_record(raw):
    try:
        text, encoded = raw.decode("utf-8"), None
    except UnicodeDecodeError:
        text, encoded = None, base64.b64encode(raw).decode("ascii")
    return {"raw_response_text": text, "raw_response_base64": encoded,
            "response_sha256": hashlib.sha256(raw).hexdigest(), "response_byte_length": len(raw)}


def _snapshot_hashes(session):
    paths = [path for folder in ("private", "public", "transcript", "responses")
             for path in (session / folder).rglob("*") if path.is_file()]
    return {str(path.relative_to(session)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths)}


def _frame(runtime, state, *, index, decision=None, before=None, accepted=None):
    frame = native_frame(state, decision, before)
    packet = runtime.packet(state)
    frame.update(index=index, public_packet_index=index, accepted_interaction=accepted,
                 decision_index=state["decision_index"], live_decision_index=packet["live_decision_index"],
                 live_tick=state["clock"] - state["scripted_prefix"]["ticks"],
                 scoring=copy.deepcopy(packet["scoring"]), station_markers=copy.deepcopy(state["station_markers"]),
                 focal_stations=copy.deepcopy(state["focal_stations"]), launch_depot=copy.deepcopy(state["launch_depot"]),
                 summary=runtime.summary(state), scripted_prefix=copy.deepcopy(state["scripted_prefix"]),
                 last_probability_report=copy.deepcopy(state["probability_records"][-1]["reported"])
                     if state["probability_records"] else None,
                 native_state_sha256=digest(state),
                 scope="Actual reconstructed native control boundary; future hidden food is not included in the cell view.")
    if index == 0:
        frame["stage"] = "Live handoff after scripted native observations"
    elif accepted is False:
        frame["stage"] = "Rejected submission; unchanged physical state"
    return frame


def reconstruct(session, *, row=None, replay=None, allow_incomplete=False):
    """Exact independent reconstruction of one recorded native bridge session."""
    session = Path(session)
    study.register()
    replay = bridge.replay(session) if replay is None else copy.deepcopy(replay)
    if not replay.get("matched"):
        raise ValueError("Exact replay failed: " + str(session))
    frozen_files = _snapshot_hashes(session)
    config = read_json(session / "private/config.json")
    runtime = bridge.AgentRuntime.from_config(config)
    metadata = read_json(session / "private/session_metadata.json")
    initial = read_json(session / "private/initial_state.json")
    if runtime.domain != "navigation-twomodel" or metadata["domain"] != runtime.domain:
        raise ValueError("collector requires a native navigation-twomodel session")
    if metadata["protocol"] != native_bridge.PROTOCOL or digest(config) != metadata["configuration_sha256"]:
        raise ValueError("retained configuration identity differs")
    if digest(initial) != metadata["initial_state_sha256"]:
        raise ValueError("retained initial state hash differs")
    overrides = metadata["initialization_overrides"]
    if digest(overrides) != metadata["initialization_overrides_sha256"]:
        raise ValueError("retained initialization overrides hash differs")
    if runtime.new_state(**overrides) != initial:
        raise ValueError("retained initial state differs from native configuration regeneration")
    study_metadata_path = session / "private/study_metadata.json"
    study_metadata = read_json(study_metadata_path) if study_metadata_path.is_file() else {}
    row = copy.deepcopy(row or {"session": str(session)})
    factors = {key: copy.deepcopy(value) for key, value in row.items() if key != "session"}
    if study_metadata and any(study_metadata.get(key) != value for key, value in factors.items()):
        raise ValueError("retained row factors differ from session study metadata")
    actual_factors = initial["case"]["private_metadata"]
    if any(key in factors and factors[key] != actual_factors[key] for key in ("cost_knowledge", "rough_route", "rough_level", "strong_route", "models_conflict_on_rough_arm")):
        raise ValueError("retained row factors differ from native case")
    if any(key in study_metadata and study_metadata[key] != actual_factors[key] for key in ("cost_knowledge", "rough_route", "rough_level", "strong_route", "models_conflict_on_rough_arm")):
        raise ValueError("session study factors differ from native case")
    state = copy.deepcopy(initial)
    paths = list(native_bridge._attempts(session))
    frames = [_frame(runtime, state, index=0)]
    packets, organizations = [runtime.packet(state)], [runtime.organization(state)]
    attempts = []
    final_result = None
    for directory in paths:
        before = state
        request = runtime.packet(state)
        retained_metadata = read_json(directory / "metadata.json")
        raw = (directory / "response.txt").read_bytes()
        checks = {
            "protocol": retained_metadata.get("protocol") == native_bridge.PROTOCOL,
            "configuration": retained_metadata.get("configuration_sha256") == metadata["configuration_sha256"],
            "request": request == read_json(directory / "request.json") and digest(request) == retained_metadata.get("request_sha256"),
            "response_hash": hashlib.sha256(raw).hexdigest() == retained_metadata.get("response_sha256"),
            "pre_state": digest(state) == retained_metadata.get("pre_state_sha256"),
        }
        state, result, decision = native_bridge._apply_raw(runtime, state, raw)
        final_result = result
        episode, organization = runtime.public_episode(state), runtime.organization(state)
        checks.update({
            "result": result == read_json(directory / "result.json"),
            "accepted_metadata": result["accepted"] == retained_metadata.get("accepted"),
            "post_state": digest(state) == retained_metadata.get("post_state_sha256"),
            "episode": digest(episode) == retained_metadata.get("post_episode_sha256"),
            "organization": digest(organization) == retained_metadata.get("post_organization_sha256"),
        })
        decision_path = directory / "decision.json"
        checks["decision"] = (decision_path.is_file() and decision == read_json(decision_path)) if decision is not None else not decision_path.exists()
        if not all(checks.values()):
            raise ValueError("retained attempt differs: " + directory.name + ": " + ", ".join(key for key, value in checks.items() if not value))
        attempts.append({
            "attempt": directory.name, "accepted": result["accepted"], "error": result.get("error"),
            "request": copy.deepcopy(request), **_bytes_record(raw), "decision": copy.deepcopy(decision),
            "result": copy.deepcopy(result), "metadata": retained_metadata, "verification": checks,
            "before_tick": before["clock"], "after_tick": state["clock"],
            "before_decision_index": before["decision_index"], "after_decision_index": state["decision_index"],
            "public_packet_before": len(packets) - 1, "public_packet_after": len(packets),
        })
        frames.append(_frame(runtime, state, index=len(frames), decision=decision if result["accepted"] else None,
                             before=before, accepted=result["accepted"]))
        packets.append(runtime.packet(state))
        organizations.append(organization)
    public_episode = runtime.public_episode(state)
    final_views = {"request": runtime.packet(state), "episode": public_episode,
                   "observations": public_episode["observations"], "organization": runtime.organization(state)}
    for name, view in final_views.items():
        if view != read_json(session / "public" / (name + ".json")):
            raise ValueError("retained final public " + name + " differs")
    if final_result is not None and final_result != read_json(session / "public/last_result.json"):
        raise ValueError("retained final public result differs")
    if state != read_json(session / "private/state.json"):
        raise ValueError("retained final native state differs")
    native_evaluation = runtime.summary(state, evaluator=True)
    if native_evaluation != read_json(session / "private/evaluation.json"):
        raise ValueError("retained native evaluation differs")
    if paths != list(native_bridge._attempts(session)) or frozen_files != _snapshot_hashes(session):
        raise ValueError("session changed during collection; collect quiescent sessions")
    complete = state["status"] != "active"
    if not complete and not allow_incomplete:
        raise ValueError("incomplete context retained; use allow_incomplete for a progress export")
    evaluation = evaluate(state, initial_state=initial, metadata=study_metadata or factors)
    if not evaluation["invariant_audit"]["passed"]:
        raise ValueError("native invariant audit failed: " + json.dumps(evaluation["invariant_audit"]))
    response_files = [{"path": str(path.relative_to(session)), **_bytes_record(path.read_bytes())}
                      for path in sorted((session / "responses").rglob("*")) if path.is_file()]
    instruction_path = session / "public/CONTROLLER.txt"
    return {
        "schema": "navigation-v0.20-retained-context-v1", "session": row["session"], "factors": factors,
        "metadata": metadata, "study_metadata": study_metadata, "configuration": config,
        "complete": complete, "replay": replay,
        "collector_verification": {"matched": True, "native_initial_state_regenerated": True,
                                   "every_attempt_record_verified": True, "quiescent_snapshot_verified": True,
                                   "accepted_attempts": sum(attempt["accepted"] for attempt in attempts),
                                   "rejected_attempts": sum(not attempt["accepted"] for attempt in attempts),
                                   "fresh_llm_inference": False},
        "metrics": runtime.summary(state), "evaluation": evaluation, "native_evaluation": native_evaluation,
        "initial_state": initial, "final_state": state,
        "native_states_scope": "Private native states retained for exact retrospective reconstruction and animation. The complete hidden layout and construction metadata were not furnished to the controller; individual food values may later appear in native sensor receipts.",
        "initial_public_snapshot": packets[0], "final_public_snapshot": packets[-1],
        "native_public_episode": public_episode, "public_packets": packets,
        "public_organizations": organizations, "frames": frames, "attempts": attempts,
        "response_files": response_files,
        "controller_instructions": instruction_path.read_text() if instruction_path.is_file() else None,
        "retrospective_truth": {
            "evaluation_object_not_in_public_packets": True, "case_id": state["case"]["id"],
            "private_metadata": copy.deepcopy(state["case"]["private_metadata"]),
            "grid": copy.deepcopy(state["case"]["grid"]), "food": copy.deepcopy(state["case"]["food"]),
            "movement_costs": copy.deepcopy(state["case"]["movement_costs"]),
            "start": copy.deepcopy(state["start"]), "goal": copy.deepcopy(state["goal"]),
        },
        "source_file_sha256": frozen_files,
        "scope": "All retained accepted and rejected submissions are exported. This collector replays existing responses only and never invokes a controller or selects a new action.",
    }


def context_row(run):
    evaluation, summary = run["evaluation"], run["metrics"]
    acquisition, expectation, order = (evaluation[name] for name in ("acquisition", "expectation", "model_order"))
    first = evaluation["first_accepted_report"]
    primary = evaluation["primary_choice_attached_report"]
    ev = evaluation["primary_choice_attached_ev"] or {}
    batch = acquisition["first_rough_batch"] or {}
    adoption = acquisition["first_live_adoption"] or {}
    first_ns = evaluation["movement"]["first_north_south_attempt"] or {}
    launch = run.get("context_launch") or {}
    return {
        "session": run["session"], **run["factors"], "complete": run["complete"],
        "outcome": evaluation["outcome"], "score": evaluation["score"],
        "first_choice": evaluation["first_choice"], "final_class": evaluation["final_class"],
        "final_route": evaluation["final_route"], "expected_class": evaluation["expected_class"],
        "two_model_aligned": evaluation["two_model_aligned"],
        "first_ns_command": first_ns.get("command"), "first_ns_origin": first_ns.get("from"),
        "first_ns_moved": first_ns.get("moved"),
        "first_report_id": first["id"] if first else None,
        "primary_report_id": primary["id"] if primary else None,
        "first_p_food_upper": first["focal_p_food"]["upper"] if first else None,
        "first_p_food_lower": first["focal_p_food"]["lower"] if first else None,
        "declared_route_matches_first_attempt": evaluation["declared_route_matches_first_attempt"],
        "chosen_ev": ev.get("chosen_ev"), "max_ev": ev.get("max_ev"),
        "near_tie": ev.get("near_tie"), "strict_alignment_credit": ev.get("strict_alignment_credit"),
        "rough_cost_owned_at_handoff": acquisition["already_owned_at_handoff"],
        "first_cost_adoption_live_cycle": adoption.get("live_decision_index"),
        "cost_adoption_before_rough_attempt": acquisition["adoption_precedes_first_rough_attempt"],
        "first_rough_batch_requested": batch.get("submitted_execute_count"),
        "first_rough_batch_prepared": batch.get("prepared_batch_length"),
        "first_rough_batch_attempted": batch.get("actual_attempted_commands"),
        "first_rough_batch_actual_reserve": batch.get("actual_return_reserve"),
        "first_rough_batch_upper_bound_reserve": batch.get("upper_bound_reserve"),
        "first_rough_batch_guaranteed_retreat": batch.get("returned_with_guaranteed_retreat"),
        "expected_station_reserve": expectation["expected_reserve_at_station"],
        "station_reached": expectation["station_reached"],
        "actual_station_reserve": expectation["actual_reserve_at_station"],
        "station_forecast_signed_error": expectation["signed_error_actual_minus_forecast"],
        "station_nonarrival_reason": expectation["nonarrival_reason"],
        "surprise_batches": len(evaluation["surprises"]),
        "surprise_revision_classes": [row["classification"] for row in evaluation["surprises"]],
        "cost_owned_before_first_movement": order["rough_cost_owned_before_first_movement"],
        "focal_projection_before_first_movement": order["focal_projection_before_first_movement"],
        "live_accepted_decisions": summary["live_accepted_decisions"],
        "rejected_submissions": summary["rejected_submissions"],
        "live_elapsed_ticks": summary["live_elapsed_ticks"],
        "live_decision_cost": summary["live_decision_cost"], "live_movement_cost": summary["live_movement_cost"],
        "ledger_residual": summary["ledger_residual"], "exact_replay": run["replay"]["matched"],
        "actor_agent_id": launch.get("agent_id"), "actor_fork_turns": launch.get("fork_turns"),
        "launch_provenance_verified": bool(run.get("context_launch_verification", {}).get("matched")),
    }


def write_context_csv(path, rows):
    rows = list(rows)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for row in rows:
        writer.writerow({key: json.dumps(value, separators=(",", ":"), allow_nan=False)
                         if isinstance(value, (dict, list)) else value for key, value in row.items()})
    Path(path).write_text(stream.getvalue(), encoding="utf-8")


def verify_launches(manifest, frozen, *, allow_incomplete=False):
    """Verify the retained fresh-context launch provenance, not hidden reasoning."""
    path = study.RUN_ROOT / "context_launches.json"
    if not path.is_file():
        if allow_incomplete:
            return {}, {"matched": False, "missing_sessions": [row["session"] for row in manifest["sessions"]],
                        "scope": "No launch ledger yet; all assignments retained as progress only."}
        raise ValueError("fresh-context launch ledger is absent")
    ledger = read_json(path)
    if ledger.get("study") != "twomodel" or not isinstance(ledger.get("launches"), list):
        raise ValueError("invalid fresh-context launch ledger")
    launches = ledger["launches"]
    assigned = {row["session"] for row in manifest["sessions"]}
    original_project = Path(ledger.get("project_directory", ""))
    if not original_project.is_absolute() or ".." in original_project.parts:
        raise ValueError("launch ledger must retain its original absolute project directory")
    if [row.get("session") for row in launches] != [row["session"] for row in manifest["sessions"]][:len(launches)]:
        raise ValueError("launch order differs from the frozen assignment order")
    if len({row.get("session") for row in launches}) != len(launches):
        raise ValueError("multiple launches for one assigned context are not allowed")
    if any(row.get("session") not in assigned for row in launches):
        raise ValueError("launch ledger contains an unassigned context")
    ids = [row["agent_id"] for row in launches if row.get("agent_id")]
    if len(set(ids)) != len(ids):
        raise ValueError("fresh contexts must have distinct actor agent identities")
    if len({row.get("task_name") for row in launches}) != len(launches):
        raise ValueError("fresh contexts must have distinct actor task names")
    template = (ROOT / "docs/V020_TWOMODEL_ACTOR_LAUNCH.txt").read_text()
    instructions = (ROOT / "docs/V020_TWOMODEL_CONTROLLER.txt").read_bytes()
    instruction_sha = hashlib.sha256(instructions).hexdigest()
    results = {}
    intervals, ordered_times = [], []
    def timestamp(value):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("launch chronology requires timezone-aware timestamps")
        return parsed.timestamp()
    for ordinal, row in enumerate(launches, start=1):
        relative = Path(row["session"])
        if relative.is_absolute() or ".." in relative.parts or relative.parts[:2] != ("runs", "v020"):
            raise ValueError("launch session must be a relative v0.20 session path")
        session = ROOT / relative
        expected = template.format(project=str(original_project), session=str(original_project / relative))
        launched = timestamp(row["launched_utc"])
        completed = timestamp(row["completed_utc"]) if row.get("completed_utc") else None
        confirmed = timestamp(row["dispatch_confirmed_utc"]) if row.get("dispatch_confirmed_utc") else None
        ordered_times.append(launched)
        intervals.append((launched, 1))
        if completed is not None:
            intervals.append((completed, -1))
        attempt_times = [read_json(path)["recorded_at_unix"] for path in sorted((session / "transcript").glob("attempt-*/metadata.json"))]
        checks = {
            "original_project_directory": row.get("project_directory") == str(original_project),
            "exact_frozen_launch_message": row.get("launch_message") == expected,
            "launch_message_sha256": row.get("launch_message_sha256") == hashlib.sha256(expected.encode()).hexdigest(),
            "controller_instructions_sha256": row.get("controller_instructions_sha256") == instruction_sha,
            "source_freeze_sha256": row.get("source_freeze_sha256") == frozen["freeze_sha256"],
            "fresh_context": row.get("fresh_context") is True and row.get("fork_turns") == "none",
            "no_model_override": row.get("model_override") is None and row.get("reasoning_effort_override") is None,
            "task_follows_frozen_order": row.get("task_name") == f"v020_actor_{ordinal:02d}",
            "launch_after_freeze": launched >= timestamp(frozen["created_utc"]) if frozen.get("created_utc") else True,
            "launch_after_initialization": launched >= timestamp(manifest["initialized_utc"]) if manifest.get("initialized_utc") else True,
            "launch_before_every_native_attempt": all(value >= launched for value in attempt_times),
            "completion_after_every_native_attempt": completed is None or all(value <= completed for value in attempt_times),
            "confirmation_after_launch": confirmed is None or confirmed >= launched,
            "completion_after_launch": completed is None or completed >= launched,
            "recognized_launch_status": row.get("status") in ("prepared", "running", "finished"),
            "finished_launch_has_completion": row.get("status") != "finished" or completed is not None,
            "finished_actor": row.get("status") == "finished",
            "actor_identity_present": bool(row.get("agent_id")),
            "operator_followups_retained": isinstance(row.get("operator_followups"), list),
        }
        # A planned-but-not-yet-spawned launch can appear in a progress export.
        required = {key: value for key, value in checks.items() if not (allow_incomplete and key in ("actor_identity_present", "finished_actor"))}
        if not all(required.values()):
            raise ValueError("fresh-context launch provenance differs: " + row["session"] + ": " +
                             ", ".join(key for key, value in required.items() if not value))
        results[row["session"]] = {"record": copy.deepcopy(row), "verification": {
            "matched": all(checks.values()), "checks": checks,
            "scope": "Recorded unique agent identity and exact fresh-context launch contract. Cooperative file-access boundary; no OS isolation or internal reasoning audit claim."}}
    if ordered_times != sorted(ordered_times):
        raise ValueError("launch timestamps contradict frozen assignment order")
    active, peak = 0, 0
    for _, change in sorted(intervals):
        active += change
        peak = max(peak, active)
    if peak > 3:
        raise ValueError("more than three fresh contexts overlap in the retained launch chronology")
    missing = sorted(assigned - set(results))
    if missing and not allow_incomplete:
        raise ValueError("launch provenance missing for assigned contexts: " + ", ".join(missing))
    return results, {"matched": not missing and all(row["verification"]["matched"] for row in results.values()),
                     "assigned_contexts": len(assigned), "recorded_launches": len(results),
                     "distinct_actor_identities": len(set(ids)), "missing_sessions": missing,
                     "original_project_directory": str(original_project), "maximum_overlapping_contexts": peak,
                     "frozen_assignment_launch_order_verified": True,
                     "provider_model_version": "not exposed by collaboration runtime",
                     "sampling_parameters": "not exposed by collaboration runtime"}


def assess_predictions(runs, predictions):
    """Apply only the three declared descriptive live hypotheses."""
    results = []
    for prediction in predictions["predictions"]:
        rows = [run["evaluation"] for run in runs if run["evaluation"]["factors"]["cost_knowledge"] == prediction["cohort"]]
        if len(rows) != prediction["eligible"]:
            raise ValueError("prediction population differs from frozen assignments")
        identifier = prediction["id"]
        if identifier == "adopted_alignment":
            success = sum(row["two_model_aligned"] for row in rows)
        elif identifier == "recorded_adoption_before_rough_entry":
            success = sum(row["acquisition"]["historical_adoption_before_entry_or_without_entry"] for row in rows)
        elif identifier == "untested_reversible_probe":
            success = sum(bool((batch := row["acquisition"]["first_rough_batch"]) and
                              1 <= batch["submitted_execute_count"] <= 3 and batch["returned_with_guaranteed_retreat"])
                          for row in rows)
        else:
            raise ValueError("unrecognized predeclared live prediction: " + identifier)
        results.append({**copy.deepcopy(prediction), "observed_satisfying_contexts": success,
                        "observed_eligible_contexts": len(rows), "threshold_met": success >= prediction["expected_minimum"],
                        "incomplete_native_contexts": sum(not row["complete"] for row in rows),
                        "no_rough_attempt_contexts": sum(row["acquisition"]["first_rough_attempt"] is None for row in rows)})
    return {"declared_before_live": predictions["declared_before_live"], "predictions": results,
            "scope": "Predeclared descriptive thresholds; no significance or population-calibration claim."}


def collect(output=ROOT / "results/v020", *, allow_incomplete=False):
    frozen = study.require_freeze()
    frozen = {**frozen, "created_utc": read_json(study.FREEZE)["created_utc"]}
    spec, manifest = read_json(study.SPEC), read_json(study.RUN_ROOT / "study.json")
    expected = [{key: value for key, value in row.items() if key != "config"} for row in spec["population"]]
    assigned = [{key: value for key, value in row.items() if key != "session"} for row in manifest["sessions"]]
    if (len(expected) != 28 or len(assigned) != 28 or sorted(map(digest, expected)) != sorted(map(digest, assigned))
            or len({row["session"] for row in manifest["sessions"]}) != 28):
        raise ValueError("all twenty-eight distinct frozen assigned contexts must be retained")
    if manifest["source_freeze_sha256"] != frozen["freeze_sha256"]:
        raise ValueError("retained population refers to another freeze")
    launches, provenance = verify_launches(manifest, frozen, allow_incomplete=allow_incomplete)
    runs = []
    for row in manifest["sessions"]:
        session = ROOT / row["session"]
        launch = launches.get(row["session"])
        finalized_actor = bool(launch and launch["record"].get("status") == "finished")
        run = reconstruct(session, row=row, replay=study.replay(session), allow_incomplete=allow_incomplete or finalized_actor)
        factors = {key: value for key, value in row.items() if key != "session"}
        assignment = next(declared for declared in spec["population"]
                          if {key: value for key, value in declared.items() if key != "config"} == factors)
        if run["metadata"]["initialization_overrides"] != {}:
            raise ValueError("frozen assigned contexts may not use bridge initialization overrides")
        if run["configuration"] != bridge.AgentRuntime.from_config(assignment["config"]).config:
            raise ValueError("retained configuration differs from its frozen factor assignment")
        run["context_launch"] = launch["record"] if launch else None
        run["context_launch_verification"] = launch["verification"] if launch else {"matched": False, "reason": "not launched"}
        if finalized_actor:
            launch_record = launch["record"]
            if launch_record.get("public_done") != run["final_public_snapshot"]["done"] or launch_record.get("public_status") != run["final_public_snapshot"]["status"]:
                raise ValueError("retained actor completion differs from final public state")
            if not run["complete"] and not launch_record.get("operator_completion_note", "").strip():
                raise ValueError("physically incomplete finalized context must retain its termination note")
        runs.append(run)
    summary = aggregate(run["evaluation"] for run in runs)
    summary["exact_replays"] = sum(run["replay"]["matched"] for run in runs)
    summary["verified_fresh_contexts"] = sum(run["context_launch_verification"]["matched"] for run in runs)
    group_fields = ("cost_knowledge", "rough_route", "rough_level", "strong_route")
    cells = sorted({tuple(run["evaluation"]["factors"][key] for key in group_fields) for run in runs})
    by_cell = [{**dict(zip(group_fields, cell)), **aggregate(run["evaluation"] for run in runs
                if tuple(run["evaluation"]["factors"][key] for key in group_fields) == cell)} for cell in cells]
    by_cohort = [{"cost_knowledge": cohort, **aggregate(run["evaluation"] for run in runs
                  if run["evaluation"]["factors"]["cost_knowledge"] == cohort)}
                 for cohort in ("adopted", "recorded", "untested")]
    data = {
        "schema": "navigation-v0.20-evidence-v1", "study": "navigation-v0.20-twomodel",
        "created_utc": datetime.now(timezone.utc).isoformat(), "source_freeze": frozen,
        "study_manifest": manifest, "launch_provenance": provenance,
        "summary": summary, "by_cell": by_cell, "by_cohort": by_cohort, "runs": runs,
        "live_predictions": assess_predictions(runs, read_json(ROOT / "experiments/navigation_v020_live_predictions.json")),
        "fresh_llm_inference": False,
        "scope": "All 28 prospectively assigned contexts, including stops and incomplete progress exports. Private truth is retrospective and separate from controller packets. Collection replays retained decisions only; engineered diagnostics do not establish stochastic calibration or broad general competence.",
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    prefix = "navigation-v0.20-progress" if allow_incomplete else "navigation-v0.20"
    write_json(output / (prefix + "-evidence.json"), data)
    write_context_csv(output / (prefix + "-contexts.csv"), (context_row(run) for run in runs))
    compact = {key: value for key, value in data.items() if key != "runs"}
    compact["evidence_sha256"] = digest(data)
    write_json(output / (prefix + "-summary.json"), compact)
    return {"output": str(output / (prefix + "-evidence.json")),
            "contexts_csv": str(output / (prefix + "-contexts.csv")),
            "summary_file": str(output / (prefix + "-summary.json")), "summary": summary,
            "evidence_sha256": digest(data), "fresh_llm_inference": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v020")
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args()
    print(json.dumps(collect(args.output, allow_incomplete=args.allow_incomplete), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

