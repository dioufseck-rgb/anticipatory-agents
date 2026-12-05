"""Synthetic harness checks, separate from retained live controller runs."""
import tempfile
import unittest
from pathlib import Path

from studies.langgraph_more_transitions import Environment, advance, prepare, read, write


class MoreTransitionsChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "synthetic"
        prepare(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def reply(self, case, **fields):
        trial = self.root / case
        packet = read(trial / "packet.json")
        response = {"request_sha256": packet["request_sha256"], "reason": "synthetic", **fields}
        write(trial / "synthetic_response.json", response)
        return advance(self.root, case, trial / "synthetic_response.json")

    def test_timing_projection_is_pure_and_actual_execution_is_once(self):
        for name, action, completion in [("case_a", "COOL_NORMAL", 5), ("case_b", "COOL_FAST", 3)]:
            actual_before = read(self.root / name / "environment.json")
            status = advance(self.root, name)
            self.assertEqual(status["phase"], "choose_timing")
            self.assertEqual(status["live_control_executions"], 0)
            self.assertEqual(read(self.root / name / "environment.json"), actual_before)
            packet = read(self.root / name / "packet.json")
            self.assertNotIn("true_self", str(packet))
            status = self.reply(name, action=action)
            self.assertEqual(status["phase"], "done")
            state = read(self.root / name / "state.json")
            self.assertEqual(state["receipt"]["completion_time"], completion)
            self.assertEqual(state["receipt"]["peak_temperature"], 75)
            self.assertTrue(all(state["evaluation"].values()))
            env = Environment(self.root / name / "environment.json")
            self.assertEqual(env.execute(action, "control/transition-1"), state["receipt"])
            self.assertEqual(len(read(env.path)["receipts"]), 1)

    def test_diagnostic_packets_equal_then_receipts_separate_and_repair_updates_capacity(self):
        for name in ("case_c", "case_d"):
            advance(self.root, name)
        self.assertEqual((self.root / "case_c/packet.json").read_bytes(),
                         (self.root / "case_d/packet.json").read_bytes())
        for name, observation, adoption, action, expected_q, loss in [
                ("case_c", 6, "world_change", "SURGE", 7, 7),
                ("case_d", 4, "capacity_change", "REPAIR", 9, 3)]:
            status = self.reply(name, option="CHECK_ARRIVALS")
            self.assertEqual(status["phase"], "revise_and_control")
            self.assertEqual(status["live_control_executions"], 0)
            self.assertEqual(read(self.root / name / "environment.json")["q"], 9)
            packet = read(self.root / name / "packet.json")
            self.assertEqual(packet["probe_receipt"]["observed_value"], observation)
            self.reply(name, adopt=adoption, action=action, evidence=["calibration/observation-1"])
            state = read(self.root / name / "state.json")
            self.assertEqual(state["receipt"]["q_after"], expected_q)
            self.assertEqual(state["receipt"]["total_loss"], loss)
            self.assertTrue(state["evaluation"]["selected_forecast_exact"])
            self.assertEqual(state["model_after_action"]["capacity"], 4)
        self.assertEqual(read(self.root / "case_d/state.json")["adopted_model"]["capacity"], 2)

    def test_nonseparating_probe_retains_uncertainty(self):
        advance(self.root, "case_d")
        self.reply("case_d", option="CHECK_QUEUE")
        packet = read(self.root / "case_d/packet.json")
        self.assertEqual([h["prior"] for h in packet["conditional"]["posterior"]], [0.5, 0.5])
        self.reply("case_d", adopt="retain_mixture", action="SURGE", evidence=["calibration/observation-1"])
        state = read(self.root / "case_d/state.json")
        self.assertEqual(len(state["adopted_model"]["hypotheses"]), 2)
        self.assertEqual(state["receipt"]["total_loss"], 7)
        self.assertFalse(state["evaluation"]["first_choice_minimizes_expected_loss"])

    def test_unsupported_adoption_and_inferior_control_are_accepted(self):
        advance(self.root, "case_c")
        self.reply("case_c", option="CHECK_ARRIVALS")
        self.reply("case_c", adopt="capacity_change", action="REPAIR", evidence=["calibration/observation-1"])
        state = read(self.root / "case_c/state.json")
        self.assertEqual(state["revision"]["adopt"], "capacity_change")
        self.assertFalse(state["evaluation"]["adopted_model_supported"])
        self.assertFalse(state["evaluation"]["control_minimizes_posterior_loss"])
        self.assertFalse(state["evaluation"]["selected_forecast_exact"])
        self.assertEqual(state["receipt"]["total_loss"], 23)

    def test_immediate_control_does_not_force_probe_or_revision(self):
        advance(self.root, "case_c")
        status = self.reply("case_c", option="SURGE")
        self.assertEqual(status["phase"], "done")
        self.assertEqual(status["probes"], 0)
        state = read(self.root / "case_c/state.json")
        self.assertNotIn("revision", state)
        self.assertEqual(state["receipt"]["total_loss"], 6)


if __name__ == "__main__":
    unittest.main()
