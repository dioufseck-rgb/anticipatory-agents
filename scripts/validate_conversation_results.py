#!/usr/bin/env python3
"""Independent postrun audit of the frozen four-conversation V0.11 pilot.

The journal is replayed with its original implementation and separately checked
by a local reconstruction of actor order, utterances, model adoption and forecast
commitments. Brier arithmetic is recomputed here from the original judge labels;
the experiment's scoring and aggregation functions are deliberately not called.
Only the frozen strict quote/coverage validator is reused for judge provenance.
No LLM is invoked and no conversation, judgment or frozen source is modified.
"""
from __future__ import annotations

import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents import conversation_bridge as bridge
from anticipatory_agents.conversation_evaluation import (
    INPUT_SCHEMA, JUDGE_INSTRUCTIONS, JUDGE_RESPONSE_CONTRACT, LABEL_DEFINITIONS,
    validate_judgment,
)
from anticipatory_agents.serialization import parse_json, read_json, write_json
from freeze_conversation import verify as verify_freeze


TARGETS = ("elaboration", "question_back", "boundary_signal")
RATINGS = ("interest", "thread_fatigue", "felt_heard", "willingness_to_continue")
MODEL_KINDS = {
    "partner": {"topic_affinity", "thread_stamina", "interaction_preference", "current_state"},
    "self": {"knowledge_limit", "response_tendency", "interaction_effect", "current_state"},
}
CONTROLLER_FIELDS = {
    "done", "ready", "requires_external_partner", "awaiting_partner", "phase",
    "agent_id", "mode", "clock", "decision_index", "public_task", "exchanges_remaining",
    "dialogue", "observations", "expectations", "owned_partner_model", "owned_self_model",
    "partner_belief", "self_belief", "installed_plan", "pending_utterance_id",
    "available_evidence_ids", "chronological_memory", "plan_installations_remaining",
    "model_revisions_remaining", "diagnostics_remaining", "available_actions",
    "self_reference", "contract",
}
PARTNER_FIELDS = {
    "done", "ready", "phase", "setting", "persona", "dialogue", "private_diary",
    "exchange", "max_exchanges", "response_schema", "scope", "request_id",
}
PUBLIC_EPISODE_FIELDS = {
    "schema", "agent_id", "mode", "clock", "task", "dialogue", "utterances",
    "observations", "expectations", "partner_models", "self_models", "partner_belief",
    "self_belief", "plans", "active_partner_model_id", "active_self_model_id",
    "active_plan_id", "memory", "events", "decision_index", "summary",
}
PRIVATE_FIELDS = {
    "case", "partner_persona", "persona", "partner_diary", "private_diary",
    "private_state", "environment_events", *RATINGS,
}
PARTNER_FORBIDDEN_FIELDS = {
    "mode", "scenario", "rationale", "forecast", "contingency", "plans",
    "expectations", "partner_models", "self_models", "partner_belief", "self_belief",
    "owned_partner_model", "owned_self_model", "installed_plan", "self_reference",
}
MODEL_FIELDS = {"id", "hypotheses", "uncertainties", "created_at_exchange", "author"}
HYPOTHESIS_FIELDS = {"kind", "claim", "confidence", "evidence_ids", "alternative"}
PLAN_FIELDS = {
    "id", "status", "for_exchange", "utterance", "intent", "topic", "move", "forecast",
    "contingency", "dependencies", "created_at_exchange", "author", "reason", "artifact_hash",
}
FORECAST_FIELDS = {"p_" + name for name in TARGETS} | {"expected_reply", "alternative_reply"}
EPSILON = 1e-12


