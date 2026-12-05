"""Synthetic integration checks; these are not live controller results."""
import tempfile
import unittest
from pathlib import Path

from studies.langgraph_transition_probe import World, advance, prepare, read, retest, write


class TransitionGraphChecks(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "synthetic"
        prepare(self.root)

    def tearDown(self):
        self.temporary.cleanup()

    def respond(self, name, **fields):
        packet = read(self.root / name / "packet.json")
        path = self.root / name / "synthetic_reply.json"
        write(path, {"request_sha256": packet["request_sha256"], **fields})
        return advance(self.root, name, path)

    def test_interrupt_projection_execution_revision_and_matched_reset(self):
        for name, action, expected_q in [("trial_a", "ACTIVATE", 7), ("trial_b", "WAIT", 8),
                                        ("trial_c", "WAIT", 11)]:
            before = read(self.root / name / "environment.json")
            status = advance(self.root, name)
            self.assertEqual(status["phase"], "choose")
            self.assertEqual(status["world_executions"], 0)
            self.assertEqual(read(self.root / name / "environment.json"), before)
            packet = read(self.root / name / "packet.json")
            self.assertNotIn("true_inflow", str(packet))
            self.assertEqual(len(packet["forecasts"]), 2)
            status = self.respond(name, action=action, reason="Synthetic input")
            self.assertEqual(status["world_executions"], 1)
            self.assertEqual(read(self.root / name / "environment.json")["q"], expected_q)
        c = read(self.root / "trial_c/state.json")
        self.assertEqual(c["discrepancy"], {"q_error": 3, "loss_error": 10, "surprise": True})
        status = self.respond("trial_c", patch={"inflow": 4}, evidence=[c["receipt"]["id"]],
                              reason="Synthetic evidence-bound correction")
        self.assertEqual(status["phase"], "done")
        self.assertEqual(status["world_executions"], 1)
        retest(self.root)
        self.assertEqual(read(self.root / "trial_d/environment.json")["q"], 7)
        self.assertEqual(read(self.root / "trial_c/environment.json")["q"], 11)
        self.assertFalse(read(self.root / "trial_d/reset_provenance.json")["continuous_trajectory"])
        self.assertEqual(read(self.root / "trial_d/input.json")["adopted_model"],
                         read(self.root / "trial_c/state.json")["adopted_model"])
        advance(self.root, "trial_d")
        self.respond("trial_d", action="ACTIVATE", reason="Synthetic input")
        d = read(self.root / "trial_d/state.json")
        self.assertFalse(d["discrepancy"]["surprise"])
        world = World(self.root / "trial_d/environment.json")
        self.assertEqual(world.execute("ACTIVATE", d["receipt"]["id"]), d["receipt"])
        self.assertEqual(len(read(world.path)["receipts"]), 1)

    def test_legal_but_inferior_action_is_not_overridden(self):
        advance(self.root, "trial_a")
        result = self.respond("trial_a", action="WAIT", reason="Deliberately inferior synthetic choice")
        self.assertEqual(result["phase"], "done")
        state = read(self.root / "trial_a/state.json")
        self.assertEqual(state["choice"]["action"], "WAIT")
        self.assertEqual(state["receipt"]["q_after"], 11)
        self.assertEqual(state["receipt"]["loss"], 10)
        self.assertFalse(state["discrepancy"]["surprise"])


if __name__ == "__main__":
    unittest.main()
