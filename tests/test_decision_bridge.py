import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents.decision_bridge import start, step, replay, read_json, write_json
from test_decision_agent import fixture


class DecisionBridgeTests(unittest.TestCase):
    def test_raw_decisions_public_projection_rejections_and_exact_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            session = Path(directory)
            start(session, rows=fixture(), days=1, start_origin=504, provider="test")
            request = read_json(session / "public/request.json")
            invalid = session / "responses/invalid.json"
            invalid.write_text('{"packet_id":"stale", "action":"operate"}')
            self.assertFalse(step(session, invalid)["accepted"])
            self.assertEqual(request, read_json(session / "public/request.json"))
            analyze = session / "responses/analyze.json"
            write_json(analyze, {"packet_id": request["packet_id"], "action": "analyze",
                "expression": "mean7", "rationale": "Compare against the same elapsed days."})
            response = step(session, analyze)
            self.assertTrue(response["accepted"])
            for path in (session / "public").glob("*.json"):
                value = path.read_text()
                self.assertNotIn('"operational"', value)
                self.assertNotIn('"adjusted_objective_delta"', value)
                self.assertNotIn('"final_assessment_grounded"', value)
            request = read_json(session / "public/request.json")
            operate = session / "responses/operate.json"
            raw = json.dumps({"packet_id": request["packet_id"], "action": "operate",
                "model_id": "model-000", "rationale": "Deploy the inspected candidate."}, indent=3) + "\n"
            operate.write_text(raw)
            output = step(session, operate)
            self.assertTrue(output["done"])
            self.assertNotIn("final_assessment_grounded", output["summary"])
            self.assertEqual((session / "transcript/attempt-002/response.txt").read_text(), raw)
            repeated = replay(session)
            self.assertTrue(repeated["matched"], repeated)
            self.assertEqual(repeated["accepted_decisions"], 2)
            self.assertEqual(repeated["rejected_decisions"], 1)
            self.assertFalse(repeated["fresh_llm_inference"])


if __name__ == "__main__":
    unittest.main()
