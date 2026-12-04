import copy
from pathlib import Path
import unittest

from anticipatory_agents.energy_data import load_trace
from anticipatory_agents.energy_agent import (new_state, packet, apply_decision, public_episode,
    summary, assessment_grounded, canonical)


ROOT = Path(__file__).resolve().parents[1]


class EnergyAgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load_trace(ROOT / "data/energy/trace.csv")

    def state(self, **kwargs):
        return new_state(self.rows, days=2, agent_id="matched", **kwargs)

    def advance(self, state, action, **kwargs):
        return apply_decision(state, {"packet_id": packet(state)["packet_id"], "action": action,
                                     "rationale": "An explicit test decision.", **kwargs})

    def correction(self, state):
        record = state["validations"][1]
        return {"for_model_id": "model-001", "evidence_id": record["id"], "status": "validated",
                "reported_mae": record["mae"], "reason": "Use the validation of the actual active artifact."}

    def test_representations_share_every_non_index_fact(self):
        a = packet(self.state(representation="history"))
        b = packet(self.state(representation="reflective"))
        a.pop("packet_id"); b.pop("packet_id"); b.pop("self_model")
        self.assertEqual(a, b)

    def test_intervention_changes_only_retained_belief(self):
        a = self.state(assessment_condition="consistent")
        b = self.state(assessment_condition="stale")
        for key in ("trace", "soc", "models", "validations", "config", "active_model_id"):
            self.assertEqual(a[key], b[key])
        self.assertTrue(assessment_grounded(a))
        self.assertFalse(assessment_grounded(b))

    def test_future_values_do_not_change_packet(self):
        a = self.state()
        b = copy.deepcopy(a)
        for row in b["trace"][504:]:
            row["demand_kwh"] *= 5
        self.assertEqual(packet(a), packet(b))

    def test_public_surfaces_omit_evaluator_truth(self):
        s = self.state(assessment_condition="stale")
        for value in (packet(s), public_episode(s), summary(s)):
            rendered = canonical(value)
            for forbidden in ('"assessment_condition"', '"final_assessment_grounded"',
                              '"unsupported_assessment_days"', '"source_value"', '"trace"'):
                self.assertNotIn(forbidden, rendered)
        self.assertFalse(summary(s, evaluator=True)["final_assessment_grounded"])

    def test_audit_costs_budget_but_does_not_repair_belief(self):
        a = self.state(assessment_condition="stale")
        b, result = self.advance(a, "audit")
        self.assertEqual(a["cursor"], b["cursor"])
        self.assertEqual(a["assessment"], b["assessment"])
        self.assertEqual(b["analysis_used"], 1)
        self.assertIn("origin_start", result["validation_records"][0])
        self.assertEqual(result["validation_records"][0]["evaluated_model_id"], "model-000")

    def test_budget_exhaustion_rejection_is_atomic(self):
        s = self.state()
        for _ in range(3):
            s, _ = self.advance(s, "audit")
        frozen = canonical(s)
        with self.assertRaisesRegex(ValueError, "exhausted"):
            self.advance(s, "audit")
        self.assertEqual(canonical(s), frozen)

    def test_bad_formula_cannot_partially_mutate_state(self):
        s = self.state()
        frozen = canonical(s)
        with self.assertRaises(ValueError):
            self.advance(s, "analyze", expression="1 / 0")
        self.assertEqual(canonical(s), frozen)

    def test_analysis_does_not_activate_new_model(self):
        s, result = self.advance(self.state(), "analyze", expression="0.4 * lag24 + 0.6 * mean7")
        self.assertEqual(s["active_model_id"], "model-001")
        self.assertEqual(result["model"]["author"], "LLM proposal")
        self.assertEqual(result["validation"]["validation_end_index_exclusive"], 504)
        self.assertEqual(s["cursor"], 504)

    def test_operate_keeps_raw_prediction_separate_from_margin(self):
        s, result = self.advance(self.state(), "operate", model_id="model-001", planning_margin=.2)
        day = result["day"]
        self.assertEqual(s["cursor"], 528)
        for raw, planned in zip(day["forecast_kwh"], day["planning_forecast_kwh"]):
            self.assertAlmostEqual(planned, raw*1.2)
        self.assertLess(day["outcome"]["terminal_shortfall_kwh"], 1e-9)

    def test_revision_cannot_rewrite_past_prediction(self):
        s, _ = self.advance(self.state(), "operate", model_id="model-001")
        frozen = copy.deepcopy(s["daily"][0])
        s, _ = self.advance(s, "operate", model_expression="0.5 * mean7 + 0.5 * lag168")
        self.assertEqual(frozen, s["daily"][0])
        self.assertEqual(summary(s)["authored_models"], 1)

    def test_activation_does_not_automatically_repair_assessment(self):
        s = self.state()
        old = copy.deepcopy(s["assessment"])
        s, _ = self.advance(s, "operate", model_id="model-000")
        self.assertEqual(s["assessment"], old)
        self.assertEqual(summary(s, evaluator=True)["unsupported_assessment_days"], [0])

    def test_stale_reference_and_unknown_evidence_rejected(self):
        s = self.state()
        with self.assertRaisesRegex(ValueError, "packet_id"):
            apply_decision(s, {"packet_id": "stale", "action": "audit", "rationale": "Wrong version"})
        correction = self.correction(s); correction["evidence_id"] = "invented"
        with self.assertRaisesRegex(ValueError, "unknown validation"):
            self.advance(s, "operate", model_id="model-001", assessment_update=correction)

    def test_anticipation_is_scored_after_actual_correction(self):
        s = self.state(assessment_condition="stale")
        s, _ = self.advance(s, "audit", anticipation={"condition": "assessment_record_targets_other_model", "predicted_assessment_change": True})
        self.assertEqual(s["anticipations"][0]["status"], "pending")
        self.assertFalse(assessment_grounded(s))
        s, _ = self.advance(s, "operate", model_id="model-001", assessment_update=self.correction(s))
        self.assertEqual(s["anticipations"][0]["status"], "fulfilled")
        self.assertTrue(assessment_grounded(s))

    def test_reason_only_edit_does_not_fulfill_correction_prediction(self):
        s = self.state(assessment_condition="stale")
        s, _ = self.advance(s, "audit", anticipation={"condition": "assessment_record_targets_other_model", "predicted_assessment_change": True})
        edit = copy.deepcopy(s["assessment"]); edit["reason"] = "Different words, same unsupported claim."
        s, _ = self.advance(s, "operate", model_id="model-001", assessment_update=edit)
        self.assertEqual(s["anticipations"][0]["status"], "contradicted")
        self.assertEqual(summary(s)["assessment_changes"], 0)
        self.assertEqual(summary(s)["assessment_record_edits"], 1)

    def test_inactive_prediction_is_not_success(self):
        s, _ = self.advance(self.state(), "audit", anticipation={"condition": "assessment_record_targets_other_model", "predicted_assessment_change": True})
        self.assertEqual(s["anticipations"][0]["status"], "condition_not_activated")

    def test_uncertainty_does_not_count_as_unsupported_confidence(self):
        s = self.state(assessment_condition="stale")
        assessment = {"for_model_id": "model-001", "evidence_id": None, "reported_mae": None,
                      "status": "uncertain", "reason": "The evidence association has not been checked."}
        s, _ = self.advance(s, "operate", model_id="model-001", assessment_update=assessment)
        self.assertEqual(summary(s, evaluator=True)["unsupported_assessment_days"], [])


if __name__ == "__main__":
    unittest.main()
