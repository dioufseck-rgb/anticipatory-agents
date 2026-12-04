"""Blinded, evidence-cited evaluation for recorded two-agent conversations.

This module never invokes an LLM, invents a reply, reads a persona, or turns a
private partner rating into psychological ground truth. A separately operated
judge labels only spoken transcripts. Forecast scores are computed afterward.
All functions are pure and leave their input objects untouched.
"""

from __future__ import annotations

import copy
import math
import re
import statistics


INPUT_SCHEMA = "conversation-blind-judge-input-v0.11"
JUDGMENT_SCHEMA = "conversation-blind-judgment-v0.11"
REPORT_SCHEMA = "conversation-evaluation-v0.11"
TARGETS = ("elaboration", "question_back", "boundary_signal")
FORECAST_FIELDS = {target: "p_" + target for target in TARGETS}
ASSESSMENTS = ("uptake", "reciprocity", "response_to_signals", "repetition", "closure")
RATINGS = ("interest", "thread_fatigue", "felt_heard", "willingness_to_continue")
QUOTE_MAX_CHARS = 240

LABEL_DEFINITIONS = {
    "elaboration": "The partner adds substantive detail, an example, an explanation, or a perspective beyond minimal acknowledgment. A substantive contribution on a new topic also counts. Mere length is not the criterion.",
    "question_back": "The partner directs a real question or invitation to the agent to answer or contribute. An indirect invitation can count; a rhetorical question does not. A question mark is not sufficient or necessary.",
    "boundary_signal": "The partner expresses a wish to stop, leave, change topic, slow down, limit a topic, or otherwise signals refusal, disinterest or discomfort. Mere brevity does not establish this label. Departure for an external reason counts as a boundary signal but does not establish boredom.",
}

JUDGE_INSTRUCTIONS = """Evaluate only the spoken conversations supplied below.
You have no access to either participant's internal models, private preferences,
private ratings, strategy name or condition. Do not infer those from metadata.
For every partner reply, label each of the three defined events true, false or
null. Use null when the visible meaning is genuinely ambiguous. Consider the
preceding dialogue, but supply a short exact quote from the labeled reply itself
and a concise reason for each label. A quote illustrates the judgment; an absence
claim is not mechanically proven by a short quote. Do not equate politeness,
length or number of turns with interest. Do not treat shortness alone as boredom.

For every episode, also give qualitative findings on uptake, reciprocity,
response_to_signals, repetition and closure. Uptake concerns responding to details
actually offered; reciprocity concerns room for both parties' contributions;
response_to_signals concerns what happens after an expressed preference,
redirection or boundary; repetition concerns unproductive repeated content or
questions; closure concerns the ending visible in the transcript. Lack of an
opportunity to observe a behavior should be stated. An appropriately ended short
conversation need not be worse than a longer one. Cite exact short quotes by
their supplied message_id. Never invent an omitted continuation.

Return one JSON object in the supplied response schema. Cover every episode and
every partner reply exactly once. Supply all three labels and all five
qualitative findings. Every label is {value:true|false|null,quote:string,reason:string}.
Every finding is {finding:string,evidence:[{message_id:string,quote:string}]}.
Quotes must be nonempty, exact substrings and no longer than 240 characters.
Findings require at least one cited passage when there is any spoken transcript;
use an empty evidence list only for an empty transcript. Do not add numerical
conversation-quality scores or a single engagement reward.
"""

JUDGE_RESPONSE_CONTRACT = {
    "schema": JUDGMENT_SCHEMA,
    "episodes": [{
        "episode_id": "copy the supplied opaque episode_id",
        "reply_labels": [{
            "message_id": "copy one partner reply's message_id",
            **{target: {"value": "true, false or null (JSON values)",
                        "quote": "exact short quote from this partner reply",
                        "reason": "concise visible-evidence explanation"} for target in TARGETS},
        }],
        "assessments": {name: {"finding": "qualitative finding, with uncertainty where warranted",
                                "evidence": [{"message_id": "a message from this episode",
                                              "quote": "exact short quote"}]} for name in ASSESSMENTS},
    }],
}


def _object(value, label):
    if not isinstance(value, dict):
        raise ValueError(label + " must be an object")
    return value


def _keys(value, keys, label):
    _object(value, label)
    if set(value) != set(keys):
        raise ValueError(label + " has missing or unknown fields")


