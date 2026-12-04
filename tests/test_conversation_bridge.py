"""Joint actor chronology, privacy and integrity of the conversation broker."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents import conversation_bridge as bridge
from anticipatory_agents.serialization import digest, read_json, write_json


def plan_fields(*, mode="anticipatory", move="open", message="Hello. What caught your interest here?"):
    fields = {"action": "replan", "intent": "Offer a low-pressure opening.", "topic": "community gathering",
              "move": move, "utterance": message,
              "contingency": "If they prefer another subject, follow their contribution."}
    if mode == "anticipatory":
        fields["forecast"] = {"p_elaboration": .65, "p_question_back": .4, "p_boundary_signal": .1,
                              "expected_reply": "They may volunteer a concrete interest.",
                              "alternative_reply": "A short polite answer may be ambiguous."}
    return fields


def reply_fields(request_id, *, end=False):
    return {"request_id": request_id, "message": "Hello. I enjoyed seeing a repaired old radio. Have you tried fixing one?",
            "end_conversation": end,
            "private_state": {"interest": 4, "thread_fatigue": 1, "felt_heard": 3,
                              "willingness_to_continue": 4, "current_thread": "repair",
                              "reason": "PRIVATE_PARTNER_RATING_SENTINEL is evaluator-only."}}


class ConversationBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.session = Path(self.temporary.name) / "session"
        bridge.start(self.session, scenario="depth", mode="anticipatory")
        self.counter = 0

    def send_controller(self, fields, *, packet_id=None, rationale="Fixture controller decision."):
        request = read_json(self.session / "public/request.json")
        response = {"packet_id": request["packet_id"] if packet_id is None else packet_id,
                    "rationale": rationale, **fields}
        path = self.session / "responses" / f"response-{self.counter:03d}.json"
        self.counter += 1
        write_json(path, response)
        return bridge.controller(self.session, path), path

    def send_partner(self, response=None):
        if response is None:
            request = read_json(self.session / "partner/request.json")
            response = reply_fields(request["request_id"])
        path = self.session / "partner-responses" / f"response-{self.counter:03d}.json"
        self.counter += 1
        write_json(path, response)
        return bridge.partner(self.session, path), path

    def speak(self, *, move="open"):
        prepared, _ = self.send_controller(plan_fields(move=move))
        self.assertTrue(prepared["accepted"], prepared)
        sent, _ = self.send_controller({"action": "advance", "steps": 1})
        self.assertTrue(sent["accepted"], sent)

    def test_start_does_not_invent_partner_dialogue_or_replace_session(self):
        controller = read_json(self.session / "public/request.json")
        partner = read_json(self.session / "partner/request.json")
        self.assertFalse(controller["done"])
        self.assertEqual(controller["phase"], "controller")
        self.assertFalse(partner["ready"])
        self.assertEqual(read_json(self.session / "public/dialogue.json"), [])
        before = read_json(self.session / "private/state.json")
        with self.assertRaisesRegex(ValueError, "already exists"):
            bridge.start(self.session, scenario="variety", mode="ordinary")
        self.assertEqual(read_json(self.session / "private/state.json"), before)

    def test_partner_receives_only_own_context_and_spoken_words(self):
        fields = plan_fields()
        fields["forecast"]["expected_reply"] = "PRIVATE_CONTROLLER_FORECAST_SENTINEL"
        result, _ = self.send_controller(fields, rationale="PRIVATE_CONTROLLER_REASON_SENTINEL")
        self.assertTrue(result["accepted"], result)
        self.send_controller({"action": "advance", "steps": 1})
        request = read_json(self.session / "partner/request.json")
        encoded = json.dumps(request)
        self.assertTrue(request["ready"])
        self.assertIn(fields["utterance"], encoded)
        self.assertNotIn("PRIVATE_CONTROLLER_FORECAST_SENTINEL", encoded)
        self.assertNotIn("PRIVATE_CONTROLLER_REASON_SENTINEL", encoded)
        self.assertNotIn('"mode"', encoded)
        self.assertNotIn('"owned_partner_model"', encoded)
        self.assertNotIn('"owned_self_model"', encoded)
        self.assertNotIn('"forecast"', encoded)
        public = "\n".join(path.read_text() for path in (self.session / "public").glob("*.json"))
        self.assertNotIn(request["persona"], public)
        self.assertNotIn('"partner_persona"', public)

    def test_private_partner_state_never_enters_public_views_or_receipts(self):
        self.speak()
        reply, _ = self.send_partner()
        self.assertTrue(reply["accepted"], reply)
        public = "\n".join(path.read_text() for path in (self.session / "public").glob("*.json"))
        self.assertNotIn("PRIVATE_PARTNER_RATING_SENTINEL", public)
        self.assertNotIn('"private_state"', public)
        self.assertNotIn('"partner_diary"', public)
        self.assertIn("PRIVATE_PARTNER_RATING_SENTINEL", (self.session / "private/state.json").read_text())
        self.assertNotIn("summary", reply)
        self.assertNotIn("result", reply)
        receipt = read_json(self.session / "partner/last_result.json")
        self.assertNotIn("summary", receipt)
        self.assertNotIn("result", receipt)

    def test_controller_cannot_rewrite_commitment_while_partner_is_pending(self):
        self.speak()
        state_before = read_json(self.session / "private/state.json")
        partner_before = read_json(self.session / "partner/request.json")
        rejected, _ = self.send_controller(plan_fields(message="Replace the words after they were sent."))
        self.assertFalse(rejected["accepted"])
        self.assertIn("not ready", rejected["error"])
        self.assertEqual(read_json(self.session / "private/state.json"), state_before)
        self.assertEqual(read_json(self.session / "partner/request.json"), partner_before)
        self.assertTrue(bridge.replay(self.session)["matched"])

    def test_stale_partner_reply_and_wrong_phase_are_state_preserving(self):
        before = read_json(self.session / "private/state.json")
        rejected, _ = self.send_partner(reply_fields("not-a-current-request"))
        self.assertFalse(rejected["accepted"])
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        self.speak()
        correct = reply_fields(read_json(self.session / "partner/request.json")["request_id"])
        incorrect = copy.deepcopy(correct)
        incorrect["request_id"] = "stale-request"
        before = read_json(self.session / "private/state.json")
        rejected, _ = self.send_partner(incorrect)
        self.assertFalse(rejected["accepted"])
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        accepted, _ = self.send_partner(correct)
        self.assertTrue(accepted["accepted"], accepted)
        after = read_json(self.session / "private/state.json")
        duplicate, _ = self.send_partner(correct)
        self.assertFalse(duplicate["accepted"])
        self.assertEqual(read_json(self.session / "private/state.json"), after)
        replay = bridge.replay(self.session)
        self.assertTrue(replay["matched"], replay)
        self.assertEqual(replay["accepted_partner_replies"], 1)
        self.assertEqual(replay["rejected_submissions"], 3)

    def test_strict_json_rejections_preserve_state_and_exact_raw_bytes(self):
        before = read_json(self.session / "private/state.json")
        bad_inputs = (b'{"packet_id":"x","packet_id":"y"}', b'{"x":NaN}', b'{"x":1e9999}', b'\xff',
                      b'[' * 2000 + b']' * 2000, b' ' * (bridge.MAX_RESPONSE_BYTES + 1))
        for index, raw in enumerate(bad_inputs):
            path = self.session / "responses" / f"raw-{index}.txt"
            path.write_bytes(raw)
            rejected = bridge.controller(self.session, path)
            self.assertFalse(rejected["accepted"])
            attempt = self.session / "transcript" / rejected["attempt"]
            self.assertEqual((attempt / "response.txt").read_bytes(), raw)
            self.assertEqual(read_json(attempt / "metadata.json")["response_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(read_json(self.session / "private/state.json"), before)
        replay = bridge.replay(self.session)
        self.assertTrue(replay["matched"], replay)
        self.assertEqual(replay["rejected_submissions"], len(bad_inputs))

    def test_requests_are_bound_to_actor_and_current_controller_packet(self):
        original = read_json(self.session / "public/request.json")["packet_id"]
        prepared, _ = self.send_controller(plan_fields(), packet_id=original)
        self.assertTrue(prepared["accepted"], prepared)
        before = read_json(self.session / "private/state.json")
        stale, _ = self.send_controller({"action": "advance", "steps": 1}, packet_id=original)
        self.assertFalse(stale["accepted"])
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        sent, controller_path = self.send_controller({"action": "advance", "steps": 1})
        self.assertTrue(sent["accepted"], sent)
        before = read_json(self.session / "private/state.json")
        wrong_actor = bridge.partner(self.session, controller_path)
        self.assertFalse(wrong_actor["accepted"])
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        partner_request = read_json(self.session / "partner/request.json")
        cross_bound = reply_fields(original)
        rejected, _ = self.send_partner(cross_bound)
        self.assertFalse(rejected["accepted"])
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        accepted, _ = self.send_partner(reply_fields(partner_request["request_id"]))
        self.assertTrue(accepted["accepted"], accepted)
        self.assertTrue(bridge.replay(self.session)["matched"])

    def test_complete_interleaved_transcript_replays_both_actors(self):
        self.speak()
        accepted, _ = self.send_partner()
        self.assertTrue(accepted["accepted"], accepted)
        self.speak(move="close")
        request = read_json(self.session / "partner/request.json")
        accepted, _ = self.send_partner(reply_fields(request["request_id"], end=True))
        self.assertTrue(accepted["accepted"], accepted)
        self.assertTrue(read_json(self.session / "public/request.json")["done"])
        self.assertTrue(read_json(self.session / "partner/request.json")["done"])
        replay = bridge.replay(self.session)
        self.assertTrue(replay["matched"], replay)
        self.assertEqual(replay["accepted_decisions"], 4)
        self.assertEqual(replay["accepted_partner_replies"], 2)
        self.assertFalse(replay["fresh_llm_inference"])
        self.assertGreater(replay["exact_checks"], 80)
        self.assertEqual(bridge.wait_for_turn(self.session, role="partner", timeout=0)["status"], "done")

    def test_published_view_tampering_and_incomplete_attempt_refuse_mutation(self):
        request_path = self.session / "public/request.json"
        original = read_json(request_path)
        write_json(request_path, {**original, "tampered": True})
        before = read_json(self.session / "private/state.json")
        with self.assertRaisesRegex(ValueError, "Published view differs"):
            self.send_controller(plan_fields())
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        write_json(request_path, original)
        (self.session / "transcript/attempt-000000").mkdir()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.send_controller(plan_fields())
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        self.assertFalse(bridge.replay(self.session)["matched"])

    def test_checkpoint_tampering_and_source_mismatch_are_reported(self):
        path = self.session / "private/state.json"
        original = read_json(path)
        write_json(path, {**original, "unauthorized_field": True})
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            self.send_controller(plan_fields())
        write_json(path, original)
        metadata_path = self.session / "private/session_metadata.json"
        metadata = read_json(metadata_path)
        metadata["sources"]["kernel.py"] = "wrong-source-identity"
        metadata["source_set_sha256"] = digest(metadata["sources"])
        write_json(metadata_path, metadata)
        with self.assertRaisesRegex(ValueError, "source differs"):
            self.send_controller(plan_fields())
        replay = bridge.replay(self.session)
        self.assertFalse(replay["matched"])
        self.assertTrue(any("source differs" in value for value in replay["mismatches"]))

    def test_interrupted_publish_leaves_a_visible_incomplete_attempt(self):
        prepared, _ = self.send_controller(plan_fields())
        self.assertTrue(prepared["accepted"], prepared)
        with patch.object(bridge, "_publish", side_effect=OSError("interrupted publication fixture")):
            with self.assertRaisesRegex(OSError, "interrupted publication"):
                self.send_controller({"action": "advance", "steps": 1})
        attempt = self.session / "transcript/attempt-000001"
        self.assertTrue((attempt / "response.txt").is_file())
        self.assertFalse((attempt / "metadata.json").exists())
        before = read_json(self.session / "private/state.json")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.send_controller({"action": "advance", "steps": 1})
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        self.assertFalse(bridge.replay(self.session)["matched"])

    def test_writer_lock_refuses_simultaneous_mutation(self):
        request = read_json(self.session / "public/request.json")
        path = self.session / "responses/locked.json"
        write_json(path, {"packet_id": request["packet_id"], "rationale": "Lock fixture.", **plan_fields()})
        before = read_json(self.session / "private/state.json")
        with bridge._lock(self.session, exclusive=True):
            with self.assertRaisesRegex(ValueError, "busy"):
                bridge.controller(self.session, path)
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        self.assertEqual(list((self.session / "transcript").iterdir()), [])

    def test_wait_uses_only_actor_view_and_has_a_strict_bound(self):
        before = read_json(self.session / "private/state.json")
        with patch.object(bridge, "_load_runtime", side_effect=AssertionError("wait must not load private state")):
            controller = bridge.wait_for_turn(self.session, role="controller", timeout=0)
            partner = bridge.wait_for_turn(self.session, role="partner", timeout=0)
        self.assertEqual(controller["status"], "ready")
        self.assertEqual(partner["status"], "timeout")
        self.assertNotIn("request", partner)
        self.assertNotIn("summary", partner)
        for value in (-1, 20.1, True, float("inf"), float("nan"), 10 ** 1000, "20"):
            with self.assertRaises(ValueError):
                bridge.wait_for_turn(self.session, role="partner", timeout=value)
        self.assertEqual(read_json(self.session / "private/state.json"), before)
        with self.assertRaises(ValueError):
            bridge.wait_for_turn(self.session, role="evaluator", timeout=0)

    def test_ordinary_mode_keeps_same_external_reply_protocol(self):
        self.session = Path(self.temporary.name) / "ordinary"
        bridge.start(self.session, scenario="variety", mode="ordinary")
        prepared, _ = self.send_controller(plan_fields(mode="ordinary", move="close", message="It was nice meeting you. Enjoy the rest of the gathering."))
        self.assertTrue(prepared["accepted"], prepared)
        sent, _ = self.send_controller({"action": "advance", "steps": 1})
        self.assertTrue(sent["accepted"], sent)
        partner_context = json.dumps(read_json(self.session / "partner/request.json"))
        self.assertNotIn('"mode"', partner_context)
        self.assertNotIn("ordinary", partner_context)
        answer, _ = self.send_partner()
        self.assertTrue(answer["accepted"], answer)
        self.assertTrue(answer["done"])
        replay = bridge.replay(self.session)
        self.assertTrue(replay["matched"], replay)


if __name__ == "__main__":
    unittest.main()