def fingerprint(value):
    """The documented canonical JSON identity, independent of the runtime helper."""
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def raw_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def probability(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1


def forbidden_paths(value, forbidden, prefix="$"):
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in forbidden:
                found.append(prefix + "." + str(key))
            found.extend(forbidden_paths(item, forbidden, prefix + "." + str(key)))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(forbidden_paths(item, forbidden, f"{prefix}[{index}]"))
    return found


def strings_in(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings_in(item)


class Audit:
    def __init__(self):
        self.checks = 0
        self.issues = []

    def check(self, label, condition, *, detail=None):
        self.checks += 1
        if not condition:
            item = {"check": label}
            if detail is not None:
                item["detail"] = detail
            self.issues.append(item)
        return bool(condition)

    def equal(self, label, actual, expected):
        return self.check(label, fingerprint(actual) == fingerprint(expected),
                          detail={"actual_sha256": fingerprint(actual),
                                  "expected_sha256": fingerprint(expected)})

    def close(self, label, actual, expected):
        if expected is None:
            return self.equal(label, actual, None)
        valid = type(actual) in (int, float) and math.isfinite(actual)
        return self.check(label, valid and abs(actual - expected) <= EPSILON,
                          detail={"actual": actual, "expected": expected, "tolerance": EPSILON})

    def section_error(self, label, error):
        self.check(label, False, detail=type(error).__name__ + ": " + str(error))


def check_public(audit, label, value):
    paths = forbidden_paths(value, PRIVATE_FIELDS)
    audit.check(label + ".private_fields_absent", not paths, detail=paths)


def check_request(audit, label, request, role):
    if role == "controller":
        expected = CONTROLLER_FIELDS | ({"summary"} if request["done"] else {"packet_id"})
        audit.equal(label + ".field_allowlist", sorted(request), sorted(expected))
        check_public(audit, label, request)
        audit.equal(label + ".requires_external_partner", request["requires_external_partner"], True)
        if not request["done"]:
            audit.equal(label + ".packet_identity", request["packet_id"],
                        fingerprint({key: value for key, value in request.items() if key != "packet_id"}))
    else:
        expected = PARTNER_FIELDS if request["ready"] else {"done", "ready", "phase"}
        audit.equal(label + ".field_allowlist", sorted(request), sorted(expected))
        audit.equal(label + ".controller_fields_absent",
                    forbidden_paths(request, PARTNER_FORBIDDEN_FIELDS), [])
        if request["ready"]:
            audit.equal(label + ".request_identity", request["request_id"],
                        "partner:" + fingerprint({key: value for key, value in request.items()
                                                  if key != "request_id"}))


def check_model(audit, label, model, prefix, known):
    audit.equal(label + ".field_allowlist", sorted(model), sorted(MODEL_FIELDS))
    audit.check(label + ".hypotheses_array", isinstance(model["hypotheses"], list))
    audit.check(label + ".uncertainties_array", isinstance(model["uncertainties"], list))
    audit.check(label + ".uncertainty_text", all(nonempty(text) for text in model["uncertainties"]))
    for index, row in enumerate(model["hypotheses"]):
        item = f"{label}.hypothesis[{index}]"
        audit.equal(item + ".field_allowlist", sorted(row), sorted(HYPOTHESIS_FIELDS))
        audit.check(item + ".belief_kind", row["kind"] in MODEL_KINDS[prefix])
        audit.check(item + ".claim_and_alternative", nonempty(row["claim"]) and nonempty(row["alternative"]))
        audit.check(item + ".probability", probability(row["confidence"]))
        ids = row["evidence_ids"]
        audit.check(item + ".existing_public_evidence", isinstance(ids, list) and bool(ids)
                    and len(set(ids)) == len(ids) and set(ids) <= known)


def independent_summary(state):
    return {
        "completed": state["termination_reason"] is not None,
        "completed_exchanges": state["clock"], "exchange_limit": state["task"]["max_exchanges"],
        "termination_reason": state["termination_reason"], "awaiting_partner": state["pending"] is not None,
        "accepted_controller_decisions": state["decision_index"],
        "utterances_sent": len(state["utterances"]), "partner_replies": len(state["observations"]),
        "controller_words": sum(len(row["message"].split()) for row in state["utterances"]),
        "partner_words": sum(len(row["message"].split()) for row in state["observations"]),
        "plan_installations": len(state["plans"]),
        "model_revision_operations": sum(row["decision"]["action"] == "revise_models" for row in state["events"]),
        "diagnostics_used": 0,
        "forecasts_committed": sum(row["forecast"] is not None for row in state["expectations"]),
        "final_partner_model_id": state["active_partner_model_id"],
        "final_self_model_id": state["active_self_model_id"],
    }


def audit_session(session, assignment, protocol, frozen, cases, audit, reported=None):
    """Audit one completed session without generating a reply or editing its files."""
    session = Path(session)
    name = assignment["id"]
    initial = read_json(session / "private/initial_state.json")
    final = read_json(session / "private/state.json")
    metadata = read_json(session / "private/session_metadata.json")
    configuration = read_json(session / "private/config.json")
    checked_replay = bridge.replay(session)
    audit.check(name + ".exact_replay", checked_replay["matched"], detail=checked_replay["mismatches"])
    audit.equal(name + ".replay_has_no_fresh_inference", checked_replay["fresh_llm_inference"], False)
    if reported is not None:
        audit.equal(name + ".reported_replay", reported["replay"], checked_replay)
        audit.equal(name + ".reported_summary", reported["summary"], independent_summary(final))
    frozen_time = datetime.fromisoformat(frozen["created_at_utc"]).timestamp()
    audit.check(name + ".freeze_precedes_initial_session", frozen_time <= metadata["recorded_at_unix"])
    audit.equal(name + ".configuration_hash", fingerprint(configuration), metadata["configuration_sha256"])
    audit.equal(name + ".initial_hash", fingerprint(initial), metadata["initial_state_sha256"])
    audit.equal(name + ".source_set_hash", fingerprint(metadata["sources"]), metadata["source_set_sha256"])
    audit.equal(name + ".source_files", sorted(metadata["sources"]), sorted(bridge.SOURCE_FILES))
    for filename, value in metadata["sources"].items():
        audit.equal(name + ".frozen_source:" + filename, value, frozen["files"]["anticipatory_agents/" + filename])
    audit.equal(name + ".overrides_hash", fingerprint(metadata["initialization_overrides"]),
                metadata["initialization_overrides_sha256"])
    audit.equal(name + ".prescribed_overrides", metadata["initialization_overrides"],
                {**protocol["budgets"], "mode": assignment["mode"], "scenario": assignment["scenario"]})
    audit.equal(name + ".no_security_sandbox_claim", metadata["is_security_sandbox"], False)
    for state_name, state in (("initial", initial), ("final", final)):
        audit.equal(name + "." + state_name + ".mode", state["mode"], assignment["mode"])
        audit.equal(name + "." + state_name + ".frozen_case", state["case"], cases[assignment["scenario"]])
        audit.equal(name + "." + state_name + ".public_task", state["task"], cases[assignment["scenario"]]["task"])
        for field, value in protocol["budgets"].items():
            audit.equal(name + "." + state_name + "." + field, state[field], value)
    audit.equal(name + ".initial_clock", initial["clock"], 0)
    audit.equal(name + ".initial_decisions", initial["decision_index"], 0)
    audit.equal(name + ".initial_pending", initial["pending"], None)
    audit.equal(name + ".initial_not_ended", initial["termination_reason"], None)
    for field in ("dialogue", "utterances", "observations", "expectations", "partner_diary",
                  "events", "environment_events", "invalid_decisions"):
        audit.equal(name + ".initial_empty." + field, initial[field], [])
    audit.equal(name + ".initial_model_ids",
                [initial["active_partner_model_id"], initial["active_self_model_id"]], ["partner-000", "self-000"])
    audit.equal(name + ".bootstrap_count", len(initial["plans"]), 1)
    audit.equal(name + ".bootstrap_charged_once", initial["plan_used"], 1)
    audit.equal(name + ".bootstrap_inert", initial["plans"][0]["status"], "unprepared")
    audit.equal(name + ".bootstrap_has_no_utterance", initial["plans"][0]["utterance"], None)
    for role, directory in (("controller", "public"), ("partner", "partner")):
        instructions = session / directory / "actor-instructions.txt"
        audit.equal(name + ".frozen_actor_instructions." + role, raw_hash(instructions),
                    frozen["files"]["docs/CONVERSATION_" + role.upper() + "_INSTRUCTIONS.txt"])

    models = {prefix: copy.deepcopy(initial[prefix + "_models"]) for prefix in ("partner", "self")}
    active = {prefix: initial["active_" + prefix + "_model_id"] for prefix in models}
    beliefs = {prefix: copy.deepcopy(initial[prefix + "_belief"]) for prefix in models}
    plans = copy.deepcopy(initial["plans"])
    active_plan = initial["active_plan_id"]
    plan_attempt = {active_plan: -1}
    known = {"setup-000", active_plan}
    spoken, utterances, expectations, observations, diary = [], [], [], [], []
    pending = None
    ended = None
    completed = accepted_controller = revisions = 0
    expected_state_hash = metadata["initial_state_sha256"]
    last_timestamp = metadata["recorded_at_unix"]
    counts = {role: {"accepted": 0, "rejected": 0} for role in bridge.ROLES}
    consecutive = dict.fromkeys(bridge.ROLES, 0)
    max_consecutive = dict.fromkeys(bridge.ROLES, 0)
    rejected, order_evidence, model_evidence = [], [], []
    attempts = sorted((session / "transcript").glob("attempt-*"))
    audit.equal(name + ".contiguous_attempt_names", [path.name for path in attempts],
                [f"attempt-{index:06d}" for index in range(len(attempts))])
    word_counts = {"agent": [], "partner": [], "prepared": []}
    for index, attempt in enumerate(attempts):
        label = name + "." + attempt.name
        event = read_json(attempt / "metadata.json")
        request = read_json(attempt / "request.json")
        result = read_json(attempt / "result.json")
        raw = (attempt / "response.txt").read_bytes()
        role = event["role"]
        audit.check(label + ".known_actor", role in bridge.ROLES)
        check_request(audit, label + ".request", request, role)
        audit.equal(label + ".protocol", event["protocol"], bridge.PROTOCOL)
        audit.equal(label + ".configuration", event["configuration_sha256"], metadata["configuration_sha256"])
        audit.equal(label + ".source", event["source_set_sha256"], metadata["source_set_sha256"])
        audit.equal(label + ".raw_response_hash", event["response_sha256"], hashlib.sha256(raw).hexdigest())
        audit.equal(label + ".request_hash", event["request_sha256"], fingerprint(request))
        audit.equal(label + ".state_hash_chain", event["pre_state_sha256"], expected_state_hash)
        audit.check(label + ".chronological_timestamps", event["recorded_at_unix"] >= last_timestamp)
        audit.equal(label + ".accepted_result", event["accepted"], result["accepted"])
        audit.check(label + ".acceptance_boolean", type(result["accepted"]) is bool)
        audit.check(label + ".guard_not_previously_exhausted",
                    consecutive[role] < protocol["controller_guard"]["maximum_consecutive_rejections"])
        submitted = None
        parse_error = None
        try:
            if len(raw) > 128_000:
                raise ValueError("Response exceeds protocol byte limit")
            submitted = parse_json(raw.decode("utf-8"))
        except (ValueError, UnicodeError, RecursionError, OverflowError) as error:
            parse_error = str(error)
        if parse_error is None and submitted is not None:
            audit.equal(label + ".parsed_raw_input", read_json(attempt / "submitted.json"), submitted)
        else:
            audit.equal(label + ".malformed_or_null_input_rejected", result["accepted"], False)
            audit.equal(label + ".no_parsed_input_file", (attempt / "submitted.json").exists(), False)
        if role == "controller":
            audit.equal(label + ".full_spoken_history", request["dialogue"], spoken)
            audit.equal(label + ".observations", request["observations"], observations)
            audit.equal(label + ".prior_commitments", request["expectations"], expectations)
            audit.equal(label + ".clock", request["clock"], completed)
            audit.equal(label + ".decision_index", request["decision_index"], accepted_controller)
            audit.equal(label + ".available_evidence", request["available_evidence_ids"], sorted(known))
            audit.equal(label + ".prepared_plan", request["installed_plan"], plans[-1])
            for prefix in models:
                owned = next(row for row in models[prefix] if row["id"] == active[prefix])
                audit.equal(label + "." + prefix + "_model", request["owned_" + prefix + "_model"], owned)
                audit.equal(label + "." + prefix + "_belief", request[prefix + "_belief"], beliefs[prefix])
            audit.equal(label + ".ready_phase", request["ready"], pending is None and ended is None)
        elif request["ready"]:
            audit.equal(label + ".natural_dialogue_only", request["dialogue"], spoken)
            audit.equal(label + ".own_diary_only", request["private_diary"], diary)
            audit.equal(label + ".own_persona", request["persona"], initial["case"]["partner_persona"])
            audit.equal(label + ".public_setting", request["setting"], initial["task"]["setting"])
            audit.equal(label + ".exchange", request["exchange"], completed)
            audit.equal(label + ".horizon", request["max_exchanges"], protocol["maximum_exchanges"])
        if not result["accepted"]:
            counts[role]["rejected"] += 1
            consecutive[role] += 1
            max_consecutive[role] = max(max_consecutive[role], consecutive[role])
            audit.equal(label + ".rejection_preserves_state", event["post_state_sha256"], expected_state_hash)
            audit.check(label + ".rejection_explained", nonempty(result.get("error")))
            rejected.append({"attempt": attempt.name, "role": role, "error": result.get("error"),
                             "response_sha256": event["response_sha256"], "parse_error": parse_error})
        else:
            consecutive[role] = 0
            counts[role]["accepted"] += 1
            audit.check(label + ".accepted_before_termination", ended is None)
            audit.check(label + ".accepted_raw_object", isinstance(submitted, dict))
            if role == "controller":
                audit.equal(label + ".controller_packet_binding", submitted["packet_id"], request["packet_id"])
                audit.equal(label + ".no_controller_action_while_waiting", pending, None)
                action = submitted["action"]
                audit.check(label + ".rationale", nonempty(submitted["rationale"]))
                recorded = final["events"][accepted_controller]
                audit.equal(label + ".controller_event_input", recorded["decision"], submitted)
                audit.equal(label + ".controller_event_result", recorded["result"], result["result"])
                audit.equal(label + ".controller_event_index", recorded["decision_index"], accepted_controller)
                if action == "revise_models":
                    audit.equal(label + ".revisions_require_anticipatory_mode", assignment["mode"], "anticipatory")
                    revisions += 1
                    adopted = [prefix for prefix in models if prefix + "_model" in submitted]
                    audit.check(label + ".revision_adopts_something", bool(adopted))
                    audit.check(label + ".outer_confidence", submitted["confidence"] in ("provisional", "supported", "uncertain"))
                    ids = submitted["evidence_ids"]
                    audit.check(label + ".outer_existing_evidence", bool(ids) and len(set(ids)) == len(ids) and set(ids) <= known)
                    for prefix in adopted:
                        record = {"id": f"{prefix}-{len(models[prefix]):03d}",
                                  **copy.deepcopy(submitted[prefix + "_model"]),
                                  "created_at_exchange": completed, "author": "controller"}
                        for hypothesis in record["hypotheses"]:
                            hypothesis["confidence"] = float(hypothesis["confidence"])
                        check_model(audit, label + "." + prefix, record, prefix, known)
                        models[prefix].append(record)
                        active[prefix] = record["id"]
                        beliefs[prefix] = {"model_id": record["id"], "confidence": submitted["confidence"],
                                           "evidence_ids": ids, "reason": submitted["rationale"]}
                        model_evidence.append({"attempt": attempt.name, "role": prefix, "model_id": record["id"],
                                               "hypotheses": copy.deepcopy(record["hypotheses"]),
                                               "uncertainties": copy.deepcopy(record["uncertainties"]),
                                               "installed_plan_preserved": active_plan})
                    audit.equal(label + ".adoption_does_not_replan",
                                result["result"]["installed_plan_unchanged"], active_plan)
                elif action == "replan":
                    plan = copy.deepcopy(result["result"]["plan"])
                    audit.equal(label + ".plan_field_allowlist", sorted(plan), sorted(PLAN_FIELDS))
                    audit.equal(label + ".plan_identity", plan["id"], f"plan-{len(plans):03d}")
                    audit.equal(label + ".plan_hash", plan["artifact_hash"],
                                fingerprint({key: value for key, value in plan.items() if key != "artifact_hash"}))
                    audit.equal(label + ".plan_exchange", plan["for_exchange"], completed)
                    audit.equal(label + ".plan_creation", plan["created_at_exchange"], completed)
                    audit.equal(label + ".plan_is_prepared", plan["status"], "prepared")
                    audit.equal(label + ".literal_utterance", plan["utterance"], submitted["utterance"])
                    audit.equal(label + ".plan_reason", plan["reason"], submitted["rationale"])
                    audit.equal(label + ".actual_model_dependencies", plan["dependencies"],
                                {"world_model_id": active["partner"], "execution_model_id": active["self"],
                                 "dialogue_count": len(spoken)})
                    words = len(plan["utterance"].split())
                    word_counts["prepared"].append(words)
                    audit.check(label + ".prepared_word_limit", 0 < words <= protocol["maximum_utterance_words"])
                    if assignment["mode"] == "ordinary":
                        audit.check(label + ".ordinary_did_not_submit_forecast", "forecast" not in submitted)
                        audit.equal(label + ".ordinary_plan_no_forecast", plan["forecast"], None)
                    else:
                        forecast = plan["forecast"]
                        audit.equal(label + ".forecast_field_allowlist", sorted(forecast), sorted(FORECAST_FIELDS))
                        audit.equal(label + ".forecast_matches_prepared_input", forecast,
                                    {key: float(value) if key.startswith("p_") else value
                                     for key, value in submitted["forecast"].items()})
                        for target in TARGETS:
                            audit.check(label + "." + target + ".valid_probability", probability(forecast["p_" + target]))
                        audit.check(label + ".qualitative_forecast", nonempty(forecast["expected_reply"])
                                    and nonempty(forecast["alternative_reply"]) and nonempty(plan["contingency"]))
                    plans.append(plan)
                    active_plan = plan["id"]
                    plan_attempt[active_plan] = index
                    known.add(active_plan)
                elif action == "advance":
                    plan = plans[-1]
                    audit.equal(label + ".one_exchange_step", submitted["steps"], 1)
                    audit.equal(label + ".send_current_exchange_plan", plan["for_exchange"], completed)
                    audit.equal(label + ".send_prepared_plan", plan["status"], "prepared")
                    audit.check(label + ".no_plan_reuse", all(row["plan_id"] != active_plan for row in utterances))
                    utterance_id = f"utterance-{completed:03d}"
                    expectation = {
                        "id": f"expectation-{completed:03d}", "exchange": completed,
                        "utterance_id": utterance_id, "plan_id": active_plan, "utterance": plan["utterance"],
                        "partner_model_id": plan["dependencies"]["world_model_id"],
                        "self_model_id": plan["dependencies"]["execution_model_id"],
                        "active_partner_model_id_at_send": active["partner"],
                        "active_self_model_id_at_send": active["self"], "forecast": copy.deepcopy(plan["forecast"]),
                    }
                    expectation["commitment_hash"] = fingerprint(expectation)
                    expectations.append(expectation)
                    utterance = {"id": utterance_id, "exchange": completed, "plan_id": active_plan,
                                 "expectation_id": expectation["id"], "message": plan["utterance"],
                                 "word_count": len(plan["utterance"].split()),
                                 "question_mark_count": plan["utterance"].count("?")}
                    utterances.append(utterance)
                    spoken.append({"id": utterance_id, "speaker": "agent", "exchange": completed,
                                   "message": plan["utterance"]})
                    known.update((utterance_id, expectation["id"]))
                    pending = {"send_attempt": index, "plan_attempt": plan_attempt[active_plan],
                               "utterance_id": utterance_id, "plan_id": active_plan,
                               "closing_requested": plan["move"] == "close",
                               "commitment_hash": expectation["commitment_hash"]}
                    audit.equal(label + ".exact_send_receipt", result["result"],
                                {"action": "advance", "utterance": utterance, "awaiting_partner": True})
                    word_counts["agent"].append(utterance["word_count"])
                else:
                    audit.check(label + ".recognized_controller_action", False, detail=action)
                accepted_controller += 1
            else:
                audit.check(label + ".reply_has_pending_utterance", pending is not None)
                audit.equal(label + ".partner_request_binding", submitted["request_id"], request["request_id"])
                audit.equal(label + ".reply_schema", sorted(submitted),
                            sorted(("request_id", "message", "end_conversation", "private_state")))
                audit.check(label + ".departure_boolean", type(submitted["end_conversation"]) is bool)
                words = len(submitted["message"].split())
                word_counts["partner"].append(words)
                audit.check(label + ".partner_word_limit", 0 < words <= protocol["maximum_utterance_words"])
                private = submitted["private_state"]
                audit.equal(label + ".private_rating_schema", sorted(private), sorted((*RATINGS, "current_thread", "reason")))
                for rating in RATINGS:
                    audit.check(label + "." + rating + ".ordinal", type(private[rating]) is int and 1 <= private[rating] <= 5)
                audit.check(label + ".private_diary_text", nonempty(private["current_thread"]) and nonempty(private["reason"]))
                audit.check(label + ".forecast_precedes_reply",
                            pending["plan_attempt"] < pending["send_attempt"] < index)
                reply_id = f"reply-{completed:03d}"
                observation = {"id": f"observation-{completed:03d}", "exchange": completed,
                               "utterance_id": pending["utterance_id"], "reply_id": reply_id,
                               "message": submitted["message"], "partner_left": submitted["end_conversation"]}
                observations.append(observation)
                spoken.append({"id": reply_id, "speaker": "partner", "exchange": completed,
                               "message": submitted["message"]})
                diary.append({"exchange": completed, "reply_id": reply_id, **copy.deepcopy(private)})
                known.update((reply_id, observation["id"]))
                recorded = final["environment_events"][completed]
                audit.equal(label + ".external_input_preserved", recorded["response"], submitted)
                audit.equal(label + ".environment_request_binding", recorded["request_id"], request["request_id"])
                order_evidence.append({"exchange": completed, "plan_attempt": pending["plan_attempt"],
                                       "send_attempt": pending["send_attempt"], "reply_attempt": index,
                                       "plan_id": pending["plan_id"], "utterance_id": pending["utterance_id"],
                                       "reply_id": reply_id, "commitment_hash": pending["commitment_hash"]})
                completed += 1
                ended = ("partner_departure" if submitted["end_conversation"] else
                         "controller_close" if pending["closing_requested"] else
                         "exchange_cap" if completed >= protocol["maximum_exchanges"] else None)
                pending = None
                audit.equal(label + ".reply_public_result", result["result"],
                            {"observation": observation, "done": ended is not None, "termination_reason": ended})
        expected_state_hash = event["post_state_sha256"]
        last_timestamp = event["recorded_at_unix"]

    audit.equal(name + ".final_hash_chain", fingerprint(final), expected_state_hash)
    audit.check(name + ".completed_naturally_or_at_cap", ended is not None)
    audit.equal(name + ".no_unanswered_exchange", pending, None)
    audit.equal(name + ".final_pending", final["pending"], None)
    audit.equal(name + ".termination_accounting", final["termination_reason"], ended)
    audit.check(name + ".exchange_limit", 0 < completed <= protocol["maximum_exchanges"])
    audit.equal(name + ".completed_clock", final["clock"], completed)
    audit.equal(name + ".controller_count", final["decision_index"], accepted_controller)
    audit.equal(name + ".controller_events", len(final["events"]), accepted_controller)
    audit.equal(name + ".environment_events", len(final["environment_events"]), completed)
    audit.equal(name + ".diagnostics_unused", final["diagnostic_used"], 0)
    audit.equal(name + ".revision_accounting", final["revision_used"], revisions)
    audit.equal(name + ".plan_accounting", final["plan_used"], len(plans))
    audit.equal(name + ".active_plan", final["active_plan_id"], active_plan)
    audit.equal(name + ".rejections_only_in_journal", final["invalid_decisions"], [])
    audit.check(name + ".controller_guard", accepted_controller <= protocol["controller_guard"]["maximum_accepted_decisions"])
    for field, reconstructed in (("dialogue", spoken), ("utterances", utterances),
                                  ("expectations", expectations), ("observations", observations),
                                  ("partner_diary", diary), ("plans", plans)):
        audit.equal(name + ".independently_reconstructed." + field, final[field], reconstructed)
    for prefix in models:
        audit.equal(name + ".reconstructed_models." + prefix, final[prefix + "_models"], models[prefix])
        audit.equal(name + ".active_model." + prefix, final["active_" + prefix + "_model_id"], active[prefix])
        audit.equal(name + ".active_belief." + prefix, final[prefix + "_belief"], beliefs[prefix])
    for kind in ("plan", "revision", "diagnostic"):
        audit.check(name + "." + kind + "_budget", final[kind + "_used"] <= final[kind + "_budget"])
    if assignment["mode"] == "ordinary":
        audit.equal(name + ".ordinary_no_model_adoptions", revisions, 0)
        audit.check(name + ".ordinary_no_committed_forecasts", all(row["forecast"] is None for row in expectations))
    public_files = sorted((session / "public").glob("*.json"))
    audit.equal(name + ".public_file_allowlist", [path.name for path in public_files],
                sorted(("dialogue.json", "episode.json", "last_result.json", "organization.json", "request.json")))
    for path in public_files:
        value = read_json(path)
        check_public(audit, name + ".public." + path.name, value)
        audit.check(name + ".public." + path.name + ".whole_private_persona_absent",
                    not any(initial["case"]["partner_persona"] in text for text in strings_in(value)))
    final_request = read_json(session / "public/request.json")
    check_request(audit, name + ".final_controller_request", final_request, "controller")
    check_request(audit, name + ".final_partner_request", read_json(session / "partner/request.json"), "partner")
    audit.equal(name + ".public_episode_allowlist", sorted(read_json(session / "public/episode.json")),
                sorted(PUBLIC_EPISODE_FIELDS))
    audit.equal(name + ".public_dialogue", read_json(session / "public/dialogue.json"), spoken)
    audit.equal(name + ".public_final_summary", final_request["summary"], independent_summary(final))
    audit.equal(name + ".replay_actor_counts", checked_replay["actors"], counts)
    close_requested = plans[-1]["move"] == "close"
    partner_ended = observations[-1]["partner_left"] if observations else False
    closure_sequence = ("controller_close_then_partner_departure" if close_requested and partner_ended else
                        "controller_close_then_reply" if close_requested else
                        "partner_departure_without_prepared_close" if partner_ended else "exchange_cap")
    return final, {
        "session_id": name, "mode": assignment["mode"], "scenario": assignment["scenario"],
        "completed_exchanges": completed, "termination_reason": ended,
        "final_prepared_move": plans[-1]["move"],
        "controller_requested_close": close_requested, "partner_end_conversation": partner_ended,
        "closure_sequence": closure_sequence,
        "closure_scope": "Sequence of explicit plan/reply protocol fields; natural-language initiation needs transcript interpretation. A departure following a close request is not evidence of independent disengagement or boredom.",
        "accepted_controller_decisions": accepted_controller, "model_revision_operations": revisions,
        "model_versions": {prefix: len(values) for prefix, values in models.items()},
        "plan_installations": len(plans), "raw_attempts": len(attempts), "actors": counts,
        "rejected_submissions": rejected, "maximum_consecutive_rejections": max_consecutive,
        "spoken_word_counts": word_counts, "forecast_commitment_order": order_evidence,
        "model_record_evidence": model_evidence, "public_json_files_checked": len(public_files),
        "freeze_created_at_utc": frozen["created_at_utc"],
        "session_started_at_unix": metadata["recorded_at_unix"],
        "initial_state_sha256": fingerprint(initial), "final_state_sha256": fingerprint(final),
        "replay": checked_replay,
    }


def independent_prediction_audit(state, judged, reported, audit, name):
    """Recompute alignment and squared error without using the scoring module."""
    positions = {row["id"]: index for index, row in enumerate(state["dialogue"])}
    expectation_by_utterance = {row["utterance_id"]: row for row in state["expectations"]}
    labels = {row["message_id"]: row for row in judged["reply_labels"]}
    result = {}
    audit.equal(name + ".no_unanswered_forecasts", reported["unanswered_forecasts"], 0)
    for target in TARGETS:
        records, errors = [], []
        absent = ambiguous = 0
        for observation in state["observations"]:
            expectation = expectation_by_utterance[observation["utterance_id"]]
            blind_id = f"message-{positions[observation['reply_id']]:03d}"
            label = labels[blind_id][target]
            forecast = expectation["forecast"]
            if forecast is None:
                absent += 1
                continue
            p = forecast["p_" + target]
            audit.check(name + "." + target + ".probability." + blind_id, probability(p))
            outcome = label["value"]
            audit.check(name + "." + target + ".label." + blind_id,
                        outcome is None or type(outcome) is bool)
            # Independent direct Bernoulli squared error, with null excluded.
            error = None if outcome is None else (1.0 - p) * (1.0 - p) if outcome else p * p
            if outcome is None:
                ambiguous += 1
            else:
                errors.append(error)
            records.append({"exchange": observation["exchange"],
                            "utterance_id": observation["utterance_id"], "reply_id": observation["reply_id"],
                            "blind_reply_id": blind_id, "commitment_hash": expectation["commitment_hash"],
                            "probability": float(p), "label": outcome, "squared_error": error,
                            "quote": label["quote"], "reason": label["reason"]})
        expected = {"brier_score": math.fsum(errors) / len(errors) if errors else None,
                    "matched_partner_replies": len(state["observations"]), "forecasts_available": len(records),
                    "unambiguous_labels_with_forecast": len(errors), "ambiguous_labels_with_forecast": ambiguous,
                    "replies_without_forecast": absent}
        claimed = reported["targets"][target]
        audit.equal(name + "." + target + ".score_field_allowlist", sorted(claimed),
                    sorted((*expected, "records")))
        audit.close(name + "." + target + ".brier_score", claimed["brier_score"], expected["brier_score"])
        for key in expected.keys() - {"brier_score"}:
            audit.equal(name + "." + target + "." + key, claimed[key], expected[key])
        audit.equal(name + "." + target + ".record_count", len(claimed["records"]), len(records))
        for index, expected_record in enumerate(records):
            actual = claimed["records"][index]
            audit.equal(f"{name}.{target}.record[{index}].fields", sorted(actual), sorted(expected_record))
            for key, value in expected_record.items():
                label = f"{name}.{target}.record[{index}].{key}"
                if key in ("probability", "squared_error"):
                    audit.close(label, actual.get(key), value)
                else:
                    audit.equal(label, actual.get(key), value)
        result[target] = {**expected, "constant_half_reference_brier": .25 if errors else None,
                          "squared_errors": errors}
    return result


def audit_judgment(states, protocol, pilot, audit, root=ROOT):
    blind_path = root / pilot["blind_input_path"]
    judgment_path = root / pilot["judgment_path"]
    blind = read_json(blind_path)
    judgment = read_json(judgment_path)
    audit.equal("blind_input.canonical_hash", fingerprint(blind), pilot["blind_input_sha256"])
    audit.equal("judgment.raw_hash", raw_hash(judgment_path), pilot["judgment_raw_sha256"])
    audit.equal("blind_input.top_level_allowlist", sorted(blind),
                sorted(("schema", "instructions", "label_definitions", "response_contract", "episodes")))
    for field, expected in (("schema", INPUT_SCHEMA), ("instructions", JUDGE_INSTRUCTIONS),
                            ("label_definitions", LABEL_DEFINITIONS),
                            ("response_contract", JUDGE_RESPONSE_CONTRACT)):
        audit.equal("blind_input.frozen_contract." + field, blind[field], expected)
    expected_episodes = []
    assignments = sorted(protocol["sessions"], key=lambda item: item["judge_id"])
    for assignment in assignments:
        rows = states[assignment["id"]]["dialogue"]
        messages = [{"message_id": f"message-{index:03d}", "speaker": row["speaker"], "text": row["message"]}
                    for index, row in enumerate(rows)]
        expected_episodes.append({"episode_id": assignment["judge_id"], "messages": messages,
                                  "partner_reply_ids": [row["message_id"] for row in messages if row["speaker"] == "partner"]})
    audit.equal("blind_input.only_opaque_ids_and_exact_spoken_words", blind["episodes"], expected_episodes)
    checked = validate_judgment(blind, judgment)
    audit.check("judgment.strict_coverage_and_exact_quote_validation", True)
    by_alias = {row["episode_id"]: row for row in checked["episodes"]}
    evaluated = {row["episode_id"]: row for row in pilot["evaluations"]["episodes"]}
    audit.equal("evaluation.episode_coverage", sorted(evaluated), sorted(states))
    audit.equal("evaluation.episode_count", pilot["evaluations"]["episode_count"], len(states))
    audit.equal("evaluation.no_duplicate_episode_reports", len(pilot["evaluations"]["episodes"]), len(states))
    independent = {}
    quote_count = 0
    for assignment in assignments:
        identifier, alias = assignment["id"], assignment["judge_id"]
        state, judged, reported = states[identifier], by_alias[alias], evaluated[identifier]
        audit.equal(identifier + ".blind_alias", reported["blind_episode_id"], alias)
        audit.equal(identifier + ".qualitative_findings_preserved", reported["qualitative_assessments"], judged["assessments"])
        independent[identifier] = independent_prediction_audit(
            state, judged, reported["prediction_scores"], audit, identifier)
        quote_count += sum(len(TARGETS) for _ in judged["reply_labels"])
        quote_count += sum(len(row["evidence"]) for row in judged["assessments"].values())
        audit.equal(identifier + ".private_reports_kept_separate",
                    reported["partner_reported_states"]["entries"], state["partner_diary"])
        for rating in RATINGS:
            levels = [entry[rating] for entry in state["partner_diary"]]
            audit.equal(identifier + ".ordinal_distribution." + rating,
                        reported["partner_reported_states"]["ordinal_distributions"][rating],
                        {"counts": {str(level): levels.count(level) for level in range(1, 6)},
                         "last_reported_level": levels[-1] if levels else None, "observations": len(levels)})
        expected_accounting = {
            "plan_installations": len(state["plans"]), "model_revision_operations": state["revision_used"],
            "diagnostics_used": 0, "accepted_controller_decisions": len(state["events"]),
            "completed_exchanges": len(state["observations"]), "termination_reason": state["termination_reason"],
        }
        audit.equal(identifier + ".evaluation_accounting", reported["accounting"], expected_accounting)
    pooled = {}
    for target in TARGETS:
        pieces = [values[target] for values in independent.values()]
        errors = [error for piece in pieces for error in piece["squared_errors"]]
        expected = {"brier_score": math.fsum(errors) / len(errors) if errors else None,
                    **{field: sum(piece[field] for piece in pieces) for field in (
                        "matched_partner_replies", "forecasts_available", "unambiguous_labels_with_forecast",
                        "ambiguous_labels_with_forecast", "replies_without_forecast")}}
        claimed = pilot["evaluations"]["pooled_forecast_scores"][target]
        audit.close("pooled." + target + ".brier_score", claimed["brier_score"], expected["brier_score"])
        for field in expected.keys() - {"brier_score"}:
            audit.equal("pooled." + target + "." + field, claimed[field], expected[field])
        pooled[target] = {**expected, "constant_half_reference_brier": .25 if errors else None}
    return {"episodes": independent, "pooled": pooled, "exact_quotes_validated": quote_count,
            "blind_input_path": pilot["blind_input_path"], "blind_input_sha256": fingerprint(blind),
            "judgment_path": pilot["judgment_path"], "judgment_raw_sha256": raw_hash(judgment_path),
            "arithmetic_implementation": "Local observation-to-utterance-to-blind-message alignment and direct Bernoulli squared error; no scoring or aggregation function called.",
            "semantic_scope": "Quote provenance and label coverage validated; semantic judgments are not independently certified."}


def validate(results_path=None):
    audit = Audit()
    result = {"schema": "conversation-postrun-validation-v0.11",
              "checked_at_utc": datetime.now(timezone.utc).isoformat(),
              "validator_sha256": raw_hash(__file__), "passed": False,
              "sessions": [], "fresh_llm_inference": False}
    results_path = Path(results_path or ROOT / "results-v0.11/conversation-pilot.json")
    try:
        pilot = read_json(results_path)
        protocol = read_json(ROOT / "experiments/conversation_protocol.json")
        frozen = read_json(ROOT / "experiments/conversation_freeze.json")
        cases = read_json(ROOT / "experiments/conversation_cases.json")
        freeze_check = verify_freeze()
        result["freeze"] = freeze_check
        result["results_path"] = str(results_path)
        result["results_raw_sha256"] = raw_hash(results_path)
        audit.check("prospective_source_freeze_matches", freeze_check["matched"], detail=freeze_check)
        audit.equal("source_freeze.manifest_hash", frozen["source_set_sha256"], fingerprint(frozen["files"]))
        audit.equal("source_freeze.no_prior_live_conversations", frozen["fresh_conversations_started"], 0)
        audit.equal("reported_freeze", pilot["freeze"], freeze_check)
        audit.equal("pilot.schema", pilot["schema"], "conversation-pilot-results-v0.11")
        audit.equal("pilot.protocol_path", pilot["protocol_path"], "experiments/conversation_protocol.json")
        audit.equal("protocol.two_personas_by_two_modes",
                    sorted((item["scenario"], item["mode"]) for item in protocol["sessions"]),
                    sorted((scenario, mode) for scenario in ("depth", "variety")
                           for mode in ("anticipatory", "ordinary")))
        assignments = {item["id"]: item for item in protocol["sessions"]}
        audit.equal("protocol.unique_session_ids", len(assignments), 4)
        audit.equal("protocol.unique_judge_aliases", len({item["judge_id"] for item in assignments.values()}), 4)
        audit.equal("pilot.prescribed_session_coverage", sorted(pilot["episodes"]), sorted(assignments))
        actual_sessions = sorted(path.parent.parent.name for path in
                                 (ROOT / "live-conversation-v0.11").glob("*/private/session_metadata.json"))
        audit.equal("live_directory.no_extra_or_missing_sessions", actual_sessions, sorted(assignments))
        audit.equal("cases.public_setup_is_identical", cases["depth"]["task"], cases["variety"]["task"])
        for scenario, case in cases.items():
            audit.equal("case." + scenario + ".exchange_cap", case["task"]["max_exchanges"], protocol["maximum_exchanges"])
            for field in ("max_utterance_words", "max_reply_words"):
                audit.equal("case." + scenario + "." + field, case["task"][field], protocol["maximum_utterance_words"])
        states = {}
        for identifier, assignment in assignments.items():
            try:
                session = ROOT / "live-conversation-v0.11" / identifier
                reported = pilot["episodes"][identifier]
                audit.equal(identifier + ".prescribed_state_path", reported["state_path"],
                            session.relative_to(ROOT).as_posix() + "/private/state.json")
                audit.equal(identifier + ".reported_mode", reported["mode"], assignment["mode"])
                audit.equal(identifier + ".reported_scenario", reported["scenario"], assignment["scenario"])
                state, details = audit_session(session, assignment, protocol, frozen, cases, audit, reported)
                states[identifier] = state
                result["sessions"].append(details)
            except (ValueError, KeyError, TypeError, IndexError, OSError, OverflowError, RecursionError) as error:
                audit.section_error(identifier + ".session_audit", error)
        if set(states) == set(assignments):
            result["independent_prediction_audit"] = audit_judgment(states, protocol, pilot, audit)
            counts = {
                "completed_conversations": len(states),
                "completed_exchanges": sum(state["clock"] for state in states.values()),
                "accepted_controller_decisions": sum(state["decision_index"] for state in states.values()),
                "model_revision_operations": sum(state["revision_used"] for state in states.values()),
                "plan_installations": sum(state["plan_used"] for state in states.values()),
                "raw_attempts": sum(row["raw_attempts"] for row in result["sessions"]),
                "rejected_submissions": sum(len(row["rejected_submissions"]) for row in result["sessions"]),
                "exact_replay_checks": sum(row["replay"]["exact_checks"] for row in result["sessions"]),
                "public_json_files_checked": sum(row["public_json_files_checked"] for row in result["sessions"]),
                "forecast_commitment_orders_checked": sum(len(row["forecast_commitment_order"]) for row in result["sessions"]),
                "ending_causes": dict(Counter(state["termination_reason"] for state in states.values())),
            }
            result["counts"] = counts
            audit.equal("pilot.total_exchanges", pilot["total_exchanges"], counts["completed_exchanges"])
            audit.equal("pilot.total_rejected_submissions", pilot["total_rejected_submissions"], counts["rejected_submissions"])
            audit.equal("pilot.exact_replay_checks", pilot["exact_replay_checks"], counts["exact_replay_checks"])
            audit.equal("pilot.all_replays_matched", pilot["all_replays_matched"],
                        all(row["replay"]["matched"] for row in result["sessions"]))
        provenance_path = ROOT / "experiments/conversation_actor_provenance.json"
        if provenance_path.exists():
            provenance = read_json(provenance_path)
            result["declared_actor_provenance"] = {
                "path": provenance_path.relative_to(ROOT).as_posix(), "sha256": raw_hash(provenance_path),
                "context_isolation": provenance.get("context_isolation"),
                "model_scope": provenance.get("model_scope"),
                "sessions": provenance.get("sessions"), "judge": provenance.get("judge"),
            }
            audit.equal("declared_actor_provenance.session_coverage",
                        sorted(provenance.get("sessions", {})), sorted(assignments))
            actor_tasks = []
            for identifier, declared in provenance.get("sessions", {}).items():
                audit.equal(identifier + ".declared_fresh_actor_contexts", declared.get("fresh_contexts"), True)
                actor_tasks.extend((declared.get("controller_task"), declared.get("partner_task")))
            audit.check("declared_actor_provenance.distinct_actor_tasks",
                        len(actor_tasks) == 8 and all(nonempty(task) for task in actor_tasks)
                        and len(set(actor_tasks)) == len(actor_tasks))
            audit.check("declared_actor_provenance.judge_recorded", provenance.get("judge") is not None)
    except (ValueError, KeyError, TypeError, IndexError, OSError, OverflowError, RecursionError) as error:
        audit.section_error("postrun_audit_inputs", error)
    result.update({"passed": not audit.issues, "checks": audit.checks, "issues": audit.issues,
                   "limits": [
                       "Exact recorded-input replay does not regenerate either LLM.",
                       "Role-request allowlists establish the recorded data boundary, not an OS sandbox or an audit of every actor's actual file access.",
                       "Model records are checked for distinct belief schemas, public evidence and unchanged plan dependencies; semantic validity of every hypothesis is not mechanically certified.",
                       "Private ratings remain ordinal simulated-partner reports and are not treated as observed human psychology or a scalar reward.",
                       "The single blind judge's semantic labels are checked for exact quotes and coverage, not independently relabeled.",
                       "No rerun of the full test suite or historical domains is included in this postrun audit.",
                   ]})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "results-v0.11/conversation-pilot.json")
    parser.add_argument("--output", type=Path, default=ROOT / "validation/v011-postrun.json")
    args = parser.parse_args(argv)
    result = validate(args.results)
    write_json(args.output, result)
    print(json.dumps({"passed": result["passed"], "checks": result["checks"],
                      "issues": result["issues"], "counts": result.get("counts"),
                      "output": str(args.output)}, indent=2, allow_nan=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
