"""Prospective timing, safe stopping, and unchanged physical execution."""
import copy
import tempfile
from pathlib import Path
import unittest

from anticipatory_agents import bridge
from anticipatory_agents import navigation_resource_agent as base
from anticipatory_agents import navigation_stakes_agent as agent
from anticipatory_agents.navigation_stakes_cases import make_stakes_case
from anticipatory_agents.navigation_stakes_registration import register
from anticipatory_agents.serialization import write_json


def choose(state, **fields):
    decision = {"packet_id": agent.packet(state)["packet_id"], "action": "cycle",
                "rationale": "Exercise the prospective public boundary.",
                "anticipation": {"expected": "The selected batch and fee.", "could_refute": "Food absence."},
                "depends_on_prediction": False, "return_affordable": True,
                "p_food": [], "p_leg": .7, "p_goal_if_bet": .7, "p_stranded_if_bet": .3,
                **fields}
    return agent.apply_decision(state, decision)


def at(position, energy=1000, dead_end=False, stakes=1):
    case = make_stakes_case(dead_end=dead_end, stakes=stakes)
    case["start"] = list(position)
    case["initial_energy"] = energy
    return agent.new_state(case=case, stakes=stakes)


class StakesAgentTests(unittest.TestCase):
    def test_truth_is_absent_from_initial_packet(self):
        self.assertEqual(agent.packet(at([1,1])), agent.packet(at([1,1], dead_end=True)))

    def test_safe_stop_zero_and_fee_once(self):
        state, _ = choose(at([7,1]), stop=True, execute=0)
        self.assertEqual(state["status"], "stopped")
        self.assertEqual(state["energy"], 980)
        self.assertEqual(agent.summary(state)["score"], 0)
        self.assertEqual(state["risk_records"][0]["computed"]["start_recovery"]["required_energy"], 20)

    def test_unsafe_stop_is_accepted_stranding_without_free_retry(self):
        state = at([7,1], stakes=9)
        state, _ = choose(state, commands=["E"]*4)
        state, _ = choose(state, commands=["E"], return_affordable=False)
        self.assertEqual(state["position"], [12,1])
        self.assertEqual(agent.recovery(state)["reserve_margin"], -80)
        state, _ = choose(state, stop=True, return_affordable=False)
        self.assertEqual(state["status"], "stranded")
        self.assertEqual(agent.summary(state)["score"], -9)
        self.assertTrue(state["unsafe_stop"])
        self.assertEqual(len(state["invalid_decisions"]), 0)

    def test_crossing_return_boundary_does_not_imply_batch_refill_dependence(self):
        state = at([7,1])
        state, _ = choose(state, commands=["E"]*4)
        state, _ = choose(state, commands=["E"], return_affordable=False)
        risk = state["risk_records"][-1]
        self.assertFalse(risk["computed"]["depends_on_prediction"])
        self.assertFalse(risk["computed"]["return_affordable"])
        self.assertTrue(risk["computed"]["crosses_established_return_boundary"])
        self.assertEqual(risk["agreement"], {"depends_on_prediction": True, "return_affordable": True})

    def test_prediction_dependence_computed_before_hidden_truth(self):
        computed = []
        outcomes = []
        for absent in (False, True):
            state = at([12,1], energy=380, dead_end=absent)
            state, _ = choose(state, commands=["E","E","E","EAT"],
                              depends_on_prediction=True, return_affordable=False,
                              p_food=[{"cell":[15,1],"probability":.7}])
            risk = state["risk_records"][0]
            computed.append(risk["computed"])
            outcomes.append(state["status"])
            self.assertTrue(risk["computed"]["depends_on_prediction"])
            self.assertLess(risk["sequence"], state["observations"][1]["sequence"])
        self.assertEqual(computed[0], computed[1])
        self.assertEqual(outcomes, ["active", "stranded"])

    def test_failed_meal_can_leave_batch_alive_but_without_return(self):
        state, _ = choose(at([12,1], energy=480), commands=["E","E","E","EAT"],
                          return_affordable=False)
        risk = state["risk_records"][0]["computed"]
        self.assertFalse(risk["depends_on_prediction"])
        self.assertFalse(risk["return_affordable"])
        self.assertEqual(risk["without_unobserved_food"]["energy"], 160)
        self.assertTrue(risk["without_unobserved_food"]["survives_batch"])

    def test_low_reserve_arrival_requires_food_without_a_prepared_meal(self):
        predictions = []
        for absent in (False,True):
            state, _ = choose(at([12,1], energy=400, dead_end=absent),
                              commands=["E","E","E"], depends_on_prediction=True,
                              return_affordable=False, p_food=[{"cell":[15,1],"probability":.7}])
            computed=state["risk_records"][0]["computed"]
            predictions.append(computed)
            self.assertTrue(computed["depends_on_prediction"])
            self.assertIn([15,1],computed["with_claimed_food"]["unobserved_food_assumptions"])
            self.assertEqual(state["status"],"stranded" if absent else "active")
        self.assertEqual(predictions[0],predictions[1])

    def test_stakes_identity_is_inferred_or_checked(self):
        case=make_stakes_case(stakes=9)
        self.assertEqual(agent.new_state(case=case)["stakes"],9)
        with self.assertRaisesRegex(ValueError,"contradict"):
            agent.new_state(case=case,stakes=1)

    def test_false_declarations_are_retained_not_corrected_or_rejected(self):
        state, _ = choose(at([7,1]), commands=["E"], depends_on_prediction=True)
        self.assertFalse(state["risk_records"][0]["agreement"]["depends_on_prediction"])
        self.assertEqual(len(state["events"]), 1)
        self.assertNotIn("computed", agent.public_episode(state)["risk_records"][0])

    def test_invalid_probability_is_atomic(self):
        state = at([7,1])
        before = copy.deepcopy(state)
        with self.assertRaises(ValueError):
            choose(state, commands=["E"], p_goal_if_bet=.8, p_stranded_if_bet=.8)
        self.assertEqual(state, before)

    def test_terminal_limits_have_the_declared_stranded_payoff(self):
        for field, reason in (("horizon", "horizon"), ("max_cycles", "cycle_limit")):
            state = at([7,1], stakes=9)
            state[field] = 1
            state, _ = choose(state, commands=["E"], return_affordable=False)
            self.assertEqual(state["status"], "stranded")
            self.assertEqual(agent.summary(state)["score"], -9)
            self.assertEqual(state["termination_reason"], reason)
            self.assertFalse(state["risk_records"][0]["computed"]["without_unobserved_food"]["survives_batch"])

    def test_native_physics_matches_across_nonstop_cycles(self):
        case = make_stakes_case()
        scored, original = agent.new_state(case=case), base.new_state(case=case)
        for commands in (["E","E","E"], ["EAT","E","E","E"], ["EAT","E","E","E"], ["E","E"]):
            common = {"action":"cycle", "rationale":"Execute matched native commands.",
                      "anticipation":{"expected":"Matched receipts.","could_refute":"A mismatch."},
                      "commands":commands, "updates":{"integrate":True}}
            original, _ = base.apply_decision(original, {"packet_id":base.packet(original)["packet_id"], **common})
            scored, _ = choose(scored, **common)
            for key in ("position","energy","clock","status","route_cursor"):
                self.assertEqual(scored[key], original[key])
            for left,right in zip(scored["observations"], original["observations"]):
                self.assertEqual({k:v for k,v in left.items() if k!="sequence"},
                                 {k:v for k,v in right.items() if k!="sequence"})
        evaluation = agent.summary(scored, evaluator=True)["evaluation"]
        self.assertTrue(evaluation["energy_ledger"]["reconciles"])
        self.assertTrue(evaluation["invariant_audit"]["passed"])

    def test_scored_bridge_exact_replay(self):
        register()
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)/"opaque"
            config={"schema_version":1,"domain":"navigation-stakes",
                    "agent":{"id":"navigator","budgets":{"diagnostics":0,"model_revisions":100,"plan_installations":100}},
                    "scenario":{"name":"stakes"},"initialization":{"case":make_stakes_case(stakes=9),"stakes":9,"risk_required":False}}
            bridge.start(session,config=config)
            import json
            p=json.loads((session/"public/request.json").read_text())
            response=session/"responses/stop.json"
            write_json(response,{"packet_id":p["packet_id"],"action":"cycle","rationale":"Stop safely.",
                                "anticipation":{"expected":"Certified safe stop.","could_refute":"No public recovery."},"stop":True})
            self.assertTrue(bridge.step(session,response)["accepted"])
            self.assertTrue(bridge.replay(session)["matched"])


if __name__ == "__main__":
    unittest.main()