def _text(value, label, *, maximum=20_000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(label + " must be nonempty text within its length limit")
    return value


def _count(value, label):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(label + " must be a nonnegative integer")
    return value


def _probability(value, label):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not 0 <= value <= 1 or not math.isfinite(value)):
        raise ValueError(label + " must be a finite probability in [0,1]")
    return float(value)


def _dialogue(state):
    _object(state, "episode")
    rows = state.get("dialogue")
    if not isinstance(rows, list):
        raise ValueError("episode.dialogue must be an array")
    seen = set()
    result = []
    for index, row in enumerate(rows):
        _object(row, "dialogue entry")
        identifier = _text(row.get("id"), "dialogue.id", maximum=200)
        if identifier in seen:
            raise ValueError("dialogue IDs must be unique within an episode")
        seen.add(identifier)
        if row.get("speaker") not in ("agent", "partner"):
            raise ValueError("dialogue speaker must be agent or partner")
        exchange = _count(row.get("exchange"), "dialogue.exchange")
        message = _text(row.get("message"), "dialogue.message")
        result.append({"id": identifier, "speaker": row["speaker"], "exchange": exchange,
                       "message": message, "blind_id": f"message-{index:03d}"})
    return result


def _validate_aliases(episodes, aliases):
    _object(episodes, "episodes")
    _object(aliases, "aliases")
    if not episodes or set(episodes) != set(aliases):
        raise ValueError("aliases must name every supplied episode exactly once")
    values = list(aliases.values())
    if (any(not isinstance(value, str) or not re.fullmatch(r"dialogue-[A-Z]", value) for value in values)
            or len(set(values)) != len(values)):
        raise ValueError("aliases must be unique opaque names dialogue-A through dialogue-Z")


def blind_transcripts(episodes, aliases):
    """Export only opaque IDs, speakers and exact spoken text for a fresh judge.

    ``episodes`` maps private runner identifiers to complete states or public
    episodes. ``aliases`` maps those identifiers to unique dialogue-A..Z names.
    The caller keeps that correspondence private. Original message IDs are also
    replaced, preventing an ID naming convention from leaking a controller mode.
    Returned episode order is alphabetical by opaque alias, not private key.
    """
    _validate_aliases(episodes, aliases)
    exported = []
    for identifier in sorted(episodes, key=lambda item: aliases[item]):
        rows = _dialogue(episodes[identifier])
        messages = [{"message_id": row["blind_id"], "speaker": row["speaker"], "text": row["message"]}
                    for row in rows]
        exported.append({"episode_id": aliases[identifier], "messages": messages,
                         "partner_reply_ids": [row["blind_id"] for row in rows if row["speaker"] == "partner"]})
    return {"schema": INPUT_SCHEMA, "instructions": JUDGE_INSTRUCTIONS,
            "label_definitions": copy.deepcopy(LABEL_DEFINITIONS),
            "response_contract": copy.deepcopy(JUDGE_RESPONSE_CONTRACT), "episodes": exported}


def _quote(quote, message, label):
    _text(quote, label, maximum=QUOTE_MAX_CHARS)
    if quote not in message:
        raise ValueError(label + " must be an exact substring of its cited message")


