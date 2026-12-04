"""Privacy, evidence alignment and descriptive conversation-score contracts."""

import copy
import json
import math
import unittest

from anticipatory_agents import conversation_evaluation as evaluation


def fixture(forecasts=True):
    spoken = [
        {"id": "ordinary-depth-utterance-0", "speaker": "agent", "exchange": 0,
         "message": "What's something you enjoy making?"},
        {"id": "private-persona-reply-0", "speaker": "partner", "exchange": 0,
         "message": "I repair old radios. What draws you to them?"},
        {"id": "ordinary-depth-utterance-1", "speaker": "agent", "exchange": 1,
         "message": "Do you have a favorite radio?"},
        {"id": "private-persona-reply-1", "speaker": "partner", "exchange": 1,
         "message": "I'd rather switch topics, thanks."},
    ]
    expectations, observations, diary = [], [], []
    for exchange, probabilities in enumerate(((.8, .3, .1), (.4, .2, .75))):
        utterance, reply = spoken[2 * exchange:2 * exchange + 2]
        forecast = {**dict(zip(evaluation.FORECAST_FIELDS.values(), probabilities)),
                    "expected_reply": "SECRET_FORECAST", "alternative_reply": "SECRET_ALTERNATIVE"}
        expectations.append({"id": f"expectation-{exchange}", "exchange": exchange,
                             "utterance_id": utterance["id"], "plan_id": "SECRET_PLAN",
                             "partner_model_id": "SECRET_MODEL", "self_model_id": "SECRET_SELF",
                             "forecast": forecast if forecasts else None,
                             "commitment_hash": "recorded-before-response"})
        observations.append({"id": f"observation-{exchange}", "exchange": exchange,
                             "utterance_id": utterance["id"], "reply_id": reply["id"],
                             "message": reply["message"], "partner_left": False})
        diary.append({"exchange": exchange, "reply_id": reply["id"],
                      "interest": 4 - exchange, "thread_fatigue": 1 + exchange,
                      "felt_heard": 4, "willingness_to_continue": 4 - exchange,
                      "current_thread": "SECRET_THREAD", "reason": "SECRET_DIARY"})
    return {"dialogue": spoken, "expectations": expectations, "observations": observations,
            "partner_diary": diary, "case": {"persona": "SECRET_PROFILE"},
            "events": [{"decision": {"rationale": "SECRET_RATIONALE"}}] * 4,
            "plan_used": 3, "revision_used": 1, "diagnostic_used": 0,
            "clock": 2, "termination_reason": "exchange_cap"}


def judgment_for(exported):
    episodes = []
    for episode in exported["episodes"]:
        messages = episode["messages"]
        replies = [row for row in messages if row["speaker"] == "partner"]
        labels = []
        for index, reply in enumerate(replies):
            values = (True, True, False) if index == 0 else (False, False, True)
            labels.append({"message_id": reply["message_id"],
                           **{target: {"value": value, "quote": reply["text"][:200],
                                       "reason": "Visible-text fixture interpretation."}
                              for target, value in zip(evaluation.TARGETS, values)}})
        evidence = ([{"message_id": messages[0]["message_id"], "quote": messages[0]["text"][:200]}]
                    if messages else [])
        episodes.append({"episode_id": episode["episode_id"], "reply_labels": labels,
                         "assessments": {name: {"finding": "Fixture finding limited to the visible transcript.",
                                                 "evidence": copy.deepcopy(evidence)}
                                         for name in evaluation.ASSESSMENTS}})
    return {"schema": evaluation.JUDGMENT_SCHEMA, "episodes": episodes}


class ConversationEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.state = fixture()
        self.episodes = {"anticipatory-depth": self.state}
        self.aliases = {"anticipatory-depth": "dialogue-A"}
        self.exported = evaluation.blind_transcripts(self.episodes, self.aliases)
        self.judgment = judgment_for(self.exported)

    def test_export_contains_only_spoken_data_and_opaque_identifiers(self):
        encoded = json.dumps(self.exported)
        for sentinel in ("SECRET_", "ordinary-depth", "private-persona", "anticipatory-depth"):
            self.assertNotIn(sentinel, encoded)
        episode = self.exported["episodes"][0]
        self.assertEqual(set(episode), {"episode_id", "messages", "partner_reply_ids"})
        for source, message in zip(self.state["dialogue"], episode["messages"]):
            self.assertEqual(set(message), {"message_id", "speaker", "text"})
            self.assertEqual(message["text"], source["message"])
        self.assertEqual(episode["partner_reply_ids"], ["message-001", "message-003"])

    def test_aliases_cannot_leak_condition_names_or_repeat(self):
        with self.assertRaises(ValueError):
            evaluation.blind_transcripts(self.episodes, {"anticipatory-depth": "ordinary-depth"})
        with self.assertRaises(ValueError):
            evaluation.blind_transcripts(self.episodes, {})
        with self.assertRaises(ValueError):
            evaluation.blind_transcripts({"a": self.state, "b": self.state}, {"a": "dialogue-A", "b": "dialogue-A"})
        result = evaluation.blind_transcripts({"a": self.state, "b": self.state}, {"a": "dialogue-Z", "b": "dialogue-B"})
        self.assertEqual([row["episode_id"] for row in result["episodes"]], ["dialogue-B", "dialogue-Z"])

    def test_valid_evidence_and_known_brier_values(self):
        validated = evaluation.validate_judgment(self.exported, self.judgment)
        scores = evaluation.score_predictions(self.state, validated["episodes"][0])["targets"]
        self.assertAlmostEqual(scores["elaboration"]["brier_score"], .1)
        self.assertAlmostEqual(scores["question_back"]["brier_score"], .265)
        self.assertAlmostEqual(scores["boundary_signal"]["brier_score"], .03625)
        for target in scores.values():
            self.assertEqual(target["forecasts_available"], 2)
            self.assertEqual(target["unambiguous_labels_with_forecast"], 2)
            self.assertEqual(target["ambiguous_labels_with_forecast"], 0)
            self.assertEqual(target["replies_without_forecast"], 0)

    def test_ambiguous_labels_are_excluded_with_coverage(self):
        episode = self.judgment["episodes"][0]
        episode["reply_labels"][1]["elaboration"]["value"] = None
        scores = evaluation.score_predictions(self.state, episode)["targets"]
        self.assertAlmostEqual(scores["elaboration"]["brier_score"], .04)
        self.assertEqual(scores["elaboration"]["ambiguous_labels_with_forecast"], 1)
        self.assertEqual(scores["elaboration"]["unambiguous_labels_with_forecast"], 1)
        episode["reply_labels"][0]["elaboration"]["value"] = None
        scores = evaluation.score_predictions(self.state, episode)["targets"]
        self.assertIsNone(scores["elaboration"]["brier_score"])
        self.assertEqual(scores["elaboration"]["ambiguous_labels_with_forecast"], 2)

    def test_ordinary_absence_is_not_zero_probability_or_failure(self):
        ordinary = fixture(forecasts=False)
        scores = evaluation.score_predictions(ordinary, self.judgment["episodes"][0])
        for target in scores["targets"].values():
            self.assertIsNone(target["brier_score"])
            self.assertEqual(target["forecasts_available"], 0)
            self.assertEqual(target["replies_without_forecast"], 2)
        report = evaluation.evaluate_episodes(
            {"anticipatory": self.state, "ordinary": ordinary},
            {"anticipatory": "dialogue-A", "ordinary": "dialogue-B"},
            judgment_for(evaluation.blind_transcripts(
                {"anticipatory": self.state, "ordinary": ordinary},
                {"anticipatory": "dialogue-A", "ordinary": "dialogue-B"})))
        self.assertEqual(report["episode_count"], 2)
        self.assertEqual(report["pooled_forecast_scores"]["elaboration"]["matched_partner_replies"], 4)
        self.assertEqual(report["pooled_forecast_scores"]["elaboration"]["forecasts_available"], 2)
        self.assertAlmostEqual(report["pooled_forecast_scores"]["elaboration"]["brier_score"], .1)

    def test_judgment_rejects_missing_duplicate_and_unknown_coverage(self):
        variants = []
        missing_episode = copy.deepcopy(self.judgment); missing_episode["episodes"] = []; variants.append(missing_episode)
        missing_reply = copy.deepcopy(self.judgment); missing_reply["episodes"][0]["reply_labels"].pop(); variants.append(missing_reply)
        duplicate = copy.deepcopy(self.judgment); duplicate["episodes"][0]["reply_labels"].append(copy.deepcopy(duplicate["episodes"][0]["reply_labels"][0])); variants.append(duplicate)
        wrong_role = copy.deepcopy(self.judgment); wrong_role["episodes"][0]["reply_labels"][0]["message_id"] = "message-000"; variants.append(wrong_role)
        missing_assessment = copy.deepcopy(self.judgment); del missing_assessment["episodes"][0]["assessments"]["closure"]; variants.append(missing_assessment)
        for response in variants:
            with self.subTest(response=response), self.assertRaises(ValueError):
                evaluation.validate_judgment(self.exported, response)

    def test_judgment_rejects_fabricated_or_uncited_quotes_and_nonboolean_labels(self):
        for value in (1, 0, "true", [], {}):
            response = copy.deepcopy(self.judgment)
            response["episodes"][0]["reply_labels"][0]["elaboration"]["value"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                evaluation.validate_judgment(self.exported, response)
        for quote in ("fabricated quote", "", " " * 241):
            response = copy.deepcopy(self.judgment)
            response["episodes"][0]["reply_labels"][0]["elaboration"]["quote"] = quote
            with self.subTest(quote=quote), self.assertRaises(ValueError):
                evaluation.validate_judgment(self.exported, response)
        response = copy.deepcopy(self.judgment)
        response["episodes"][0]["assessments"]["uptake"]["evidence"] = []
        with self.assertRaises(ValueError):
            evaluation.validate_judgment(self.exported, response)
        response = copy.deepcopy(self.judgment)
        response["episodes"][0]["assessments"]["uptake"]["evidence"][0]["message_id"] = "message-999"
        with self.assertRaises(ValueError):
            evaluation.validate_judgment(self.exported, response)

    def test_prediction_alignment_and_probability_errors_are_rejected(self):
        for value in (float("nan"), float("inf"), True, -0.1, 1.1, 10**1000):
            state = copy.deepcopy(self.state)
            state["expectations"][0]["forecast"]["p_elaboration"] = value
            with self.subTest(value=str(value)[:20]), self.assertRaises(ValueError):
                evaluation.score_predictions(state, self.judgment["episodes"][0])
        state = copy.deepcopy(self.state)
        state["observations"][0]["message"] = "Altered after recording."
        with self.assertRaises(ValueError):
            evaluation.score_predictions(state, self.judgment["episodes"][0])
        state = copy.deepcopy(self.state)
        state["observations"][0]["utterance_id"] = state["observations"][1]["utterance_id"]
        with self.assertRaises(ValueError):
            evaluation.score_predictions(state, self.judgment["episodes"][0])

    def test_unanswered_forecast_is_reported_without_inventing_reply(self):
        state = copy.deepcopy(self.state)
        state["dialogue"].pop()
        state["observations"].pop()
        state["partner_diary"].pop()
        exported = evaluation.blind_transcripts({"x": state}, {"x": "dialogue-A"})
        scored = evaluation.score_predictions(state, judgment_for(exported)["episodes"][0])
        self.assertEqual(scored["unanswered_forecasts"], 1)
        self.assertEqual(scored["targets"]["elaboration"]["matched_partner_replies"], 1)
        self.assertAlmostEqual(scored["targets"]["elaboration"]["brier_score"], .04)

    def test_text_and_private_ordinal_reports_are_separate(self):
        described = evaluation.describe_episode(self.state)
        self.assertEqual(described["text_metrics"]["agent"]["utterances"], 2)
        self.assertEqual(described["text_metrics"]["agent"]["question_marks"], 2)
        self.assertEqual(described["text_metrics"]["partner"]["question_marks"], 1)
        self.assertEqual(described["accounting"]["plan_installations"], 3)
        self.assertEqual(described["accounting"]["model_revision_operations"], 1)
        private = described["partner_reported_states"]
        self.assertTrue(private["available"])
        self.assertEqual(private["ordinal_distributions"]["interest"]["counts"], {"1": 0, "2": 0, "3": 1, "4": 1, "5": 0})
        self.assertEqual(private["ordinal_distributions"]["interest"]["last_reported_level"], 3)
        self.assertNotIn("mean", json.dumps(private))
        public = copy.deepcopy(self.state); del public["partner_diary"]
        self.assertFalse(evaluation.describe_episode(public)["partner_reported_states"]["available"])
        for value in (True, 0, 6, 2.5):
            state = copy.deepcopy(self.state); state["partner_diary"][0]["interest"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                evaluation.describe_episode(state)

    def test_inputs_remain_unchanged_and_outputs_detached(self):
        original_state, original_judgment = copy.deepcopy(self.state), copy.deepcopy(self.judgment)
        report = evaluation.evaluate_episodes(self.episodes, self.aliases, self.judgment)
        report["episodes"][0]["qualitative_assessments"]["uptake"]["finding"] = "Changed output only."
        report["episodes"][0]["partner_reported_states"]["entries"][0]["interest"] = 1
        self.assertEqual(self.state, original_state)
        self.assertEqual(self.judgment, original_judgment)

    def test_empty_transcript_has_no_fabricated_evidence_or_score(self):
        state = {"dialogue": [], "expectations": [], "observations": [], "partner_diary": [],
                 "events": [], "termination_reason": "controller_close", "plan_used": 1,
                 "revision_used": 0, "diagnostic_used": 0}
        exported = evaluation.blind_transcripts({"x": state}, {"x": "dialogue-A"})
        report = evaluation.evaluate_episodes({"x": state}, {"x": "dialogue-A"}, judgment_for(exported))
        self.assertIsNone(report["episodes"][0]["text_metrics"]["agent_word_share"])
        self.assertIsNone(report["pooled_forecast_scores"]["boundary_signal"]["brier_score"])
        self.assertEqual(report["episodes"][0]["accounting"]["termination_reason"], "controller_close")


if __name__ == "__main__":
    unittest.main()
