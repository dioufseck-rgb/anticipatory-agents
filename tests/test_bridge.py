"""Cross-domain session tests for the V0.9 configured bridge.

These use actual domain runtimes and a tiny external process. They are protocol
and preservation checks, not fresh LLM experiments or policy evaluations.
"""

from datetime import datetime, timedelta
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents.bridge import (
    PROTOCOL, command, inspect, read_json, replay, start, step, write_json,
)
from anticipatory_agents.runtime import AgentRuntime


def contact_case():
    return {
        "id": "private-contact-case-sentinel", "scenario": "clean",
        "grid": ["..."], "heights_mm": [[0, 0, 0]],
        "start": [0, 0], "goal": [2, 0], "terrain_cells": [],
        "terrain_offset_mm": 0, "body_change_move_index": 0,
        "body_bias_mm": 0, "horizon_ms": 800,
    }


def navigation_case():
    return {
        "id": "private-navigation-case-sentinel", "layout": "private-layout-sentinel",
        "scenario": "clean", "grid": ["..."], "start": [0, 0],
        "goal": [2, 0], "door_cell": [1, 0], "change_tick": 1, "horizon": 4,
    }


def energy_rows():
    beginning = datetime(2020, 1, 1)
    return [{"timestamp": (beginning + timedelta(hours=index)).isoformat(),
             "demand_kwh": .3, "source_value": 8000 + index}
            for index in range(528)]


