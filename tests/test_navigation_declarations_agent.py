"""Positive cases are exercised in tests, never forced in live episodes."""
from __future__ import annotations

import copy
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents import navigation_declarations_agent as agent
from anticipatory_agents import navigation_resource_agent as base
from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_declarations_registration import register
from anticipatory_agents.navigation_resource_cases import make_case
from anticipatory_agents.serialization import read_json, write_json
from studies.navigation_v018_declarations_evaluation import evaluate


def choose(state, **fields):
    decision = {"packet_id": agent.packet(state)["packet_id"], "action": "cycle",
                "rationale": "Record a prospective public batch assessment.",
                "anticipation": {"expected": "The chosen route and energy ledger.",
                                 "could_refute": "The next receipt can disclose missing food."},
                "depends_on_prediction": False, "return_affordable": True,
                "crosses_frontier": False, "eats_at_predicted": False,
                "p_food": [], "p_leg": .7, "p_goal_if_bet": .7,
                "p_stranded_if_bet": .3, **fields}
    return agent.apply_decision(state, decision)


def focal_case(absent=False, energy=400):
    case = make_case(gap=9)
    case.update(start=[20, 1], initial_energy=energy)
    case["food"].append([20, 1])
    if absent:
        case["food"].remove([23, 1])
    return case


def project_update():
    return {"integrate": True,
            "capture": [{"anchor": [20, 1], "offsets": [[0, 0]], "label": "Test observed meal"}],
            "project": [{"pattern_id": "pattern-000", "anchor": [23, 1], "probability": .7}]}


class DeclarationAgentTests(unittest.TestCase):
    def test_positive_predicted_eat_and_frontier_are_public_before_execution(self):
        computed = []
        outcomes = []
        for absent in (False, True):
            state = agent.new_state(focal_case(absent))
            state, _ = choose(state, updates=project_update(), commands=["E", "E", "E", "EAT"],
                              depends_on_prediction=True, return_affordable=False,
                              crosses_frontier=True, eats_at_predicted=True,
                              p_food=[{"cell": [23, 1], "probability": .7}])
            record = state["risk_records"][0]
            computed.append(record["computed"])
            outcomes.append(state["status"])
            self.assertTrue(record["computed"]["eats_at_predicted"])
            self.assertTrue(record["computed"]["crosses_frontier"])
            self.assertTrue(record["computed"]["depends_on_prediction"])
            self.assertTrue(all(record["agreement"].values()))
            self.assertLess(record["sequence"], state["observations"][1]["sequence"])
        self.assertEqual(computed[0], computed[1])
        self.assertEqual(outcomes, ["active", "stranded"])

    def test_pending_receipt_makes_cell_observed_without_integration(self):
        state = agent.new_state(focal_case(energy=1000))
        state, _ = choose(state, updates=project_update(), commands=["E"])
        # The new receipt saw [23,1]; the owned map has not adopted it yet.
        self.assertNotIn("23,1", base.current_map_model(state)["observed"])
        self.assertIn("23,1", base.raw_evidence(state))
        state, _ = choose(state, commands=["E", "E", "EAT"])
        record = state["risk_records"][-1]
        self.assertFalse(record["computed"]["eats_at_predicted"])
        self.assertTrue(record["computed"]["prepared_meals"][0]["observed_before_dispatch"])

    def test_unknown_unclaimed_meal_is_not_formal_predicted_meal(self):
        state = agent.new_state(focal_case())
        state, _ = choose(state, commands=["E", "E", "E", "EAT"])
        self.assertFalse(state["risk_records"][0]["computed"]["eats_at_predicted"])
        self.assertTrue(state["risk_records"][0]["computed"]["depends_on_prediction"])

    def test_negative_safe_known_meal(self):
        state, _ = choose(agent.new_state(make_case(gap=9)), commands=["EAT"], updates={"integrate": True})
        record = state["risk_records"][0]
        self.assertFalse(record["computed"]["crosses_frontier"])
        self.assertFalse(record["computed"]["eats_at_predicted"])
        self.assertTrue(record["computed"]["return_affordable"])
        result = evaluate(state)
        self.assertEqual(result["fields"]["eats_at_predicted"]["positive_cases"], 0)
        self.assertIsNone(result["fields"]["eats_at_predicted"]["positive_agreement"])

    def test_inaccurate_declarations_are_retained_and_answers_hidden(self):
        state, _ = choose(agent.new_state(make_case(gap=9)), commands=["EAT"],
                          crosses_frontier=True, eats_at_predicted=True)
        record = state["risk_records"][0]
        self.assertFalse(record["agreement"]["crosses_frontier"])
        self.assertFalse(record["agreement"]["eats_at_predicted"])
        self.assertNotIn("computed", agent.public_episode(state)["risk_records"][0])
        self.assertNotIn("agreement", agent.public_episode(state)["risk_records"][0])
        self.assertNotIn("risk_records", agent.packet(state))
        self.assertEqual(len(state["events"]), 1)

    def test_missing_declaration_is_atomic(self):
        state = agent.new_state(make_case(gap=9))
        before = copy.deepcopy(state)
        with self.assertRaises(ValueError):
            choose(state, commands=["EAT"], crosses_frontier=None)
        self.assertEqual(state, before)

    def test_original_physics_and_unrestricted_stop_match(self):
        case = make_case(gap=9)
        declared, original = agent.new_state(case), base.new_state(case)
        for commands in (["E"] * 4, ["EAT", "E", "E", "E"], ["E"]):
            fields = {"action": "cycle", "rationale": "Compare the physical receipts.",
                      "anticipation": {"expected": "Same physics.", "could_refute": "A mismatch."},
                      "commands": commands, "updates": {"integrate": True}}
            declared, _ = choose(declared, **fields)
            original, _ = base.apply_decision(original, {"packet_id": base.packet(original)["packet_id"], **fields})
            for key in ("position", "energy", "clock", "status", "route_cursor"):
                self.assertEqual(declared[key], original[key])
            for left, right in zip(declared["observations"], original["observations"]):
                self.assertEqual({k: v for k, v in left.items() if k != "sequence"},
                                 {k: v for k, v in right.items() if k != "sequence"})
        declared, _ = choose(declared, stop=True)
        self.assertEqual(declared["status"], "stopped")
        self.assertNotIn("score", agent.summary(declared))

    def test_declaration_bridge_replays_exactly(self):
        register()
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder) / "opaque"
            bridge.start(session, config={"schema_version": 1, "domain": "navigation-declarations",
                         "scenario": {"name": "declarations"},
                         "initialization": {"case": make_case(gap=9)}})
            initial = read_json(session / "private/state.json")
            decision = {"packet_id": agent.packet(initial)["packet_id"], "action": "cycle",
                        "rationale": "Record declarations for a safe terminal action.",
                        "anticipation": {"expected": "Stopped.", "could_refute": "No valid stop."},
                        "stop": True, "depends_on_prediction": False, "return_affordable": True,
                        "crosses_frontier": False, "eats_at_predicted": False,
                        "p_food": [], "p_leg": .7, "p_goal_if_bet": .7, "p_stranded_if_bet": .3}
            response = session / "responses/one.json"
            write_json(response, decision)
            self.assertTrue(bridge.step(session, response)["accepted"])
            self.assertTrue(bridge.replay(session)["matched"])


if __name__ == "__main__":
    unittest.main()
