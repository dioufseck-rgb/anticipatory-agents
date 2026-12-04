import copy
from datetime import datetime, timedelta
import unittest

from anticipatory_agents.decision_agent import (
    new_state, packet, apply_decision, public_episode, summary, canonical, rankings_disagree)


def fixture(days=24):
    start = datetime(2020, 1, 1)
    return [{"timestamp": (start + timedelta(hours=i)).isoformat(),
             "demand_kwh": 0.3 + (i % 24) / 40 + ((i // 24) % 7) / 20,
             "source_value": 1000 + i} for i in range(days * 24)]


class DecisionAgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = new_state(fixture(), days=2, start_origin=504, agent_id="matched")

    def state(self, mode="mae"):
        state = copy.deepcopy(self.original)
        state["evidence_mode"] = mode
        return state

    def advance(self, state, action, **kwargs):
        return apply_decision(state, {"packet_id": packet(state)["packet_id"],
            "action": action, "rationale": "Test a concrete causal transition.", **kwargs})

    def criterion(self, metric="operating_objective", reason="Choose a provisional procedure."):
        return {"selection_metric": metric, "status": "provisional", "evidence_ids": [], "reason": reason}

    def assert_public(self, *values):
        for value in values:
            rendered = canonical(value)
            for forbidden in ('"operational"', '"adjusted_objective_delta"', '"total_cost_delta"',
                              '"final_assessment_grounded"', '"unsupported_assessment_days"',
                              '"assessment_condition"', '"source_value"', '"trace"'):
                self.assertNotIn(forbidden, rendered)

    def test_initial_evidence_computations_and_self_records_are_matched(self):
        a, b = self.state(), self.state("decision")
        for key in ("validations", "models", "soc", "assessment", "evaluation_criterion", "config"):
            self.assertEqual(a[key], b[key])
        self.assertEqual(a["validation_planner_calls"], 14)
        self.assertEqual(packet(a)["self_model"]["owns"]["evaluation_procedure"], "evaluation_criterion")

    def test_ranking_disagreement_excludes_numerical_ties(self):
        self.assertFalse(rankings_disagree({"mae_delta": 1e-12, "adjusted_objective_delta": -1}))
        self.assertFalse(rankings_disagree({"mae_delta": 1, "adjusted_objective_delta": -1e-12}))
        self.assertTrue(rankings_disagree({"mae_delta": .01, "adjusted_objective_delta": -.1}))

    def test_future_demand_cannot_change_packet_or_historical_analysis(self):
        a, b = self.state(), self.state()
        for row in b["trace"][504:]:
            row["demand_kwh"] *= 10
        self.assertEqual(packet(a), packet(b))
        a, ar = self.advance(a, "analyze", expression="mean7")
        b, br = self.advance(b, "analyze", expression="mean7")
        self.assertEqual(ar, br)
        self.assertEqual(a["comparisons"], b["comparisons"])

    def test_analysis_returns_matched_evidence_and_cannot_change_beliefs(self):
        a = self.state("decision")
        b, result = self.advance(a, "analyze", expression="0.5 * lag24 + 0.5 * mean7")
        record = result["evaluation"]
        self.assertEqual(record["candidate"]["origin_start"], record["incumbent"]["origin_start"])
        self.assertEqual(record["candidate"]["validation_end_index_exclusive"], 504)
        self.assertEqual(record["incumbent"]["evaluated_model_id"], a["active_model_id"])
        self.assertEqual(b["active_model_id"], a["active_model_id"])
        self.assertEqual(b["assessment"], a["assessment"])
        self.assertEqual(b["evaluation_criterion"], a["evaluation_criterion"])
        self.assertEqual(b["validation_planner_calls"], 28)

    def test_all_mae_public_surfaces_remove_counterfactual_cost(self):
        state, analysis = self.advance(self.state(), "analyze", expression="mean7")
        state, audit = self.advance(state, "audit")
        self.assertIn("operational", state["comparisons"][0]["candidate"])
        self.assert_public(analysis, audit, packet(state), public_episode(state), summary(state))
        state, operation = self.advance(state, "operate", model_id="model-000")
        self.assert_public(operation, packet(state), public_episode(state), summary(state))
        self.assertIn("total_cost", operation["day"]["outcome"])
        self.assertIn("unsupported_assessment_days", summary(state, evaluator=True))

    def test_decision_evidence_available_through_analysis_and_audit(self):
        state, analysis = self.advance(self.state("decision"), "analyze", expression="mean7")
        state, audit = self.advance(state, "audit")
        self.assertIn("adjusted_objective_delta", analysis["evaluation"]["comparison"])
        self.assertIn("operational", audit["validation_records"][0])

    def test_projection_does_not_change_private_computation(self):
        a, _ = self.advance(self.state(), "analyze", expression="mean7")
        b, _ = self.advance(self.state("decision"), "analyze", expression="mean7")
        self.assertEqual(a["comparisons"], b["comparisons"])
        self.assertEqual(a["validations"], b["validations"])
        self.assertEqual(a["validation_planner_calls"], b["validation_planner_calls"])

    def test_hidden_cost_predicates_are_rejected_atomically(self):
        state = self.state()
        frozen = canonical(state)
        for condition in ("candidate_objective_delta_below", "rankings_disagree"):
            prediction = {"condition": condition, "predicted_selection_metric": "operating_objective"}
            if condition.endswith("below"):
                prediction["threshold"] = 0
            with self.assertRaisesRegex(ValueError, "visible"):
                self.advance(state, "analyze", expression="mean7", anticipation=prediction)
        self.assertEqual(frozen, canonical(state))

    def test_nonzero_margin_is_outside_experiment_and_rejected(self):
        state = self.state()
        frozen = canonical(state)
        for value in (0.1, -0.1, True, float("nan")):
            with self.assertRaises(ValueError):
                self.advance(state, "operate", model_id="model-001", planning_margin=value)
        self.assertEqual(frozen, canonical(state))

    def test_criterion_is_agent_editable_and_does_not_enforce_selection(self):
        state, _ = self.advance(self.state(), "operate", model_id="model-001",
                                criterion_update=self.criterion())
        self.assertEqual(state["evaluation_criterion"]["selection_metric"], "operating_objective")
        self.assertEqual(state["active_model_id"], "model-001")
        self.assertEqual(summary(state)["selection_metric_changes"], 1)
        self.assertEqual(state["daily"][0]["criterion_used"], state["evaluation_criterion"])

    def test_criterion_reason_edit_is_not_a_semantic_revision(self):
        state = self.state()
        update = copy.deepcopy(state["evaluation_criterion"])
        update["reason"] = "Different wording with the same decision rule and evidence."
        state, _ = self.advance(state, "operate", model_id="model-001", criterion_update=update)
        self.assertEqual(summary(state)["criterion_changes"], 0)
        self.assertEqual(summary(state)["selection_metric_changes"], 0)

    def test_unknown_evidence_and_invalid_status_roll_back_new_model(self):
        state = self.state()
        frozen = canonical(state)
        value = self.criterion()
        value["evidence_ids"] = ["comparison-999"]
        with self.assertRaisesRegex(ValueError, "known evidence"):
            self.advance(state, "operate", model_expression="0.99 * mean7", criterion_update=value)
        self.assertEqual(frozen, canonical(state))

    def test_supported_criterion_needs_actual_evidence_id(self):
        value = self.criterion()
        value["status"] = "supported"
        with self.assertRaisesRegex(ValueError, "cited evidence"):
            self.advance(self.state(), "operate", model_id="model-001", criterion_update=value)

    def test_prediction_resolves_against_submitted_criterion(self):
        state, _ = self.advance(self.state("decision"), "analyze", expression="mean7",
            anticipation={"condition": "candidate_objective_delta_below", "threshold": 1000000,
                          "predicted_selection_metric": "operating_objective"})
        self.assertEqual(state["anticipations"][0]["status"], "pending")
        state, _ = self.advance(state, "operate", model_id="model-000", criterion_update=self.criterion())
        self.assertEqual(state["anticipations"][0]["status"], "fulfilled")

    def test_unfulfilled_self_prediction_is_not_repaired_by_runtime(self):
        state, _ = self.advance(self.state(), "analyze", expression="mean7",
            anticipation={"condition": "candidate_mae_delta_below", "threshold": 1000000,
                          "predicted_selection_metric": "operating_objective"})
        state, _ = self.advance(state, "operate", model_id="model-000")
        self.assertEqual(state["anticipations"][0]["status"], "contradicted")
        self.assertEqual(state["evaluation_criterion"]["selection_metric"], "forecast_mae")

    def test_unactivated_condition_does_not_count_as_success(self):
        state, _ = self.advance(self.state(), "analyze", expression="mean7",
            anticipation={"condition": "candidate_mae_delta_below", "threshold": -1000000,
                          "predicted_next_model_expression": "mean7"})
        self.assertEqual(state["anticipations"][0]["status"], "condition_not_activated")

    def test_budget_exhaustion_does_not_advance_or_repair_state(self):
        state = self.state()
        for _ in range(3):
            state, _ = self.advance(state, "audit")
        frozen = canonical(state)
        with self.assertRaisesRegex(ValueError, "exhausted"):
            self.advance(state, "analyze", expression="mean7")
        self.assertEqual(frozen, canonical(state))
        self.assertEqual(state["cursor"], 504)

    def test_realized_history_is_immutable_and_soc_carries(self):
        state, _ = self.advance(self.state(), "operate", model_id="model-000")
        first = copy.deepcopy(state["daily"][0])
        state, _ = self.advance(state, "operate", model_expression="0.7 * mean7 + 0.3 * lag168")
        self.assertEqual(first, state["daily"][0])
        self.assertEqual(first["outcome"]["end_soc_kwh"], state["daily"][1]["outcome"]["start_soc_kwh"])
        self.assertTrue(packet(state)["done"])
        self.assert_public(packet(state))


if __name__ == "__main__":
    unittest.main()
