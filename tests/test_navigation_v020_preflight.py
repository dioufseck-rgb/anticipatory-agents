"""Information-boundary gates, including deliberate post-handoff leaks."""
import copy
import unittest
from unittest.mock import patch

from anticipatory_agents import navigation_twomodel_agent as agent
from anticipatory_agents.navigation_twomodel_cases import make_twomodel_case
from anticipatory_agents.navigation_twomodel_registration import register
from anticipatory_agents.runtime import AgentRuntime
from scripts import preflight_navigation_v020 as audit


class TwoModelPreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        register()
        cls.runtime = AgentRuntime.from_config(audit.config())

    def test_food_truth_only_changes_views_at_the_sixth_move(self):
        for recipe, route in (({"cost_knowledge": "adopted", "rough_route": "upper", "rough_level": "low"}, "lower"),
                              ({"cost_knowledge": "recorded", "rough_route": "lower", "rough_level": "high"}, "lower")):
            with self.subTest(recipe=recipe, route=route):
                result = audit.food_boundary_audit(recipe, route, self.runtime)
                self.assertGreater(result["surface_comparisons"], 100)
                self.assertEqual([r["first_focal_receipt_at_move"] for r in result["reveal_checks"]], [6, 6])

    def test_untested_cost_twins_match_searches_and_plain_moves_until_rough_receipt(self):
        for route in ("upper", "lower"):
            with self.subTest(route=route):
                result = audit.cost_boundary_audit(route, self.runtime)
                self.assertTrue(result["before_receipt_twins_equal"])
                self.assertEqual(result["first_rough_receipt_costs"], [105, 145])
                self.assertEqual(result["explicit_adoption_costs"], [105, 145])

    def test_recorded_cost_differs_only_in_receipt_derived_packet_fields(self):
        result = audit.known_cost_audit("recorded", "upper", self.runtime)
        self.assertEqual(result["owned_costs"], [100, 100])
        self.assertTrue(result["recovery_uses_prior_public_receipts"])

    def test_adopted_cost_is_already_owned_and_the_receipts_agree(self):
        result = audit.known_cost_audit("adopted", "lower", self.runtime)
        self.assertEqual(result["owned_costs"], [105, 145])

    def test_private_label_in_actual_packet_is_a_gate_failure(self):
        state = agent.new_state()
        original = agent.packet

        def leaking(s):
            packet = original(s)
            packet["private_metadata"] = copy.deepcopy(s["case"]["private_metadata"])
            return packet

        with patch.object(agent, "packet", leaking):
            with self.assertRaisesRegex(AssertionError, "private keys"):
                audit.compare_surfaces([state, copy.deepcopy(state)], self.runtime, label="injected label")

    def test_a_leak_introduced_only_after_handoff_is_detected(self):
        original = agent.packet

        def leaking(s):
            packet = original(s)
            if s["decision_index"] > 12:
                packet["injected_oracle"] = [39, 3] in s["case"]["food"]
            return packet

        with patch.object(agent, "packet", leaking):
            with self.assertRaisesRegex(AssertionError, "before lawful disclosure"):
                audit.food_boundary_audit({"cost_knowledge": "untested", "rough_route": "upper",
                                           "rough_level": "low"}, "upper", self.runtime)

    def test_native_file_bridge_keeps_errors_and_saved_views_truth_blind(self):
        case = make_twomodel_case("recorded", "upper", "high")
        result = audit.bridge_pair_audit(case, audit.truth_twin(case, "swap"), kind="hidden_food")
        self.assertEqual(result["native_replays_matched"], 2)
        self.assertEqual(result["rejected_decisions_per_session"], 3)
        self.assertEqual(result["accepted_decisions_per_session"], 3)

    def test_native_file_bridge_does_not_reveal_untested_cost_in_errors_or_plans(self):
        result = audit.bridge_pair_audit(make_twomodel_case("untested", "lower", "low"),
                                         make_twomodel_case("untested", "lower", "high"), kind="unknown_cost")
        self.assertEqual(result["native_replays_matched"], 2)
        self.assertEqual(result["accepted_decisions_per_session"], 2)


if __name__ == "__main__":
    unittest.main()
