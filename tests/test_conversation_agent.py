"""Domain invariants for explicit utterance plans and an external reply port."""
from __future__ import annotations

import copy
import json
import unittest
from unittest.mock import patch

from anticipatory_agents import conversation_agent as agent
from anticipatory_agents import conversation_cases as cases
from anticipatory_agents import kernel
from anticipatory_agents.runtime import AgentRuntime


def decide(state, action, **fields):
    return agent.apply_decision(state, {"packet_id": agent.packet(state).get("packet_id", "ended"),
                                       "action": action, "rationale": "Fixture evidence and purpose.",
                                       **fields})


def plan_fields(**overrides):
    return {"utterance": "Hello. What has caught your attention lately?",
            "intent": "Make a low-pressure opening.", "topic": "recent discoveries", "move": "open",
            "forecast": {"p_elaboration": .65, "p_question_back": .35, "p_boundary_signal": .05,
                         "expected_reply": "They may describe a concrete recent interest.",
                         "alternative_reply": "They may prefer a brief greeting without elaborating."},
            "contingency": "If the invitation feels too broad, share a small supplied fictional experience.",
            **overrides}


def speak(state, **overrides):
    state, _ = decide(state, "replan", **plan_fields(**overrides))
    state, _ = decide(state, "advance", steps=1)
    return state


def reply(state, **overrides):
    return {"request_id": agent.partner_packet(state)["request_id"],
            "message": "I repaired an old stool this week. Its loose joint took some patience. Have you tried that?",
            "end_conversation": False,
            "private_state": {"interest": 4, "thread_fatigue": 1, "felt_heard": 3,
                              "willingness_to_continue": 4, "current_thread": "repair",
                              "reason": "PRIVATE_REACTION_SENTINEL: this was an inviting opening."},
            **overrides}


def hypothesis(kind="topic_affinity", claim="Repair may be interesting to this partner."):
    return {"hypotheses": [{"kind": kind, "claim": claim, "confidence": .55,
                            "evidence_ids": ["setup-000"],
                            "alternative": "The interest may depend on the particular story."}],
            "uncertainties": ["Their preference is not established by this limited evidence."]}


