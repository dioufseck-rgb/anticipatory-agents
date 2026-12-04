"""Fourth-profile bridge and independent arithmetic corruption checks."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents import bridge
from anticipatory_agents.runtime import AgentRuntime, available_profiles
from anticipatory_agents.serialization import write_json
from anticipatory_agents.thermal_agent import summary
from anticipatory_agents.thermal_cases import get_case
from anticipatory_agents.thermal_experiments import run_control

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("thermal_arithmetic_audit", ROOT / "scripts/check_thermal_arithmetic.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class ThermalIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = run_control(get_case("both"), "adaptive_predictive")

    def test_fourth_profile_has_identical_public_initial_views(self):
        self.assertIn("thermal", available_profiles())
        runtime = AgentRuntime.from_config("thermal")
        states = [runtime.new_state(scenario=name) for name in ("clean", "loss", "heater", "both")]
        for view in ("packet", "organization", "public_episode"):
            values = [getattr(runtime, view)(state) for state in states]
            self.assertTrue(all(value == values[0] for value in values))
        self.assertEqual(runtime.summary(states[0])["steps"], 0)

    def test_shared_bridge_replays_diagnostic_adoption_and_replan(self):
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary) / "session"
            bridge.start(session, config="thermal", overrides={"scenario": "both"})
            for index, fields in enumerate((
                {"action": "test_heater"},
                {"action": "revise_models", "loss_rate": .05, "gain_c": 1.4,
                 "heat_state_c": .7, "confidence": "supported", "evidence_ids": ["diagnostic-000"]},
                {"action": "replan"}, {"action": "advance", "steps": 2},
            )):
                public = json.loads((session / "public/request.json").read_text())
                path = session / "responses" / f"{index}.json"
                write_json(path, {"packet_id": public["packet_id"], "rationale": "Bridge integration fixture.", **fields})
                self.assertTrue(bridge.step(session, path)["accepted"])
            replay = bridge.replay(session)
            self.assertTrue(replay["matched"], replay)
            self.assertEqual(replay["accepted_decisions"], 4)

    def test_independent_arithmetic_matches_and_detects_physical_corruption(self):
        good = audit.check_state(self.state, summary(self.state, evaluator=True))
        self.assertTrue(good["matched"], good["mismatches"])
        broken = copy.deepcopy(self.state)
        broken["observations"][9]["temperature_after_c"] += .1
        bad = audit.check_state(broken)
        self.assertFalse(bad["matched"])
        self.assertTrue(any("temperature_after_c" in row["field"] for row in bad["mismatches"]))

    def test_independent_arithmetic_detects_prediction_and_score_corruption(self):
        broken = copy.deepcopy(self.state)
        broken["expectations"][3]["estimated_heat_before_c"] += .2
        claimed = summary(self.state, evaluator=True)
        claimed["electricity_cost"] += 1
        bad = audit.check_state(broken, claimed)
        labels = [row["field"] for row in bad["mismatches"]]
        self.assertTrue(any("estimated_heat_before_c" in label for label in labels))
        self.assertIn("summary.electricity_cost", labels)


if __name__ == "__main__":
    unittest.main()
