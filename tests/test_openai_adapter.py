"""Offline checks for provider response handling; no live API calls."""
import importlib.util
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("example_openai_controller", Path(__file__).parents[1] / "examples" / "openai_controller.py")
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)


class AdapterTests(unittest.TestCase):
    def test_extracts_message_text_and_rejects_incomplete_or_refused_response(self):
        raw = '{"action":"work"}'
        response = {"status":"completed", "output":[{"type":"reasoning"}, {"type":"message","content":[{"type":"output_text","text":raw}]}]}
        self.assertEqual(adapter.extract_decision(response), raw)
        for bad in ({"status":"incomplete","output":response["output"]},
                    {"status":"completed","output":[{"type":"message","content":[{"type":"refusal"}]}]}):
            with self.assertRaises(ValueError):
                adapter.extract_decision(bad)

    def test_missing_configuration_does_not_call_network(self):
        with patch.dict(adapter.os.environ, {}, clear=True), patch.object(adapter.urllib.request, "urlopen") as request:
            with self.assertRaises(ValueError):
                adapter.generate({"instructions":"JSON"})
            request.assert_not_called()

    def test_http_adapter_sends_only_public_packet_and_keeps_key_out_of_payload(self):
        body = {"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":'{"action":"work"}'}]}]}
        def respond(request, timeout):
            payload = json.loads(request.data)
            self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
            self.assertFalse(payload["store"])
            self.assertEqual(payload["text"]["format"], {"type":"json_object"})
            self.assertNotIn("example-not-a-secret", request.data.decode())
            self.assertEqual(timeout,55)
            return io.BytesIO(json.dumps(body).encode())
        with patch.dict(adapter.os.environ, {"OPENAI_API_KEY":"example-not-a-secret","OPENAI_MODEL":"configured-model"}, clear=True), patch.object(adapter.urllib.request,"urlopen", side_effect=respond):
            self.assertEqual(json.loads(adapter.generate({"instructions":"Return JSON","observation":{"energy":17}})), {"action":"work"})


if __name__ == "__main__":
    unittest.main()