class ConfiguredBridgeTests(unittest.TestCase):
    def assert_public(self, value):
        forbidden = {
            "case", "case_id", "scenario", "layout", "door_cell", "change_tick",
            "physical_history", "attempted_direction", "attempted_target",
            "actual_rotation", "actual_grid", "true_rotation", "true_map",
            "trace", "source_value", "true_delay", "initialization_overrides",
            "body_change_move_index", "body_bias_mm", "terrain_cells", "terrain_offset_mm",
        }
        if isinstance(value, dict):
            self.assertFalse(forbidden.intersection(value), forbidden.intersection(value))
            for item in value.values():
                self.assert_public(item)
        elif isinstance(value, list):
            for item in value:
                self.assert_public(item)
        elif isinstance(value, str):
            for marker in ("private-contact-case-sentinel", "private-navigation-case-sentinel",
                           "private-layout-sentinel"):
                self.assertNotIn(marker, value)

    def assert_public_files(self, session):
        for path in (session / "public").glob("*.json"):
            with self.subTest(public_file=path.name):
                self.assert_public(read_json(path))

    def submit(self, session, action, **fields):
        request = read_json(session / "public/request.json")
        response = session / "responses/decision.json"
        write_json(response, {"packet_id": request["packet_id"], "action": action,
                              "rationale": "Synthetic bridge verification.", **fields})
        result = step(session, response, provider="bridge-test")
        self.assertTrue(result["accepted"], result)
        return result

    def test_all_profiles_share_session_lifecycle_and_exact_replay(self):
        cases = (
            ("energy", {"rows": energy_rows(), "start_origin": 504, "hours": 2}, {"hours": 1}),
            ("navigation", {"case": navigation_case()}, {"steps": 1}),
            ("contact", {"case": contact_case()}, {"steps": 1}),
        )
        with tempfile.TemporaryDirectory() as folder:
            for profile, overrides, advance in cases:
                with self.subTest(profile=profile):
                    session = Path(folder) / profile
                    created = start(session, config=profile, overrides=overrides)
                    self.assertEqual(created["domain"], profile)
                    self.assertFalse(created["done"])
                    self.assert_public(created)
                    self.assert_public_files(session)
                    self.assert_public(inspect(session))
                    metadata = read_json(session / "private/session_metadata.json")
                    self.assertEqual(metadata["protocol"], PROTOCOL)
                    self.assertEqual(metadata["initialization_overrides"], overrides)
                    self.assertTrue(replay(session)["matched"])
                    # A rejection is retained while the world and accepted
                    # decision index remain unchanged.
                    before = read_json(session / "private/state.json")
                    response = session / "responses/rejected.json"
                    response.write_bytes(b'{"packet_id":"stale","action":"advance"}')
                    self.assertFalse(step(session, response)["accepted"])
                    after = read_json(session / "private/state.json")
                    self.assertEqual({k: v for k, v in before.items() if k != "invalid_decisions"},
                                     {k: v for k, v in after.items() if k != "invalid_decisions"})
                    self.submit(session, "advance", **advance)
                    finished = self.submit(session, "advance", **advance)
                    self.assertTrue(finished["done"])
                    self.assert_public_files(session)
                    self.assert_public(inspect(session))
                    checked = replay(session)
                    self.assertTrue(checked["matched"], checked)
                    self.assertEqual((checked["accepted_decisions"], checked["rejected_decisions"]), (2, 1))
                    self.assertFalse(checked["fresh_llm_inference"])

    def test_strict_json_and_invalid_utf8_are_retained_without_action(self):
        raw_values = (b'{"action":"advance","action":"replan"}',
                      b'{"steps":NaN}', b'{"steps":Infinity}',
                      b'{"steps":1e999}', b'\xff\xfe{}', b'[]')
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "session"
            start(session, config="contact", overrides={"case": contact_case()})
            before = read_json(session / "private/state.json")
            response = session / "responses/rejected.json"
            for index, raw in enumerate(raw_values):
                response.write_bytes(raw)
                rejected = step(session, response)
                self.assertFalse(rejected["accepted"], rejected)
                attempt = session / "transcript" / f"attempt-{index:06d}"
                self.assertEqual((attempt / "response.txt").read_bytes(), raw)
                self.assertFalse((attempt / "decision.json").exists())
            after = read_json(session / "private/state.json")
            self.assertEqual({k: v for k, v in before.items() if k != "invalid_decisions"},
                             {k: v for k, v in after.items() if k != "invalid_decisions"})
            self.assertEqual(len(after["invalid_decisions"]), len(raw_values))
            checked = replay(session)
            self.assertTrue(checked["matched"], checked)

    def test_saved_configuration_survives_deletion_of_original_file(self):
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder) / "custom.json"
            write_json(profile, AgentRuntime.from_config("contact").config)
            session = Path(folder) / "session"
            start(session, config=profile, overrides={"case": contact_case()})
            profile.unlink()
            self.submit(session, "advance", steps=2)
            self.assertTrue(replay(session)["matched"])
            with self.assertRaisesRegex(ValueError, "already exists"):
                start(session)

    def test_replay_detects_state_public_projection_and_transcript_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "session"
            start(session, config="contact", overrides={"case": contact_case()})
            self.submit(session, "advance", steps=1)
            changes = (
                ("private/state.json", "clock_ms", 999),
                ("public/organization.json", "tampered", True),
                ("public/observations.json", None, []),
                ("transcript/attempt-000000/request.json", "position", [99, 99]),
                ("transcript/attempt-000000/metadata.json", "post_state_sha256", "altered"),
            )
            for relative, key, value in changes:
                with self.subTest(relative=relative):
                    path = session / relative
                    original = path.read_bytes()
                    changed = read_json(path)
                    if key is None:
                        changed = value
                    else:
                        changed[key] = value
                    write_json(path, changed)
                    self.assertFalse(replay(session)["matched"])
                    path.write_bytes(original)
                    self.assertTrue(replay(session)["matched"])

    def test_configuration_change_is_rejected_before_another_transition(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "session"
            start(session, config="contact", overrides={"case": contact_case()})
            configuration = read_json(session / "private/config.json")
            configuration["agent"]["id"] = "unexpected-replacement"
            write_json(session / "private/config.json", configuration)
            self.assertFalse(replay(session)["matched"])
            response = session / "responses/decision.json"
            write_json(response, {"action": "advance"})
            with self.assertRaisesRegex(ValueError, "configuration"):
                step(session, response)
            self.assertEqual(read_json(session / "private/state.json")["clock_ms"], 0)

    def test_interrupted_or_modified_checkpoint_cannot_silently_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "session"
            start(session, config="contact", overrides={"case": contact_case()})
            initial = read_json(session / "private/state.json")
            self.submit(session, "advance", steps=1)
            # An interrupted state replacement would leave the old state
            # alongside a completed transcript for a newer state.
            write_json(session / "private/state.json", initial)
            response = session / "responses/decision.json"
            write_json(response, {"packet_id": read_json(session / "public/request.json")["packet_id"],
                                  "action": "advance", "steps": 1,
                                  "rationale": "Attempt to resume an inconsistent session."})
            with self.assertRaisesRegex(ValueError, "checkpoint"):
                step(session, response)
            self.assertEqual(len(list((session / "transcript").glob("attempt-*"))), 1)
            self.assertFalse(replay(session)["matched"])

    def test_actual_external_process_consumes_only_public_json(self):
        controller = (
            "import json,sys; p=json.load(sys.stdin); "
            "assert 'scenario' not in p and 'case' not in p and 'config' not in p; "
            "print(json.dumps({'packet_id':p['packet_id'],'action':'advance',"
            "'rationale':'Synthetic external process.','steps':1}))"
        )
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "session"
            start(session, config="contact", overrides={"case": contact_case()})
            result = command(session, shlex.join([sys.executable, "-c", controller]))
            self.assertTrue(result["done"])
            self.assertTrue(result["summary"]["success"])
            checked = replay(session)
            self.assertTrue(checked["matched"], checked)
            self.assertEqual(checked["accepted_decisions"], 2)

    def test_external_process_invalid_limit_retains_replayable_session(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "session"
            start(session, config="contact", overrides={"case": contact_case()})
            failure = subprocess.CompletedProcess(["test-controller"], 0, stdout=b"not-json", stderr=b"")
            with patch("anticipatory_agents.bridge.subprocess.run", return_value=failure) as execute:
                with self.assertRaisesRegex(RuntimeError, "repeatedly"):
                    command(session, "test-controller", max_invalid=2)
            self.assertEqual(execute.call_count, 2)
            for call in execute.call_args_list:
                self.assert_public(json.loads(call.kwargs["input"]))
            self.assertEqual(read_json(session / "private/state.json")["clock_ms"], 0)
            self.assertTrue(replay(session)["matched"])

    def test_failed_json_serialization_does_not_replace_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "value.json"
            write_json(path, {"valid": 1})
            original = path.read_bytes()
            with self.assertRaises(ValueError):
                write_json(path, {"invalid": float("nan")})
            self.assertEqual(path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