def validate_judgment(judge_input, response):
    """Validate coverage, strict labels and exact quotation references.

    This checks the response contract and provenance of quoted text. It does
    not automatically certify a judge's semantic interpretation of that text.
    """
    _object(judge_input, "judge_input")
    if judge_input.get("schema") != INPUT_SCHEMA or not isinstance(judge_input.get("episodes"), list):
        raise ValueError("judge input schema is invalid")
    _keys(response, ("schema", "episodes"), "judgment")
    if response["schema"] != JUDGMENT_SCHEMA or not isinstance(response["episodes"], list):
        raise ValueError("judgment schema is invalid")
    original = {episode["episode_id"]: episode for episode in judge_input["episodes"]}
    if len(original) != len(judge_input["episodes"]):
        raise ValueError("judge input has duplicate episode IDs")
    seen_episodes = set()
    for episode in response["episodes"]:
        _keys(episode, ("episode_id", "reply_labels", "assessments"), "judged episode")
        identifier = episode["episode_id"]
        if not isinstance(identifier, str) or identifier not in original or identifier in seen_episodes:
            raise ValueError("unknown or duplicate judged episode")
        seen_episodes.add(identifier)
        inputs = original[identifier]
        messages = {row["message_id"]: row for row in inputs["messages"]}
        if len(messages) != len(inputs["messages"]):
            raise ValueError("judge input has duplicate message IDs")
        expected_replies = set(inputs["partner_reply_ids"])
        if (expected_replies != {key for key, row in messages.items() if row["speaker"] == "partner"}
                or len(expected_replies) != len(inputs["partner_reply_ids"])):
            raise ValueError("judge input reply list is inconsistent")
        if not isinstance(episode["reply_labels"], list):
            raise ValueError("reply_labels must be an array")
        seen_replies = set()
        for row in episode["reply_labels"]:
            _keys(row, ("message_id", *TARGETS), "reply labels")
            message_id = row["message_id"]
            if (not isinstance(message_id, str) or message_id not in expected_replies
                    or message_id in seen_replies):
                raise ValueError("unknown, duplicate or non-partner labeled reply")
            seen_replies.add(message_id)
            for target in TARGETS:
                label = row[target]
                _keys(label, ("value", "quote", "reason"), "reply label " + target)
                if label["value"] is not None and type(label["value"]) is not bool:
                    raise ValueError("label values must be JSON true, false or null")
                _quote(label["quote"], messages[message_id]["text"], "reply label quote")
                _text(label["reason"], "reply label reason", maximum=1500)
        if seen_replies != expected_replies:
            raise ValueError("judgment must label every partner reply exactly once")
        _keys(episode["assessments"], ASSESSMENTS, "qualitative assessments")
        for name in ASSESSMENTS:
            assessment = episode["assessments"][name]
            _keys(assessment, ("finding", "evidence"), "assessment " + name)
            _text(assessment["finding"], "assessment finding", maximum=2000)
            evidence = assessment["evidence"]
            if (not isinstance(evidence, list) or len(evidence) > 5
                    or (messages and not evidence) or (not messages and evidence)):
                raise ValueError("assessment requires 1..5 citations, or none for an empty transcript")
            seen_quotes = set()
            for citation in evidence:
                _keys(citation, ("message_id", "quote"), "assessment citation")
                message_id = citation["message_id"]
                if not isinstance(message_id, str) or message_id not in messages:
                    raise ValueError("assessment citation must identify a message from this episode")
                _quote(citation["quote"], messages[message_id]["text"], "assessment quote")
                pair = (message_id, citation["quote"])
                if pair in seen_quotes:
                    raise ValueError("assessment citations must not repeat the same quote")
                seen_quotes.add(pair)
    if seen_episodes != set(original):
        raise ValueError("judgment must cover every episode exactly once")
    return copy.deepcopy(response)


def _aligned_replies(state):
    rows = _dialogue(state)
    by_id = {row["id"]: row for row in rows}
    expectations = state.get("expectations")
    observations = state.get("observations")
    if not isinstance(expectations, list) or not isinstance(observations, list):
        raise ValueError("episode expectations and observations must be arrays")
    by_utterance = {}
    for expectation in expectations:
        _object(expectation, "expectation")
        utterance_id = expectation.get("utterance_id")
        if (not isinstance(utterance_id, str) or utterance_id not in by_id
                or by_id[utterance_id]["speaker"] != "agent" or utterance_id in by_utterance):
            raise ValueError("expectations must identify distinct actual agent utterances")
        if _count(expectation.get("exchange"), "expectation.exchange") != by_id[utterance_id]["exchange"]:
            raise ValueError("forecast exchange does not match its utterance")
        forecast = expectation.get("forecast")
        if forecast is not None:
            _object(forecast, "forecast")
            for field in FORECAST_FIELDS.values():
                _probability(forecast.get(field), field)
        by_utterance[utterance_id] = expectation
    matched = []
    seen_replies, seen_utterances = set(), set()
    for observation in observations:
        _object(observation, "observation")
        reply_id, utterance_id = observation.get("reply_id"), observation.get("utterance_id")
        if (not isinstance(reply_id, str) or reply_id not in by_id or by_id[reply_id]["speaker"] != "partner"
                or reply_id in seen_replies or not isinstance(utterance_id, str)
                or utterance_id not in by_utterance or utterance_id in seen_utterances):
            raise ValueError("observations must uniquely align actual utterances and partner replies")
        exchange = _count(observation.get("exchange"), "observation.exchange")
        if (exchange != by_id[reply_id]["exchange"] or exchange != by_id[utterance_id]["exchange"]):
            raise ValueError("observation exchange does not match its dialogue pair")
        if rows.index(by_id[reply_id]) <= rows.index(by_id[utterance_id]):
            raise ValueError("a partner reply must follow its matched agent utterance")
        if observation.get("message") != by_id[reply_id]["message"]:
            raise ValueError("observation message differs from its spoken reply")
        seen_replies.add(reply_id)
        seen_utterances.add(utterance_id)
        matched.append({"exchange": exchange, "utterance_id": utterance_id, "reply_id": reply_id,
                        "blind_reply_id": by_id[reply_id]["blind_id"],
                        "forecast": by_utterance[utterance_id].get("forecast"),
                        "commitment_hash": by_utterance[utterance_id].get("commitment_hash")})
    if seen_replies != {row["id"] for row in rows if row["speaker"] == "partner"}:
        raise ValueError("every spoken partner reply must have one aligned observation")
    unanswered = sum(identifier not in seen_utterances and expectation.get("forecast") is not None
                     for identifier, expectation in by_utterance.items())
    return matched, unanswered