class ConversationCasesTests(unittest.TestCase):
    def test_hidden_personas_share_public_task_and_return_detached_cases(self):
        depth, variety = cases.get_case("depth"), cases.get_case("variety")
        self.assertEqual(depth["task"], variety["task"])
        self.assertNotEqual(depth["partner_persona"], variety["partner_persona"])
        self.assertEqual(depth["task"]["max_exchanges"], 8)
        self.assertEqual(depth["task"]["max_utterance_words"], 80)
        self.assertEqual(depth["task"]["max_reply_words"], 80)
        self.assertIn("fictional", depth["task"]["own_fictional_identity"])
        depth["task"]["max_exchanges"] = 1
        self.assertEqual(cases.get_case()["task"]["max_exchanges"], 8)

    def test_case_schema_and_limits_are_explicit(self):
        for scenario in ("unknown", None, False):
            with self.subTest(scenario=scenario), self.assertRaises(ValueError):
                cases.get_case(scenario)
        for field, value in (("max_exchanges", True), ("max_reply_words", 0),
                             ("max_utterance_words", 121)):
            case = cases.get_case()
            case["task"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                cases.validate_case(case)
        case = cases.get_case()
        case["hidden_gain"] = .8
        with self.assertRaises(ValueError):
            cases.validate_case(case)


class ConversationAgentTests(unittest.TestCase):
    def assertDecisionRejected(self, state, action, **fields):
        before = copy.deepcopy(state)
        with self.assertRaises(ValueError):
            decide(state, action, **fields)
        self.assertEqual(state, before)

    def assertReplyRejected(self, state, response):
        before = copy.deepcopy(state)
        with self.assertRaises(ValueError):
            agent.receive_partner_reply(state, response)
        self.assertEqual(state, before)

    def test_public_initial_state_does_not_identify_private_persona(self):
        runtime = AgentRuntime.from_config("conversation")
        depth = runtime.new_state(scenario="depth")
        variety = runtime.new_state(scenario="variety")
        for render in (agent.packet, agent.public_episode, agent.summary, runtime.organization):
            self.assertEqual(render(depth), render(variety))
        self.assertTrue(agent.packet(depth)["requires_external_partner"])
        self.assertEqual(runtime.organization(depth)["active_models"],
                         {"environment": "partner-000", "execution": "self-000"})

    def test_bootstrap_is_owned_and_charged_but_cannot_speak(self):
        state = agent.new_state()
        self.assertEqual(state["plan_used"], 1)
        self.assertEqual(len(state["plans"]), 1)
        self.assertEqual(state["active_plan_id"], "plan-000")
        self.assertEqual(agent.installed_plan(state)["status"], "unprepared")
        self.assertEqual(agent.partner_packet(state),
                         {"done": False, "ready": False, "phase": "waiting_for_controller"})
        self.assertDecisionRejected(state, "advance", steps=1)
        self.assertEqual(state["dialogue"], [])
        self.assertEqual(state["expectations"], [])

    def test_anticipatory_plan_requires_every_field_and_valid_probabilities(self):
        state = agent.new_state()
        for missing in agent.ACTION_FIELDS["replan"]:
            fields = plan_fields()
            del fields[missing]
            with self.subTest(missing=missing):
                self.assertDecisionRejected(state, "replan", **fields)
        for invalid in (True, -0.1, 1.1, float("nan"), float("inf"), "0.5"):
            fields = plan_fields()
            fields["forecast"]["p_elaboration"] = invalid
            with self.subTest(probability=invalid):
                self.assertDecisionRejected(state, "replan", **fields)
        self.assertDecisionRejected(state, "replan", **plan_fields(utterance="word " * 81))
        accepted, _ = decide(state, "replan", **plan_fields(utterance="word " * 80))
        self.assertEqual(agent.word_count(agent.installed_plan(accepted)["utterance"]), 80)

    def test_ordinary_mode_authors_exact_text_without_required_forecast(self):
        state = agent.new_state(mode="ordinary")
        state, _ = decide(state, "replan", utterance="Hello! I enjoyed the music outside.")
        self.assertIsNone(agent.installed_plan(state)["forecast"])
        self.assertIsNone(agent.installed_plan(state)["contingency"])
        self.assertEqual(agent.installed_plan(state)["move"], "respond")
        self.assertDecisionRejected(state, "revise_models", partner_model=hypothesis(),
                                    confidence="provisional", evidence_ids=["setup-000"])
        sent, _ = decide(state, "advance", steps=1)
        self.assertEqual(sent["dialogue"][-1]["message"], "Hello! I enjoyed the music outside.")
        self.assertIsNone(sent["expectations"][-1]["forecast"])
        self.assertEqual(sent["revision_used"], 0)

    def test_forecast_is_committed_before_any_reply_and_clock_counts_replies(self):
        original = agent.new_state()
        exact_text = "Hello.\nWhat caught your attention lately?"
        prepared, _ = decide(original, "replan", **plan_fields(utterance=exact_text))
        plan = copy.deepcopy(agent.installed_plan(prepared))
        sent, result = decide(prepared, "advance", steps=1)
        self.assertEqual(sent["clock"], 0)
        self.assertEqual(sent["dialogue"][-1]["message"], exact_text)
        self.assertEqual(sent["plans"], prepared["plans"])
        self.assertEqual(sent["observations"], [])
        expectation = copy.deepcopy(sent["expectations"][0])
        commitment = expectation.pop("commitment_hash")
        self.assertEqual(commitment, kernel.digest(expectation))
        self.assertEqual(expectation["forecast"], plan["forecast"])
        self.assertTrue(result["awaiting_partner"])
        self.assertFalse(agent.packet(sent)["ready"])
        self.assertTrue(agent.partner_packet(sent)["ready"])
        completed, observed = agent.receive_partner_reply(sent, reply(sent))
        self.assertEqual(completed["clock"], 1)
        self.assertEqual(completed["decision_index"], sent["decision_index"])
        self.assertEqual(completed["expectations"], sent["expectations"])
        self.assertEqual(completed["active_partner_model_id"], "partner-000")
        self.assertEqual(completed["active_self_model_id"], "self-000")
        self.assertFalse(observed["done"])
        self.assertEqual(original["dialogue"], [])

    def test_pending_exchange_blocks_all_controller_decisions(self):
        state = speak(agent.new_state())
        self.assertDecisionRejected(state, "replan", **plan_fields())
        self.assertDecisionRejected(state, "advance", steps=1)
        self.assertDecisionRejected(state, "revise_models", partner_model=hypothesis(),
                                    confidence="provisional", evidence_ids=["utterance-000"])
        self.assertEqual(agent.packet(state)["available_actions"], [])

    def test_partner_request_is_independent_of_unspoken_models_and_mode(self):
        anticipatory = agent.new_state()
        anticipatory, _ = decide(anticipatory, "revise_models",
                                 partner_model=hypothesis(claim="PRIVATE_MODEL_SENTINEL"),
                                 confidence="provisional", evidence_ids=["setup-000"])
        fields = plan_fields()
        fields["forecast"]["expected_reply"] = "PRIVATE_FORECAST_SENTINEL"
        anticipatory = speak(anticipatory, **fields)
        ordinary = agent.new_state(mode="ordinary")
        ordinary, _ = decide(ordinary, "replan", utterance=fields["utterance"])
        ordinary, _ = decide(ordinary, "advance", steps=1)
        private_request = agent.partner_packet(anticipatory)
        self.assertEqual(private_request, agent.partner_packet(ordinary))
        encoded = json.dumps(private_request)
        for marker in ("PRIVATE_MODEL_SENTINEL", "PRIVATE_FORECAST_SENTINEL",
                       '"mode"', '"forecast"', '"rationale"', '"partner_belief"'):
            self.assertNotIn(marker, encoded)
        self.assertTrue(private_request["request_id"].startswith("partner:"))
        self.assertNotEqual(private_request["request_id"], agent.packet(anticipatory)["packet_id"])

    def test_private_diary_stays_out_of_every_public_view(self):
        runtime = AgentRuntime.from_config("conversation")
        sent = speak(runtime.new_state())
        state, result = agent.receive_partner_reply(sent, reply(sent))
        for view in (agent.packet(state), agent.public_episode(state), agent.summary(state),
                     runtime.organization(state), result):
            encoded = json.dumps(view)
            self.assertNotIn("PRIVATE_REACTION_SENTINEL", encoded)
            self.assertNotIn(state["case"]["partner_persona"], encoded)
            self.assertNotIn('"private_state"', encoded)
            self.assertNotIn('"partner_diary"', encoded)
        self.assertIn("PRIVATE_REACTION_SENTINEL", json.dumps(agent.summary(state, evaluator=True)))
        next_sent = speak(state)
        self.assertIn("PRIVATE_REACTION_SENTINEL", json.dumps(agent.partner_packet(next_sent)))
        self.assertEqual(state["partner_diary"][0]["reply_id"], state["observations"][0]["reply_id"])

    def test_wrong_stale_and_duplicate_partner_replies_are_atomic(self):
        initial = agent.new_state()
        self.assertReplyRejected(initial, {})
        pending = speak(initial)
        correct = reply(pending)
        wrong = {**correct, "request_id": "partner:stale"}
        self.assertReplyRejected(pending, wrong)
        state, _ = agent.receive_partner_reply(pending, correct)
        self.assertReplyRejected(state, correct)
        new_pending = speak(state)
        self.assertNotEqual(agent.partner_packet(new_pending)["request_id"], correct["request_id"])
        self.assertReplyRejected(new_pending, correct)

    def test_partner_schema_and_private_ordinal_ranges_are_strict_and_atomic(self):
        state = speak(agent.new_state())
        examples = []
        missing = reply(state)
        del missing["private_state"]
        examples.append(missing)
        examples.append({**reply(state), "extra": "unexpected"})
        examples.append(reply(state, end_conversation=1))
        examples.append(reply(state, message="word " * 81))
        for rating in agent.RATING_FIELDS:
            for invalid in (True, 0, 6, 2.5, "3"):
                invalid_reply = reply(state)
                invalid_reply["private_state"][rating] = invalid
                examples.append(invalid_reply)
        missing_rating = reply(state)
        del missing_rating["private_state"]["felt_heard"]
        examples.append(missing_rating)
        for index, response in enumerate(examples):
            with self.subTest(example=index):
                self.assertReplyRejected(state, response)

    def test_adoption_preserves_plan_and_committed_prediction_dependencies(self):
        state, _ = decide(agent.new_state(), "replan", **plan_fields())
        original_plan = copy.deepcopy(agent.installed_plan(state))
        revised, result = decide(state, "revise_models", partner_model=hypothesis(),
                                 self_model=hypothesis("interaction_effect", "A broad opening may be difficult to answer."),
                                 confidence="provisional", evidence_ids=["setup-000"])
        self.assertEqual(agent.installed_plan(revised), original_plan)
        self.assertEqual(revised["revision_used"], 1)
        self.assertEqual(revised["plan_used"], 2)
        self.assertEqual(result["installed_plan_unchanged"], original_plan["id"])
        sent, _ = decide(revised, "advance", steps=1)
        expectation = sent["expectations"][0]
        self.assertEqual(expectation["partner_model_id"], "partner-000")
        self.assertEqual(expectation["self_model_id"], "self-000")
        self.assertEqual(expectation["active_partner_model_id_at_send"], "partner-001")
        self.assertEqual(expectation["active_self_model_id_at_send"], "self-001")
        self.assertEqual(expectation["forecast"], original_plan["forecast"])
        runtime = AgentRuntime.from_config("conversation")
        edges = [item for item in runtime.organization(sent)["relations"]
                 if item["relation"] == "compiled_from"]
        self.assertEqual({item["to"] for item in edges}, {"partner-000", "self-000"})

    def test_revision_validation_is_atomic_for_both_models_and_evidence(self):
        state = agent.new_state()
        variants = []
        for key, value in (("kind", "actuation_gain"), ("confidence", float("nan")),
                           ("confidence", True), ("evidence_ids", ["private-rating"]),
                           ("evidence_ids", []), ("evidence_ids", ["setup-000", "setup-000"])):
            model = hypothesis()
            model["hypotheses"][0][key] = value
            variants.append(model)
        variants.append({"hypotheses": [], "uncertainties": [], "latent_gain": .5})
        for index, model in enumerate(variants):
            with self.subTest(example=index):
                self.assertDecisionRejected(state, "revise_models", partner_model=model,
                                            confidence="provisional", evidence_ids=["setup-000"])
        self.assertDecisionRejected(state, "revise_models", partner_model=hypothesis(),
                                    self_model=hypothesis("topic_affinity"),
                                    confidence="supported", evidence_ids=["setup-000"])
        self.assertDecisionRejected(state, "revise_models", partner_model=hypothesis(),
                                    confidence="certain", evidence_ids=["setup-000"])
        self.assertDecisionRejected(state, "revise_models", partner_model=hypothesis(),
                                    confidence="provisional", evidence_ids=["not-observed"])

    def test_old_plan_cannot_be_reused_after_receiving_a_reply(self):
        pending = speak(agent.new_state())
        state, _ = agent.receive_partner_reply(pending, reply(pending))
        self.assertDecisionRejected(state, "advance", steps=1)
        self.assertDecisionRejected(state, "advance", steps=2)
        self.assertDecisionRejected(state, "advance", steps=True)
        fresh = speak(state)
        self.assertEqual(fresh["pending"]["exchange"], 1)

    def test_cap_is_distinct_from_both_natural_closure_routes(self):
        case = cases.get_case()
        case["task"]["max_exchanges"] = 1
        for move, end, expected in (("share", False, "exchange_cap"),
                                    ("close", False, "controller_close"),
                                    ("share", True, "partner_departure"),
                                    ("close", True, "partner_departure")):
            with self.subTest(move=move, end=end):
                pending = speak(agent.new_state(case), move=move)
                self.assertFalse(agent.done(pending))
                state, result = agent.receive_partner_reply(pending, reply(pending, end_conversation=end))
                self.assertTrue(result["done"])
                self.assertEqual(state["termination_reason"], expected)
                self.assertEqual(agent.summary(state)["termination_reason"], expected)
                self.assertTrue(agent.packet(state)["requires_external_partner"])
                self.assertFalse(agent.packet(state)["ready"])
                self.assertEqual(agent.packet(state)["available_actions"], [])
                self.assertTrue(agent.partner_packet(state)["done"])
                self.assertDecisionRejected(state, "replan", **plan_fields())
                self.assertReplyRejected(state, reply(pending))

    def test_budget_exhaustion_and_unknown_operations_are_atomic(self):
        initial = agent.new_state(plan_budget=1, revision_budget=0)
        self.assertDecisionRejected(initial, "replan", **plan_fields())
        self.assertDecisionRejected(initial, "revise_models", partner_model=hypothesis(),
                                    confidence="provisional", evidence_ids=["setup-000"])
        self.assertDecisionRejected(initial, "diagnose_partner")
        for arguments in ({"plan_budget": 0}, {"diagnostic_budget": 1},
                           {"revision_budget": True}, {"mode": "unknown"}):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                agent.new_state(**arguments)

    def test_full_ordinary_episode_keeps_every_spoken_turn(self):
        state = agent.new_state(mode="ordinary")
        for exchange in range(8):
            state, _ = decide(state, "replan", utterance=f"Here is contribution number {exchange}.")
            state, _ = decide(state, "advance", steps=1)
            state, _ = agent.receive_partner_reply(state, reply(state, message=f"Here is reply number {exchange}."))
        self.assertEqual(state["clock"], 8)
        self.assertEqual(len(agent.packet(state)["dialogue"]), 16)
        self.assertEqual(state["termination_reason"], "exchange_cap")
        self.assertEqual(state["decision_index"], 16)
        self.assertEqual(state["plan_used"], 9)
        self.assertEqual(state["revision_used"], 0)
        self.assertTrue(all(item["forecast"] is None for item in state["expectations"]))
        self.assertEqual(agent.summary(state)["forecasts_committed"], 0)

    def test_public_views_results_and_injected_payloads_are_detached(self):
        state, result = decide(agent.new_state(), "replan", **plan_fields())
        result["plan"]["utterance"] = "Mutated result"
        request = agent.packet(state)
        request["installed_plan"]["utterance"] = "Mutated packet"
        episode = agent.public_episode(state)
        episode["plans"][-1]["utterance"] = "Mutated episode"
        self.assertEqual(agent.installed_plan(state)["utterance"], plan_fields()["utterance"])
        state, result = decide(state, "advance", steps=1)
        result["utterance"]["message"] = "Mutated receipt"
        request = agent.partner_packet(state)
        request["dialogue"][0]["message"] = "Mutated partner request"
        response = reply(state)
        after, observed = agent.receive_partner_reply(state, response)
        response["private_state"]["reason"] = "Mutated response"
        observed["observation"]["message"] = "Mutated observation receipt"
        self.assertNotEqual(after["partner_diary"][0]["reason"], "Mutated response")
        self.assertNotEqual(after["observations"][0]["message"], "Mutated observation receipt")
        self.assertNotEqual(after["environment_events"][0]["response"]["private_state"]["reason"], "Mutated response")

    def test_controller_uses_shared_kernel_and_rejects_stale_binding(self):
        state = agent.new_state()
        request = agent.packet(state)
        with patch.object(kernel, "run_decision", wraps=kernel.run_decision) as shared:
            prepared, _ = decide(state, "replan", **plan_fields())
        self.assertEqual(shared.call_count, 1)
        before = copy.deepcopy(prepared)
        with self.assertRaises(ValueError):
            agent.apply_decision(prepared, {"packet_id": request["packet_id"], "action": "advance",
                                             "steps": 1, "rationale": "Use a stale request."})
        self.assertEqual(prepared, before)


if __name__ == "__main__":
    unittest.main()
