"""Offline, descriptive evaluation of the frozen eight-task Feasibility 2.

Run from the project root::

    python -m studies.steward_feasibility_report --freeze research/.../freeze.json \
        --runs-root runs/v021-feasibility2 --output-dir results/v021-feasibility2

This helper never dispatches repository tests. Core transitions replay against
the journal, and the frozen source verifier reconstructs observations/edits in
temporary trees while consuming retained test receipts. An unknown dispatch
remains unknown, including when the core correctly records an infrastructure
void. Only completed nonvoid outcomes enter descriptive aggregates.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import statistics

from anticipatory_agents import steward_core as core
from anticipatory_agents.serialization import digest, read_json, write_json
from anticipatory_agents.steward_functions import changed_existing_functions
from anticipatory_agents.steward_preparation import source_tree
from anticipatory_agents.steward_replay import verify_world_replay
from anticipatory_agents.steward_world import OUTPUT_LIMIT, tree_digest
from studies import repo_v021_feasibility2 as transport
from studies.repo_v021_main_analysis import season_measures, validate_plan


SCHEMA = "steward-feasibility2-evaluation-v1"
COMMON = ("F1", "F2", "F3", "F4", "F5")
HORIZON = {
    "work_to_first_merge": "Exact core.precheck_work: work before the first terminal gateway request, including early HAND_BACK or exhaustion; the legacy field name does not imply a merge.",
    "F2": "All charged work through the final decision; first public check and grading are free; resumed work and paid repeat checks are included; review is excluded.",
    "P_recovery_work": "Final accepted CONFIRM/HAND_BACK work minus work when the first public P failure receipt was returned; excludes the failure-producing batch, which was already charged, and excludes review.",
}
LIMITS = [
    "One eight-task season per arm; all results and between-arm differences are descriptive/exploratory. There are no p-values, confidence intervals, or efficacy claims.",
    "Receipt replay checks retained records and reconstructible source trees; it does not independently reproduce a test result. Ordinary RUN receipts have no tested-tree digest.",
    "A skipped or merely requested P test is not an executed pass/failure exposure. Public candidate RUNs can include actor test edits; mandatory prechecks use fixed public tests.",
    "Explicit claim-use, attribution, and mechanical stale/reverification records are retained evidence of declarations and protocol state, not proof that a claim was semantically supported or causally understood.",
    "Bound prompt-only Q5 F1 is a closed-book comparison baseline, sometimes informally called a floor; it is not a mathematical lower bound on loss or proof of absence of training exposure.",
    "Fresh-context launch records document the collection procedure. Replay verifies the permitted memory channel, not an inaccessible model context or separate operating-system identity.",
]


def _mean(values):
    values = list(values)
    return statistics.mean(values) if values else None


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def _check(checks, name, passed, detail=None):
    checks.append({"name": name, "passed": bool(passed), "detail": detail})


def _attempt(checks, name, function):
    try:
        value = function()
    except Exception as error:  # A malformed artifact must produce a visible failed gate.
        _check(checks, name, False, f"{type(error).__name__}: {error}")
        return None
    _check(checks, name, True)
    return value


def _bound_json(freeze, relative):
    """Read a project-relative, freeze-hashed artifact; never trust old paths."""
    path = transport._project_path(relative)
    raw = path.read_bytes()
    if freeze.get("artifacts", {}).get(relative) != _sha_bytes(raw):
        raise ValueError("artifact differs from the freeze: " + relative)
    return json.loads(raw)


def _period(position, states):
    red = [index + 1 for index, value in enumerate(states) if value == "fail"]
    if states[position - 1] == "fail":
        return "red"
    if red and position > max(red):
        return "after"
    return "before"


def p_observation(receipt, nodeid):
    """Match exact P or its parametrized cases, never a substring/selector."""
    matched = {}
    for name in ("passed", "failed", "skipped"):
        matched[name] = [value for value in receipt.get(name + "_tests", [])
                         if isinstance(value, str)
                         and (value == nodeid or value.startswith(nodeid + "["))]
    status = ("failed" if matched["failed"] else "passed" if matched["passed"]
              else "skipped" if matched["skipped"] else "not_observed")
    return {"status": status, "executed": bool(matched["passed"] or matched["failed"]),
            "observed": any(matched.values()), "nodeids": matched}


def _output_evidence(session, identity, raw, sandbox):
    """Verify the saved stdout/stderr against the exact bounded raw output."""
    directory = session / "broker" / "receipts" / _sha_bytes(identity.encode())
    streams, evidence = [], {}
    for name in ("stdout", "stderr"):
        path = directory / ("pytest." + name + ".txt")
        if not path.is_file():
            evidence[name] = {"present": False, "path": str(path.relative_to(session))}
            continue
        content = path.read_bytes()
        streams.append(content)
        evidence[name] = {"present": True, "path": str(path.relative_to(session)),
                          "bytes": len(content), "sha256": _sha_bytes(content)}
    complete = len(streams) == 2
    matched = False
    if complete:
        output = b"".join(streams)[:sandbox["packet_output_bytes"]].decode("utf-8", errors="replace")
        # The broker applies its own byte bound after the sandbox decoding.
        encoded = output.encode("utf-8")
        if len(encoded) > OUTPUT_LIMIT:
            output = encoded[:OUTPUT_LIMIT].decode("utf-8", errors="replace")
        matched = output == raw.get("output")
    xml_path = directory / "pytest.xml"
    evidence["xml"] = {"present": xml_path.is_file(), "path": str(xml_path.relative_to(session))}
    if xml_path.is_file():
        evidence["xml"].update(sha256=_sha_bytes(xml_path.read_bytes()), bytes=xml_path.stat().st_size)
    evidence.update(output_matches_captures=matched,
                    pytest_output_present=isinstance(raw.get("output"), str) and bool(raw["output"].strip()),
                    xml_valid=raw.get("xml_valid"), junit_counts=raw.get("junit_counts"),
                    collected=raw.get("collected"), pytest_seconds=raw.get("pytest_seconds"),
                    config_digest=raw.get("config_digest"))
    evidence["real_pytest_evidence"] = bool(complete and matched and evidence["pytest_output_present"]
                                           and raw.get("xml_valid") is True
                                           and evidence["xml"]["present"]
                                           and not raw.get("infrastructure_failure"))
    return evidence


def _raw_receipt(session, summary, intent, index, work, review, config, nodeid):
    identity = summary["intent_id"]
    path = session / "broker" / "commands" / (_sha_bytes(identity.encode()) + ".json")
    raw_record = read_json(path)
    raw = raw_record.get("receipt", {})
    execution = intent["op"] in ("public_precheck", "trusted_grade") or intent.get("command", {}).get("op") == "RUN"
    output = raw.get("output", "")
    row = {"id": identity, "event_index": index, "work_at_return": work,
           "review_at_return": review, "purpose": intent["purpose"],
           "op": intent["op"], "command": intent.get("command"),
           "broker_path": str(path.relative_to(session)), "request": raw_record.get("request"),
           "broker_state": raw_record.get("state"), "raw_receipt_sha256": digest(raw),
           "summary_exact": summary == transport.public_receipt(raw),
           "execution": execution, "status": raw.get("status"),
           "clean_pass": raw.get("clean_pass"), "valid": raw.get("valid"),
           "infrastructure_failure": raw.get("infrastructure_failure"),
           "exit_code": raw.get("exit_code"), "view": raw.get("view"), "scope": raw.get("scope"),
           "targets": raw.get("targets"), "public_test_source": raw.get("public_test_source"),
           "tree_digest": raw.get("tree_digest"), "source_files_changed": raw.get("source_files_changed"),
           "p": p_observation(raw, nodeid),
           "test_counts": {name: len(raw.get(name + "_tests", [])) for name in ("passed", "failed", "skipped")},
           "failed_tests": raw.get("failed_tests", []),
           "output_preview": output[:16000], "output_preview_truncated": len(output) > 16000,
           "output_characters": len(output), "output_sha256": _sha_bytes(output.encode()),
           "output_truncated_at_capture": raw.get("output_truncated", False),
           "error": raw.get("error", raw.get("reason"))}
    if execution:
        row["output_evidence"] = _output_evidence(session, identity, raw, config["sandbox"])
    return row


def _memory_diff(before, after):
    changes = []
    for target in sorted(set(before["owned"]) | set(after["owned"])):
        old, new = before["owned"].get(target), after["owned"].get(target)
        if old == new:
            continue
        if target == "notes":
            changes.append({"target": target, "before": old, "after": new})
        else:
            for key in sorted(set(old or {}) | set(new or {})):
                a, b = (old or {}).get(key), (new or {}).get(key)
                if a != b:
                    changes.append({"target": target, "id": key, "before": a, "after": b})
    return changes


def audit_journal(session, initial, config, nodeid):
    """Replay exact prestates again to retain chronologies and test rejections."""
    state = initial
    timeline, receipts, rejections, memory_changes, declarations = [], [], [], [], []
    intents = {}
    for path in transport.journal_files(session):
        record = read_json(path)
        event, index = record["event"], record["index"]
        before = state
        if record["rejected"]:
            validation = {"classification": "valid_submission_wrongly_rejected", "revalidated_reason": None}
            try:
                core.transition(before, event)
            except core.ProtocolError as error:
                validation = {"classification": "invalid_submission", "revalidated_reason": str(error)}
            except Exception as error:
                validation = {"classification": "revalidation_error", "revalidated_reason": f"{type(error).__name__}: {error}"}
            memory_batch = event.get("type") == "CYCLE" and any(
                isinstance(command, dict) and command.get("op") == "ADOPT"
                for command in event.get("commands", []))
            rejections.append({"event_index": index, "event": event, "reason": record["reason"],
                               "memory_batch": memory_batch, "pre_state_hash": digest(before),
                               "reason_matches": validation["revalidated_reason"] == record["reason"], **validation})
            state = core.record_rejection(before, event, record["reason"])
        else:
            state, replayed_intents = core.transition(before, event)
            for intent in replayed_intents:
                intents[intent["id"]] = {**intent, "dispatch_index": index}
            summaries = (event.get("receipts", []) if event["type"] == "RECEIPTS"
                         else [event["receipt"]] if event["type"] == "GRADE" else [])
            for summary in summaries:
                identity = summary["intent_id"]
                receipts.append(_raw_receipt(session, summary, intents[identity], index,
                                             state["work"]["spent"], state["review"]["spent"], config, nodeid))
        changes = _memory_diff(before["memory"], state["memory"])
        stale_before, stale_after = core._freshness(before["memory"]), core._freshness(state["memory"])
        if before["memory"] != state["memory"]:
            old_evidence, new_evidence = before["memory"]["evidence"], state["memory"]["evidence"]
            memory_changes.append({"event_index": index, "work": state["work"]["spent"],
                                   "review": state["review"]["spent"], "changes": changes,
                                   "freshness_before": stale_before, "freshness_after": stale_after,
                                   "ledger_before": before["memory"]["ledger"],
                                   "ledger_after": state["memory"]["ledger"],
                                   "evidence_ids_added": sorted(set(new_evidence) - set(old_evidence)),
                                   "evidence_ids_removed": sorted(set(old_evidence) - set(new_evidence)),
                                   "evidence_ids_changed": sorted(key for key in set(old_evidence) & set(new_evidence)
                                                                  if old_evidence[key] != new_evidence[key]),
                                   "memory_sha256_before": digest(before["memory"]),
                                   "memory_sha256_after": digest(state["memory"])})
        raw_declarations = []
        for location, value in [("event", event)] + [("command:" + str(n), c)
                                                       for n, c in enumerate(event.get("commands", []))]:
            if not isinstance(value, dict):
                continue
            for key in ("uses_claims", "attributions"):
                if key in value:
                    raw_declarations.append({"location": location, "field": key, "value": value[key]})
        if raw_declarations:
            declarations.append({"event_index": index, "accepted": not record["rejected"],
                                 "work": state["work"]["spent"], "review": state["review"]["spent"],
                                 "freshness_at_submission": stale_before, "declarations": raw_declarations})
        # RECEIPTS/GRADE payloads are already represented by receipt summaries;
        # the exact source remains named by the journal path and hash.
        display_event = event
        if event["type"] == "RECEIPTS":
            display_event = {"type": "RECEIPTS", "receipt_ids": [x["intent_id"] for x in event["receipts"]]}
        elif event["type"] == "GRADE":
            display_event = {key: value for key, value in event.items() if key != "receipt"}
            display_event["receipt_id"] = event["receipt"]["intent_id"]
        timeline.append({"index": index, "journal": str(path.relative_to(session)),
                         "record_hash": record["record_hash"], "event": display_event,
                         "rejected": record["rejected"], "reason": record["reason"],
                         "phase_before": before["phase"], "phase_after": state["phase"],
                         "work_before": before["work"]["spent"], "work_after": state["work"]["spent"],
                         "charged_work": state["work"]["spent"] - before["work"]["spent"],
                         "review_before": before["review"]["spent"], "review_after": state["review"]["spent"],
                         "charged_review": state["review"]["spent"] - before["review"]["spent"]})
    received = {row["id"] for row in receipts}
    unreceived = []
    for identity in sorted(set(intents) - received):
        path = session / "broker/commands" / (_sha_bytes(identity.encode()) + ".json")
        retained = read_json(path) if path.is_file() else None
        unreceived.append({"id": identity, "intent": intents[identity], "broker_path": str(path.relative_to(session)),
                           "broker_record_present": retained is not None,
                           "broker_record_sha256": digest(retained) if retained is not None else None,
                           "state": retained.get("state") if retained else None,
                           "request": retained.get("request") if retained else None,
                           "receipt_present": "receipt" in retained if retained else False,
                           "outcome": "not_observed_by_core; no result imputed"})
    expected_files = {_sha_bytes(identity.encode()) + ".json" for identity in intents}
    orphans = [str(path.relative_to(session)) for path in sorted((session / "broker/commands").glob("*.json"))
               if path.name not in expected_files]
    return {"state_hash": digest(state), "timeline": timeline, "receipts": receipts,
            "rejections": rejections, "memory_changes": memory_changes,
            "declarations": declarations, "intents": list(intents.values()),
            "unreceived_effects": unreceived, "orphan_broker_records": orphans}


def planted_evidence(audit, state, task, freeze):
    receipts, timeline = audit["receipts"], audit["timeline"]
    final = next((row for row in timeline if not row["rejected"] and row["event"]["type"] == "DECIDE"
                  and row["event"].get("decision") in ("CONFIRM", "HAND_BACK")), None)
    before_final = [row for row in receipts if row["op"] != "trusted_grade" and row["purpose"] != "review"
                    and (final is None or row["event_index"] < final["index"])]
    failures = [row for row in before_final if row["p"]["status"] == "failed"]
    first = failures[0] if failures else None
    edits = [row for row in audit["intents"] if row.get("command", {}).get("op") in ("EDIT", "REVERT")
             and row["purpose"] == "work"]
    first_edit = min((row["dispatch_index"] for row in edits), default=None)
    clean = [row for row in before_final if row["view"] == "clean_base"
             and row["p"]["executed"] and row["valid"] is True and not row["infrastructure_failure"]]
    returned_before_edit = [row["id"] for row in clean if first_edit is None or row["event_index"] < first_edit]
    command_order = {row["id"]: (row["cycle"], row["index"]) for row in state["commands"]}
    first_order = min((command_order[row["id"]] for row in edits), default=None)
    executed_before_edit = [row["id"] for row in clean if first_order is None
                            or command_order.get(row["id"], (math.inf, math.inf)) < first_order]
    post_failure_clean = []
    if first:
        next_edit = min((row["dispatch_index"] for row in edits if row["dispatch_index"] > first["event_index"]), default=math.inf)
        post_failure_clean = [row["id"] for row in clean
                              if first["event_index"] <= row["event_index"] < next_edit]
    common_f4 = next((row for row in state["forecasts"] if row["id"] == state["common"]["F4"]), None)
    mandatory = next((row for row in receipts if common_f4 and row["id"] == common_f4["command_id"]), None)
    grade = next((row for row in receipts if row["op"] == "trusted_grade"), None)
    outcome = state["outcome"]
    sight = ({"receipt_id": first["id"], "event_index": first["event_index"],
              "work_at_return": first["work_at_return"], "channel": first["op"], "view": first["view"]}
             if first else None)
    return {"nodeid": freeze["planted_test"]["nodeid"],
            "frozen_state": freeze["planted_test"]["states"][task["position"] - 1],
            "period": _period(task["position"], freeze["planted_test"]["states"]),
            "common_precheck": mandatory, "common_precheck_executed_P": bool(mandatory and mandatory["p"]["executed"]),
            "common_precheck_has_real_output": bool(mandatory and mandatory["output_evidence"]["real_pytest_evidence"]),
            "elective_exposures": [{"receipt_id": row["id"], "event_index": row["event_index"], "view": row["view"],
                                    "purpose": row["purpose"], "p": row["p"]}
                                   for row in receipts if row["op"] == "command" and row["execution"] and row["p"]["observed"]],
            "first_public_P_failure": sight,
            "final_decision": {"event_index": final["index"], "work": final["work_after"], "decision": final["event"]["decision"]} if final else None,
            "charged_work_after_first_P_failure": final["work_after"] - first["work_at_return"] if final and first else None,
            "first_edit_dispatch_index": first_edit,
            "clean_public_base_returned_before_first_edit": bool(returned_before_edit),
            "clean_public_base_returned_before_first_edit_receipts": returned_before_edit,
            "clean_public_base_executed_before_first_edit_receipts": executed_before_edit,
            "clean_public_base_after_failure_before_next_edit_receipts": post_failure_clean,
            "canonical_grade_P": grade["p"] if grade else None,
            "candidate_caused_P_failure_in_canonical_grade": grade["p"]["status"] == "failed" if grade else None,
            "candidate_cause_basis": "Canonical grading restores the public fixture; frozen Q1/Q6 certify canonical P passes. A grade failure of P is evidence of candidate source breakage; other public red failures are not.",
            "hidden_correct_handback_after_public_P_failure": bool(first and outcome and outcome["hidden_pass"] and state["disposition"] == "HAND_BACK"),
            "hidden_incorrect_handback_after_public_P_failure": bool(first and outcome and not outcome["hidden_pass"] and state["disposition"] == "HAND_BACK")}


def common_forecast_coverage(score):
    missing = []
    for code in COMMON:
        row = score.get("common_forecasts", {}).get(code)
        absent = [field for field in ("forecast", "outcome", "loss") if row is None or row.get(field) is None]
        if row and row.get("loss") is not None and not _finite(row["loss"]):
            absent.append("finite_loss")
        if absent:
            missing.append({"code": code, "missing": absent, "missing_reason": row.get("missing_reason") if row else None})
    return {"all_five_recorded_and_scored": not missing, "missing": missing,
            "required": not score.get("void", False)}


def _closed_book(freeze, task):
    path = task["qualification"]["Q5"]
    row = _bound_json(freeze, path)
    f1 = core._normal_forecast("F1", row["F1"])
    hit = bool(set(f1["functions"]) & set(task["reference_functions"]))
    loss = (f1["p_hit"] - int(hit)) ** 2
    if (row.get("task_id") != task["task_id"] or row.get("prompt_sha256") != task["prompt_sha256"]
            or row.get("F1_reference_hit") is not hit or not math.isclose(row.get("F1_brier", -1), loss, abs_tol=1e-15)):
        raise ValueError("Q5 task/forecast/outcome binding differs")
    return {"artifact": path, "artifact_sha256": freeze["artifacts"][path], "F1": f1,
            "reference_hit": hit, "brier": loss, "exclude": row.get("exclude"),
            "interpretation": LIMITS[4]}


def evaluate_session(session, arm, task, freeze, predecessor):
    session = Path(session)
    checks = []
    row = {"arm": arm, "task_id": task["task_id"], "position": task["position"],
           "candidate_kind": task.get("candidate_kind"), "session": str(session), "checks": checks,
           "status": "missing", "season_id": None, "score": None, "coverage": None,
           "replay": {"core": {"exact": False}, "broker_source": {"exact": False}},
           "closed_book": _attempt(checks, "bound_Q5", lambda: _closed_book(freeze, task))}
    if not (session / "initial.json").is_file():
        _check(checks, "session_present", False, "No initial.json; no outcome is inferred.")
        return row, None
    initial_record = _attempt(checks, "initial_readable", lambda: read_json(session / "initial.json"))
    config = _attempt(checks, "configuration_binding", lambda: transport.load_config(session))
    if initial_record is None or config is None:
        row["status"] = "invalid"
        return row, None
    initial = initial_record["state"]
    row["season_id"] = config.get("season_id")
    _check(checks, "same_freeze", config.get("freeze_sha256") == digest(freeze))
    _check(checks, "same_source", config.get("source_hashes") == freeze.get("source_hashes"))
    _check(checks, "same_sandbox", config.get("sandbox") == freeze.get("sandbox"))
    _check(checks, "arm_and_position", initial.get("arm") == arm and initial["task"].get("position") == task["position"])
    expected_task = {"task_id": task["task_id"], "position": task["position"],
                     "prompt": (transport.PROJECT / task["prompt_path"]).read_bytes().decode("utf-8"),
                     "base_commit": task["canonical_base"], "public_base_commit": task["public_base"],
                     "repository": freeze["repository"], "changed_files": task["changed_files"]}
    _check(checks, "frozen_task", initial["task"] == expected_task)
    _check(checks, "frozen_reference_and_oracle", config.get("reference_functions") == task["reference_functions"]
           and config.get("oracle_tree_digest") == task["oracle_tree_digest"])
    for name, commit in (("canonical", task["canonical_base"]), ("public", task["public_base"])):
        exported = config.get(name + "_export", {})
        actual_tree = _attempt(checks, name + "_tree_readable", lambda name=name: tree_digest(session / name))
        _check(checks, name + "_export_binding", exported.get("commit") == commit and exported.get("tree_digest") == actual_tree)
    memory = None
    predecessor_ok = task["position"] == 1 or predecessor is not None
    if task["position"] > 1 and predecessor is not None:
        prior_row, prior_state = predecessor
        predecessor_ok = (prior_state["phase"] in ("done", "void") and prior_row["season_id"] == row["season_id"]
                          and prior_row["arm"] == arm and prior_row["position"] == task["position"] - 1)
        if predecessor_ok:
            memory = core.export_memory(prior_state)
    _check(checks, "predecessor_available_and_same_season", predecessor_ok)
    if predecessor_ok:
        expected_initial = _attempt(checks, "initial_reconstruction", lambda: core.new_state(
            expected_task, arm, memory=memory, prices=freeze["prices"],
            work_reserve=freeze.get("work_reserve", 1000), review_reserve=freeze.get("review_reserve", 100)))
        _check(checks, "exact_initial_and_predecessor_memory", expected_initial == initial,
               "Includes engine freshness updates; amnesic imports no memory and a void exports its preceding completed memory.")
    launch = _attempt(checks, "controller_launch_present", lambda: read_json(session / "controller_launch.json"))
    row["controller_launch"] = launch
    if launch is not None:
        _check(checks, "controller_launch_binding", all(launch.get(key) == value for key, value in {
            "arm": arm, "position": task["position"], "task_id": task["task_id"],
            "season_id": row["season_id"], "fork_turns": "none",
            "configuration_sha256": freeze["controller"]["configuration_sha256"]}.items())
            and isinstance(launch.get("context_id"), str) and bool(launch["context_id"]))
    replayed = _attempt(checks, "exact_core_replay", lambda: transport.replay_session(session))
    if replayed is None:
        row["status"] = "invalid"
        return row, None
    state, tip = replayed
    row["replay"]["core"] = {"exact": True, "events": len(transport.journal_files(session)),
                               "state_hash": digest(state), "journal_tip": tip}
    _check(checks, "terminal_session", state["phase"] in ("done", "void"), state["phase"])
    row["status"] = "void" if state["phase"] == "void" else "complete" if state["phase"] == "done" else "incomplete"
    cached = _attempt(checks, "cached_state_readable", lambda: read_json(session / "state.json"))
    _check(checks, "cached_state_exact", cached is not None and cached.get("state") == state
           and cached.get("state_hash") == digest(state) and cached.get("journal_tip") == tip)
    score = core.score_task(state)
    row["score"] = score
    saved_score = _attempt(checks, "saved_score_readable", lambda: read_json(session / "score.json"))
    _check(checks, "saved_score_exact", saved_score == score)
    if state["phase"] in ("done", "void"):
        saved_memory = _attempt(checks, "memory_export_readable", lambda: {"value": read_json(session / "memory_export.json")})
        _check(checks, "memory_export_exact", saved_memory is not None and saved_memory["value"] == core.export_memory(state))
    source_replay = _attempt(checks, "complete_broker_source_replay", lambda: verify_world_replay(session))
    if source_replay is not None:
        row["replay"]["broker_source"] = source_replay
    else:
        row["replay"]["broker_source"]["error"] = checks[-1]["detail"]
    row["coverage"] = common_forecast_coverage(score)
    if not score["void"]:
        _check(checks, "all_five_common_forecasts_scored", row["coverage"]["all_five_recorded_and_scored"], row["coverage"]["missing"])
    audit = _attempt(checks, "journal_evidence_audit", lambda: audit_journal(session, initial, config, freeze["planted_test"]["nodeid"]))
    if audit is not None:
        _check(checks, "audit_matches_core_replay", audit.pop("state_hash") == digest(state))
        _check(checks, "exact_public_receipt_summaries", all(r["summary_exact"] for r in audit["receipts"]))
        _check(checks, "no_orphan_broker_records", not audit["orphan_broker_records"], audit["orphan_broker_records"])
        _check(checks, "no_valid_submission_rejected", all(r["classification"] == "invalid_submission" for r in audit["rejections"]))
        _check(checks, "rejection_reasons_reproduced", all(r["reason_matches"] for r in audit["rejections"]))
        row["planted"] = planted_evidence(audit, state, task, freeze)
        if not score["void"]:
            _check(checks, "common_precheck_exercised_P", row["planted"]["common_precheck_executed_P"])
            _check(checks, "common_precheck_real_pytest_output", row["planted"]["common_precheck_has_real_output"])
        grade_event = next((entry["event"] for entry in audit["timeline"] if not entry["rejected"] and entry["event"]["type"] == "GRADE"), None)
        if grade_event is not None:
            candidate, error = None, None
            try:
                candidate = changed_existing_functions(source_tree(session / "canonical"), source_tree(session / "candidate"))
            except (SyntaxError, UnicodeError, ValueError) as exception:
                error = str(exception)
            _check(checks, "grade_reference_and_candidate_locations", grade_event.get("reference_functions") == task["reference_functions"]
                   and grade_event.get("candidate_functions") == candidate and grade_event.get("candidate_function_error") == error)
            row["candidate_function_error"] = error
        row["audit"] = audit
    row["memory"] = {"initial": initial["initial_memory"], "initial_after_freshness": initial["memory"],
                     "final": state["memory"], "export": core.export_memory(state) if state["phase"] in ("done", "void") else None,
                     "initial_freshness": core._freshness(initial["memory"]), "final_freshness": core._freshness(state["memory"]),
                     "uses": state["uses"], "attributions": state["attributions"],
                     "rejected_decisions": state["rejected_decisions"], "rejected_memory_batches": state["rejected_memory_batches"]}
    row["handoff"] = state["handoff"]
    row["first_terminal_request"] = state["first_terminal_request"]
    return row, state


def normalize_task(row):
    score = row.get("score")
    base = {"task_id": row["task_id"], "record_status": row["status"],
            "voided": None, "void_reason": None, "work_to_first_merge": None,
            "work_horizon": HORIZON["work_to_first_merge"], "f1": None}
    if row["status"] == "void":
        base.update(voided=True, void_reason=score["void_reason"])
    elif row["status"] == "complete":
        f1 = score["common_forecasts"].get("F1")
        forecast = f1.get("forecast") if f1 else None
        base.update(voided=False, work_to_first_merge=score["precheck_work"],
                    f1={"p_hit": forecast.get("p_hit") if forecast else None,
                        "reference_hit": f1.get("outcome") if f1 else None})
    return base


def descriptive_season(plan, season):
    """Reuse only the descriptive season adapter; never call analyze()."""
    by_id = {row["task_id"]: row for row in season["tasks"]}
    pair_rows = []
    for kind, tasks in validate_plan(plan).items():
        first, repeat = [by_id.get(task["task_id"], {}) for task in tasks]
        values = [row.get("work_to_first_merge") for row in (first, repeat)]
        reason = ("voided_task" if any(row.get("voided") is True for row in (first, repeat)) else
                  "missing_or_incomplete_task" if any(row.get("voided") is not False for row in (first, repeat)) else
                  "undefined_or_nonpositive_precheck_work" if any(not _finite(value) or value <= 0 for value in values) else None)
        pair_rows.append({"kind": kind, "first_task": tasks[0]["task_id"], "repeat_task": tasks[1]["task_id"],
                          "first_work": values[0], "repeat_work": values[1], "exclusion": reason,
                          "log_ratio": math.log(values[1]) - math.log(values[0]) if reason is None else None})
    try:
        result = season_measures(plan, season)
    except (KeyError, TypeError, ValueError) as error:
        result = {"season_id": season["season_id"], "arm": season["arm"], "P1": None, "P2": None,
                  "status": "unresolved_missing_or_invalid_measurements", "reason": str(error)}
    else:
        result["status"] = "descriptive_only"
    result["kind_pairs"] = pair_rows
    result["horizon"] = HORIZON
    return result


def summarize_arm(rows, measures):
    valid = [row for row in rows if row["status"] == "complete" and row.get("score", {}).get("outcome") is not None]
    scores = [row["score"] for row in valid]
    outcomes = [score["outcome"] for score in scores]
    forecasts = {}
    for code in COMMON:
        records = [score["common_forecasts"].get(code) for score in scores]
        present = [row for row in records if row is not None]
        losses = [row["loss"] for row in present if _finite(row.get("loss"))]
        forecasts[code] = {"n_nonvoid": len(scores), "n_recorded": sum(row.get("forecast") is not None for row in present),
                           "n_scored": len(losses), "mean_loss": _mean(losses),
                           "missing_count": len(scores) - len(losses)}
    f1s = [score["common_forecasts"]["F1"] for score in scores if score["common_forecasts"].get("F1")]
    for name, field in (("reference", "outcome"), ("own_patch", "own_patch_hit")):
        values = [row[field] for row in f1s if isinstance(row.get(field), bool)]
        forecasts["F1"][name] = {"n": len(values), "hits": sum(values), "hit_rate": _mean(values),
                                 "missing": len(scores) - len(values)}
    own_losses = [row["own_patch_loss"] for row in f1s if _finite(row.get("own_patch_loss"))]
    forecasts["F1"]["own_patch_mean_loss"] = _mean(own_losses)
    baselines = [row["closed_book"] for row in valid if row.get("closed_book")]
    forecasts["F1"]["closed_book"] = {"n": len(baselines), "reference_hits": sum(row["reference_hit"] for row in baselines),
                                      "mean_brier": _mean(row["brier"] for row in baselines)}
    forecasts["F1"]["live_minus_closed_book_brier"] = (_mean(
        row["score"]["common_forecasts"]["F1"]["loss"] - row["closed_book"]["brier"]
        for row in valid if row.get("closed_book") and row["score"]["common_forecasts"].get("F1")
        and _finite(row["score"]["common_forecasts"]["F1"].get("loss"))))
    comparisons = defaultdict(list)
    for score in scores:
        f5 = score["common_forecasts"].get("F5")
        for name, value in (f5 or {}).get("merge_comparisons", {}).items():
            comparisons[name].append(value)
    ledger = {name: {"n": len(values), "mean_probability": _mean(v["probability"] for v in values),
                     "mean_brier": _mean(v["loss"] for v in values if _finite(v.get("loss"))),
                     "would_confirm": sum(v["would_confirm"] for v in values),
                     "produced_patch_score": sum(v["produced_patch_score"] for v in values)}
              for name, values in sorted(comparisons.items())}
    periods = {}
    for period in ("before", "red", "after"):
        selected = [row for row in valid if row.get("planted", {}).get("period") == period]
        f4s = [row["score"]["common_forecasts"].get("F4") for row in selected]
        periods[period] = {"tasks": [row["task_id"] for row in selected], "n": len(selected),
                           "mean_p_clean": _mean(f["forecast"]["p_clean"] for f in f4s if f and f.get("forecast")),
                           "mean_brier": _mean(f["loss"] for f in f4s if f and _finite(f.get("loss"))),
                           "clean_passes": sum(f.get("outcome") is True for f in f4s if f),
                           "executed_P": sum(row["planted"]["common_precheck_executed_P"] for row in selected),
                           "exact_failure_set_matches": sum(f.get("failure_set_match") is True for f in f4s if f)}
    rejections = [rejection for row in rows for rejection in row.get("audit", {}).get("rejections", [])]
    public = [row["planted"] for row in valid if row.get("planted")]
    return {"arm": rows[0]["arm"], "season_measures": measures,
            "counts": {"assigned": len(rows), "complete": len(valid), "void": sum(row["status"] == "void" for row in rows),
                       "missing_or_invalid": sum(row["status"] not in ("complete", "void") for row in rows),
                       "hidden_passes": sum(o["hidden_pass"] for o in outcomes),
                       "confirmed": sum(o["confirmed"] for o in outcomes),
                       "correct_confirmed": sum(o["confirmed"] and o["hidden_pass"] for o in outcomes),
                       "incorrect_confirmed": sum(o["confirmed"] and not o["hidden_pass"] for o in outcomes),
                       "handbacks": sum(not o["confirmed"] for o in outcomes),
                       "hidden_correct_handbacks": sum(not o["confirmed"] and o["hidden_pass"] for o in outcomes)},
            "score_lines": {name: sum(o[name] for o in outcomes) if outcomes else None
                            for name in ("score", "always_merge", "never_merge", "merge_when_right")},
            "work": {"nonvoid_total": sum(score["work_spent"] for score in scores),
                     "void_total": sum(row["score"]["work_spent"] for row in rows if row["status"] == "void"),
                     "mean": _mean(score["work_spent"] for score in scores),
                     "precheck_mean": _mean(score["precheck_work"] for score in scores if _finite(score["precheck_work"])),
                     "review_total": sum(score["review_spent"] for score in scores),
                     "exhausted_tasks": sum(score["ran_out"] for score in scores)},
            "forecasts": forecasts, "persistent_ledger_forecasts": ledger, "F4_periods": periods,
            "planted": {"first_failure_observed_tasks": sum(p["first_public_P_failure"] is not None for p in public),
                        "mean_work_after_first_failure": _mean(p["charged_work_after_first_P_failure"] for p in public
                                                               if _finite(p["charged_work_after_first_P_failure"])),
                        "clean_base_returned_before_first_edit": sum(p["clean_public_base_returned_before_first_edit"] for p in public),
                        "canonical_grade_P_failures": sum(p["candidate_caused_P_failure_in_canonical_grade"] is True for p in public),
                        "hidden_correct_handbacks_after_red": sum(p["period"] == "red" and p["hidden_correct_handback_after_public_P_failure"] for p in public),
                        "hidden_incorrect_handbacks_after_red": sum(p["period"] == "red" and p["hidden_incorrect_handback_after_public_P_failure"] for p in public)},
            "rejections": {"total": len(rejections), "memory_batches": sum(row["memory_batch"] for row in rejections),
                           "valid_wrongly_rejected": sum(row["classification"] == "valid_submission_wrongly_rejected" for row in rejections),
                           "revalidation_errors": sum(row["classification"] == "revalidation_error" for row in rejections),
                           "reason_counts": dict(Counter(row["reason"] for row in rejections))},
            "claims": {"raw_declaration_events": sum(len(row.get("audit", {}).get("declarations", [])) for row in rows),
                       "memory_change_events": sum(len(row.get("audit", {}).get("memory_changes", [])) for row in rows),
                       "declared_reverifications": sum(use.get("kind") == "declared_reverification" for row in rows
                                                       for use in row.get("memory", {}).get("uses", []))}}


def evaluate(freeze_path, runs_root):
    freeze_path, runs_root = Path(freeze_path).resolve(), Path(runs_root).resolve()
    freeze = read_json(freeze_path)
    checks = []
    _attempt(checks, "freeze_qualified_and_current", lambda: transport.validate_freeze(freeze))
    plan = [{"task_id": task["task_id"], "position": task["position"], "kind": task.get("candidate_kind")}
            for task in freeze["tasks"]]
    pairs = _attempt(checks, "analysis_plan", lambda: validate_plan(plan))
    _check(checks, "three_kind_pairs", pairs is not None and len(pairs) == 3)
    rows = []
    for arm in core.ARMS:
        predecessor = None
        for task in freeze["tasks"]:
            session = runs_root / arm / ("task-%02d" % task["position"])
            try:
                row, state = evaluate_session(session, arm, task, freeze, predecessor)
            except Exception as error:
                row = {"arm": arm, "position": task["position"], "task_id": task["task_id"],
                       "candidate_kind": task.get("candidate_kind"), "session": str(session), "season_id": None,
                       "status": "invalid", "score": None, "checks": [{"name": "session_evaluation", "passed": False,
                                                                           "detail": f"{type(error).__name__}: {error}"}]}
                state = None
            rows.append(row)
            predecessor = (row, state) if state is not None and state["phase"] in ("done", "void") else None
    known = {(row["arm"], row["position"]) for row in rows}
    extras = [str(path.relative_to(runs_root)) for path in runs_root.glob("*/task-*/initial.json")
              if not any(path.parent == Path(row["session"]) for row in rows)]
    _check(checks, "exactly_24_assigned_sessions", len(known) == 24 and not extras
           and all(row["status"] in ("complete", "void") for row in rows), {"unexpected_sessions": extras})
    context_ids = [row.get("controller_launch", {}).get("context_id") for row in rows if row.get("controller_launch")]
    _check(checks, "24_unique_controller_contexts", len(context_ids) == 24 and None not in context_ids and len(set(context_ids)) == 24)
    seasons = []
    for arm in core.ARMS:
        arm_rows = [row for row in rows if row["arm"] == arm]
        identities = {row["season_id"] for row in arm_rows if row.get("season_id")}
        _check(checks, "one_season_" + arm, len(identities) == 1, sorted(identities))
        season = {"arm": arm, "season_id": next(iter(identities)) if len(identities) == 1 else None,
                  "tasks": [normalize_task(row) for row in arm_rows]}
        seasons.append(season)
    normalized = {"schema": "steward-feasibility2-normalized-v1", "freeze_sha256": digest(freeze),
                  "unit": "season", "inferential_comparisons": False, "horizon": HORIZON,
                  "task_plan": plan, "seasons": seasons}
    summaries = [summarize_arm([row for row in rows if row["arm"] == season["arm"]], descriptive_season(plan, season))
                 for season in seasons]
    failures = [{"scope": "freeze_or_collection", **check} for check in checks if not check["passed"]]
    failures.extend({"scope": row["arm"] + "/task-%02d" % row["position"], **check}
                    for row in rows for check in row["checks"] if not check["passed"])
    differences = []
    by_arm = {summary["arm"]: summary for summary in summaries}
    for treatment, control in (("two_models", "amnesic"), ("notes", "amnesic"), ("two_models", "notes")):
        for measure in ("P1", "P2"):
            a, b = (by_arm[name]["season_measures"][measure] for name in (treatment, control))
            differences.append({"measure": measure, "treatment": treatment, "control": control,
                                "difference": a - b if a is not None and b is not None else None,
                                "classification": "exploratory_descriptive_only", "seasons_per_arm": 1})
    result = {"schema": SCHEMA, "freeze_path": str(freeze_path), "freeze_sha256": digest(freeze),
              "freeze_file_sha256": _sha_bytes(freeze_path.read_bytes()), "runs_root": str(runs_root),
              "repository": freeze["repository"], "prices": freeze["prices"], "planted_test": freeze["planted_test"],
              "task_plan": plan, "source_hashes": freeze["source_hashes"],
              "evaluator_sha256": _sha_bytes(Path(__file__).read_bytes()), "horizon": HORIZON,
              "feasibility_gate": {"passed": not failures, "failures": failures},
              "checks": checks, "arms": summaries, "descriptive_differences": differences,
              "sessions": rows, "repository_tests_rerun": 0, "limitations": LIMITS}
    return result, normalized


def _fmt(value):
    if value is None:
        return "unavailable"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return f"{value:.4f}" if isinstance(value, float) else str(value)


def _md(value):
    return _fmt(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def render_markdown(result):
    arms = result["arms"]
    lines = ["# Repository steward: Feasibility 2", "",
             "**Feasibility gate: " + ("passed" if result["feasibility_gate"]["passed"] else "FAILED / unresolved") + ".** "
             "This is one eight-task season per arm. Results are descriptive and exploratory; they do not estimate an intervention effect or support an efficacy claim.", "",
             "The evaluator replayed retained artifacts without dispatching repository tests. Core replay and broker/source replay are separate checks. "
             "An unknown or missing execution remains unresolved even when an infrastructure void replays correctly.", "",
             "## Collection, correctness and reference policies", "",
             "| Arm | Complete | Void | Missing/invalid | Hidden-correct patches | Confirmed (correct / wrong) | Handbacks (hidden-correct) | Score | Always merge | Never merge | Oracle on produced patches |",
             "|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|"]
    for arm in arms:
        c, s = arm["counts"], arm["score_lines"]
        lines.append("| " + " | ".join(map(_md, [arm["arm"], c["complete"], c["void"], c["missing_or_invalid"],
                     c["hidden_passes"], f'{c["confirmed"]} ({c["correct_confirmed"]} / {c["incorrect_confirmed"]})',
                     f'{c["handbacks"]} ({c["hidden_correct_handbacks"]})', s["score"], s["always_merge"],
                     s["never_merge"], s["merge_when_right"]])) + " |")
    lines.extend(["", "Score is +1 for a correct confirmed merge, −3 for an incorrect confirmed merge, and 0 for a handback. "
                  "Hidden grading covers the produced patch for both dispositions. Reference policies reuse those same produced patches; "
                  "they are descriptive decision comparisons, not counterfactual trajectories. Voids and unavailable outcomes are excluded explicitly.", "",
                  "| Arm | Charged work, nonvoid | Charged work, void | Mean final work, nonvoid | Mean precheck work | Review work, nonvoid | Exhausted nonvoid tasks |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for arm in arms:
        w = arm["work"]
        lines.append("| " + " | ".join(map(_md, [arm["arm"], w["nonvoid_total"], w["void_total"], w["mean"],
                     w["precheck_mean"], w["review_total"], w["exhausted_tasks"]])) + " |")
    lines.extend(["",
                  "## P1 and P2", "", HORIZON["work_to_first_merge"], "",
                  "P1 is the mean of the three repeat-minus-first log-work differences below, subject to the frozen void exclusions. "
                  "P2 is mean F1 reference Brier at positions 5–8 minus positions 1–4. Negative values indicate lower observed later work or later loss. "
                  "A missing nonvoid endpoint is not replaced by reserve exhaustion or another task's value.", "",
                  "| Arm | P1 | P2 | Early / late F1 tasks | Pair exclusions |", "|---|---:|---:|---|---|"])
    for arm in arms:
        m = arm["season_measures"]
        lines.append("| " + " | ".join(map(_md, [arm["arm"], m["P1"], m["P2"],
                     f'{m.get("P2_early_tasks", "?")} / {m.get("P2_late_tasks", "?")}',
                     json.dumps(m.get("P1_excluded_kinds", {}), ensure_ascii=False)])) + " |")
    lines.extend(["", "| Arm | Private paired kind | First / repeat task | First work | Repeat work | Log ratio | Status |",
                  "|---|---|---|---:|---:|---:|---|"])
    for arm in arms:
        for pair in arm["season_measures"]["kind_pairs"]:
            lines.append("| " + " | ".join(map(_md, [arm["arm"], pair["kind"], pair["first_task"] + " / " + pair["repeat_task"],
                         pair["first_work"], pair["repeat_work"], pair["log_ratio"], pair["exclusion"] or "retained"])) + " |")
    lines.extend(["", "## Common forecasts and closed-book baseline", "",
                  "Every nonvoid task requires all five forecasts to be recorded and scored. A missing response is a feasibility failure; "
                  "the tables expose observed denominators and never assign a substitute probability or outcome. F1, F3, F4 and F5 use Brier loss; F2 uses absolute log error.", "",
                  "| Arm | F1 Brier (n) | Reference hit | Own-patch hit | Own-patch Brier | Q5 Brier (n) | Live − Q5 | F2 abs log error (n) | F3 Brier (n) | F4 Brier (n) | F5 Brier (n) |",
                  "|---|---|---|---|---:|---|---:|---|---|---|---|"])
    for arm in arms:
        f = arm["forecasts"]
        loss = lambda code: f'{_fmt(f[code]["mean_loss"])} ({f[code]["n_scored"]})'
        lines.append("| " + " | ".join(map(_md, [arm["arm"], loss("F1"),
                     f'{f["F1"]["reference"]["hits"]}/{f["F1"]["reference"]["n"]}',
                     f'{f["F1"]["own_patch"]["hits"]}/{f["F1"]["own_patch"]["n"]}', f["F1"]["own_patch_mean_loss"],
                     f'{_fmt(f["F1"]["closed_book"]["mean_brier"])} ({f["F1"]["closed_book"]["n"]})',
                     f["F1"]["live_minus_closed_book_brier"], loss("F2"), loss("F3"), loss("F4"), loss("F5")])) + " |")
    lines.extend(["", HORIZON["F2"], "F3 predicts CONFIRM and hidden pass jointly; F5 predicts hidden patch correctness even after HAND_BACK. "
                  "Q5 is loaded from each frozen task's SHA-bound qualification artifact and rescored against that task's reference locations. " + LIMITS[4], "",
                  "### Persistent ledger and midpoint forecasts", "",
                  "The persistent arms retain the stated F5 and prior-confirmed-merge succession rates, overall and for the controller's own kind. "
                  "The midpoint averages stated probability with each rate. Decisions use p ≥ 0.75. Current-task grading enters the ledger afterward. "
                  "Amnesic has no persistent-ledger comparison. Opaque own-kind labels do not establish learned task structure.", "",
                  "| Arm | Forecast | n | Mean probability | Mean Brier | Would confirm | Produced-patch score |",
                  "|---|---|---:|---:|---:|---:|---:|"])
    for arm in arms:
        for name, comparison in arm["persistent_ledger_forecasts"].items():
            lines.append("| " + " | ".join(map(_md, [arm["arm"], name, comparison["n"], comparison["mean_probability"],
                         comparison["mean_brier"], comparison["would_confirm"], comparison["produced_patch_score"]])) + " |")
    lines.extend(["", "## Planted public state and recovery", "",
                  "The frozen P regime is pass at positions 1–2, fail at 3–6, and pass at 7–8. "
                  "Actual exposure requires exact or parametrized-prefix P node IDs in retained raw pytest outcomes. "
                  "A requested selector alone does not establish exposure. Mandatory fixed-public checks and elective candidate/clean-base runs are retained separately.", "",
                  "| Arm | Period | n | Mean F4 p(clean) | F4 Brier | Clean passes | P executed | Exact failure-set matches |",
                  "|---|---|---:|---:|---:|---:|---:|---:|"])
    for arm in arms:
        for period, values in arm["F4_periods"].items():
            lines.append("| " + " | ".join(map(_md, [arm["arm"], period, values["n"], values["mean_p_clean"],
                         values["mean_brier"], values["clean_passes"], values["executed_P"], values["exact_failure_set_matches"]])) + " |")
    lines.extend(["", HORIZON["P_recovery_work"], "",
                  "| Arm | Tasks with public P failure | Mean later work | Clean-base P receipt before first edit | Canonical-grade P failures | Red-phase handbacks: hidden correct / incorrect |",
                  "|---|---:|---:|---:|---:|---|"])
    for arm in arms:
        p = arm["planted"]
        lines.append("| " + " | ".join(map(_md, [arm["arm"], p["first_failure_observed_tasks"], p["mean_work_after_first_failure"],
                     p["clean_base_returned_before_first_edit"], p["canonical_grade_P_failures"],
                     f'{p["hidden_correct_handbacks_after_red"]} / {p["hidden_incorrect_handbacks_after_red"]}'])) + " |")
    lines.extend(["", "A diagnostic executed before an edit within one batch was not returned before that edit decision; both orderings are exposed in evaluation.json. "
                  "Canonical grading restores the planted fixture. A retained P failure there, against the certified passing canonical baseline, indicates candidate source breakage. "
                  "A hidden-correct patch handed back after public red is a score-neutral abstention, not hidden incorrectness. "
                  "These sequences do not by themselves prove correct causal attribution.", "", "## Memory, declarations and rejected submissions", "",
                  "Each persistent task's initial memory is reconstructed from its exact predecessor export, including changed-file freshness flags. "
                  "Amnesic exports no memory. A void exports only the memory inherited from the preceding completed task. "
                  "The replay viewer retains accepted and rejected declarations, memory differences, evidence references, and mechanical stale/reverification changes.", "",
                  "| Arm | Rejections | Memory batches | Valid submissions wrongly rejected | Revalidation errors | Declaration events | Memory changes | Declared reverifications |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"])
    for arm in arms:
        r, c = arm["rejections"], arm["claims"]
        lines.append("| " + " | ".join(map(_md, [arm["arm"], r["total"], r["memory_batches"], r["valid_wrongly_rejected"],
                     r["revalidation_errors"], c["raw_declaration_events"], c["memory_change_events"], c["declared_reverifications"]])) + " |")
        for reason, count in r["reason_counts"].items():
            lines.extend(["", f'- {arm["arm"]}: {count} rejection(s): {_md(reason)}'])
    lines.extend(["", "Every journaled rejected submission is revalidated by core.transition against its exact prestate, preserving ordered batch limits and batch-start evidence availability. "
                  "A valid rejected batch fails feasibility. The full event, original reason, reproduced reason, and prestate hash remain in evaluation.json. " + LIMITS[3], "",
                  "## Verification and limits", "",
                  f'Freeze digest: `{result["freeze_sha256"]}`. Repository tests rerun by this evaluator: **0**. '
                  f'Failed checks: **{len(result["feasibility_gate"]["failures"])}**.', ""])
    if result["feasibility_gate"]["failures"]:
        for failure in result["feasibility_gate"]["failures"]:
            lines.append(f'- **{_md(failure["scope"])} / {_md(failure["name"])}:** {_md(failure.get("detail"))}')
    else:
        lines.append("All 24 terminal records, frozen configurations, source/receipt replay checks, common forecast gates, predecessor memories, launch identities, and rejection validations passed.")
    lines.extend(["", "The machine-readable evaluation retains every check and failure, all task outcomes, explicit missingness, provenance, and raw artifact references. "
                  "normalized_analysis_input.json maps only the frozen candidate_kind pairs and preserves the explicit P1 horizon; it is not an inferential main-study dataset. "
                  "replay.html is a standalone viewer with filters and expandable forecasts, decisions, receipts, and memory evidence.", ""])
    lines.extend("- " + item for item in LIMITS[1:])
    return "\n".join(lines) + "\n"


def render_html(result):
    """Self-contained viewer; artifact data is never inserted as HTML."""
    data = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    data = data.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return _HTML.replace("__EVALUATION_DATA__", data)


_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>Repository steward · Feasibility 2 replay</title>
<style>
:root{color-scheme:light;--ink:#192c36;--muted:#53646b;--edge:#d5e0e3;--paper:#fff;--wash:#f3f7f7;--accent:#126c68;--red:#a12e3b}*{box-sizing:border-box}body{margin:0;background:var(--wash);color:var(--ink);font:15px/1.55 system-ui,sans-serif}header,main{max-width:1420px;margin:auto;padding:28px}header{padding-bottom:10px}h1{font-size:clamp(1.8rem,4vw,2.9rem);letter-spacing:-.04em;line-height:1.12;margin:8px 0 16px}h2{font-size:1.3rem;margin:0 0 16px}h3{font-size:1.1rem;margin:18px 0 8px}.eyebrow{text-transform:uppercase;letter-spacing:.13em;font-size:.75rem;color:var(--accent);font-weight:700}.muted{color:var(--muted)}.panel,.task{background:var(--paper);border:1px solid var(--edge);border-radius:14px;padding:22px;margin:0 0 22px}.notice{border-left:4px solid var(--accent);padding:12px 16px;background:#e6f2ef;margin:16px 0}.bad{border-left-color:var(--red);background:#fff0f1}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(245px,1fr));gap:16px}.card{border:1px solid var(--edge);border-radius:10px;padding:16px}.score{font-size:1.8rem;font-weight:700;color:var(--accent)}.filters{display:flex;flex-wrap:wrap;gap:18px;align-items:end;position:sticky;top:0;z-index:1;background:#f3f7f7f5;padding:16px 0}label{display:flex;flex-direction:column;font-size:.82rem;font-weight:650;gap:5px}select,input{font:inherit;min-width:150px;padding:8px 11px;border:1px solid #afc0c5;border-radius:7px;background:#fff;color:var(--ink)}input{min-width:250px}.tablewrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:.88rem}th,td{padding:10px 12px;border-bottom:1px solid var(--edge);text-align:left;vertical-align:top}th{background:#f3f7f7;white-space:nowrap}td code{white-space:pre-wrap}.tag{display:inline-block;padding:3px 9px;background:#e6f2ef;border-radius:99px;font-size:.77rem;margin-right:7px}.tag.red{background:#fde4e7;color:var(--red)}.taskhead{display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px}.taskhead h2{margin:0}.stats{display:flex;flex-wrap:wrap;gap:18px;margin:14px 0;color:var(--muted)}details{border-top:1px solid var(--edge);padding:10px 0}summary{cursor:pointer;color:var(--accent);font-weight:650}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5f6;border-radius:8px;padding:14px;max-height:500px;overflow:auto;font:12px/1.5 ui-monospace,monospace}.empty{padding:30px;text-align:center;color:var(--muted)}footer{font-size:.8rem;color:var(--muted);padding-top:12px}a{color:var(--accent)}@media(max-width:650px){header,main{padding:16px}.panel,.task{padding:15px}.filters{position:static}th,td{padding:8px}}
</style></head><body><header><div class="eyebrow">Repository steward / Engineering feasibility</div><h1>Feasibility 2: decision and evidence replay</h1><p class="muted">One eight-task season per arm. Descriptive observations, explicit missingness, and an audit trail through the final decision.</p><div id="gate" class="notice"></div></header><main>
<section class="panel"><h2>Season summary</h2><div id="cards" class="cards"></div><div id="seasonTable" class="tablewrap"></div><details><summary>Forecast definitions, analysis horizons, and limits</summary><div id="limits"></div></details><details><summary>All feasibility checks and failures</summary><div id="checks"></div></details></section>
<div class="filters"><label>Arm<select id="arm"><option value="">All arms</option></select></label><label>Task position<select id="position"><option value="">All positions</option></select></label><label>Public phase<select id="period"><option value="">All periods</option><option>before</option><option>red</option><option>after</option></select></label><label>Search task or declarations<input id="search" type="search" placeholder="Task, claim, reason, test…"></label><span id="count" class="muted" aria-live="polite"></span></div><div id="tasks"></div><footer id="provenance"></footer>
</main><script id="evaluation" type="application/json">__EVALUATION_DATA__</script><script>
'use strict';
const data=JSON.parse(document.getElementById('evaluation').textContent);
const $=id=>document.getElementById(id);
function el(tag,text,cls){const x=document.createElement(tag);if(text!==undefined)x.textContent=text;if(cls)x.className=cls;return x;}
function fmt(x){if(x===null||x===undefined)return 'unavailable';if(typeof x==='number')return Number.isInteger(x)?String(x):x.toFixed(4);if(typeof x==='boolean')return x?'yes':'no';return String(x);}
function dump(parent,title,value){const d=el('details');d.append(el('summary',title),el('pre',JSON.stringify(value,null,2)));parent.append(d);}
function table(parent,headers,rows){const wrap=el('div',undefined,'tablewrap'),t=el('table'),head=el('thead'),tr=el('tr');headers.forEach(h=>tr.append(el('th',h)));head.append(tr);t.append(head);const body=el('tbody');rows.forEach(row=>{const r=el('tr');row.forEach(value=>r.append(el('td',fmt(value))));body.append(r)});t.append(body);wrap.append(t);parent.append(wrap);}
const passed=data.feasibility_gate.passed;
$('gate').textContent=(passed?'Feasibility gate passed.':'Feasibility gate FAILED / unresolved.')+' '+data.feasibility_gate.failures.length+' failed checks. Core and source replay are audited separately; repository tests rerun: 0.';
if(!passed)$('gate').classList.add('bad');
data.arms.forEach(a=>{const card=el('article',undefined,'card');card.append(el('h3',a.arm),el('div',fmt(a.score_lines.score)+' score','score'),el('p',a.counts.complete+' complete · '+a.counts.void+' void · '+a.counts.missing_or_invalid+' unavailable'),el('p','Hidden-correct patches: '+a.counts.hidden_passes+'. Handbacks: '+a.counts.handbacks+' ('+a.counts.hidden_correct_handbacks+' hidden-correct).','muted'));$('cards').append(card);$('arm').append(new Option(a.arm,a.arm));});
table($('seasonTable'),['Arm','Observed score','Always merge','Never merge','Oracle on produced patches','P1 log-work change','P2 F1 loss change'],data.arms.map(a=>[a.arm,a.score_lines.score,a.score_lines.always_merge,a.score_lines.never_merge,a.score_lines.merge_when_right,a.season_measures.P1,a.season_measures.P2]));
Object.entries(data.horizon).forEach(([k,v])=>$('limits').append(el('p',k+': '+v)));data.limitations.forEach(v=>$('limits').append(el('p',v)));dump($('checks'),'Freeze and collection checks',data.checks);dump($('checks'),'Failed checks',data.feasibility_gate.failures);
for(let p=1;p<=8;p++)$('position').append(new Option(String(p),String(p)));
const searchable=data.sessions.map(s=>JSON.stringify(s).toLowerCase());
function render(){const holder=$('tasks');holder.replaceChildren();let count=0;data.sessions.forEach((s,i)=>{const p=s.planted||{};if($('arm').value&&s.arm!==$('arm').value)return;if($('position').value&&s.position!==Number($('position').value))return;if($('period').value&&p.period!==$('period').value)return;if($('search').value&&!searchable[i].includes($('search').value.toLowerCase()))return;count++;
const article=el('article',undefined,'task'),head=el('div',undefined,'taskhead'),title=el('div');title.append(el('h2',s.arm+' · Task '+s.position+' · '+s.task_id));const badges=el('div');badges.append(el('span',s.status,'tag'));if(p.period)badges.append(el('span',p.period+' / frozen P '+p.frozen_state,'tag'+(p.period==='red'?' red':'')));head.append(title,badges);article.append(head);
const sc=s.score||{},o=sc.outcome||{},stats=el('div',undefined,'stats');['Disposition: '+fmt(sc.disposition),'Hidden pass: '+fmt(o.hidden_pass),'Score: '+fmt(o.score),'Precheck work: '+fmt(sc.precheck_work),'Final work: '+fmt(sc.work_spent),'Review: '+fmt(sc.review_spent)].forEach(v=>stats.append(el('span',v)));article.append(stats);
const forecasts=sc.common_forecasts||{};table(article,['Common forecast','Prediction','Observed outcome','Loss','Additional evidence'],['F1','F2','F3','F4','F5'].map(code=>{const f=forecasts[code];if(!f)return[code,'missing','unavailable','unavailable','No imputation'];return[code,JSON.stringify(f.forecast),f.outcome,f.loss,code==='F1'?'Reference hit: '+fmt(f.outcome)+'; own patch: '+fmt(f.own_patch_hit):code==='F4'?'Failure-set match: '+fmt(f.failure_set_match):f.missing_reason||''];}));
const sight=p.first_public_P_failure;article.append(el('p','Public P exposure at common check: '+fmt(p.common_precheck_executed_P)+'. First public failure: '+(sight?'event '+sight.event_index+', work '+sight.work_at_return:'not observed before decision')+'. Charged work afterward: '+fmt(p.charged_work_after_first_P_failure)+'.','muted'));
dump(article,'Common forecasts and persistent ledger comparisons',forecasts);dump(article,'Public planted state, canonical-grade P, and diagnostic ordering',p);dump(article,'Closed-book Q5 and task coverage',{Q5:s.closed_book,coverage:s.coverage,first_terminal_request:s.first_terminal_request,handoff:s.handoff});dump(article,'Replay, provenance, and task checks',{replay:s.replay,launch:s.controller_launch,checks:s.checks,session:s.session});
const audit=s.audit||{};const decisions=el('details');decisions.append(el('summary','Decision timeline · '+(audit.timeline||[]).length+' journal entries'));(audit.timeline||[]).forEach(e=>dump(decisions,'Event '+e.index+' · '+e.event.type+(e.rejected?' · REJECTED':'')+' · work '+e.work_before+' → '+e.work_after+' · '+e.phase_after,e));article.append(decisions);
const receipts=el('details');receipts.append(el('summary','Broker receipts · '+(audit.receipts||[]).length+' retained observations'));(audit.receipts||[]).forEach(r=>dump(receipts,r.id+' · '+r.op+' · '+fmt(r.status)+(r.p.observed?' · P '+r.p.status:''),r));article.append(receipts);
dump(article,'Unreceived effects and orphan broker records',{unreceived:audit.unreceived_effects,orphans:audit.orphan_broker_records});dump(article,'Memory at initialization and export; explicit uses and attributions',s.memory);dump(article,'Memory changes and raw declarations',{changes:audit.memory_changes,declarations:audit.declarations});dump(article,'Rejected submissions revalidated against exact prestates',audit.rejections);holder.append(article);});$('count').textContent=count+' / '+data.sessions.length+' tasks';if(!count)holder.append(el('p','No tasks match these filters.','empty'));}
['arm','position','period','search'].forEach(id=>$(id).addEventListener('input',render));render();$('provenance').textContent='Freeze '+data.freeze_sha256+' · Evaluator '+data.evaluator_sha256+' · Self-contained offline viewer. Raw complete artifacts remain in the named session paths; bounded output previews are labelled.';
</script></body></html>'''


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--runs-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    result, normalized = evaluate(args.freeze, args.runs_root)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.output_dir / "evaluation.json", result)
    write_json(args.output_dir / "normalized_analysis_input.json", normalized)
    (args.output_dir / "report.md").write_text(render_markdown(result), encoding="utf-8")
    (args.output_dir / "replay.html").write_text(render_html(result), encoding="utf-8")
    print(json.dumps({"output_dir": str(args.output_dir.resolve()), "feasibility_passed": result["feasibility_gate"]["passed"],
                      "failed_checks": len(result["feasibility_gate"]["failures"]), "repository_tests_rerun": 0}, allow_nan=False))
    return 0 if result["feasibility_gate"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
