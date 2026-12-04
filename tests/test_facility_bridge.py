"""Synthetic interface tests, not an LLM controller or prospective experiment."""

from datetime import datetime, timedelta
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents.facility_bridge import (
    start, step, replay, command, read_json, write_json)


def fixture():
    start_time = datetime(2020, 1, 1)
    return [{"timestamp": (start_time + timedelta(hours=i)).isoformat(),
             "demand_kwh": .3 + (.2 if 8 <= i % 24 < 18 else 0),
             "source_value": 1000.0 + i}
            for i in range(528)]


class FacilityBridgeTests(unittest.TestCase):
    def assert_public(self, value, *, receipts_visible=False):
        if isinstance(value, dict):
            for key, item in value.items():
                self.assertNotIn("scenario", key)
                self.assertNotIn("true_delay", key)
                self.assertNotIn("true_execution", key)
                self.assertNotIn(key, {"trace", "source_value"})
                if not receipts_visible:
                    self.assertNotIn(key, {"ready_at", "delivered_at"})
                self.assert_public(item, receipts_visible=receipts_visible)
            self.assertFalse({"queue", "accepted", "receipts", "last_tick"}.issubset(value))
        elif isinstance(value, list):
            for item in value:
                self.assert_public(item, receipts_visible=receipts_visible)

    def submit(self, session, number, action, **fields):
        request = read_json(session / "public/request.json")
        path = session / "responses" / f"test-{number:03d}.json"
        raw = json.dumps({"packet_id": request["packet_id"], "action": action,
                          "rationale": "A synthetic interface verification decision.", **fields}, indent=3) + "\n"
        path.write_text(raw)
        result = step(session, path, provider="synthetic_interface_test")
        self.assertTrue(result["accepted"], result)
        return raw, result

    def test_raw_responses_projection_queued_plan_replacement_and_replay(self):
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary)
            initial = start(session, rows=fixture(), scenario="delay", start_origin=504,
                            hours=24, provider="synthetic_interface_test")
            self.assert_public(initial)
            before = read_json(session / "private/state.json")
            request = read_json(session / "public/request.json")
            invalid_responses = (
                '{"packet_id":"stale", "action":"advance", "hours":4}',
                '{"packet_id":' + json.dumps(request["packet_id"]) + ',"action":"advance","action":"advance","hours":4}',
                '{"packet_id":' + json.dumps(request["packet_id"]) + ',"action":"advance","hours":NaN}',
            )
            for number, raw in enumerate(invalid_responses):
                path = session / "responses" / f"invalid-{number:03d}.json"
                path.write_text(raw)
                returned = step(session, path, provider="synthetic_interface_test")
                self.assertFalse(returned["accepted"])
                self.assert_public(returned)
                self.assertEqual((session / "transcript" / f"attempt-{number:03d}" / "response.txt").read_text(), raw)
            after = read_json(session / "private/state.json")
            self.assertEqual(len(after["invalid_decisions"]), 3)
            self.assertEqual({k: v for k, v in before.items() if k != "invalid_decisions"},
                             {k: v for k, v in after.items() if k != "invalid_decisions"})

            number = 0
            for _ in range(2):
                raw, returned = self.submit(session, number, "advance", hours=4)
                number += 1
                self.assert_public(returned)
                for path in (session / "public").glob("*.json"):
                    self.assert_public(read_json(path))
            # The adapter change has occurred in this synthetic episode. It
            # remains outside ordinary telemetry until a charged inspection.
            self.assertEqual(read_json(session / "private/state.json")["clock"], 8)
            self.submit(session, number, "inspect_execution")
            number += 1
            inspection = read_json(session / "public/last_result.json")
            self.assertIn('"delivered_at"', json.dumps(inspection))
            for path in (session / "public").glob("*.json"):
                self.assert_public(read_json(path), receipts_visible=True)

            state = read_json(session / "private/state.json")
            retained_queue = state["adapter"]["queue"]
            self.assertTrue(retained_queue)
            clock_before = state["clock"]
            self.submit(session, number, "replan")
            number += 1
            replaced = read_json(session / "private/state.json")
            self.assertEqual(replaced["clock"], clock_before)
            self.assertEqual(replaced["adapter"]["queue"], retained_queue)

            while True:
                request = read_json(session / "public/request.json")
                if request["done"]:
                    break
                state = read_json(session / "private/state.json")
                remaining = state["stop"] - state["cursor"]
                raw, returned = self.submit(session, number, "advance", hours=min(4, remaining))
                number += 1
                self.assert_public(returned, receipts_visible=True)
            self.assertTrue(returned["done"])
            final_attempt = session / "transcript" / f"attempt-{number + 2:03d}"
            self.assertEqual((final_attempt / "response.txt").read_text(), raw)
            repeated = replay(session)
            self.assertTrue(repeated["matched"], repeated)
            self.assertEqual(repeated["accepted_decisions"], number)
            self.assertEqual(repeated["rejected_decisions"], 3)
            self.assertFalse(repeated["fresh_llm_inference"])

            # Final controller-facing files are part of the replay contract,
            # even when the saved private state itself has not changed.
            completed = read_json(session / "public/request.json")
            completed["done"] = False
            write_json(session / "public/request.json", completed)
            checked = replay(session)
            self.assertFalse(checked["matched"])
            self.assertIn("final_public_request", checked["mismatches"])

    def test_command_controller_uses_public_stdin_and_stops_repeated_invalids(self):
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary) / "complete"
            start(session, rows=fixture(), scenario="clean", start_origin=504, hours=24,
                  provider="synthetic_command_test")
            observed_requests = []

            def fake_controller(args, **kwargs):
                request = json.loads(kwargs["input"])
                self.assert_public(request)
                observed_requests.append(request["packet_id"])
                raw = json.dumps({"packet_id": request["packet_id"], "action": "advance",
                                  "hours": 4, "rationale": "Fixed advance for a synthetic bridge test."}).encode()
                return subprocess.CompletedProcess(args, 0, stdout=raw, stderr=b"")

            with patch("anticipatory_agents.facility_bridge.subprocess.run", side_effect=fake_controller):
                result = command(session, "synthetic-controller --unused-argument", provider="synthetic_command_test")
            self.assertTrue(result["done"])
            self.assertEqual(len(observed_requests), 6)
            self.assertEqual(len(set(observed_requests)), 6)
            self.assertTrue(replay(session)["matched"])

            rejected_session = Path(temporary) / "reject"
            start(rejected_session, rows=fixture(), scenario="clean", start_origin=504, hours=24,
                  provider="synthetic_invalid_test")
            failure = subprocess.CompletedProcess(["synthetic-controller"], 0, stdout=b"not valid JSON", stderr=b"")
            with patch("anticipatory_agents.facility_bridge.subprocess.run", return_value=failure):
                with self.assertRaisesRegex(RuntimeError, "repeatedly"):
                    command(rejected_session, "synthetic-controller", max_invalid=2)
            state = read_json(rejected_session / "private/state.json")
            self.assertEqual(state["clock"], 0)
            self.assertEqual(len(state["invalid_decisions"]), 2)
            self.assertTrue(replay(rejected_session)["matched"])

    def test_forecast_failure_after_observation_is_recoverable_and_replays_exactly(self):
        # This formula is at the allowed ceiling when historical demand is
        # constant. A new observation raises trend, invalidating its forecast.
        rows = fixture()
        for index, row in enumerate(rows):
            row["demand_kwh"] = .5 if index < 504 else 1.0
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary)
            start(session, rows=rows, scenario="clean", start_origin=504, hours=24,
                  provider="synthetic_forecast_failure_test")
            original = read_json(session / "private/state.json")
            initial_packet = read_json(session / "public/request.json")
            self.assertEqual(initial_packet["current_world_forecast_status"],
                             {"valid": True, "error": None})

            self.submit(session, 0, "revise_models", world_expression="20 * trend",
                        confidence="provisional", evidence_ids=["setup-000"])
            activated = read_json(session / "private/state.json")
            activated_packet = read_json(session / "public/request.json")
            self.assertEqual(activated_packet["current_world_forecast_status"],
                             {"valid": True, "error": None})
            self.assertEqual(activated_packet["current_world_forecast_kwh"], [20.0] * 24)
            self.assertNotEqual(activated["active_world_model_id"], original["active_world_model_id"])
            self.assertEqual(activated["plans"], original["plans"])

            _, returned = self.submit(session, 1, "advance", hours=1)
            self.assertIsNone(returned["error"])
            self.assertFalse(returned["done"])
            failed = read_json(session / "private/state.json")
            failed_packet = read_json(session / "public/request.json")
            self.assertEqual(failed_packet["hour"], 1)
            self.assertIsNone(failed_packet["current_world_forecast_kwh"])
            self.assertFalse(failed_packet["current_world_forecast_status"]["valid"])
            self.assertIsInstance(failed_packet["current_world_forecast_status"]["error"], str)
            self.assertTrue(failed_packet["current_world_forecast_status"]["error"])
            self.assertEqual(len(failed_packet["packet_id"]), 64)
            # Observation changes the physical state, but never repairs a
            # submitted formula or replaces the installed schedule itself.
            for key in ("world_models", "active_world_model_id", "world_belief",
                        "execution_models", "active_execution_model_id", "execution_belief",
                        "plans", "active_plan_id", "plan_used", "revision_used", "solver_calls"):
                self.assertEqual(failed[key], activated[key], key)
            for path in (session / "public").glob("*.json"):
                self.assert_public(read_json(path))

            rejected_raw = json.dumps({"packet_id": failed_packet["packet_id"],
                                       "action": "replan", "rationale": "Try the failing model explicitly."}) + "\n"
            rejected_path = session / "responses/invalid-forecast-replan.json"
            rejected_path.write_text(rejected_raw)
            rejected = step(session, rejected_path, provider="synthetic_forecast_failure_test")
            self.assertFalse(rejected["accepted"])
            self.assertIn("forecast", rejected["error"].lower())
            after_rejection = read_json(session / "private/state.json")
            self.assertEqual({k: v for k, v in after_rejection.items() if k != "invalid_decisions"},
                             {k: v for k, v in failed.items() if k != "invalid_decisions"})
            self.assertEqual(len(after_rejection["invalid_decisions"]), 1)
            self.assertEqual((session / "transcript/attempt-002/response.txt").read_text(), rejected_raw)
            self.assertEqual(read_json(session / "public/request.json"), failed_packet)
            partial_replay = replay(session)
            self.assertTrue(partial_replay["matched"], partial_replay)

            self.submit(session, 2, "revise_models", world_expression="mean7",
                        confidence="supported", evidence_ids=["observation-000"])
            corrected = read_json(session / "private/state.json")
            corrected_packet = read_json(session / "public/request.json")
            self.assertEqual(corrected["active_world_model_id"], original["active_world_model_id"])
            self.assertEqual(corrected["plans"], original["plans"])
            self.assertEqual(corrected["clock"], failed["clock"])
            self.assertEqual(corrected["adapter"], failed["adapter"])
            self.assertEqual(corrected_packet["current_world_forecast_status"],
                             {"valid": True, "error": None})
            self.assertEqual(len(corrected_packet["current_world_forecast_kwh"]), 23)

            self.submit(session, 3, "replan")
            replanned = read_json(session / "private/state.json")
            self.assertNotEqual(replanned["active_plan_id"], original["active_plan_id"])
            self.assertEqual(replanned["plans"][-1]["dependencies"]["world_model_id"],
                             corrected["active_world_model_id"])
            self.assertEqual(replanned["plans"][-1]["dependencies"]["observed_history_count"], 505)
            self.assertEqual(replanned["plans"][:-1], original["plans"])
            accepted = 4
            while True:
                request = read_json(session / "public/request.json")
                if request["done"]:
                    break
                _, returned = self.submit(session, accepted, "advance",
                                           hours=min(4, request["hours_remaining"]))
                accepted += 1
                self.assert_public(returned)
            self.assertTrue(returned["done"])
            repeated = replay(session)
            self.assertTrue(repeated["matched"], repeated)
            self.assertEqual(repeated["accepted_decisions"], accepted)
            self.assertEqual(repeated["rejected_decisions"], 1)
            self.assertFalse(repeated["fresh_llm_inference"])


if __name__ == "__main__":
    unittest.main()