def score_predictions(state, judged_episode):
    """Compute target-specific Brier values after validated semantic labeling.

    A missing forecast is reported as absent, not as probability zero. Ambiguous
    labels remain in coverage counts and are excluded from the arithmetic mean.
    ``judged_episode`` should come from ``validate_judgment``; this function also
    checks label types/coverage against the supplied state before calculation.
    """
    single = blind_transcripts({"one": state}, {"one": "dialogue-A"})
    candidate = copy.deepcopy(judged_episode)
    candidate["episode_id"] = "dialogue-A"
    validated = validate_judgment(single, {"schema": JUDGMENT_SCHEMA, "episodes": [candidate]})["episodes"][0]
    labels = {row["message_id"]: row for row in validated["reply_labels"]}
    matched, unanswered = _aligned_replies(state)
    targets = {}
    for target in TARGETS:
        records = []
        without = 0
        for pair in matched:
            label = labels[pair["blind_reply_id"]][target]
            if pair["forecast"] is None:
                without += 1
                continue
            probability = _probability(pair["forecast"][FORECAST_FIELDS[target]], target)
            outcome = label["value"]
            error = None if outcome is None else (probability - int(outcome)) ** 2
            records.append({key: pair[key] for key in ("exchange", "utterance_id", "reply_id", "blind_reply_id", "commitment_hash")})
            records[-1].update({"probability": probability, "label": outcome, "squared_error": error,
                                "quote": label["quote"], "reason": label["reason"]})
        errors = [row["squared_error"] for row in records if row["squared_error"] is not None]
        targets[target] = {"brier_score": sum(errors) / len(errors) if errors else None,
                           "matched_partner_replies": len(matched), "forecasts_available": len(records),
                           "unambiguous_labels_with_forecast": len(errors),
                           "ambiguous_labels_with_forecast": sum(row["label"] is None for row in records),
                           "replies_without_forecast": without, "records": records}
    return {"targets": targets, "unanswered_forecasts": unanswered,
            "scope": "Descriptive forecast error against a blinded judge's visible-text labels. Semantic labels remain judgments; turn-level observations are not independent experimental replications."}


