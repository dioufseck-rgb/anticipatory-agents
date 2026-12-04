"""Postrun checks for prefix-only margins and prepared sensor-entry scoring."""
import copy
import unittest

from anticipatory_agents import navigation_resource_agent as agent
from studies import navigation_v015_baselines as prior
from studies.navigation_v016_baselines import ProjectorPolicy, run_policy
from studies.navigation_v016_gap9_evaluation import boundary, route_approach


def toy_case():
    case = prior.make_on_path_control(4, legs=3)
    case["landmarks"] = [{"position": [x,1], "label": "station"} for x in (1,5,9,13)]
    case["decision_fee"] = 20
    return case


def at_second_station():
    state = agent.new_state(case=toy_case())
    packet = agent.packet(state)
    return agent.apply_decision(state, prior._decision(packet, {"integrate": True}, "Test prefix.", commands=["E"]*4))[0]


class PublicMeasurementTests(unittest.TestCase):
    def test_depot_certificate_excludes_goal_and_hidden_truth(self):
        _, state = run_policy(toy_case(), "projector_commit", return_state=True)
        original = boundary(state)
        self.assertTrue(original["terminal"])
        self.assertEqual(original["certificate"]["destination_kind"], "food")
        self.assertGreater(original["established_recovery_required_energy"], 0)
        changed = copy.deepcopy(state)
        changed["case"]["food"] = []
        changed["case"]["movement_costs"] = {"plain": 9999, "rough": 8888}
        self.assertEqual(boundary(changed), original)

    def test_blind_target_inside_batch_is_retained(self):
        before = at_second_station()
        policy = ProjectorPolicy("projector_commit")
        policy.start = [1,1]
        decision = policy.decide(agent.packet(before))
        after, _ = agent.apply_decision(before, decision)
        result = route_approach(before, after, decision)
        self.assertTrue(result["approach"])
        self.assertEqual(result["next_untested_predicted_depot"], [9,1])
        self.assertEqual(result["first_sensor_entry_command_count"], 2)
        self.assertTrue(result["target_inside_or_at_prepared_endpoint"])
        self.assertTrue(result["passed_first_sensor_entry_in_prepared_batch"])
        self.assertFalse(result["prepared_endpoint_is_first_sensor_entry"])
        changed = copy.deepcopy(after)
        changed["observations"] = []
        changed["case"]["food"] = []
        self.assertEqual(route_approach(before, changed, decision), result)

    def test_short_look_is_scored_at_actual_and_prepared_endpoint(self):
        before = at_second_station()
        policy = ProjectorPolicy("projector_look")
        policy.start = [1,1]
        decision = policy.decide(agent.packet(before))
        after, _ = agent.apply_decision(before, decision)
        result = route_approach(before, after, decision)
        self.assertEqual(result["requested_commands"], 2)
        self.assertEqual(result["prepared_endpoint"], [7,1])
        self.assertTrue(result["short_batch_at_first_sensor_entry"])
        self.assertTrue(result["actual_endpoint_is_first_sensor_entry"])


if __name__ == "__main__":
    unittest.main()
