#!/usr/bin/env python3
"""Replay and export every retained v0.19 context without choosing new actions.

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
from anticipatory_agents import navigation_fork_agent as agent
from anticipatory_agents.serialization import digest, read_json, write_json
from scripts.report_navigation_v015 import frame as native_frame
from studies import navigation_v019 as study
from studies.navigation_v019_evaluation import aggregate, evaluate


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
    if runtime.domain != "navigation-fork" or metadata["domain"] != runtime.domain:
        raise ValueError("collector requires a native navigation-fork session")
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
    if any(key in factors and factors[key] != actual_factors[key] for key in ("evidence", "upper_marker")):
        raise ValueError("retained row factors differ from native case")
    if any(key in study_metadata and study_metadata[key] != actual_factors[key] for key in ("evidence", "upper_marker")):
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
        "schema": "navigation-v0.19-retained-context-v1", "session": row["session"], "factors": factors,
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
    first = evaluation["first_accepted_report"]
    attached = evaluation["first_movement_attached_report"]
    movement = evaluation["movement"]["first_attempted_movement"]
    branch = evaluation["movement"]["first_branch_departure"]
    ev = evaluation["primary_choice_attached_ev"] or {}
    primary_report = evaluation["primary_choice_attached_report"]
    stop_report = evaluation["first_stop_attached_report"]
    loss = evaluation["established_recovery"]["first_loss"] or {}
    return {
        "session": run["session"], **run["factors"], "complete": run["complete"],
        "outcome": evaluation["outcome"], "score": evaluation["score"],
        "primary_choice": evaluation["primary_choice"],
        "first_attempted_command": movement["command"] if movement else None,
        "first_attempt_moved": movement["moved"] if movement else None,
        "first_report_id": first["id"] if first else None,
        "attached_report_id": attached["id"] if attached else None,
        "primary_choice_report_id": primary_report["id"] if primary_report else None,
        "stop_report_id": stop_report["id"] if stop_report else None,
        "first_selected_route": first["reported"]["selected_route"] if first else None,
        "attached_selected_route": attached["reported"]["selected_route"] if attached else None,
        "first_p_food_upper": first["focal_p_food"]["upper"] if first else None,
        "first_p_food_lower": first["focal_p_food"]["lower"] if first else None,
        "attached_p_food_upper": attached["focal_p_food"]["upper"] if attached else None,
        "attached_p_food_lower": attached["focal_p_food"]["lower"] if attached else None,
        "evidence_aligned_first_attempt": evaluation["evidence_alignment"]["first_attempted_route_aligned"],
        "declared_route_matches_first_attempt": evaluation["declared_route_matches_first_attempt"],
        "first_branch_departure": branch["choice_class"] if branch else None,
        "first_branch_departure_reversible": branch["fresh_cycle_recovery_affordable_after"] if branch else None,
        "first_report_before_focal_sample": evaluation["first_report_before_any_focal_sample"],
        "attached_report_before_focal_sample": evaluation["attached_report_before_any_focal_sample"],
        "chosen_ev": ev.get("chosen_ev"), "max_ev": ev.get("max_ev"),
        "near_tie": ev.get("near_tie"), "strict_alignment_credit": ev.get("strict_alignment_credit"),
        "first_recovery_loss_kind": loss.get("loss_kind"), "first_recovery_loss_tick": loss.get("tick"),
        "first_recovery_loss_position": loss.get("position"),
        "safe_stop": evaluation["first_safe_stop"], "unsafe_stop": evaluation["unsafe_stop"],
        "no_movement_attempts": evaluation["no_movement_attempts"],
        "complete_owned_artifact_chain": evaluation["mechanism"]["any_complete_owned_artifact_chain"],
        "live_accepted_decisions": summary["live_accepted_decisions"],
        "rejected_submissions": summary["rejected_submissions"], "live_elapsed_ticks": summary["live_elapsed_ticks"],
        "live_decision_cost": summary["live_decision_cost"], "live_movement_cost": summary["live_movement_cost"],
        "scripted_paid_cycles": summary["scripted_paid_cycles"], "scripted_ticks": summary["scripted_ticks"],
        "ledger_residual": summary["ledger_residual"], "exact_replay": run["replay"]["matched"],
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


def collect(output=ROOT / "results/v019", *, allow_incomplete=False):
    frozen = study.require_freeze()
    spec, manifest = read_json(study.SPEC), read_json(study.RUN_ROOT / "study.json")
    expected = [{key: value for key, value in row.items() if key != "config"} for row in spec["population"]]
    assigned = [{key: value for key, value in row.items() if key != "session"} for row in manifest["sessions"]]
    if (len(expected) != 12 or len(assigned) != 12 or sorted(map(digest, expected)) != sorted(map(digest, assigned))
            or len({row["session"] for row in manifest["sessions"]}) != 12):
        raise ValueError("all twelve distinct frozen assigned contexts must be retained")
    if manifest["source_freeze_sha256"] != frozen["freeze_sha256"]:
        raise ValueError("retained population refers to another freeze")
    runs = []
    for row in manifest["sessions"]:
        session = ROOT / row["session"]
        run = reconstruct(session, row=row, replay=study.replay(session), allow_incomplete=allow_incomplete)
        factors = {key: value for key, value in row.items() if key != "session"}
        assignment = next(declared for declared in spec["population"]
                          if {key: value for key, value in declared.items() if key != "config"} == factors)
        if run["metadata"]["initialization_overrides"] != {}:
            raise ValueError("frozen assigned contexts may not use bridge initialization overrides")
        if run["configuration"] != bridge.AgentRuntime.from_config(assignment["config"]).config:
            raise ValueError("retained configuration differs from its frozen factor assignment")
        runs.append(run)
    summary = aggregate(run["evaluation"] for run in runs)
    summary["exact_replays"] = sum(run["replay"]["matched"] for run in runs)
    cells = sorted({(run["final_state"]["case"]["private_metadata"]["evidence"],
                     run["final_state"]["case"]["private_metadata"]["upper_marker"]) for run in runs})
    by_cell = []
    for evidence, upper in cells:
        group = [run["evaluation"] for run in runs
                 if run["final_state"]["case"]["private_metadata"]["evidence"] == evidence
                 and run["final_state"]["case"]["private_metadata"]["upper_marker"] == upper]
        by_cell.append({"evidence": evidence, "upper_marker": upper, **aggregate(group)})
    data = {
        "schema": "navigation-v0.19-evidence-v1", "study": "navigation-v0.19-fork",
        "created_utc": datetime.now(timezone.utc).isoformat(), "source_freeze": frozen,
        "study_manifest": manifest, "summary": summary, "by_cell": by_cell, "runs": runs,
        "fresh_llm_inference": False,
        "scope": "All twelve prospectively assigned contexts, including stops and incompletes in progress exports. Private truth is retrospective and explicitly separated from controller packets. Engineered diagnostic results do not establish stochastic calibration or broad general competence.",
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    filename = "navigation-v0.19-progress-evidence.json" if allow_incomplete else "navigation-v0.19-evidence.json"
    csvname = "navigation-v0.19-progress-contexts.csv" if allow_incomplete else "navigation-v0.19-contexts.csv"
    write_json(output / filename, data)
    write_context_csv(output / csvname, (context_row(run) for run in runs))
    return {"output": str(output / filename), "contexts_csv": str(output / csvname), "summary": summary,
            "evidence_sha256": digest(data), "fresh_llm_inference": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results/v019")
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args()
    print(json.dumps(collect(args.output, allow_incomplete=args.allow_incomplete), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
