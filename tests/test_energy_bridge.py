import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents.energy_bridge import start, step, replay, read_json, write_json


class EnergyBridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.session = Path(self.temp.name)/"session"
        start(self.session, days=1, assessment="stale")

    def tearDown(self):
        self.temp.cleanup()

    def response(self, action="operate", **fields):
        request = read_json(self.session/"public/request.json")
        decision = {"packet_id": request["packet_id"], "action": action,
                    "rationale": "Exercise the public interface.", **fields}
        path = self.session/"responses/input.json"
        raw = (json.dumps(decision, indent=2).replace("\n", "\r\n") + "\r\n").encode()
        path.write_bytes(raw)
        return path, raw

    def test_exact_raw_bytes_and_replay(self):
        path, raw = self.response(model_id="model-001")
        result = step(self.session, path)
        self.assertTrue(result["done"])
        self.assertEqual(raw, (self.session/"transcript/attempt-000/response.txt").read_bytes())
        self.assertTrue(replay(self.session)["matched"])

    def test_invalid_response_preserved_without_advancing(self):
        path = self.session/"responses/bad.json"; path.write_bytes(b"not json")
        result = step(self.session, path)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["summary"]["hours"], 0)
        self.assertTrue(replay(self.session)["matched"])

    def test_tampered_request_detected(self):
        path, _ = self.response(model_id="model-001")
        step(self.session, path)
        recorded = self.session/"transcript/attempt-000/request.json"
        request = read_json(recorded); request["battery_soc_kwh"] = 99
        write_json(recorded, request)
        self.assertFalse(replay(self.session)["matched"])

    def test_all_public_files_and_step_output_omit_private_truth(self):
        path, _ = self.response("audit")
        output = step(self.session, path)
        texts = [json.dumps(output)] + [p.read_text() for p in (self.session/"public").glob("*.json")]
        for text in texts:
            for key in ('"final_assessment_grounded"', '"unsupported_assessment_days"', '"assessment_condition"'):
                self.assertNotIn(key, text)
        self.assertFalse(read_json(self.session/"private/evaluation.json")["final_assessment_grounded"])

    def test_existing_session_is_not_overwritten(self):
        before = (self.session/"private/initial_state.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "already exists"):
            start(self.session)
        self.assertEqual(before, (self.session/"private/initial_state.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