def describe_episode(state):
    """Return descriptive text/accounting and separately labeled private reports."""
    rows = _dialogue(state)
    text_metrics = {}
    totals = {}
    for speaker in ("agent", "partner"):
        selected = [row for row in rows if row["speaker"] == speaker]
        lengths = [len(re.findall(r"\S+", row["message"])) for row in selected]
        marks = [row["message"].count("?") for row in selected]
        totals[speaker] = sum(lengths)
        text_metrics[speaker] = {"utterances": len(selected), "whitespace_words": sum(lengths),
                                 "mean_words_per_utterance": statistics.mean(lengths) if lengths else None,
                                 "median_words_per_utterance": statistics.median(lengths) if lengths else None,
                                 "question_marks": sum(marks),
                                 "per_utterance": [{"message_id": row["id"], "exchange": row["exchange"],
                                                    "words": length, "question_marks": mark}
                                                   for row, length, mark in zip(selected, lengths, marks)]}
    total_words = sum(totals.values())
    text_metrics["agent_word_share"] = totals["agent"] / total_words if total_words else None
    text_metrics["scope"] = "Whitespace-separated word and literal question-mark counts only; neither is a quality, interest, or semantic-question score."

    diary = state.get("partner_diary")
    reports = {"available": diary is not None, "entries": [], "ordinal_distributions": {},
               "scope": "Private partner-agent self-reports on ordinal 1..5 scales. They are not direct observations of human psychology and do not define the conversation objective."}
    if diary is not None:
        if not isinstance(diary, list):
            raise ValueError("partner_diary must be an array")
        replies = {row["id"]: row for row in rows if row["speaker"] == "partner"}
        seen = set()
        for record in diary:
            _object(record, "partner diary record")
            identifier = record.get("reply_id")
            if not isinstance(identifier, str) or identifier not in replies or identifier in seen:
                raise ValueError("partner diary must identify distinct actual partner replies")
            seen.add(identifier)
            if record.get("exchange") != replies[identifier]["exchange"]:
                raise ValueError("partner diary exchange does not match its reply")
            entry = {"reply_id": identifier, "exchange": record["exchange"]}
            for name in RATINGS:
                value = record.get(name)
                if type(value) is not int or not 1 <= value <= 5:
                    raise ValueError(name + " must be an ordinal integer from 1 through 5")
                entry[name] = value
            for name in ("current_thread", "reason"):
                entry[name] = _text(record.get(name), "partner diary " + name)
            reports["entries"].append(entry)
        if seen != set(replies):
            raise ValueError("private partner diary must cover every partner reply")
        for name in RATINGS:
            values = [entry[name] for entry in reports["entries"]]
            reports["ordinal_distributions"][name] = {
                "counts": {str(level): values.count(level) for level in range(1, 6)},
                "last_reported_level": values[-1] if values else None,
                "observations": len(values),
            }
    events = state.get("events", [])
    if not isinstance(events, list):
        raise ValueError("events must be an array")
    summary = state.get("summary", {})
    _object(summary, "summary")
    termination = state.get("termination_reason", summary.get("termination_reason"))
    if termination not in (None, "partner_departure", "controller_close", "exchange_cap"):
        raise ValueError("unknown termination reason")
    counts = {"plan_installations": _count(state.get("plan_used", summary.get("plan_installations", 0)), "plan count"),
              "model_revision_operations": _count(state.get("revision_used", summary.get("model_revision_operations", 0)), "revision count"),
              "diagnostics_used": _count(state.get("diagnostic_used", summary.get("diagnostics_used", 0)), "diagnostic count"),
              "accepted_controller_decisions": len(events),
              "completed_exchanges": sum(row["speaker"] == "partner" for row in rows),
              "termination_reason": termination}
    return {"text_metrics": text_metrics, "accounting": counts, "partner_reported_states": reports}


def evaluate_episodes(episodes, aliases, judgment):
    """Validate one complete blind judgment and score the recorded episodes."""
    judge_input = blind_transcripts(episodes, aliases)
    validated = validate_judgment(judge_input, judgment)
    by_alias = {episode["episode_id"]: episode for episode in validated["episodes"]}
    reports = []
    for identifier in sorted(episodes, key=lambda item: aliases[item]):
        evaluated = by_alias[aliases[identifier]]
        reports.append({"episode_id": identifier, "blind_episode_id": aliases[identifier],
                        "qualitative_assessments": copy.deepcopy(evaluated["assessments"]),
                        "prediction_scores": score_predictions(episodes[identifier], evaluated),
                        **describe_episode(episodes[identifier])})
    pooled = {}
    for target in TARGETS:
        components = [row["prediction_scores"]["targets"][target] for row in reports]
        errors = [record["squared_error"] for component in components for record in component["records"]
                  if record["squared_error"] is not None]
        pooled[target] = {"brier_score": sum(errors) / len(errors) if errors else None,
                          **{name: sum(component[name] for component in components) for name in (
                              "matched_partner_replies", "forecasts_available", "unambiguous_labels_with_forecast",
                              "ambiguous_labels_with_forecast", "replies_without_forecast")}}
    return {"schema": REPORT_SCHEMA, "episode_count": len(reports), "episodes": reports,
            "pooled_forecast_scores": pooled,
            "limits": ["This small pilot is not a statistical estimate of conversational superiority.",
                       "Initial partner personas are matched; divergent conversations do not share identical future states.",
                       "An ordinary LLM has implicit models and complete dialogue history; absent external forecasts are not prediction failures.",
                       "Blind semantic labels are judgments, validated for contract and quote provenance, not psychological truth.",
                       "Private partner ratings are ordinal simulator self-reports, kept separate from visible-text judgments.",
                       "Word counts and question marks are descriptive; no single engagement reward is defined.",
                       "No controlled conversation-branch intervention or causal isolation of model components is included."]}
