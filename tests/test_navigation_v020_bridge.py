"""Saved-session bridge checks for the two-model fork, before any live use."""
import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_twomodel_registration import register
from studies.navigation_v020_baselines import TwoModelProjector


def _config(recipe):
    return {"schema_version": 1, "domain": "navigation-twomodel", "scenario": {"name": "twomodel"},
            "agent": {"id": "navigator",
                      "budgets": {"diagnostics": 0, "model_revisions": 100, "plan_installations": 100}},
            "initialization": {"recipe": recipe, "run_prefix": True, "risk_required": False}}


class TwoModelBridgeTests(unittest.TestCase):
    def _run(self, recipe):
        register()
        with tempfile.TemporaryDirectory() as directory:
            session = Path(directory) / "opaque-session"
            bridge.start(session, config=_config(recipe), provider="deterministic_preflight")
            request = json.loads((session / "public/request.json").read_text())
            self.assertEqual((request["tick"], request["position"], request["energy"]), (46, [34, 6], 1000))
            policy, number = TwoModelProjector(), 0
            while not request["done"]:
                path = session / "responses" / f"{number}.json"
                path.write_text(json.dumps(policy.decide(request)))
                result = bridge.step(session, path, provider="deterministic_preflight")
                self.assertTrue(result["accepted"], result)
                request = json.loads((session / "public/request.json").read_text())
                number += 1
                self.assertLess(number, 12)
            replay = bridge.replay(session)
            self.assertTrue(replay["matched"], replay)
            self.assertFalse(replay["fresh_llm_inference"])
            return request, replay

    def test_registration_is_idempotent(self):
        register()
        register()

    def test_recorded_low_cost_session_reaches_the_goal_and_replays(self):
        request, replay = self._run({"cost_knowledge": "recorded", "rough_route": "upper", "rough_level": "low"})
        self.assertEqual((request["status"], request["energy"]), ("reached_goal", 280))
        self.assertEqual(replay["accepted_decisions"], 4)

    def test_untested_low_cost_session_probes_then_reaches_the_goal(self):
        request, replay = self._run({"cost_knowledge": "untested", "rough_route": "lower", "rough_level": "low"})
        self.assertEqual((request["status"], request["energy"]), ("reached_goal", 260))
        self.assertEqual(replay["accepted_decisions"], 5)

    def test_untested_high_cost_session_probes_then_stops_safely(self):
        request, replay = self._run({"cost_knowledge": "untested", "rough_route": "upper", "rough_level": "high"})
        self.assertEqual((request["status"], request["position"]), ("stopped", [34, 5]))
        self.assertEqual(replay["accepted_decisions"], 2)


if __name__ == "__main__":
    unittest.main()
