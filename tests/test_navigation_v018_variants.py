"""Synthetic helper checks; no fee-gap population outcomes before freezing."""
import copy
import unittest

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_planner import resolve_food
from studies import navigation_v015_baselines as prior
from studies import navigation_v016_baselines as baseline
from studies import navigation_v018_variants as study


def line_packet():
    case = prior.make_on_path_control(4, legs=4)
    case["food"] = [[1, 1]]
    case["decision_fee"] = 20
    return agent.packet(agent.new_state(case=case))


def offset_case():
    case = prior.make_on_path_control(4, legs=3)
    case.update(width=14, height=5,
                grid=["#" * 14] + ["#" + "." * 12 + "#"] * 3 + ["#" * 14],
                start=[5, 2], goal=[12, 2], food=[[4, 2]], decision_fee=20,
                landmarks=[{"position": [5, 1], "label": "station"},
                           {"position": [9, 1], "label": "station"}])
    return case


class SwitchTests(unittest.TestCase):
    def test_all_eight_unique_combinations(self):
        self.assertEqual(len(study.COMBINATIONS), 8)
        self.assertEqual(len({study.policy_name(x) for x in study.COMBINATIONS}), 8)
        with self.assertRaises(ValueError):
            study.policy_name(("private_truth",))

    def test_zero_switch_delegates_exactly(self):
        packet = line_packet()
        expected = baseline.ProjectorPolicy("projector_look").decide(packet)
        self.assertEqual(study.VariantPolicy().decide(packet), expected)

    def test_policy_does_not_mutate_its_public_packet(self):
        packet = line_packet()
        original = copy.deepcopy(packet)
        for features in study.COMBINATIONS:
            decision = study.VariantPolicy(features).decide(packet)
            self.assertEqual(packet, original)
            self.assertEqual(decision["packet_id"], packet["packet_id"])

    def test_hidden_food_twins_have_identical_initial_decisions(self):
        case = offset_case()
        twin = copy.deepcopy(case)
        twin["food"].append([11, 2])
        twin["private_metadata"]["hidden_label"] = "must_not_enter_policy"
        left, right = agent.packet(agent.new_state(case=case)), agent.packet(agent.new_state(case=twin))
        self.assertEqual(left, right)
        for features in study.COMBINATIONS:
            self.assertEqual(study.VariantPolicy(features).decide(left), study.VariantPolicy(features).decide(right))


class ReprojectionTests(unittest.TestCase):
    def test_offset_capture_is_real_native_public_evidence(self):
        state = agent.new_state(case=offset_case())
        packet = agent.packet(state)
        model, _, updates = prior.public_models(packet)
        model, addition = study.offset_projection_updates(packet, model, start=packet["position"])
        study._merge_updates(updates, addition)
        self.assertEqual(addition["capture"][0]["anchor"], [5, 1])
        self.assertEqual(addition["capture"][0]["offsets"], [[-1, 1]])
        self.assertEqual(model["projections"][0]["claims"][0]["cell"], [8, 2])
        state, _ = agent.apply_decision(state, prior._decision(packet, updates, "Synthetic source-evidence check.", commands=["E"]))
        self.assertFalse(state["invalid_decisions"])
        claim = resolve_food(agent.current_map_model(state), [8, 2])
        self.assertEqual(claim["status"], "predicted")
        self.assertTrue(claim["food"])
        self.assertEqual(agent.summary(state)["ledger_residual"], 0)

    def test_no_observed_empty_station_means_no_offset_rule(self):
        packet = agent.packet(agent.new_state(case=offset_case()))
        model, _, _ = prior.public_models(packet)
        model["observed"].pop("5,1")
        self.assertEqual(study.offset_projection_updates(packet, model, start=packet["position"])[1], {})

    def test_observed_absence_is_not_overwritten_or_reprojected(self):
        packet = agent.packet(agent.new_state(case=offset_case()))
        model, _, _ = prior.public_models(packet)
        model["observed"]["8,2"] = {"food": False, "evidence_ids": ["synthetic-negative"]}
        result, updates = study.offset_projection_updates(packet, model, start=packet["position"])
        self.assertNotIn("project", updates)
        self.assertFalse(result["observed"]["8,2"]["food"])


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.packet = {"position": [1, 1], "energy": 900, "decision_fee": 20,
                       "capacity": 1000, "sensor_radius": 2, "batch_limit": 4}
        self.model = {"observed": {"3,1": {"food": True}}, "projections": []}

    def test_meal_boundary_is_after_movement_and_meal(self):
        plan = study.literal_path([1, 1], ["E", "E", "EAT", "E", "E"])
        actual = study.scheduled_prefix(self.packet, self.model, plan, topup=True)
        self.assertEqual(actual["commands"], ["E", "E", "EAT"])
        self.assertEqual(actual["count"], 3)
        self.assertTrue(actual["modified"])
        self.assertEqual(study.scheduled_prefix(self.packet, self.model, plan, topup=False)["count"], 4)

    def test_departure_tops_up_then_moves_in_same_paid_cycle(self):
        self.model["observed"]["1,1"] = {"food": True}
        plan = study.literal_path([1, 1], ["E"] * 8)
        actual = study.scheduled_prefix(self.packet, self.model, plan, topup=True)
        self.assertEqual(actual["commands"], ["EAT", "E", "E", "E"])
        self.assertEqual(actual["count"], 4)

    def test_look_boundary_survives_inserted_meal(self):
        self.model["observed"]["1,1"] = {"food": True}
        self.model["projections"] = [{"active": True, "claims": [{"cell": [5, 1], "food": True}]}]
        actual = study.scheduled_prefix(self.packet, self.model,
                                       study.literal_path([1, 1], ["E"] * 8), topup=True)
        self.assertEqual(actual["commands"], ["EAT", "E", "E"])
        self.assertEqual(actual["look"]["look_cell"], [3, 1])

    def test_bet_retains_outbound_feasibility_but_drops_retreat(self):
        packet = line_packet()
        model, execution, updates = prior.public_models(packet)
        decision, plan = study.outbound_exploration(packet, model, execution, updates)
        self.assertIsNotNone(decision)
        self.assertTrue(plan["reachable"])
        self.assertGreaterEqual(min(plan["energy_trace"]), 0)
        self.assertIsNone(prior.recovery_plan(packet, model, execution, plan["target"], plan["energy_trace"][-1]))


if __name__ == "__main__":
    unittest.main()
