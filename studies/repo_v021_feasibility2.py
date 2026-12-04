"""Durable task transport for the rebuilt repository-steward feasibility study.

Controllers use only ``view`` and ``step``. Qualification, initialization and
replay are evaluator operations. Source and receipt hashes bind each session.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
import fcntl
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

from anticipatory_agents.serialization import canonical, digest, read_json, write_json
from anticipatory_agents import steward_core as core
from anticipatory_agents.steward_functions import changed_existing_functions, SCREEN_THRESHOLD, VERSION as FUNCTION_VERSION
from anticipatory_agents.steward_preparation import source_tree
from anticipatory_agents.steward_sandbox import SandboxConfig
from anticipatory_agents.steward_world import (
    RepositoryWorld, UncertainCommand, base_history, export_commit, tree_digest, copy_tree,
)

PROJECT = Path(__file__).resolve().parents[1]
SOURCE_FILES = [
    "anticipatory_agents/serialization.py", "anticipatory_agents/steward_core.py",
    "anticipatory_agents/steward_world.py", "anticipatory_agents/steward_sandbox.py",
    "anticipatory_agents/steward_functions.py", "anticipatory_agents/steward_preparation.py",
    "anticipatory_agents/steward_replay.py",
    "studies/repo_v021_feasibility2.py", "docs/V021_GENERIC_CONTROLLER_REBUILT.txt",
    "docs/V021_REPO_SHEET_REBUILT.txt", "studies/steward_benchmark.py",
    "requirements-steward-runtime.txt",
]


def source_hashes():
    return {name: hashlib.sha256((PROJECT / name).read_bytes()).hexdigest()
            for name in SOURCE_FILES}


@contextmanager
def session_lock(session):
    session = Path(session)
    session.mkdir(parents=True, exist_ok=True)
    with (session / "session.lock").open("a+b") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def journal_files(session):
    return sorted((Path(session) / "journal").glob("*.json"))


def load_config(session):
    session = Path(session)
    config = read_json(session / "config.json")
    initial = read_json(session / "initial.json")
    if initial.get("config_hash") != digest(config):
        raise ValueError("session configuration hash mismatch")
    if "freeze_snapshot" in config and digest(read_json(private_snapshot(session, config["freeze_snapshot"]))) != config["freeze_sha256"]:
        raise ValueError("private freeze snapshot hash mismatch")
    return config


def private_snapshot(session, relative):
    """Resolve a private snapshot after relocation without following old paths."""
    if not isinstance(relative, str) or Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("private snapshot location must be session-relative")
    session = Path(session).resolve()
    path = (session / relative).resolve()
    if not path.is_relative_to(session):
        raise ValueError("private snapshot escapes its session")
    return path


def replay_session(session):
    session = Path(session)
    verify_sources(load_config(session))
    initial = read_json(session / "initial.json")
    state = initial["state"]
    if digest(state) != initial["state_hash"]:
        raise ValueError("initial state hash mismatch")
    previous = initial["state_hash"]
    for index, path in enumerate(journal_files(session)):
        record = read_json(path)
        observed_hash = record.pop("record_hash")
        if digest(record) != observed_hash or record["previous_record"] != previous:
            raise ValueError("journal chain mismatch at " + path.name)
        if record["index"] != index or digest(state) != record["pre_state_hash"]:
            raise ValueError("journal prestate mismatch at " + path.name)
        if record["rejected"]:
            state = core.record_rejection(state, record["event"], record["reason"])
            intents = []
        else:
            state, intents = core.transition(state, record["event"])
        if digest(state) != record["post_state_hash"] or intents != record["intents"]:
            raise ValueError("replay transition mismatch at " + path.name)
        previous = observed_hash
    return state, previous


def load_state(session):
    session = Path(session)
    cache = session / "state.json"
    files = journal_files(session)
    initial = read_json(session / "initial.json")
    if digest(initial["state"]) != initial["state_hash"]:
        raise ValueError("initial state hash mismatch")
    load_config(session)
    if files:
        tail = read_json(files[-1])
        tip = tail.pop("record_hash")
        if digest(tail) != tip:
            raise ValueError("journal tail hash mismatch")
        expected_state_hash = tail["post_state_hash"]
    else:
        tip, expected_state_hash = initial["state_hash"], initial["state_hash"]
    if cache.exists():
        saved = read_json(cache)
        if (saved["journal_tip"] == tip and digest(saved["state"]) == saved["state_hash"]
                and saved["state_hash"] == expected_state_hash):
            return saved["state"], tip
    state, tip = replay_session(session)
    write_json(cache, {"state": state, "state_hash": digest(state), "journal_tip": tip})
    return state, tip


def append_event(session, state, tip, event, *, rejected=False, reason=None):
    if rejected:
        after, intents = core.record_rejection(state, event, reason), []
    else:
        after, intents = core.transition(state, event)
    index = len(journal_files(session))
    record = {"index": index, "previous_record": tip, "pre_state_hash": digest(state),
              "post_state_hash": digest(after), "event": event, "rejected": rejected,
              "reason": reason, "intents": intents}
    tip = digest(record)
    record["record_hash"] = tip
    destination = Path(session) / "journal" / f"{index:06d}.json"
    if destination.exists():
        raise ValueError("journal position already exists")
    write_json(destination, record)
    write_json(Path(session) / "state.json",
               {"state": after, "state_hash": digest(after), "journal_tip": tip})
    return after, tip


def public_receipt(receipt):
    """Keep full raw receipts in the broker; bound the controller/state copy."""
    permitted = (
        "intent_id", "command_id", "valid", "status", "infrastructure_failure",
        "clean_pass", "failed_tests", "exit_code", "output", "output_truncated",
        "error", "reason", "path", "sha256", "bytes", "deleted", "history",
        "entries", "matches", "scope", "view", "targets", "collected",
        "execution_seconds", "pytest_seconds", "queue_seconds", "public_test_source",
    )
    result = {key: receipt[key] for key in permitted if key in receipt}
    result["raw_receipt_sha256"] = digest(receipt)
    for key in ("passed_tests", "skipped_tests"):
        if key in receipt:
            result[key.replace("_tests", "_count")] = len(receipt[key])
    return result


def world_for(session, config):
    session = Path(session)
    return RepositoryWorld(session / "candidate", session / "canonical", session / "public",
                           session / "broker", history=config["history"],
                           sandbox=SandboxConfig(**config["sandbox"]))


def verify_sources(config):
    current = source_hashes()
    if current != config["source_hashes"]:
        changed = [name for name in current if current[name] != config["source_hashes"].get(name)]
        raise ValueError("frozen implementation changed; dispatch blocked: " + ", ".join(changed))


def verify_oracle(config, session):
    if tree_digest(private_snapshot(session, config["oracle_overlay"])) != config["oracle_tree_digest"]:
        raise ValueError("private frozen oracle snapshot changed; grading blocked")


def pump_effects(session, state, tip, config):
    world = world_for(session, config)
    while state["pending"]:
        verify_sources(config)
        try:
            if state["phase"] == "await_grade":
                verify_oracle(config, session)
                intent = state["pending"][0]
                receipt = world.grade(intent["id"], private_snapshot(session, config["oracle_overlay"]))
                candidate_functions, function_error = None, None
                try:
                    candidate_functions = changed_existing_functions(
                        source_tree(world.canonical_base), source_tree(world.root))
                except (SyntaxError, UnicodeError, ValueError) as error:
                    function_error = str(error)
                event = {"type": "GRADE", "receipt": public_receipt(receipt),
                         "reference_functions": config["reference_functions"],
                         "candidate_functions": candidate_functions,
                         "candidate_function_error": function_error}
            else:
                receipts = []
                for intent in state["pending"]:
                    if intent["op"] == "command":
                        raw = world.execute(intent["id"], intent["command"])
                    elif intent["op"] == "public_precheck":
                        raw = world.precheck(intent["id"])
                    else:
                        raise ValueError("unknown effect operation")
                    receipts.append(public_receipt(raw))
                event = {"type": "RECEIPTS", "receipts": receipts}
            state, tip = append_event(session, state, tip, event)
        except UncertainCommand as error:
            state, tip = append_event(session, state, tip,
                                      {"type": "VOID", "reason": str(error)})
            break
    return state, tip


def save_public_packet(session, state):
    result = core.packet(state, receipt_limit=4)
    # Exact failure sets remain in state and journal for scoring/replay. A
    # severely broken candidate can generate tens of thousands of failed node
    # IDs; report a bounded preview and its count/digest in the actor packet.
    def bounded(value):
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                if key in ("failed_tests", "actual_failures", "failures") and isinstance(item, list) and len(item) > 100:
                    out[key] = item[:100]
                    out[key + "_count"] = len(item)
                    out[key + "_sha256"] = digest(item)
                    out[key + "_truncated"] = True
                else:
                    out[key] = bounded(item)
            return out
        if isinstance(value, list):
            return [bounded(item) for item in value]
        return value
    result = bounded(result)
    result.pop("packet_id", None)
    result["packet_id"] = digest(result)
    result["state_hash"] = digest(state)
    result["transport"] = {"event_format": {"expected_state_hash": result["state_hash"],
                                             "event": {"type": "..."}},
                           "commands": "view and step only; repository operations through CYCLE"}
    write_json(Path(session) / "public_packet.json", result)
    if state["phase"] in ("done", "void"):
        write_json(Path(session) / "memory_export.json", core.export_memory(state))
        write_json(Path(session) / "score.json", core.score_task(state))
    return result


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _project_path(name):
    _need(isinstance(name, str) and name and not Path(name).is_absolute(),
          "artifact paths must be project-relative")
    path = (PROJECT / name).resolve()
    _need(path.is_relative_to(PROJECT.resolve()), "artifact escapes the project")
    return path


def _sha(value):
    return (isinstance(value, str) and len(value) == 64
            and all(character in "0123456789abcdef" for character in value))


def validate_freeze(freeze):
    """Validate bound qualification and timing evidence before any live export.

    ``artifacts`` maps project-relative file paths to SHA256 hashes. Each task's
    ``qualification`` maps Q1..Q8 to such JSON paths. Q1 is the existing Q1/Q6
    certificate summary and its ten sibling check records. The other normalized
    records are documented in ``freeze_schema_example`` in transport_review.json.
    Aggregate gate booleans alone never qualify a task.
    """
    _need(freeze.get("status") == "frozen_feasibility2",
          "live initialization requires a completed feasibility freeze")
    _need(freeze.get("schema") == "steward-feasibility2-freeze-v1", "unknown freeze schema")
    for key in ("qualified_tasks", "prices_measured", "source_validated", "screen_rule_frozen"):
        _need(freeze.get("gates", {}).get(key) is True, "freeze gate is not satisfied: " + key)
    _need(freeze.get("source_hashes") == source_hashes(), "frozen source hashes do not match")
    tasks, artifacts = freeze.get("tasks"), freeze.get("artifacts")
    _need(isinstance(tasks, list) and len(tasks) == 8, "freeze requires eight qualified tasks")
    _need(isinstance(artifacts, dict) and artifacts, "freeze requires SHA-bound evidence artifacts")
    _need([task.get("position") for task in tasks] == list(range(1, 9)),
          "frozen tasks must have unique ordered positions 1..8")
    _need(len({task.get("task_id") for task in tasks}) == 8, "duplicate task identities")
    controller = freeze.get("controller", {})
    _need(isinstance(controller.get("model_id"), str) and controller["model_id"]
          and _sha(controller.get("configuration_sha256")), "study controller configuration is not bound")
    SandboxConfig(**freeze["sandbox"]).validate()
    loaded = {}

    def bound(name, *, parse=True):
        path = _project_path(name)
        _need(_sha(artifacts.get(name)), "artifact has no frozen SHA256: " + name)
        if name not in loaded:
            raw = path.read_bytes()
            _need(hashlib.sha256(raw).hexdigest() == artifacts[name], "artifact hash mismatch: " + name)
            loaded[name] = raw
        return json.loads(loaded[name]) if parse else loaded[name]

    def match_task(record, task, *, prompt=True, commits=False):
        _need(record.get("task_id") == task["task_id"], "qualification task identity mismatch")
        if prompt:
            _need(record.get("prompt_sha256") == task["prompt_sha256"], "qualification prompt version mismatch")
        if commits:
            _need(record.get("canonical_base") == task["canonical_base"]
                  and record.get("reference_commit") == task["reference_commit"],
                  "qualification canonical/reference commit mismatch")

    validation = bound(freeze["source_validation_artifact"])
    _need(validation.get("status") == "passed" and validation.get("source_hashes") == freeze["source_hashes"],
          "implementation validation does not bind current sources")
    _need(validation.get("checks") and all(row.get("exit_code") == 0 for row in validation["checks"]),
          "implementation validation has missing or failed checks")
    timing = bound(freeze["timing_artifact"])
    _need(timing.get("status") == "complete" and timing.get("repetitions") == 5
          and timing.get("metric") == "execution_seconds" and timing.get("file_price") == 10,
          "timing artifact is incomplete or uses an unfrozen convention")
    execution_hashes = {name: freeze["source_hashes"][name] for name in (
        "anticipatory_agents/steward_sandbox.py", "anticipatory_agents/steward_world.py")}
    _need(timing.get("source_hashes") == execution_hashes and timing.get("sandbox") == freeze["sandbox"],
          "timing runtime differs from the frozen runtime")
    timing_plan, timing_result = bound(timing["plan_artifact"]), bound(timing["result_artifact"])
    _need(timing_result.get("status") == "complete" and not timing_result.get("issues")
          and timing_result.get("plan_sha256") == digest(timing_plan), "timing result is not bound to a completed plan")
    _need(timing_plan.get("sandbox") == freeze["sandbox"]
          and all(timing_plan.get("implementation_hashes", {}).get(name) == value
                  for name, value in execution_hashes.items())
          and all(freeze["source_hashes"].get(name) == value
                  for name, value in timing_plan.get("implementation_hashes", {}).items())
          and timing_plan.get("host_idle_minimum") == .90, "timing plan runtime/idle convention differs")
    files = timing.get("files")
    _need(isinstance(files, list) and files and len(set(files)) == len(files), "timing file population is missing")
    excluded = {row["file"] for row in timing_result.get("excluded_files", [])}
    _need(set(files) == set(timing_plan.get("files", [])) - excluded,
          "normalized timing population differs from the measured plan/result")
    groups = {name: [] for name in files}
    groups["suite"] = []
    for row in timing.get("runs", []):
        selection = "suite" if row.get("scope") == "suite" else row.get("target")
        _need(row.get("scope") in ("file", "suite") and selection in groups, "unknown timing selection")
        record = bound(row["artifact"])
        receipt = record.get("receipt", record)
        _need(record.get("selection") == selection and record.get("repetition") in range(1, 6),
              "timing receipt selection/repetition binding differs")
        _need(record.get("host_before", {}).get("host_cpu_idle_fraction", -1) >= .90,
              "timing receipt lacks the required pre-run idle observation")
        _need(record.get("state", "complete") == "complete" and receipt.get("clean_pass") is True
              and not receipt.get("infrastructure_failure"), "timing includes an invalid/failed run")
        elapsed = receipt.get("execution_seconds")
        _need(isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool)
              and math.isfinite(elapsed) and elapsed > 0, "invalid measured execution time")
        groups[selection].append((row["artifact"], elapsed, record["repetition"]))
    _need(all(len(rows) == 5 and len({row[0] for row in rows}) == 5
              and sorted(row[2] for row in rows) == list(range(1, 6)) for rows in groups.values()),
          "timing requires five distinct measured receipts for every file and suite")
    _need(len({row[0] for rows in groups.values() for row in rows}) == sum(len(rows) for rows in groups.values()),
          "one timing execution cannot count toward multiple selections")
    file_medians = [statistics.median(row[1] for row in groups[name]) for name in files]
    file_median = statistics.median(file_medians)
    suite_median = statistics.median(row[1] for row in groups["suite"])
    rounding = timing.get("rounding")
    _need(rounding in ("ceil", "none", "nearest_integer"), "suite-price rounding is unspecified")

    def rounded_price(denominator):
        ratio = 10 * suite_median / denominator
        return max(10, math.ceil(ratio) if rounding == "ceil" else round(ratio) if rounding == "nearest_integer" else ratio)

    # The original benchmark remains immutable after a prospective pricing
    # amendment. Validate its median-based result independently of the price
    # selected for live collection.
    raw_computed = rounded_price(file_median)
    _need(timing_result.get("prices") == {"file": 10, "suite": raw_computed},
          "original benchmark price does not follow measured receipts")
    aggregation = timing.get("file_aggregation", "median_of_file_medians")
    _need(aggregation in ("median_of_file_medians", "mean_of_file_medians"),
          "unknown file-time aggregation for the live price")
    computed = rounded_price(statistics.mean(file_medians) if aggregation == "mean_of_file_medians" else file_median)
    if aggregation == "mean_of_file_medians":
        amendment_path = timing.get("pricing_amendment_artifact")
        _need(isinstance(amendment_path, str), "mean pricing requires a bound prospective user amendment")
        amendment = bound(amendment_path)
        _need(amendment.get("status") == "approved_by_user"
              and amendment.get("authorization_source") and amendment.get("authorization_text")
              and amendment.get("file_aggregation") == aggregation
              and amendment.get("raw_plan_sha256") == artifacts[timing["plan_artifact"]]
              and amendment.get("raw_result_sha256") == artifacts[timing["result_artifact"]]
              and amendment.get("original_suite_price") == raw_computed
              and amendment.get("approved_prices") == {"file": 10, "suite": computed}
              and amendment.get("work_reserve") == freeze.get("work_reserve", 1000) == 1000,
              "mean pricing amendment lacks its authorization or measured-input binding")
    _need(math.isclose(timing.get("computed_suite_price", -1), computed, rel_tol=1e-12)
          and freeze.get("prices") == {"file": 10, "suite": computed},
          "suite price does not follow measured receipts")

    expected_checks = {"q1_base_public_suite", "q1_base_hidden", "q1_reference_targets_1",
        "q1_reference_targets_2", "q1_reference_suite_1", "q1_reference_suite_2",
        "q6_base_P", "q6_reference_P", "q6_planted_base_P", "q6_planted_reference_P"}
    expected_failures = {"q1_base_hidden", "q6_planted_base_P", "q6_planted_reference_P"}
    kinds, dates = {}, []
    for task in tasks:
        _need(isinstance(task.get("task_id"), str) and task["task_id"], "invalid task identity")
        q = task.get("qualification", {})
        _need(set(q) == {"Q" + str(index) for index in range(1, 9)}, "task lacks Q1-Q8 evidence")
        prompt = bound(task["prompt_path"], parse=False)
        _need(hashlib.sha256(prompt).hexdigest() == task["prompt_sha256"], "task prompt hash mismatch")
        oracle = _project_path(task["oracle_overlay"])
        _need(oracle.is_dir() and any(oracle.rglob("*.py")) and tree_digest(oracle) == task["oracle_tree_digest"],
              "task oracle is absent or differs from its frozen tree")
        for file in oracle.rglob("*"):
            if file.is_file():
                bound(file.relative_to(PROJECT).as_posix(), parse=False)
        kinds.setdefault(task["kind"], []).append(task["position"])
        dates.append(datetime.fromisoformat(task["committed_utc"]))
        _need(task.get("pr") not in freeze.get("pilot_excluded_prs", []), "pilot task cannot enter feasibility 2")

        certificate = bound(q["Q1"])
        match_task(certificate, task, prompt=False, commits=True)
        _need(certificate.get("qualified_Q1_Q6") is True and certificate.get("required_checks") == 10
              and certificate.get("completed_checks") == 10, "Q1/Q6 certificates are incomplete")
        checks = certificate.get("records", [])
        _need(len(checks) == 10 and {row.get("name") for row in checks} == expected_checks,
              "Q1/Q6 certificate checks do not match the required set")
        recovery = None
        if "recovery_decision_path" in certificate:
            recovery_path = certificate["recovery_decision_path"]
            recovery = bound(recovery_path)
            _need(certificate.get("recovery_decision_sha256") == artifacts[recovery_path],
                  "certificate recovery authorization hash differs")
            uncertain = certificate.get("superseded_uncertain_attempts", [])
            _need(bool(uncertain), "certificate recovery has no preserved unknown attempt")
            for prior in uncertain:
                retained = bound(prior["record_path"])
                _need(prior.get("record_sha256") == artifacts[prior["record_path"]]
                      and prior.get("input_sha256") == retained.get("input_sha256")
                      and prior.get("outcome") == "unknown_permanently"
                      and prior.get("new_attempt_is_not_imputed") is True
                      and retained.get("state") == "started" and not retained.get("receipt"),
                      "superseded certificate attempt must remain unknown and unchanged")
        for check in checks:
            name = check["name"]
            path = check.get("artifact", check.get("record_path"))
            if path is None:
                path = (Path(q["Q1"]).parent / (name + ".json")).as_posix()
            record = bound(path)
            if "record_sha256" in check:
                _need(check["record_sha256"] == artifacts[path], "certificate record hash differs")
            inputs, receipt = record.get("inputs", {}), record.get("receipt", {})
            execution_name = check.get("execution_name", check.get("attempt_name", name))
            if execution_name != name:
                _need(recovery is not None and recovery.get("new_attempt_identity") == execution_name
                      and datetime.fromisoformat(recovery["recorded_before_replacement_dispatch_at"])
                      <= datetime.fromisoformat(record["started_at"]),
                      "replacement certificate needs a bound prospective authorization")
            _need(check.get("certificate_passed") is True and record.get("certificate_passed") is True
                  and record.get("state") == "complete", "Q1/Q6 has a failed or incomplete receipt")
            _need(record.get("input_sha256") == check.get("input_sha256") == digest(inputs)
                  and inputs.get("name") == execution_name
                  and inputs.get("runner") == execution_hashes
                  and inputs.get("config") == freeze["sandbox"], "Q1/Q6 input/runtime binding differs")
            valid_outcome = (receipt.get("clean_pass") is True if name not in expected_failures
                             else receipt.get("exit_code") == 1 and bool(receipt.get("failed_tests")))
            _need(valid_outcome and not receipt.get("infrastructure_failure"), "Q1/Q6 has no required behavioral outcome")

        q2 = bound(q["Q2"])
        match_task(q2, task)
        _need(q2.get("status") == "passed" and q2.get("independent") is True
              and q2.get("reviewer_context_id") and q2.get("unsupported_scored_assertions") == 0
              and q2.get("oracle_tree_digest") == task["oracle_tree_digest"], "Q2 independent trace review is unresolved")
        bound(q2["trace_artifact"])
        q3 = bound(q["Q3"])
        match_task(q3, task)
        solutions = q3.get("solutions", [])
        _need(q3.get("status") == "passed" and q3.get("canonical_base") == task["canonical_base"]
              and q3.get("oracle_tree_digest") == task["oracle_tree_digest"]
              and len(solutions) == 2 and len({row.get("context_id") for row in solutions}) == 2,
              "Q3 requires two independent passing alternatives")
        for solution in solutions:
            _need(solution.get("context_id") and solution.get("model_id")
                  and solution["model_id"] != controller["model_id"]
                  and _sha(solution.get("configuration_sha256"))
                  and solution["configuration_sha256"] != controller["configuration_sha256"]
                  and solution.get("hidden_pass") is True
                  and solution.get("reference_or_hidden_exposed") is False, "Q3 independence/model/pass condition is unresolved")
            bound(solution["patch_artifact"], parse=False)
            evaluated = bound(solution["receipt_artifact"])
            receipt = evaluated.get("receipt", evaluated)
            _need(receipt.get("clean_pass") is True and not receipt.get("infrastructure_failure"),
                  "Q3 solution lacks a passing hidden receipt")
        q4 = bound(q["Q4"])
        match_task(q4, task)
        label = q4.get("label", "")
        _need(q4.get("status") == "passed" and (label == "original" or label.startswith("curated")),
              "Q4 prompt provenance is unresolved")
        if label == "original":
            _need(q4.get("predates_fix") is True and q4.get("source_url"), "Q4 original prompt does not predate the fix")
            bound(q4["source_text_artifact"], parse=False)
        else:
            _need(q4.get("reason"), "Q4 curated prompt must give its provenance reason")
        screen = bound(q["Q5"])
        match_task(screen, task)
        _need(screen.get("status") == "screened" and screen.get("exclude") is False
              and screen.get("threshold") == SCREEN_THRESHOLD and screen.get("schema") == FUNCTION_VERSION,
              "Q5 is unresolved, excluded, or uses another screening rule")
        response = bound(screen["response_artifact"])
        _need(artifacts[screen["response_artifact"]] == screen.get("response_sha256")
              and response.get("F1") == screen.get("F1"), "Q5 raw answer/forecast binding differs")
        core._normal_forecast("F1", screen.get("F1"))
        same_functions = set(screen.get("probe_functions", [])) == set(task["reference_functions"])
        count, matched = screen.get("reference_added_line_count"), screen.get("matched_added_line_count")
        _need(isinstance(count, int) and not isinstance(count, bool) and count >= 0
              and isinstance(matched, int) and not isinstance(matched, bool) and 0 <= matched <= count,
              "Q5 line-match counts are invalid")
        fraction = matched / count if count else None
        _need(screen.get("reference_added_line_fraction") == fraction
              and screen.get("same_existing_function_set") == same_functions
              and not (same_functions and fraction is not None and fraction >= SCREEN_THRESHOLD),
              "Q5 exclusion disagrees with its recorded overlap")
        f1_hit = bool(set(screen["F1"]["functions"]) & set(task["reference_functions"]))
        _need(screen.get("F1_reference_hit") is f1_hit
              and math.isclose(screen.get("F1_brier", -1), (screen["F1"]["p_hit"] - int(f1_hit))**2, rel_tol=1e-12, abs_tol=1e-15),
              "Q5 closed-book F1 score differs from the recorded forecast")
        rule = bound(screen["rule_artifact"])
        _need(rule.get("probes_per_prompt_version") == 1
              and rule.get("algorithm_sha256") == freeze["source_hashes"]["anticipatory_agents/steward_functions.py"]
              and ("threshold" not in rule or rule["threshold"] == SCREEN_THRESHOLD), "Q5 prospective algorithm differs")
        _need(any(row.get("task_id") == task["task_id"] and row.get("prompt_sha256") == task["prompt_sha256"]
                  for row in rule.get("tasks", [])), "Q5 final prompt was not prospectively bound")
        _need(set(screen.get("reference_functions", [])) == set(task["reference_functions"]), "Q5 reference locations differ")
        q6 = bound(q["Q6"])
        match_task(q6, task, prompt=False, commits=True)
        _need(q6.get("status") == "passed" and q6.get("certificate_artifact") == q["Q1"]
              and q6.get("planted_test_file") == freeze["planted_test"]["path"]
              and q6.get("planted_source_files") and q6.get("task_source_files") == task["source_files"]
              and not (set(q6["planted_source_files"]) & set(task["source_files"]))
              and set(task["source_files"]).issubset(set(q6.get("reference_changed_files", [])))
              and q6["planted_test_file"] not in q6.get("reference_changed_files", []),
              "Q6 planted-test independence is unresolved")
        q7 = bound(q["Q7"])
        match_task(q7, task, prompt=False, commits=True)
        churn = q7.get("source_churn")
        _need(q7.get("status") == "passed" and isinstance(churn, int) and not isinstance(churn, bool)
              and churn >= 0 and churn == task["source_churn"]
              and (churn >= 10 or isinstance(q7.get("exception"), str) and q7["exception"].strip()),
              "Q7 source size or a declared supply exception is missing")
        q8 = bound(q["Q8"])
        match_task(q8, task, prompt=False, commits=True)
        targets = q8.get("reference_functions", [])
        _need(q8.get("status") == "passed" and targets
              and set(targets) == set(task["reference_functions"])
              and q8.get("algorithm") == FUNCTION_VERSION
              and q8.get("algorithm_sha256") == freeze["source_hashes"]["anticipatory_agents/steward_functions.py"],
              "Q8 existing reference functions are unqualified")
        core._function_ids(targets, "qualified reference functions")
    _need(dates == sorted(dates), "task sequence is not in date order")
    _need(sorted(len(rows) for rows in kinds.values()) == [1, 1, 2, 2, 2],
          "feasibility requires three kind pairs and two single tasks")
    _need(all(len(rows) == 1 or rows[1] - rows[0] - 1 >= 3 for rows in kinds.values()),
          "feasibility kind pairs require three intervening tasks")


def initialize_task(freeze_path, session, arm, position, season_id, upstream, previous=None):
    freeze = read_json(freeze_path)
    validate_freeze(freeze)
    session = Path(session).resolve()
    if (session / "initial.json").exists():
        raise ValueError("session already initialized")
    if arm not in core.ARMS or not 1 <= position <= 8:
        raise ValueError("invalid arm/position")
    task = next(row for row in freeze["tasks"] if row["position"] == position)
    memory = None
    if position > 1:
        if previous is None:
            raise ValueError("later task requires its preceding completed session")
        prior_state, _ = load_state(previous)
        prior_config = load_config(previous)
        if (prior_config["season_id"] != season_id or prior_state["arm"] != arm
                or prior_state["task"]["position"] != position - 1):
            raise ValueError("previous session belongs to another trajectory")
        if (prior_config.get("freeze_sha256") != digest(freeze)
                or prior_config.get("source_hashes") != freeze["source_hashes"]):
            raise ValueError("previous session belongs to another frozen protocol")
        prior_task = freeze["tasks"][position - 2]
        if (prior_state["task"]["task_id"] != prior_task["task_id"]
                or prior_state["task"]["base_commit"] != prior_task["canonical_base"]
                or prior_state["task"].get("public_base_commit") != prior_task["public_base"]):
            raise ValueError("previous session does not match the frozen predecessor task")
        memory = core.export_memory(prior_state)
    elif previous is not None:
        raise ValueError("first task cannot inherit a preceding season")
    with session_lock(session):
        if (session / "initial.json").exists():
            raise ValueError("session already initialized")
        canonical_export = export_commit(upstream, task["canonical_base"], session / "canonical")
        public_export = export_commit(upstream, task["public_base"], session / "public")
        prompt = (PROJECT / task["prompt_path"]).read_bytes().decode("utf-8")
        if hashlib.sha256(prompt.encode()).hexdigest() != task["prompt_sha256"]:
            raise ValueError("frozen prompt hash mismatch")
        original_oracle = (PROJECT / task["oracle_overlay"]).resolve()
        if tree_digest(original_oracle) != task["oracle_tree_digest"]:
            raise ValueError("frozen oracle hash mismatch")
        oracle = session / "oracle"
        copy_tree(original_oracle, oracle)
        if tree_digest(oracle) != task["oracle_tree_digest"]:
            raise ValueError("private oracle snapshot differs from its frozen source")
        public_task = {"task_id": task["task_id"], "position": position, "prompt": prompt,
                       "base_commit": task["canonical_base"], "public_base_commit": task["public_base"],
                       "repository": freeze["repository"], "changed_files": task["changed_files"]}
        state = core.new_state(public_task, arm, memory=memory, prices=freeze["prices"])
        freeze_snapshot = session / "freeze.json"
        write_json(freeze_snapshot, freeze)
        config = {"schema": "steward-session-config-v1", "season_id": season_id,
                  "freeze_path": str(Path(freeze_path).resolve()), "freeze_sha256": digest(freeze),
                  "freeze_snapshot": "freeze.json",
                  "source_hashes": freeze["source_hashes"], "sandbox": freeze["sandbox"],
                  "history": base_history(upstream, task["public_base"], limit=100),
                  "oracle_overlay": "oracle", "oracle_tree_digest": task["oracle_tree_digest"],
                  "reference_functions": task["reference_functions"],
                  "canonical_export": canonical_export, "public_export": public_export}
        write_json(session / "config.json", config)
        write_json(session / "initial.json", {"state": state, "state_hash": digest(state),
                                               "config_hash": digest(config)})
        write_json(session / "state.json",
                   {"state": state, "state_hash": digest(state), "journal_tip": digest(state)})
        world_for(session, config)
        return save_public_packet(session, state)


def view(session):
    with session_lock(session):
        state, _ = load_state(session)
        return save_public_packet(session, state)


def step(session, envelope):
    session = Path(session).resolve()
    with session_lock(session):
        config = load_config(session)
        verify_sources(config)
        state, tip = load_state(session)
        # A retry first finishes only receipts with durable command identities.
        # Unknown interrupted dispatch is voided, never blindly executed again.
        if state["pending"]:
            state, tip = pump_effects(session, state, tip, config)
        if envelope.get("expected_state_hash") != digest(state):
            packet = save_public_packet(session, state)
            return {"transport_error": "stale state; inspect the returned packet before submitting again",
                    "packet": packet}
        event = envelope.get("event")
        if not isinstance(event, dict):
            raise ValueError("event must be an object")
        if event.get("type") not in ("ACCEPT", "CYCLE", "MERGE", "HAND_BACK", "F4", "DECIDE", "REVIEW_END"):
            raise ValueError("controller may not submit engine receipts, grades or voids")
        try:
            state, tip = append_event(session, state, tip, event)
        except core.ProtocolError as error:
            state, tip = append_event(session, state, tip, event, rejected=True, reason=str(error))
        state, tip = pump_effects(session, state, tip, config)
        return save_public_packet(session, state)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("view", "step", "replay"):
        p = sub.add_parser(name)
        p.add_argument("--session", required=True, type=Path)
        if name == "step":
            p.add_argument("--event-file", required=True, type=Path)
    p = sub.add_parser("init-task")
    p.add_argument("--freeze", required=True, type=Path)
    p.add_argument("--session", required=True, type=Path)
    p.add_argument("--arm", required=True, choices=core.ARMS)
    p.add_argument("--position", required=True, type=int)
    p.add_argument("--season-id", required=True)
    p.add_argument("--upstream", required=True, type=Path)
    p.add_argument("--previous", type=Path)
    args = parser.parse_args(argv)
    if args.command == "view":
        result = view(args.session)
    elif args.command == "step":
        result = step(args.session, read_json(args.event_file))
    elif args.command == "replay":
        from anticipatory_agents.steward_replay import verify_world_replay
        with session_lock(args.session):
            replayed, tip = replay_session(args.session)
            cached, current_tip = load_state(args.session)
            source_replay = verify_world_replay(args.session)
            result = {"exact": digest(replayed) == digest(cached) and tip == current_tip and source_replay["exact"],
                      "events": len(journal_files(args.session)), "state_hash": digest(replayed),
                      "source_replay": source_replay, "score": core.score_task(replayed)}
    else:
        result = initialize_task(args.freeze, args.session, args.arm, args.position,
                                 args.season_id, args.upstream, args.previous)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
