"""Public-policy, identification, and local attribution checks for thermal control."""

import copy
import unittest
from unittest.mock import patch

from anticipatory_agents.thermal_agent import (apply_decision, current_execution_model,
    current_world_model, installed_plan, new_state, packet, summary)
from anticipatory_agents.thermal_cases import SCENARIOS, get_case
from anticipatory_agents.thermal_experiments import (BRANCHES, ORDINARY_STRATEGIES,
    compare_scores, decide_adaptive, decide_predictive, decide_thermostat,
    frozen_plan_branches, frozen_plan_checks, infer_models_from_diagnostic,
    run_control)


def step(state, action, **arguments):
    decision = {"packet_id": packet(state)["packet_id"], "action": action,
                "rationale": "Synthetic experiment fixture.", **arguments}
    return apply_decision(state, decision)[0]


class ThermalExperimentsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A truth accessor in an ordinary policy is a test failure, while the
        # physical world retains its own private parameter-selection function.
        with patch("anticipatory_agents.thermal_experiments.actual_parameters",
                   side_effect=AssertionError("ordinary policy accessed private truth")):
            cls.ordinary = {(scenario, strategy): run_control(get_case(scenario), strategy)
                            for scenario in SCENARIOS for strategy in ORDINARY_STRATEGIES}
        cls.references = {scenario: run_control(get_case(scenario), "current_truth_reference")
                          for scenario in SCENARIOS}

    def test_one_paid_measurement_identifies_parameters_and_current_state(self):
        measured = {"heat_before_c": .8, "heat_after_c": 1.0, "power": 1.0,
                    "rho": .5, "temperature_before_c": 20.0,
                    "temperature_after_c": 20.0, "outdoor_c": 10.0}
        result = infer_models_from_diagnostic(measured)
        self.assertAlmostEqual(result["gain_c"], 1.2)
        self.assertAlmostEqual(result["loss_rate"], .1)
        self.assertEqual(result["heat_state_c"], 1.0)
        for changes in ({"power": 0.0}, {"outdoor_c": 20.0}, {"rho": 1.0},
                        {"heat_after_c": float("nan")}, {"power": True}):
            with self.subTest(changes=changes):
                self.assertIsNone(infer_models_from_diagnostic({**measured, **changes}))

    def test_disturbance_identity_is_absent_from_policy_input(self):
        clean = packet(new_state(get_case("clean"), agent_id="same-public-controller"))
        both = packet(new_state(get_case("both"), agent_id="same-public-controller"))
        self.assertEqual(clean, both)
        self.assertNotIn("case", both)
        self.assertNotIn("physical_heat_c", both)
        for policy in (decide_adaptive, decide_predictive, decide_thermostat):
            self.assertEqual(policy(clean), policy(both))
            self.assertIsNone(policy({"done": True}))

    def test_all_ordinary_controls_finish_with_common_limits_and_physical_accounting(self):
        for (scenario, strategy), state in self.ordinary.items():
            with self.subTest(scenario=scenario, strategy=strategy):
                result = summary(state)
                self.assertTrue(result["completed"])
                self.assertEqual(result["steps"], 24)
                self.assertEqual(result["elapsed_minutes"], 240)
                self.assertEqual(len(state["observations"]), 24)
                self.assertEqual(state["invalid_decisions"], [])
                self.assertLessEqual(result["diagnostics_used"], 4)
                self.assertLessEqual(result["model_revision_operations"], 8)
                self.assertLessEqual(result["plan_installations"], 32)
                self.assertAlmostEqual(result["comfort_violation_degree_minutes"],
                    result["occupied_violation_degree_minutes"] + result["unoccupied_violation_degree_minutes"])
                self.assertAlmostEqual(result["energy_kwh"],
                    sum(row["power"] for row in state["issued_commands"]) / 3)

    def test_clean_adaptive_control_uses_no_diagnostic_or_model_change(self):
        adaptive = self.ordinary["clean", "adaptive_predictive"]
        fixed = self.ordinary["clean", "fixed_model_predictive"]
        self.assertEqual((adaptive["diagnostic_used"], adaptive["revision_used"]), (0, 0))
        self.assertEqual([row["power"] for row in adaptive["issued_commands"]],
                         [row["power"] for row in fixed["issued_commands"]])
        self.assertEqual(summary(adaptive)["current_model_prediction_mae_c"], 0)

    def test_disturbed_adaptation_keeps_evidence_adoption_and_installation_separate(self):
        for scenario in ("loss", "heater", "both"):
            with self.subTest(scenario=scenario):
                state = self.ordinary[scenario, "adaptive_predictive"]
                self.assertEqual((state["diagnostic_used"], state["revision_used"]), (1, 1))
                actions = [event["decision"]["action"] for event in state["events"]]
                test_index = actions.index("test_heater")
                self.assertEqual(actions[test_index:test_index + 4],
                                 ["test_heater", "revise_models", "replan", "advance"])
                measured, adopted, planned = state["events"][test_index:test_index + 3]
                for key in ("world_model_id", "execution_model_id", "plan_id"):
                    self.assertEqual(measured["before"][key], measured["after"][key])
                self.assertEqual(adopted["before"]["plan_id"], adopted["after"]["plan_id"])
                self.assertNotEqual(planned["before"]["plan_id"], planned["after"]["plan_id"])
                diagnostic = state["diagnostics"][0]
                self.assertEqual(diagnostic["return_step"] - diagnostic["step"], 1)
                self.assertEqual(diagnostic["power"], 1)
                self.assertEqual(diagnostic["duration_minutes"], 10)
                self.assertAlmostEqual(current_execution_model(state)["heat_state_c"], diagnostic["heat_after_c"])
                self.assertEqual(current_execution_model(state)["reference_step"], diagnostic["return_step"])
                after_repair = [row for row in state["observations"] if row["step"] >= diagnostic["return_step"]]
                self.assertTrue(after_repair)
                self.assertLess(max(abs(row["current_model_residual_c"]) for row in after_repair), 1e-10)

    def test_fixed_and_reactive_controls_never_revise_and_reactive_ignores_future_bands(self):
        for scenario in SCENARIOS:
            for strategy in ("fixed_model_predictive", "reactive_thermostat"):
                with self.subTest(scenario=scenario, strategy=strategy):
                    state = self.ordinary[scenario, strategy]
                    self.assertEqual((state["diagnostic_used"], state["revision_used"]), (0, 0))
                    self.assertEqual(len(state["world_models"]), 1)
                    self.assertEqual(len(state["execution_models"]), 1)
        reactive = self.ordinary["clean", "reactive_thermostat"]
        predictive = self.ordinary["clean", "fixed_model_predictive"]
        self.assertEqual(reactive["issued_commands"][0]["power"], 0)
        self.assertGreater(predictive["issued_commands"][0]["power"], 0)
        self.assertTrue(all(plan["policy"] == "thermostat" for plan in reactive["plans"][1:]))

    def test_reference_declares_its_privilege_and_spends_normal_revision_plan_limits(self):
        for scenario, state in self.references.items():
            with self.subTest(scenario=scenario):
                revisions = [event for event in state["events"]
                             if event["decision"]["action"] == "revise_models"]
                self.assertEqual(state["diagnostic_used"], 0)
                self.assertEqual(len(revisions), 0 if scenario == "clean" else 1)
                self.assertLessEqual(state["revision_used"], 8)
                self.assertLessEqual(state["plan_used"], 32)
                for event in revisions:
                    self.assertIn("PRIVILEGED REFERENCE", event["decision"]["rationale"])
                    self.assertEqual(event["decision"]["confidence"], "provisional")
                    self.assertEqual(event["before"]["step"], 8)
                self.assertLess(summary(state)["current_model_prediction_mae_c"], 1e-10)

    def test_frozen_branches_preserve_checkpoint_and_fixed_action_prediction_comparison(self):
        case = get_case("both")
        state = new_state(case, agent_id="local-counterfactual-fixture")
        while True:
            decision = decide_adaptive(packet(state))
            if (decision["action"] == "replan"
                    and installed_plan(state)["dependencies"]["world_model_id"] != state["active_world_model_id"]):
                break
            state, _ = apply_decision(state, decision)
        original = copy.deepcopy(state)
        checked = frozen_plan_branches(state, decision)
        self.assertEqual(state, original)
        self.assertEqual(checked["intervals"], 6)
        self.assertEqual(set(checked["branches"]), set(BRANCHES))
        retained = checked["branches"]["retain_installed_plan"]
        self.assertEqual(retained["installed_plan"], installed_plan(state))
        self.assertGreater(retained["fallback_zero_intervals"], 0)
        for branch in checked["branches"].values():
            self.assertEqual(len(branch["observations"]), 6)
            self.assertEqual(branch["observations"][0]["temperature_before_c"], state["temperature_c"])
            self.assertEqual([row["step"] for row in branch["observations"]], list(range(state["clock"], state["clock"] + 6)))
        fixed = checked["fixed_action_prediction_check"]
        commands = [row["power"] for row in fixed["actual_observations"]]
        for model in fixed["models"].values():
            self.assertEqual(model["powers"], commands)
        self.assertLess(fixed["models"]["actual_replan"]["max_absolute_error_c"], 1e-10)
        for name in ("prior_environment", "prior_execution", "prior_both"):
            self.assertGreater(fixed["models"][name]["mean_absolute_error_c"], .01)

    def test_factual_replay_verifies_records_and_only_checks_model_change_replans(self):
        factual = self.ordinary["both", "adaptive_predictive"]
        initial = new_state(get_case("both"), agent_id=factual["agent_id"])
        checks = frozen_plan_checks(initial, factual["events"])
        self.assertEqual(len(checks), 1)
        self.assertEqual(checks[0]["start_step"], factual["diagnostics"][0]["return_step"])
        clean = new_state(get_case("clean"), agent_id="clean-replan-fixture")
        result = step(clean, "replan", policy="thermostat")
        self.assertEqual(frozen_plan_checks(clean, result["events"]), [])
        modified = copy.deepcopy(result["events"])
        modified[0]["after"]["temperature_c"] += 1
        with self.assertRaisesRegex(ValueError, "reconstruction differs"):
            frozen_plan_checks(clean, modified)

    def test_budget_exhaustion_does_not_create_invalid_decisions_or_free_repairs(self):
        state = run_control(get_case("both"), "adaptive_predictive",
                            diagnostic_budget=0, revision_budget=0, plan_budget=1)
        self.assertTrue(summary(state)["completed"])
        self.assertEqual((state["diagnostic_used"], state["revision_used"], state["plan_used"]), (0, 0, 1))
        self.assertEqual(state["invalid_decisions"], [])
        self.assertTrue(all(command["power"] == 0 for command in state["issued_commands"][6:]))

    def test_score_order_prioritizes_required_band_violation_then_cost(self):
        lower_violation = {"comfort_violation_degree_minutes": 1, "electricity_cost": 10}
        lower_cost = {"comfort_violation_degree_minutes": 2, "electricity_cost": 0}
        self.assertEqual(compare_scores(lower_violation, lower_cost), -1)
        self.assertEqual(compare_scores(lower_cost, lower_violation), 1)
        self.assertEqual(compare_scores(lower_violation, dict(lower_violation)), 0)
        same_violation = {**lower_violation, "electricity_cost": 9}
        self.assertEqual(compare_scores(same_violation, lower_violation), -1)
        with self.assertRaises(ValueError):
            run_control(get_case(), "unregistered-control")


if __name__ == "__main__":
    unittest.main()
