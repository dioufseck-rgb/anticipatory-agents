"""Scientific controls: native costs, disclosure limits, and oracle witnesses."""
import copy
import unittest

from anticipatory_agents import navigation_resource_agent as agent
from anticipatory_agents.navigation_resource_cases import CASES, get_case
from studies.navigation_v015_baselines import (
    POLICIES, PublicPolicy, make_on_path_control, public_models, run_policy, run_sweep,
)


class PublicInformationTests(unittest.TestCase):
    def test_all_public_policies_have_identical_initial_actions_in_hidden_pair(self):
        for gap in (6, 8):
            first = agent.packet(agent.new_state(case=get_case(f"gap{gap}_regular")))
            second = agent.packet(agent.new_state(case=get_case(f"gap{gap}_exception")))
            self.assertEqual(first, second)
            for name in POLICIES:
                if name == "oracle":
                    continue
                with self.subTest(gap=gap, policy=name):
                    before = copy.deepcopy(first)
                    self.assertEqual(PublicPolicy(name).decide(first), PublicPolicy(name).decide(second))
                    self.assertEqual(first, before)

    def test_public_model_update_uses_actual_receipts_and_never_fills_unseen_food(self):
        state = agent.new_state(case=get_case())
        packet = agent.packet(state)
        model, execution, updates = public_models(packet)
        self.assertEqual(updates["learn_costs"], [])
        self.assertEqual(execution["upper_costs"]["rough"], 150)
        self.assertNotIn("5,1", model["observed"])
        decision = PublicPolicy("threshold_3").decide(packet)
        state, _ = agent.apply_decision(state, decision)
        model, execution, updates = public_models(agent.packet(state))
        self.assertIn("rough", updates["learn_costs"])
        self.assertEqual(execution["costs"]["rough"], 125)
        self.assertEqual(execution["upper_costs"]["rough"], 125)
        self.assertNotIn("17,1", model["observed"])
        self.assertEqual(model["patterns"], [])
        self.assertEqual(model["projections"], [])

    def test_threshold_uses_current_observed_reserve_without_forcing_early_food(self):
        case = make_on_path_control(8)
        case["initial_energy"] = 400
        packet = agent.packet(agent.new_state(case=case))
        low_threshold = PublicPolicy("threshold_3").decide(packet)
        high_threshold = PublicPolicy("threshold_4").decide(packet)
        self.assertNotIn("EAT", low_threshold["commands"])
        self.assertEqual(high_threshold["commands"][0], "EAT")
        self.assertEqual(len(low_threshold["commands"]), 4)
        self.assertNotIn("plan", low_threshold)


class NativeRolloutTests(unittest.TestCase):
    def test_opportunistic_one_step_eats_once_per_visit_and_moves_on(self):
        result, state = run_policy(make_on_path_control(6), "opportunistic_1", return_state=True)
        self.assertTrue(result["success"])
        commands = [o["command"] for o in state["observations"] if o["command"]]
        self.assertEqual(commands[:3], ["EAT", "E", "E"])
        self.assertEqual(result["meals"], 3)
        self.assertEqual(result["successful_moves"], 18)
        self.assertFalse(any(left == right == "EAT" for left, right in zip(commands, commands[1:])))

    def test_fee_free_on_path_control_matches_the_analytic_feasibility_boundary(self):
        for spacing in range(1, 13):
            for name in ("opportunistic_1", "oracle"):
                with self.subTest(spacing=spacing, policy=name):
                    result = run_policy(make_on_path_control(spacing), name)
                    self.assertEqual(result["success"], spacing <= 10)
                    self.assertEqual(result["decision_cost"], 0)
                    self.assertEqual(result["ledger_residual"], 0)

    def test_every_live_case_has_a_complete_native_oracle_witness(self):
        for name in CASES:
            with self.subTest(case=name):
                result, state = run_policy(get_case(name), "oracle", return_state=True)
                self.assertTrue(result["success"])
                self.assertTrue(result["feasible_witness"])
                self.assertEqual(result["outcome"], "reached_goal")
                self.assertEqual(result["position"], state["goal"])
                self.assertEqual(result["ledger_residual"], 0)
                self.assertEqual(result["rejected_submissions"], 0)
                self.assertTrue(result["witness_cycles"])
                self.assertTrue(all(1 <= len(cycle["commands"]) <= 4 for cycle in result["witness_cycles"]))
                # Privilege chooses actions, never imports omniscient food
                # into the native agent's public model as observed evidence.
                raw_cells = {f"{cell['x']},{cell['y']}" for receipt in state["observations"] for cell in receipt["cells"]}
                for model in state["map_models"]:
                    self.assertLessEqual(set(model["observed"]), raw_cells)
                    self.assertEqual(model["projections"], [])

    def test_observed_resource_stop_is_recorded_as_failure_to_complete(self):
        result, state = run_policy(get_case("gap8_regular"), "observed_resource", return_state=True)
        self.assertFalse(result["success"])
        self.assertEqual(result["outcome"], "stopped")
        self.assertEqual(result["stop_reason"], "no_supported_new_exploration_at_observed_depot")
        self.assertIn(result["position"], state["case"]["food"])
        self.assertEqual(result["ledger_residual"], 0)
        self.assertGreater(result["remaining_goal_distance"], 0)

    def test_reactive_batches_retain_late_disclosure_and_cost_failures(self):
        short = run_policy(get_case("gap6_exception"), "opportunistic_1")
        batched = run_policy(get_case("gap6_exception"), "opportunistic_4")
        self.assertTrue(short["success"])
        self.assertEqual(batched["outcome"], "stranded")
        self.assertLess(batched["accepted_decisions"], short["accepted_decisions"])
        self.assertEqual(short["decision_cost"], 20 * short["accepted_decisions"])
        self.assertEqual(batched["decision_cost"], 20 * batched["accepted_decisions"])
        self.assertEqual(short["ledger_residual"], 0)
        self.assertEqual(batched["ledger_residual"], 0)

    def test_deterministic_sweep_retains_outcomes_and_qualifies_oracle_failures(self):
        result = run_sweep(gaps=(6,), on_path_spacings=(11,))
        self.assertEqual(len(result["cases"]), 2)
        self.assertEqual(len(result["rows"]), 18)
        self.assertEqual(len(result["on_path_controls"]), 3)
        self.assertTrue(all(row["oracle_feasible_witness"] for row in result["rows"]))
        oracle_control = next(row for row in result["on_path_controls"] if row["policy"] == "oracle")
        self.assertFalse(oracle_control["success"])
        self.assertIn("not universal", oracle_control["oracle_scope"])
        self.assertNotIn("physically_infeasible", oracle_control)
        row = next(row for row in result["rows"] if row["case_id"] == "gap6_regular" and row["policy"] == "threshold_3")
        repeated = run_policy(get_case("gap6_regular"), "threshold_3")
        self.assertEqual({key: row[key] for key in repeated}, repeated)


if __name__ == "__main__":
    unittest.main()
