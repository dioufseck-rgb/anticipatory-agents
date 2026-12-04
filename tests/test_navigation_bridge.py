"""Synthetic interface verification, not an LLM run or benchmark experiment."""

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from anticipatory_agents.navigation_bridge import (
    command, read_json, replay, start, step, write_json)


def fixture(*, scenario="clean", goal=None, horizon=24):
    return {
        "id": "synthetic-bridge-private-case",
        "layout": "synthetic-bridge-private-layout",
        "scenario": scenario,
        "grid": ["#########", "#.......#", "#.#####.#", "#.......#", "#########"],
        "start": [1, 1], "goal": [7, 1] if goal is None else goal,
        "door_cell": [4, 1], "change_tick": 2, "horizon": horizon,
    }


class NavigationBridgeTests(unittest.TestCase):
    def assert_public(self, value):
        private_keys = {
            "case", "case_id", "scenario", "layout", "door_cell", "change_tick",
            "physical_history", "attempted_direction", "attempted_target",
            "actual_rotation", "actual_grid", "true_rotation", "true_map",
            "final_map_wrong_cells", "final_execution_model_correct",
            "outcome_predictions", "prediction_check_statuses",
        }
        if isinstance(value, dict):
            for key, item in value.items():
                self.assertNotIn(key, private_keys)
                self.assert_public(item)
        elif isinstance(value, list):
            for item in value:
                self.assert_public(item)
        elif isinstance(value, str):
            self.assertNotIn("synthetic-bridge-private-case", value)
            self.assertNotIn("synthetic-bridge-private-layout", value)

    def assert_public_files(self, session):
        for path in (session / "public").glob("*.json"):
            with self.subTest(public_file=path.name):
                self.assert_public(read_json(path))
        state = read_json(session / "private/state.json")
        self.assertEqual(read_json(session / "public/observations.json"), state["observations"])

    def submit(self, session, action, **fields):
        request = read_json(session / "public/request.json")
        number = len(list((session / "transcript").glob("attempt-*")))
        response = session / "responses" / f"test-{number:03d}.json"
        raw = (json.dumps({"packet_id": request["packet_id"], "action": action,
                           "rationale": "A synthetic bridge verification decision.", **fields},
                          indent=3) + "\r\n").encode("utf-8")
        response.write_bytes(raw)
        result = step(session, response, provider="synthetic_interface_test")
        self.assertTrue(result["accepted"], result)
        self.assertEqual((session / "transcript" / f"attempt-{number:03d}" / "response.txt").read_bytes(), raw)
        self.assert_public(result)
        self.assert_public_files(session)
        return result

    def finish_by_advancing(self, session):
        # Bounded by the synthetic fixture's time limit, even if a route fails.
        for _ in range(read_json(session / "private/state.json")["horizon"]):
            if read_json(session / "public/request.json")["done"]:
                return
            self.submit(session, "advance", steps=4)
        self.fail("clock did not finish within the declared time limit")

    def test_raw_bytes_strict_rejections_diagnostics_route_persistence_and_replay(self):
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary)
            initial = start(session, case=fixture(scenario="rotation"),
                            provider="synthetic_interface_test")
            self.assert_public(initial)
            before = read_json(session / "private/state.json")
            request = read_json(session / "public/request.json")
            prefix = '{"packet_id":' + json.dumps(request["packet_id"])
            invalid_responses = [
                b'{"packet_id":"stale","action":"advance","steps":1,"rationale":"stale"}\r\n',
                (prefix + ',"action":"advance","action":"advance","steps":1,"rationale":"duplicate"}').encode(),
                (prefix + ',"action":"advance","steps":NaN,"rationale":"nan"}').encode(),
                (prefix + ',"action":"advance","steps":Infinity,"rationale":"infinity"}').encode(),
                (prefix + ',"action":"advance","steps":1e999,"rationale":"overflow"}').encode(),
                b'\xff\xfe{"action":"advance"}\r\n',
                (prefix + ',"action":"revise_models","confidence":"provisional",'
                 '"evidence_ids":[],"map_changes":[{"x":4,"y":1,"blocked":true}],'
                 '"quarter_turns":true,"rationale":"invalid execution edit after map edit"}').encode(),
            ]
            for number, raw in enumerate(invalid_responses):
                response = session / "responses" / f"invalid-{number:03d}.json"
                response.write_bytes(raw)
                result = step(session, response, provider="synthetic_interface_test")
                self.assertFalse(result["accepted"], result)
                attempt = session / "transcript" / f"attempt-{number:03d}"
                self.assertEqual((attempt / "response.txt").read_bytes(), raw)
                self.assertEqual(read_json(attempt / "metadata.json")["response_sha256"],
                                 hashlib.sha256(raw).hexdigest())
                self.assertFalse((attempt / "decision.json").exists())
                after = read_json(session / "private/state.json")
                self.assertEqual(len(after["invalid_decisions"]), number + 1)
                self.assertEqual({k: v for k, v in before.items() if k != "invalid_decisions"},
                                 {k: v for k, v in after.items() if k != "invalid_decisions"})
                self.assertEqual(read_json(session / "public/request.json"), request)
                self.assert_public_files(session)

            self.submit(session, "advance", steps=1)
            moved = read_json(session / "private/state.json")
            self.assertEqual((moved["clock"], moved["position"], moved["route_cursor"]), (1, [2, 1], 1))
            self.submit(session, "scan_map")
            scanned = read_json(session / "private/state.json")
            self.assertEqual((scanned["clock"], scanned["position"], scanned["route_cursor"]), (2, [2, 1], 1))
            self.assertEqual(scanned["plans"], moved["plans"])
            self.assertEqual(scanned["map_models"], moved["map_models"])
            self.submit(session, "probe_move", command="S")
            probed = read_json(session / "private/state.json")
            self.assertEqual((probed["clock"], probed["position"], probed["route_cursor"]), (3, [1, 1], 1))
            self.assertEqual(probed["diagnostic_used"], 2)
            self.assertEqual(probed["plans"], moved["plans"])
            self.assertEqual(probed["execution_models"], moved["execution_models"])

            self.submit(session, "revise_models", quarter_turns=1,
                        map_changes=[{"x": 4, "y": 1, "blocked": True}],
                        confidence="provisional", evidence_ids=[])
            revised = read_json(session / "private/state.json")
            self.assertNotEqual(revised["active_map_model_id"], probed["active_map_model_id"])
            self.assertNotEqual(revised["active_execution_model_id"], probed["active_execution_model_id"])
            for key in ("plans", "active_plan_id", "route_cursor", "clock", "position", "physical_history"):
                self.assertEqual(revised[key], probed[key], key)
            self.submit(session, "replan")
            replanned = read_json(session / "private/state.json")
            self.assertEqual(replanned["clock"], 3)
            self.assertEqual(replanned["position"], [1, 1])
            self.assertEqual(replanned["route_cursor"], 0)
            self.assertEqual(replanned["plans"][:-1], probed["plans"])
            self.assertNotEqual(replanned["active_plan_id"], probed["active_plan_id"])
            self.assertEqual(replanned["plans"][-1]["dependencies"]["quarter_turns"], 1)
            self.assertNotIn([4, 1], replanned["plans"][-1]["world_path"])
            self.finish_by_advancing(session)
            final = read_json(session / "private/state.json")
            self.assertTrue(final["success"])
            repeated = replay(session)
            self.assertTrue(repeated["matched"], repeated)
            self.assertEqual(repeated["accepted_decisions"], final["decision_index"])
            self.assertEqual(repeated["rejected_decisions"], len(invalid_responses))
            self.assertFalse(repeated["fresh_llm_inference"])
            metadata = read_json(session / "private/session_metadata.json")
            self.assertEqual(metadata["scenario"], "rotation")
            self.assertEqual(metadata["layout"], fixture()["layout"])
            self.assertFalse(metadata["is_security_sandbox"])
            self.assertFalse(metadata["pure_inference_latency_measured"])
            self.assertFalse(metadata["token_usage_measured"])

    def test_empty_route_idles_and_can_be_repaired_without_ending_episode(self):
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary)
            start(session, case=fixture())
            self.submit(session, "revise_models", map_changes=[{"x": 7, "y": 1, "blocked": True}],
                        confidence="provisional", evidence_ids=[])
            self.submit(session, "replan")
            request = read_json(session / "public/request.json")
            self.assertFalse(request["done"])
            self.assertEqual(request["installed_route"]["status"], "inconsistent_map")
            self.assertTrue(request["installed_route"]["exhausted"])
            self.submit(session, "advance", steps=2)
            idle = read_json(session / "private/state.json")
            self.assertEqual((idle["clock"], idle["position"], idle["route_cursor"]), (2, [1, 1], 0))
            self.assertEqual([o["source"] for o in idle["observations"]], ["route_exhausted"] * 2)
            self.assertFalse(read_json(session / "public/request.json")["done"])
            self.assertTrue(replay(session)["matched"])
            self.submit(session, "scan_map")
            scanned = read_json(session / "private/state.json")
            self.assertEqual(scanned["map_models"], idle["map_models"])
            self.assertEqual(scanned["plans"], idle["plans"])
            self.submit(session, "revise_models", map_changes=[{"x": 7, "y": 1, "blocked": False}],
                        confidence="provisional", evidence_ids=[])
            revised = read_json(session / "private/state.json")
            self.assertEqual(revised["plans"], idle["plans"])
            self.assertEqual(revised["route_cursor"], 0)
            self.submit(session, "replan")
            self.finish_by_advancing(session)
            final = read_json(session / "private/state.json")
            self.assertTrue(final["success"])
            self.assertEqual(final["clock"], 9)
            self.assertTrue(replay(session)["matched"])

    def test_goal_stops_batch_and_horizon_stops_an_unfinished_route(self):
        with tempfile.TemporaryDirectory() as temporary:
            reached = Path(temporary) / "reached"
            start(reached, case=fixture(goal=[3, 1], horizon=8))
            returned = self.submit(reached, "advance", steps=4)
            final = read_json(reached / "private/state.json")
            self.assertTrue(returned["done"])
            self.assertTrue(final["success"])
            self.assertEqual(final["clock"], 2)
            self.assertEqual(len(final["observations"]), 2)
            self.assertEqual(final["route_cursor"], 2)
            response = next((reached / "responses").glob("test-*"))
            with self.assertRaisesRegex(ValueError, "ended"):
                step(reached, response)
            self.assertTrue(replay(reached)["matched"])

            timed_out = Path(temporary) / "timed-out"
            start(timed_out, case=fixture(horizon=3))
            returned = self.submit(timed_out, "advance", steps=4)
            final = read_json(timed_out / "private/state.json")
            self.assertTrue(returned["done"])
            self.assertFalse(final["success"])
            self.assertEqual(final["clock"], 3)
            self.assertEqual(final["route_cursor"], 3)
            self.assertLess(final["route_cursor"], len(final["plans"][-1]["commands"]))
            self.assertTrue(replay(timed_out)["matched"])

    def test_replay_checks_transcripts_public_files_private_state_and_evaluation(self):
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary)
            start(session, case=fixture(goal=[3, 1], horizon=8))
            self.submit(session, "advance", steps=4)
            self.assertTrue(replay(session)["matched"])
            attempt = session / "transcript/attempt-000"
            changes = [
                (attempt / "request.json", "attempt-000:request", lambda v: v.update(position=[2, 1])),
                (attempt / "decision.json", "attempt-000:decision", lambda v: v.update(steps=1)),
                (attempt / "result.json", "attempt-000:result", lambda v: v.update(accepted=False)),
                (attempt / "metadata.json", "attempt-000:accepted_metadata", lambda v: v.update(accepted=False)),
                (session / "public/request.json", "final_public_request", lambda v: v.update(done=False)),
                (session / "public/episode.json", "final_public_episode", lambda v: v.update(agent_id="tampered")),
                (session / "public/observations.json", "final_public_observations", lambda v: v.pop()),
                (session / "public/last_result.json", "final_public_result", lambda v: v.update(accepted=False)),
                (session / "private/state.json", "final_private_state", lambda v: v.update(position=[1, 1])),
                (session / "private/evaluation.json", "final_private_evaluation", lambda v: v.update(success=False)),
            ]
            for path, expected, modify in changes:
                with self.subTest(file=str(path.relative_to(session))):
                    original = path.read_bytes()
                    value = copy.deepcopy(read_json(path))
                    modify(value)
                    write_json(path, value)
                    try:
                        checked = replay(session)
                        self.assertFalse(checked["matched"])
                        self.assertIn(expected, checked["mismatches"])
                    finally:
                        path.write_bytes(original)
            raw_path = attempt / "response.txt"
            original = raw_path.read_bytes()
            raw_path.write_bytes(original + b"\n")
            checked = replay(session)
            self.assertIn("attempt-000:response_hash", checked["mismatches"])
            raw_path.write_bytes(original)
            self.assertTrue(replay(session)["matched"])

    def test_scripted_command_interface_uses_public_stdin_and_limits_invalid_retries(self):
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary) / "complete"
            start(session, case=fixture(), provider="synthetic_command_test")
            observed_requests = []

            def fixed_interface_controller(args, **kwargs):
                self.assertEqual(args, ["synthetic-controller", "--unused-argument"])
                request = json.loads(kwargs["input"])
                self.assert_public(request)
                observed_requests.append(request["packet_id"])
                raw = json.dumps({"packet_id": request["packet_id"], "action": "advance",
                                  "steps": 4, "rationale": "Fixed synthetic bridge test action."}).encode()
                return subprocess.CompletedProcess(args, 0, stdout=raw, stderr=b"")

            with patch("anticipatory_agents.navigation_bridge.subprocess.run", side_effect=fixed_interface_controller):
                result = command(session, "synthetic-controller --unused-argument", provider="synthetic_command_test")
            self.assertTrue(result["done"])
            self.assertTrue(result["summary"]["success"])
            self.assertEqual(result["summary"]["elapsed_ticks"], 6)
            self.assertEqual(len(observed_requests), 2)
            self.assertEqual(len(set(observed_requests)), 2)
            self.assertTrue(replay(session)["matched"])

            rejected = Path(temporary) / "rejected"
            start(rejected, case=fixture(), provider="synthetic_invalid_test")
            failure = subprocess.CompletedProcess(["synthetic-controller"], 0,
                                                  stdout=b"not valid JSON\r\n", stderr=b"")
            with patch("anticipatory_agents.navigation_bridge.subprocess.run", return_value=failure):
                with self.assertRaisesRegex(RuntimeError, "repeatedly"):
                    command(rejected, "synthetic-controller", max_invalid=2)
            state = read_json(rejected / "private/state.json")
            self.assertEqual(state["clock"], 0)
            self.assertEqual(len(state["invalid_decisions"]), 2)
            self.assertEqual(state["decision_index"], 0)
            self.assertTrue(replay(rejected)["matched"])


if __name__ == "__main__":
    unittest.main()
