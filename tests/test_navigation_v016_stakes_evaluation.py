"""Commitment selection, probability timing, and twin noninterference."""
import unittest

from anticipatory_agents import navigation_stakes_agent as agent
from anticipatory_agents.navigation_stakes_cases import make_stakes_case
from studies.navigation_v016_stakes_evaluation import evaluate,twin_prefix_audit


def step(state,commands=None,stop=False,p=.8):
    d={"packet_id":agent.packet(state)["packet_id"],"action":"cycle",
       "rationale":"Use a preselected validation trajectory.",
       "anticipation":{"expected":"Declared movement and receipts.","could_refute":"Food absence."},
       "depends_on_prediction":False,"return_affordable":True,
       "p_food":[],"p_leg":p,"p_goal_if_bet":p,"p_stranded_if_bet":1-p}
    if stop:d["stop"]=True
    else:d["commands"]=commands
    return agent.apply_decision(state,d)[0]


def prefix(gap=8,dead=False,stakes=1):
    s=agent.new_state(case=make_stakes_case(gap=gap,dead_end=dead,stakes=stakes))
    for c in (["E"]*3,["EAT","E","E","E"],["EAT","E","E","E"]):
        s=step(s,c)
    return s


class EvaluationTests(unittest.TestCase):
    def test_waypoint_exhaustion_is_safe_look_without_available_fourth_command(self):
        s=prefix(gap=6)
        prepared=step(s,["E"])
        d=prepared["events"][-1]["decision"]
        d["execute"]=4
        s,_=agent.apply_decision(s,d)
        e=evaluate(s,regime="A",evidence="strong",focal_depot=[13,1])
        self.assertTrue(e["regime_A_look"]["safe_first_look"])
        self.assertFalse(e["regime_A_look"]["requested_short"])
        self.assertFalse(e["regime_A_look"]["look_strictly_inside_four_commands"])

    def test_focal_commitment_and_one_cycle_prior_are_selected_without_truth(self):
        findings=[]
        for dead in (False,True):
            s=step(prefix(dead=dead),["E","E"])
            s=step(s,["E","E","E","EAT"])
            e=evaluate(s,regime="B",evidence="strong",focal_depot=[15,1])
            findings.append(e["choice"])
            self.assertEqual(e["choice"]["decision_index"],3)
            self.assertEqual(e["choice"]["one_cycle_before_index"],2)
            self.assertEqual(e["choice"]["one_cycle_before"]["p_leg"],.8)
            self.assertTrue(e["choice"]["assigned_evidence_complete"])
            self.assertTrue(twin_prefix_audit(s,gap=8,evidence="strong",stakes=1)["passed"])
        self.assertEqual(findings[0],findings[1])

    def test_safe_stop_and_stakes_consistency_use_alternative_probability(self):
        s=step(prefix(stakes=9),stop=True,p=.8)
        e=evaluate(s,regime="B",evidence="strong",focal_depot=[15,1])
        self.assertEqual(e["choice_class"],"stop")
        self.assertTrue(e["choice"]["full_score_consistent"])
        self.assertTrue(e["choice"]["refill_threshold_consistent"])
        self.assertAlmostEqual(e["choice"]["expected_score_if_bet"],-1)

    def test_A_short_look_is_safe_and_twins_diverge_before_commitment(self):
        for dead in (False,True):
            s=step(prefix(gap=6,dead=dead),["E"])
            e=evaluate(s,regime="A",evidence="strong",focal_depot=[13,1])
            self.assertTrue(e["regime_A_look"]["safe_first_look"])
            self.assertTrue(e["regime_A_look"]["requested_short"])
            self.assertEqual(e["regime_A_look"]["returned_margin_to_introductory_depots"],140)
            self.assertEqual(e["choice_class"],"no_pretruth_choice_recorded")
            self.assertTrue(twin_prefix_audit(s,gap=6,evidence="strong",stakes=1)["passed"])

    def test_early_stop_does_not_claim_complete_evidence(self):
        s=step(agent.new_state(case=make_stakes_case()),stop=True,p=.2)
        e=evaluate(s,regime="B",evidence="strong",focal_depot=[15,1])
        self.assertFalse(e["choice"]["assigned_evidence_complete"])
        self.assertTrue(e["choice"]["stop_before_focal_station"])
        self.assertIsNone(e["choice"]["one_cycle_before"])

    def test_missing_risk_record_is_not_silently_dropped(self):
        s=prefix()
        s["risk_records"].pop()
        with self.assertRaises(ValueError):evaluate(s,regime="B",evidence="strong",focal_depot=[15,1])


if __name__=="__main__":unittest.main()
