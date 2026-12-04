"""Offline compatibility check for the shared provider adapter and energy packet."""

import importlib.util
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from anticipatory_agents.energy_agent import new_state, packet, apply_decision
from anticipatory_agents.energy_data import load_trace


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("energy_example_adapter", ROOT / "examples/openai_controller.py")
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


class EnergyAdapterTests(unittest.TestCase):
    def test_real_energy_packet_is_compatible_without_private_state(self):
        state = new_state(load_trace(ROOT / "data/energy/trace.csv"), days=1, assessment_condition="stale")
        request_packet = packet(state)
        decision = {"packet_id": request_packet["packet_id"], "action": "operate",
                    "model_id": "model-001", "rationale": "Offline adapter compatibility fixture."}
        def respond(request, timeout):
            payload = json.loads(request.data)
            self.assertEqual(payload["input"][0]["content"], request_packet["instructions"])
            user_text = payload["input"][1]["content"]
            self.assertNotIn('"assessment_condition"', user_text)
            self.assertNotIn('"trace"', user_text)
            body = {"status":"completed", "output":[{"type":"message", "content":[{"type":"output_text", "text":json.dumps(decision)}]}]}
            return io.BytesIO(json.dumps(body).encode())
        with patch.dict(adapter.os.environ, {"OPENAI_API_KEY":"test-fixture","OPENAI_MODEL":"configured-model"}, clear=True), patch.object(adapter.urllib.request, "urlopen", side_effect=respond):
            returned = json.loads(adapter.generate(request_packet))
        next_state, _ = apply_decision(state, returned)
        self.assertEqual(next_state["cursor"], 528)


if __name__ == "__main__":
    unittest.main()
