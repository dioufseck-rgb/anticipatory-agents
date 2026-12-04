import copy
import json
import math
import unittest

from anticipatory_agents.reflective_models import (
    apply_revision, evaluate_expression, make_registry, model_refs,
    predict_cost, self_graph, validate_expression,
)


def reference(identifier="r1", value=5, t=0):
    return {"evidence_id": identifier, "t": t, "action": "reference",
            "brownout": False, "observed_extra_cost": value,
            "measurement": {"unit_cost": value}, "work_streak_before": 0}


def inspection(identifier="i1", value=2, t=1):
    return {"evidence_id": identifier, "t": t, "action": "inspect",
            "brownout": False, "measurement": {"demand": value}}


class ExpressionTests(unittest.TestCase):
    def test_executable_interaction_model_and_condition(self):
        values = {"unit_cost": 3, "demand": 2, "fatigue_rate": 2, "work_streak": 2}
        formula = "unit_cost * demand + fatigue_rate * work_streak * max(demand - 1, 0)"
        self.assertEqual(evaluate_expression(formula, values), 10)
        formula = "unit_cost * demand if 0 <= work_streak < 2 else unit_cost * demand + abs(-2)"
        self.assertEqual(evaluate_expression(formula, values), 8)

    def test_small_arithmetic_grammar(self):
        self.assertEqual(evaluate_expression("min(12, +unit_cost / 2 + 4)", {"unit_cost": 4}), 6)
        self.assertEqual(validate_expression("  unit_cost*demand "), "unit_cost * demand")

    def test_rejects_code_execution_and_unapproved_syntax(self):
        attacks = ["__import__('os').system('echo no')", "unit_cost.real", "[unit_cost][0]",
                   "(lambda: 3)()", "sum([1, 2])", "2 ** 100", "[x for x in range(3)]",
                   "max(*[1, 2])", "max(a=1, b=2)", "unknown + 1", "3 if unit_cost else 1",
                   "3 if unit_cost > 0 and demand > 0 else 1", "True", "unit_cost > 2"]
        for expression in attacks:
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                validate_expression(expression)

    def test_rejects_nonfinite_boolean_and_undefined_results(self):
        for expression in ["1e999", "True + 1", "abs(False)"]:
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                validate_expression(expression)
        for expression in ["unit_cost / 0", "-unit_cost", "1e308 * 1e308"]:
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                evaluate_expression(expression, {"unit_cost": 3})
        for value in [True, math.nan, math.inf, "3"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                evaluate_expression("unit_cost", {"unit_cost": value})

    def test_resource_limits_and_missing_variables(self):
        for expression in ["1" * 513, "+" * 20 + "1", "+".join("1" for _ in range(80))]:
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                validate_expression(expression)
        with self.assertRaises(ValueError):
            evaluate_expression("unit_cost * demand", {"unit_cost": 3})


class RegistryTests(unittest.TestCase):
    def test_self_model_contains_both_models_and_its_own_role_finitely(self):
        registry = make_registry("a")
        graph = self_graph(registry)
        refs = model_refs(registry)
        self.assertEqual(refs, {"self": "a/self@1", "environment": "a/environment@1"})
        encoded = json.dumps(graph)
        self.assertLess(len(encoded), 7000)
        edges = {(edge["source"], edge["target"], edge["relation"]) for edge in graph["edges"]}
        self.assertIn((refs["self"], refs["self"], "represents_own_model_role"), edges)
        self.assertIn((refs["self"], refs["environment"], "represents_owned_model"), edges)
        self.assertIn((refs["self"], "a/controller", "represents_modeling_process"), edges)
        for model in refs.values():
            self.assertIn(("a", model, "contains"), edges)
            self.assertIn(("a/controller", model, "revises"), edges)
        identifiers = {node["id"] for node in graph["nodes"]}
        for edge in graph["edges"]:
            self.assertIn(edge["source"], identifiers)
            self.assertIn(edge["target"], identifiers)

    def test_direct_self_revision_does_not_mutate_old_model_or_world_version(self):
        registry = make_registry("a")
        before = copy.deepcopy(registry)
        proposal = {"self_parameters": {"unit_cost": 5}, "evidence_ids": ["r1"],
                    "explanation": "The standardized reference measured the current unit cost."}
        updated, event = apply_revision(registry, proposal, [reference()])
        self.assertEqual(registry, before)
        self.assertEqual(updated["self_version"], 2)
        self.assertEqual(updated["environment_version"], 1)
        self.assertEqual(predict_cost(updated, {"work_streak": 0}), 5)
        self.assertEqual(event["warnings"], [])
        updated["history"][0]["self_parameters"]["unit_cost"] = 99
        self.assertEqual(registry["history"][0]["self_parameters"]["unit_cost"], 3)

    def test_environment_revision_updates_selfs_reference_and_preserves_history(self):
        registry = make_registry("a")
        updated, event = apply_revision(registry, {
            "environment_parameters": {"demand": 2}, "evidence_ids": ["i1"],
            "explanation": "Inspection reports a higher task demand."}, [inspection()])
        self.assertEqual(model_refs(updated), {"self": "a/self@2", "environment": "a/environment@2"})
        self.assertEqual(updated["history"][0]["model_refs"], model_refs(registry))
        self.assertTrue(event["self_version_includes_reference_maintenance"])
        self.assertEqual(predict_cost(updated, {"work_streak": 0}), 6)

    def test_structural_revision_is_executable_but_marked_provisional(self):
        evidence = [{"evidence_id": "w1", "t": 1, "action": "work", "brownout": False,
                     "observed_extra_cost": 8, "work_streak_before": 1}]
        updated, event = apply_revision(make_registry("a", demand=2), {
            "self_parameters": {"fatigue_rate": 2},
            "work_cost_expression": "unit_cost * demand + fatigue_rate * work_streak * max(demand-1, 0)",
            "evidence_ids": ["w1"], "explanation": "Extra cost may depend on prior activity and load.",
            "uncertainty": ["The mechanism needs another discriminating observation."]}, evidence)
        self.assertEqual(predict_cost(updated, {"work_streak": 1}), 8)
        self.assertIn("work_cost_alone_does_not_identify_self_environment_or_interaction", event["warnings"])
        self.assertIn("structural_revision_requires_prospective_validation", event["warnings"])
        self.assertEqual(event["epistemic_status"], "fallible_working_model")

    def test_failed_revision_never_changes_registry(self):
        registry = make_registry("a")
        before = copy.deepcopy(registry)
        with self.assertRaisesRegex(ValueError, "contradicts"):
            apply_revision(registry, {"self_parameters": {"unit_cost": 4},
                "evidence_ids": ["r1"], "explanation": "Wrong claim."}, [reference()])
        self.assertEqual(registry, before)

    def test_latest_cited_direct_measurement_supports_a_changed_regime(self):
        evidence = [reference("old", 4, 0), reference("new", 5, 3)]
        updated, event = apply_revision(make_registry("a"), {
            "self_parameters": {"unit_cost": 5}, "evidence_ids": ["new", "old"],
            "explanation": "The newest direct measurement indicates a changed unit cost."}, evidence)
        self.assertEqual(updated["self_parameters"]["unit_cost"], 5)
        self.assertTrue(any("historical_unit_cost" in warning for warning in event["warnings"]))

    def test_rejects_fabricated_evidence_and_unauthorized_mutation(self):
        for extra in [{"goals": ["survive"]}, {"history": []}, {"self_version": 99},
                      {"self_parameters": {"unknown_parameter": 3}}]:
            proposal = {"self_parameters": {"unit_cost": 5}, "evidence_ids": ["r1"],
                        "explanation": "Proposed change."}
            proposal.update(extra)
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                apply_revision(make_registry("a"), proposal, [reference()])
        with self.assertRaisesRegex(ValueError, "nonexistent"):
            apply_revision(make_registry("a"), {"self_parameters": {"unit_cost": 5},
                "evidence_ids": ["fabricated"], "explanation": "Unsupported."}, [reference()])

    def test_rejects_noop_and_invalid_numeric_parameters(self):
        with self.assertRaisesRegex(ValueError, "actually change"):
            apply_revision(make_registry("a"), {"self_parameters": {"unit_cost": 3},
                "work_cost_expression": "unit_cost*demand", "evidence_ids": ["r1"],
                "explanation": "No change."}, [reference()])
        for bad in [True, math.inf, math.nan, -1, 13]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                make_registry("a", unit_cost=bad)
        for bad in [False, 0, 4]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                make_registry("a", demand=bad)

    def test_censored_work_cannot_become_exact_direct_support(self):
        evidence = [{"evidence_id": "censored", "action": "reference", "brownout": True,
                     "measurement": {"unit_cost": 5}}]
        _, event = apply_revision(make_registry("a"), {"self_parameters": {"unit_cost": 4},
            "evidence_ids": ["censored"], "explanation": "A hypothesis needing measurement."}, evidence)
        self.assertIn("unit_cost_is_a_working_hypothesis_without_direct_measurement", event["warnings"])
        self.assertIn("cited_records_supply_no_direct_cost_or_demand_measurement", event["warnings"])

    def test_accepts_evidence_mapping_and_rejects_duplicate_or_mismatched_ids(self):
        proposal = {"environment_parameters": {"demand": 2}, "evidence_ids": ["i1"],
                    "explanation": "Measured load."}
        updated, _ = apply_revision(make_registry("a"), proposal, {"i1": inspection()})
        self.assertEqual(updated["environment_parameters"]["demand"], 2)
        for evidence in [[inspection(), inspection()], {"wrong": inspection()}]:
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                apply_revision(make_registry("a"), proposal, evidence)

    def test_public_streak_must_be_an_integer_and_truth_is_not_read(self):
        registry = make_registry("a")
        self.assertEqual(predict_cost(registry, {"work_streak": 0,
            "hidden_unit_cost": 99, "hidden_demand": 99}), 3)
        for invalid in [True, -1, 0.5, None]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                predict_cost(registry, {"work_streak": invalid})


if __name__ == "__main__":
    unittest.main()
