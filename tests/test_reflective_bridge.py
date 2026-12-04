"""Protocol-boundary tests using an independent, tiny evaluator fixture.

The fixture intentionally avoids dependence on the experiment matrix.  These
tests check recording, rejection and replay, not controller quality.
"""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch

from anticipatory_agents.reflective_agent import canonical, digest
from anticipatory_agents.reflective_bridge import (
    read_json, replay_session, start_session, step_session, write_json,
)


class ReflectiveBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.counter = 0
        self.private_markers = ("PRIVATE_CASE_19ee", "PRIVATE_FAMILY_208b", "SECRET_TRIAL_6d8d")
        self.trial = {
            "trial_id": self.private_markers[2],
            "initial_unit_cost": 3,
            "initial_demand": 1,
            "initial_evidence": [],
            "case": {
                "case_id": self.private_markers[0], "family": self.private_markers[1],
                "horizon": 3, "initial_energy": 17,
                "unit_cost": [5, 5, 5], "demand": [1.5, 1.5, 1.5],
                "interaction": [2, 2, 2], "supply": [1, 1, 1],
            },
        }

    def _start(self):
        self.counter += 1
        session = self.root / f"session-{self.counter}"
        module = types.ModuleType("anticipatory_agents.reflective_experiments")
        module.make_trials = lambda: [copy.deepcopy(self.trial)]
        with patch.dict("sys.modules", {module.__name__: module}):
            result = start_session(session, self.trial["trial_id"], "test-agent",
                                   provider="test_controller")
        return session, result

    @staticmethod
    def _decision(packet, action="work"):
        return {
            "packet_id": packet["packet_id"], "action": action,
            "rationale": "Use the current working model and visible energy to choose an action.",
            "model_refs": copy.deepcopy(packet["model_refs"]),
            "self_assessment": {
                "held_models": list(packet["model_refs"].values()),
                "decision_dependencies": ["working_models.self_parameters.unit_cost", "observation.energy"],
                "possible_error": "The cost model may differ from the actual dynamics.",
            },
            "hypotheses": [],
        }

    def _submit(self, session, *, action="work", decision=None, raw=None):
        if raw is None:
            if decision is None:
                decision = self._decision(read_json(session / "public/request.json"), action)
            raw = (json.dumps(decision, indent=2) + "\n").encode()
        path = session / "responses/submission.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        result = step_session(session, path, provider="test_controller", actor="unit-test")
        return result, path

    def _assert_no_private_labels(self, value):
        encoded = value if isinstance(value, str) else json.dumps(value)
        for marker in self.private_markers:
            self.assertNotIn(marker, encoded)

    def test_start_refuses_overwrite_and_publishes_only_public_data(self):
        session, result = self._start()
        self._assert_no_private_labels(result)
        packet = read_json(session / "public/request.json")
        self.assertEqual(packet["packet_id"], result["packet_id"])
        unhashed = copy.deepcopy(packet)
        del unhashed["packet_id"]
        self.assertEqual(digest(unhashed), packet["packet_id"])
        for path in (session / "public").iterdir():
            self._assert_no_private_labels(path.read_text())
        private_state = read_json(session / "private/state.json")
        self.assertEqual(private_state["world"]["case"]["family"], self.private_markers[1])
        before = {str(path.relative_to(session)): path.read_bytes()
                  for path in session.rglob("*") if path.is_file()}
        module = types.ModuleType("anticipatory_agents.reflective_experiments")
        module.make_trials = lambda: [copy.deepcopy(self.trial)]
        with patch.dict("sys.modules", {module.__name__: module}), self.assertRaisesRegex(ValueError, "not empty"):
            start_session(session, self.trial["trial_id"], "different-agent")
        after = {str(path.relative_to(session)): path.read_bytes()
                 for path in session.rglob("*") if path.is_file()}
        self.assertEqual(before, after)

    def test_request_and_raw_response_are_recorded_byte_exactly_with_hashes(self):
        session, _ = self._start()
        packet_path = session / "public/request.json"
        request_bytes = packet_path.read_bytes()
        packet = read_json(packet_path)
        decision = self._decision(packet)
        # CRLF and non-ASCII content make accidental newline normalization or
        # encoding changes observable; raw provider output must remain intact.
        decision["rationale"] = "A measured decision — using my current model."
        raw = (" \r\n" + json.dumps(decision, indent=2, ensure_ascii=False).replace("\n", "\r\n")
               + "\r\n\t").encode("utf-8")
        result, _ = self._submit(session, raw=raw)
        self.assertTrue(result["accepted"])
        attempt = session / "transcript/attempt-000"
        self.assertEqual((attempt / "request.json").read_bytes(), request_bytes)
        self.assertEqual((attempt / "response.txt").read_bytes(), raw)
        meta = read_json(attempt / "metadata.json")
        self.assertEqual(meta["source"]["request_sha256"], digest(packet))
        self.assertEqual(meta["source"]["raw_response_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(read_json(attempt / "decision.json"), decision)
        self.assertEqual(meta["source"]["kind"], "test_controller")
        self.assertIsNone(meta["source"]["llm_tokens"])

    def test_rejected_decision_is_recorded_without_advancing_world_or_models(self):
        session, _ = self._start()
        before = read_json(session / "private/state.json")
        packet = read_json(session / "public/request.json")
        bad = self._decision(packet)
        bad["model_refs"]["self"] = "another-agent/self@1"
        raw = json.dumps(bad).encode()
        result, _ = self._submit(session, raw=raw)
        self.assertFalse(result["accepted"])
        after = read_json(session / "private/state.json")
        for field in ("world", "registry", "evidence", "events", "commitments"):
            self.assertEqual(after[field], before[field], field)
        self.assertEqual(len(after["attempts"]), 1)
        self.assertEqual(after["attempts"][0]["status"], "rejected")
        self.assertEqual(read_json(session / "public/request.json"), packet)
        self.assertEqual((session / "transcript/attempt-000/response.txt").read_bytes(), raw)
        self.assertFalse((session / "transcript/attempt-000/decision.json").exists())
        self.assertEqual(read_json(session / "public/episode.json")["summary"]["invalid_decisions"], 1)
        replay = replay_session(session)
        self.assertTrue(replay["matched"])
        self.assertEqual(replay["decisions_checked"], 0)
        self.assertEqual(replay["rejected_attempts_preserved"], 1)

    def test_malformed_then_valid_outputs_replay_exactly_without_silent_repair(self):
        session, _ = self._start()
        raw = b'{"action":"work",\nBROKEN JSON\n}\n'
        rejected, _ = self._submit(session, raw=raw)
        self.assertFalse(rejected["accepted"])
        accepted, _ = self._submit(session)
        self.assertTrue(accepted["accepted"])
        self.assertEqual((session / "transcript/attempt-000/response.txt").read_bytes(), raw)
        self.assertEqual(read_json(session / "transcript/attempt-000/metadata.json")["status"], "rejected")
        self.assertEqual(read_json(session / "transcript/attempt-001/metadata.json")["status"], "accepted")
        replay = replay_session(session)
        self.assertTrue(replay["matched"])
        self.assertEqual(replay["decisions_checked"], 1)
        self.assertEqual(replay["rejected_attempts_preserved"], 1)
        episode = read_json(session / "public/episode.json")
        self.assertEqual(replay["episode_sha256"], digest(episode))
        self.assertEqual(episode["summary"]["invalid_decisions"], 1)

    def test_stale_packet_is_rejected_even_when_model_versions_are_unchanged(self):
        session, _ = self._start()
        old_packet = read_json(session / "public/request.json")
        first, _ = self._submit(session)
        self.assertTrue(first["accepted"])
        before = read_json(session / "private/state.json")
        stale, _ = self._submit(session, decision=self._decision(old_packet))
        self.assertFalse(stale["accepted"])
        self.assertIn("packet_id", stale["error"])
        after = read_json(session / "private/state.json")
        self.assertEqual(before["world"], after["world"])
        self.assertEqual(before["registry"], after["registry"])
        self.assertEqual(before["events"], after["events"])
        accepted, _ = self._submit(session, action="charge")
        self.assertTrue(accepted["accepted"])
        self.assertTrue(replay_session(session)["matched"])

    def test_replay_rejects_tampered_request_response_or_parsed_decision(self):
        for target in ("request", "raw_response", "parsed_decision"):
            with self.subTest(target=target):
                session, _ = self._start()
                accepted, _ = self._submit(session)
                self.assertTrue(accepted["accepted"])
                directory = session / "transcript/attempt-000"
                if target == "request":
                    path = directory / "request.json"
                    value = read_json(path)
                    value["observation"]["energy"] += 1
                    write_json(path, value)
                elif target == "raw_response":
                    path = directory / "response.txt"
                    path.write_bytes(path.read_bytes() + b" ")
                else:
                    path = directory / "decision.json"
                    value = read_json(path)
                    value["action"] = "charge"
                    write_json(path, value)
                with self.assertRaises(ValueError):
                    replay_session(session)

    def test_completed_session_replays_and_does_not_publish_evaluator_labels(self):
        session, _ = self._start()
        for action in ("work", "charge", "work"):
            result, _ = self._submit(session, action=action)
            self.assertTrue(result["accepted"])
            self._assert_no_private_labels(result)
        self.assertTrue(result["done"])
        self.assertTrue((session / "private/evaluation.json").is_file())
        for path in (session / "public").iterdir():
            self._assert_no_private_labels(path.read_text())
        final_packet = read_json(session / "public/request.json")
        self.assertTrue(final_packet["done"])
        replay = replay_session(session)
        self.assertTrue(replay["matched"])
        self.assertEqual(replay["decisions_checked"], 3)
        self.assertEqual(replay["summary"], read_json(session / "public/episode.json")["summary"])
        self._assert_no_private_labels(replay)


if __name__ == "__main__":
    unittest.main()
