"""Independent tests of forecast populations, costs and disclosure-time recovery."""
import copy
import json
import unittest

from studies.navigation_v015_evaluation import evaluate, recovery_certificate


def observation(identifier, sequence, *, cells=(), decision=0, tick=0,
                command=None, start=(5, 1), target=None, before=500, after=None,
                movement=0, gain=0, moved=False, ate=False, failure=None,
                route_index=None, plan_id=None, terrain="plain"):
    return {
        "id": identifier, "sequence": sequence, "created_at_decision": decision,
        "returned_at_tick": tick, "command": command, "from": list(start),
        "to": list(target or start), "moved": moved, "terrain": terrain,
        "energy_before": before, "energy_after": before - movement + gain if after is None else after,
        "movement_cost": movement, "meal_gain": gain, "ate": ate, "failure": failure,
        "cells": [{"x": x, "y": y, "food": food} for x, y, food in cells],
        "route_index": route_index, "plan_id": plan_id,
    }


def state():
    grid = ["#############", "#...........#", "######.######", "#...........#", "#############"]
    return {
        "case": {"grid": grid[:], "food": [[3, 1], [6, 3]], "movement_costs": {"plain": 100, "rough": 125}},
        "start": [5, 1], "position": [5, 1], "goal": [11, 3], "energy": 500,
        "initial_energy": 500, "capacity": 1000, "decision_fee": 20, "batch_limit": 4,
        "clock": 0, "status": "active", "success": False, "arrival_tick": None,
        "observations": [observation("o0", 1, cells=[(3, 1, True), (5, 1, False)], decision=-1)],
        "map_models": [{"id": "m0", "sequence": 2, "created_at_decision": -1, "created_at_tick": 0,
                        "width": 13, "height": 5, "grid": grid[:], "observed": {}, "patterns": [], "projections": []}],
        "execution_models": [{"id": "e0", "sequence": 3, "created_at_decision": -1, "created_at_tick": 0,
                              "costs": {"plain": 100, "rough": 100}, "upper_costs": {"plain": 100, "rough": 150},
                              "bounds": {"plain": [100, 100], "rough": [100, 150]},
                              "learned_terrains": [], "evidence_ids": []}],
        "active_map_model_id": "m0", "active_execution_model_id": "e0",
        "forecasts": [], "forecast_resolutions": [], "plans": [], "events": [], "invalid_decisions": [],
    }


def forecast(identifier="f0", sequence=4, *, food=True, probability=.8, cell=(8, 1), source_cell=None):
    return {
        "id": identifier, "sequence": sequence, "created_at_decision": 0, "created_at_tick": 0,
        "cell": list(cell), "food": food, "probability": probability,
        "projection_id": "projection-0", "pattern_id": "pattern-0", "source_evidence_ids": ["o0"],
        "source_cells": [list(source_cell or ((3, 1) if food else (5, 1)))], "evidence_cutoff_sequence": 1,
    }


def add_projection(s, active=True, sequence=5, identifier="m1"):
    model = copy.deepcopy(s["map_models"][-1])
    model.update(id=identifier, sequence=sequence, created_at_decision=0)
    model["projections"] = [{"id": "projection-0", "active": active, "pattern_id": "pattern-0"}]
    s["map_models"].append(model)
    s["active_map_model_id"] = identifier


def resolve(s, claim, receipt, food, active=True):
    s["forecast_resolutions"].append({
        "forecast_id": claim["id"], "observation_id": receipt["id"], "observed_food": food,
        "correct": claim["food"] == food, "sequence": receipt["sequence"] + 1,
        "returned_at_tick": receipt["returned_at_tick"], "created_at_decision": receipt["created_at_decision"],
        "projection_active_at_disclosure": active,
    })


def snapshot(position, energy, tick=0, cursor=0, status="active"):
    return {"tick": tick, "position": list(position), "energy": energy, "status": status,
            "map_model_id": "m1", "execution_model_id": "e0", "plan_id": "p0", "route_cursor": cursor}


def dispatch(receipt, sequence, *, predicted_cost=None, predicted_before=None, predicted_after=None, food_status=None):
    cost = receipt["movement_cost"] if predicted_cost is None else predicted_cost
    before = receipt["energy_before"] if predicted_before is None else predicted_before
    return {"index": receipt["route_index"], "route_index": receipt["route_index"], "sequence": sequence,
            "plan_id": receipt["plan_id"], "execution_model_id": "e0", "command": receipt["command"],
            "from": receipt["from"], "to": receipt["to"], "terrain": receipt["terrain"],
            "predicted_move_cost": cost, "decision_fee": 0, "energy_before": before,
            "energy_after": (before - cost + receipt["meal_gain"] if predicted_after is None else predicted_after),
            "meal_gain": receipt["meal_gain"], "food_status": food_status}


def batch_trace():
    """Absence first appears at x6; continuing to x8 loses the known rescue."""
    s = state()
    claim = forecast()
    s["forecasts"] = [claim]
    add_projection(s)
    receipts = [
        observation("o1", 10, tick=1, command="E", start=(5, 1), target=(6, 1), before=480,
                    movement=100, moved=True, route_index=0, plan_id="p0", cells=[(8, 1, False), (6, 3, True)]),
        observation("o2", 11, tick=2, command="E", start=(6, 1), target=(7, 1), before=380,
                    movement=100, moved=True, route_index=1, plan_id="p0", cells=[(8, 1, False)]),
        observation("o3", 12, tick=3, command="E", start=(7, 1), target=(8, 1), before=280,
                    movement=100, moved=True, route_index=2, plan_id="p0", cells=[(8, 1, False)]),
    ]
    s["observations"] += receipts
    resolve(s, claim, receipts[0], False)
    s["plans"] = [{"id": "p0", "sequence": 6, "created_at_decision": 0, "preparation": "search",
                   "cost_basis": "upper", "commands": ["E", "E", "E", "EAT"],
                   "required_food": [{"command_index": 3, "cell": [8, 1], "status": "predicted"}],
                   "reachable": True}]
    s["events"] = [{"decision_index": 0, "decision_fee": 20, "decision": {"action": "cycle", "execute": 3},
                    "before": snapshot((5, 1), 500), "after": snapshot((8, 1), 180, tick=3, cursor=3),
                    "result": {"accepted": True}, "observation_ids": [o["id"] for o in receipts],
                    "dispatch_forecast": [dispatch(o, 7 + i) for i, o in enumerate(receipts)]}]
    s.update(position=[8, 1], energy=180, clock=3)
    return s


class NavigationV015EvaluationTests(unittest.TestCase):
    def test_purity_json_and_empty_denominators(self):
        s = state()
        original = copy.deepcopy(s)
        result = evaluate(s)
        self.assertEqual(s, original)
        self.assertTrue(result["invariant_audit"]["passed"])
        self.assertTrue(result["energy_ledger"]["reconciles"])
        self.assertIsNone(result["observed_testing"]["primary_first_eligible_forecast_per_cell"]["accuracy"])
        self.assertIsNone(result["observed_testing"]["primary_first_eligible_forecast_per_cell"]["brier_score"])
        json.dumps(result, allow_nan=False)

    def test_same_cycle_forecast_precedes_disclosure_by_sequence(self):
        s = batch_trace()
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"], result["invariant_audit"]["issues"])
        self.assertEqual(result["forecast_population"]["eligible_prospective_instances"], 1)
        detail = result["forecast_details"][0]
        self.assertEqual(detail["created_at_decision"], detail["first_disclosure"]["decision_index"])
        self.assertEqual(detail["first_disclosure"]["observation_id"], "o1")
        self.assertEqual(result["observed_testing"]["all_eligible_forecast_instances"]["incorrect"], 1)

    def test_pending_raw_disclosure_disqualifies_without_integration(self):
        s = state()
        seen = observation("passive", 3, cells=[(8, 1, False)])
        s["observations"].append(seen)
        f = forecast()
        f["evidence_cutoff_sequence"] = 3
        s["forecasts"] = [f]
        result = evaluate(s)
        self.assertEqual(s["map_models"][0]["observed"], {})
        self.assertEqual(result["forecast_population"]["eligible_prospective_instances"], 0)
        self.assertIn("target_already_disclosed", result["forecast_details"][0]["ineligibility_reasons"])

    def test_source_must_be_prior_and_support_the_specific_claim(self):
        s = state()
        f = forecast(source_cell=(5, 1))
        f["source_evidence_ids"] += ["missing", "future"]
        s["forecasts"] = [f]
        s["observations"].append(observation("future", 9, cells=[(5, 1, False)]))
        result = evaluate(s)
        kinds = {i["kind"] for i in result["invariant_audit"]["issues"]}
        self.assertIn("unknown_forecast_source_evidence", kinds)
        self.assertIn("nonprior_forecast_source_evidence", kinds)
        self.assertIn("forecast_source_cell_mismatch", kinds)
        self.assertEqual(result["forecast_population"]["eligible_prospective_instances"], 0)
        self.assertEqual(result["retrospective_private_scoring"]["all_committed_forecast_instances"]["scorable"], 1)

    def test_false_claim_probability_is_probability_of_food(self):
        s = state()
        f = forecast(food=False, probability=.2)
        s["forecasts"] = [f]
        seen = observation("seen", 10, cells=[(8, 1, False)])
        s["observations"].append(seen)
        resolve(s, f, seen, False)
        result = evaluate(s)
        score = result["observed_testing"]["primary_first_eligible_forecast_per_cell"]
        self.assertEqual(score["correct"], 1)
        self.assertAlmostEqual(score["brier_score"], .04)

    def test_withdrawal_retains_original_forecast_and_observed_score(self):
        s = batch_trace()
        add_projection(s, active=False, sequence=20, identifier="m2")
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"], result["invariant_audit"]["issues"])
        detail = result["forecast_details"][0]
        self.assertTrue(detail["projection_active_at_disclosure"])
        self.assertFalse(detail["projection_active_at_end"])
        self.assertEqual(result["observed_testing"]["all_eligible_forecast_instances"]["incorrect"], 1)

    def test_repeated_claims_do_not_replace_primary_first_forecast(self):
        s = batch_trace()
        corrected = forecast("f1", sequence=6, food=False, probability=.2)
        s["forecasts"].append(corrected)
        resolve(s, corrected, s["observations"][1], False)
        result = evaluate(s)
        self.assertEqual(result["forecast_population"]["eligible_unique_target_cells"], 1)
        tests = result["observed_testing"]
        self.assertEqual(tests["all_eligible_forecast_instances"]["correct"], 1)
        self.assertEqual(tests["primary_first_eligible_forecast_per_cell"]["correct"], 0)
        self.assertEqual(tests["last_eligible_forecast_before_disclosure"]["correct"], 1)

    def test_resolution_is_verified_not_trusted(self):
        s = batch_trace()
        s["forecast_resolutions"][0]["correct"] = True
        result = evaluate(s)
        self.assertEqual(result["observed_testing"]["primary_first_eligible_forecast_per_cell"]["incorrect"], 1)
        self.assertIn("resolution_correct_mismatch", {i["kind"] for i in result["invariant_audit"]["issues"]})

    def test_unvisited_claim_stays_unresolved_in_public_testing(self):
        s = state()
        s["forecasts"] = [forecast()]
        result = evaluate(s)
        observed = result["observed_testing"]["primary_first_eligible_forecast_per_cell"]
        private = result["retrospective_private_scoring"]["primary_first_eligible_forecast_per_cell"]
        self.assertEqual((observed["scorable"], observed["unresolved"]), (0, 1))
        self.assertEqual((private["scorable"], private["incorrect"]), (1, 1))

    def test_private_truth_cannot_change_any_public_section(self):
        s = batch_trace()
        altered = copy.deepcopy(s)
        altered["case"]["food"] = [[8, 1]]
        altered["case"]["movement_costs"]["plain"] = 777
        altered["case"]["grid"][1] = "#rrrrrrrrrrr#"
        left, right = evaluate(s), evaluate(altered)
        private_left = left.pop("retrospective_private_scoring")
        private_right = right.pop("retrospective_private_scoring")
        self.assertEqual(left, right)
        self.assertNotEqual(private_left, private_right)
        public_only = copy.deepcopy(s)
        public_only.pop("case")
        public = evaluate(public_only)
        self.assertFalse(public.pop("retrospective_private_scoring")["available"])
        self.assertEqual(left, public)

    def test_ledger_separates_fees_movement_and_refill_gain(self):
        s = batch_trace()
        result = evaluate(s)["energy_ledger"]
        self.assertEqual(result["movement_cost"], 300)
        self.assertEqual(result["decision_cost"], 20)
        self.assertEqual(result["meal_gain"], 0)
        self.assertEqual(result["expected_final_energy"], 180)
        self.assertTrue(result["reconciles"])
        s["energy"] = 181
        audit = evaluate(s)["invariant_audit"]
        self.assertIn("energy_ledger_mismatch", {i["kind"] for i in audit["issues"]})

    def test_model_only_cycle_is_charged_once_and_rejection_is_free(self):
        s = state()
        s["energy"] = 480
        s["invalid_decisions"] = [{"reason": "schema failure"}]
        s["events"] = [{"decision_index": 0, "decision_fee": 20, "before": snapshot((5, 1), 500),
                        "after": snapshot((5, 1), 480), "observation_ids": [], "dispatch_forecast": [],
                        "decision": {"action": "cycle", "execute": 0}, "result": {"accepted": True}}]
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"])
        self.assertEqual(result["energy_ledger"]["accepted_control_cycles"], 1)
        self.assertEqual(result["energy_ledger"]["decision_cost"], 20)
        self.assertEqual(result["energy_ledger"]["rejected_submissions"], 1)

    def test_dispatch_cost_scoring_censors_unexecuted_tail(self):
        s = batch_trace()
        event = s["events"][0]
        event["dispatch_forecast"][0]["predicted_move_cost"] = 125
        event["dispatch_forecast"][0]["energy_after"] = 355
        tail = copy.deepcopy(event["dispatch_forecast"][-1])
        tail.update(index=3, route_index=3, command="EAT")
        event["dispatch_forecast"].append(tail)
        result = evaluate(s)["dispatch_forecasts"]
        self.assertEqual(result["committed_dispatch_prefixes"], 4)
        self.assertEqual(result["matched_attempts"], 3)
        self.assertEqual(result["unexecuted_prefixes_censored"], 1)
        self.assertEqual(result["movement_expenditure"]["scorable"], 3)
        self.assertAlmostEqual(result["movement_expenditure"]["mean_absolute_error"], 25 / 3)
        self.assertEqual(result["upper_basis_movement"]["bound_violations"], 0)
        self.assertEqual(result["details"][0]["energy_after_error"], -25)

    def test_postreceipt_dispatch_is_not_a_prospective_sample(self):
        s = batch_trace()
        s["events"][0]["dispatch_forecast"][0]["sequence"] = 99
        result = evaluate(s)
        self.assertEqual(result["dispatch_forecasts"]["movement_expenditure"]["scorable"], 2)
        self.assertIn("dispatch_does_not_precede_receipt", {i["kind"] for i in result["invariant_audit"]["issues"]})

    def test_dispatch_point_basis_overrides_the_installed_upper_plan(self):
        s = batch_trace()
        for prediction in s["events"][0]["dispatch_forecast"]:
            prediction["cost_basis"] = "estimate"
        s["events"][0]["dispatch_forecast"][0]["predicted_move_cost"] = 75
        scores = evaluate(s)["dispatch_forecasts"]
        self.assertEqual(scores["estimate_basis_movement"]["scorable"], 3)
        self.assertEqual(scores["estimate_basis_movement"]["underestimates"], 1)
        self.assertEqual(scores["upper_basis_movement"]["scorable"], 0)
        self.assertEqual(scores["upper_basis_movement"]["bound_violations"], 0)

    def test_failed_affordability_is_not_a_cost_law_observation(self):
        s = state()
        s.update(initial_energy=60, energy=40, status="stranded", clock=1)
        s["observations"][0].update(energy_before=60, energy_after=60)
        failed = observation("failed", 10, command="E", tick=1, before=40, failure="insufficient_energy",
                             route_index=0, plan_id="p0")
        s["observations"].append(failed)
        s["plans"] = [{"id": "p0", "cost_basis": "estimate"}]
        s["events"] = [{"decision_index": 0, "decision_fee": 20, "before": snapshot((5, 1), 60),
                        "after": snapshot((5, 1), 40, tick=1, status="stranded"), "observation_ids": ["failed"],
                        "dispatch_forecast": [dispatch(failed, 7, predicted_cost=100)], "result": {"accepted": True}}]
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"], result["invariant_audit"]["issues"])
        self.assertEqual(result["dispatch_forecasts"]["movement_expenditure"]["scorable"], 0)
        self.assertEqual(result["dispatch_forecasts"]["conditional_energy_after"]["scorable"], 1)

    def test_missing_food_is_separate_from_expenditure_error(self):
        s = state()
        s.update(energy=480, clock=1)
        failed = observation("failed", 10, command="EAT", tick=1, before=480, failure="no_food",
                             route_index=0, plan_id="p0")
        s["observations"].append(failed)
        predicted = dispatch(failed, 7, predicted_after=1000, food_status="predicted")
        predicted["meal_gain"] = 520
        s["plans"] = [{"id": "p0", "cost_basis": "estimate"}]
        s["events"] = [{"decision_index": 0, "decision_fee": 20, "before": snapshot((5, 1), 500),
                        "after": snapshot((5, 1), 480, tick=1), "observation_ids": ["failed"],
                        "dispatch_forecast": [predicted], "result": {"accepted": True}}]
        scores = evaluate(s)["dispatch_forecasts"]
        self.assertEqual(scores["movement_expenditure"]["scorable"], 0)
        self.assertEqual(scores["refuted_meal_assumptions"], 1)
        self.assertEqual(scores["details"][0]["energy_after_error"], 520)
        self.assertIn("required_food_absent", scores["details"][0]["error_components"])
        predicted.update(predicted_food=False, meal_gain=0, energy_after=480)
        absent = evaluate(s)["dispatch_forecasts"]
        self.assertEqual(absent["refuted_meal_assumptions"], 0)
        self.assertEqual(absent["details"][0]["energy_after_error"], 0)

    def test_recovery_is_lost_between_disclosure_and_control_return(self):
        s = batch_trace()
        recovery = evaluate(s)["false_food_recoverability"]
        self.assertEqual(recovery["supported_at_disclosure_but_not_control_return"], 1)
        detail = recovery["details"][0]
        raw = detail["raw_disclosure_immediate_control_hypothetical"]
        returned = detail["control_return"]
        self.assertTrue(raw["actionable"])
        self.assertEqual(raw["destination"], [6, 3])
        self.assertEqual(raw["required_energy"], 220)
        self.assertFalse(returned["actionable"])
        self.assertEqual(returned["required_energy"], 440)
        self.assertEqual(detail["remaining_committed_commands_at_disclosure"], ["E", "E"])
        self.assertEqual(detail["physical_ticks_until_control_return"], 2)
        self.assertTrue(detail["remaining_plan_depended_on_false_food"])

    def test_later_false_food_bet_is_audited_even_after_correct_first_absence(self):
        s = batch_trace()
        first = forecast(food=False, probability=.2)
        later = forecast("later-positive", sequence=6)
        s["forecasts"] = [first, later]
        s["forecast_resolutions"] = []
        for claim in s["forecasts"]:
            resolve(s, claim, s["observations"][1], False)
        result = evaluate(s)
        self.assertEqual(result["observed_testing"]["primary_first_eligible_forecast_per_cell"]["correct"], 1)
        recovery = result["false_food_recoverability"]
        self.assertEqual(recovery["false_food_targets_disclosed"], 1)
        self.assertEqual(recovery["details"][0]["forecast_id"], "later-positive")

    def test_recovery_accounts_for_fee_before_fifth_eat_command(self):
        s = state()
        s["map_models"][0]["grid"] = ["##############", "#............#", "##############"]
        s["goal"] = [12, 1]
        s["observations"][0]["cells"] = [{"x": 1, "y": 1, "food": True}]
        insufficient = recovery_certificate(s, position=[5, 1], energy=420, cutoff_sequence=3)
        self.assertEqual(insufficient["required_energy"], 440)
        self.assertEqual(insufficient["commands"], ["W", "W", "W", "W", "EAT"])
        self.assertFalse(insufficient["cost_feasible"])
        sufficient = recovery_certificate(s, position=[5, 1], energy=440, cutoff_sequence=3)
        self.assertTrue(sufficient["actionable"])
        self.assertEqual(sufficient["reserve_margin"], 0)

    def test_new_cycle_cannot_eat_at_zero_but_prepared_eat_has_no_cost(self):
        s = state()
        certificate = recovery_certificate(s, position=[3, 1], energy=0, cutoff_sequence=3)
        self.assertEqual(certificate["required_energy"], 20)
        self.assertFalse(certificate["actionable"])
        receipt = observation("eat", 10, command="EAT", start=(3, 1), before=0,
                              gain=1000, ate=True, route_index=0, plan_id="p0")
        # This ledger fixture isolates an already-dispatched EAT after earlier
        # commands consumed the cycle's post-fee reserve.
        s.update(initial_energy=20, energy=1000, position=[3, 1], clock=1)
        s["observations"][0].update(energy_before=20, energy_after=20)
        s["observations"].append(receipt)
        s["events"] = [{"decision_index": 0, "decision_fee": 20, "before": snapshot((3, 1), 20),
                        "after": snapshot((3, 1), 1000, tick=1), "observation_ids": ["eat"],
                        "dispatch_forecast": [dispatch(receipt, 7, food_status="observed")],
                        "result": {"accepted": True}}]
        ledger = evaluate(s)["energy_ledger"]
        self.assertTrue(ledger["reconciles"])
        self.assertEqual(ledger["eating_energy_cost"], 0)
        self.assertEqual(ledger["meal_gain"], 1000)

    def test_recovery_uses_adopted_prior_law_not_merely_future_samples(self):
        s = state()
        s["map_models"][0]["grid"] = ["########", "#.r....#", "########"]
        s["goal"] = [6, 1]
        s["observations"][0]["cells"] = [{"x": 1, "y": 1, "food": True}]
        sample = observation("sample", 7, command="W", start=(3, 1), target=(2, 1), before=500,
                             movement=125, moved=True, terrain="rough")
        s["observations"].append(sample)
        learned = copy.deepcopy(s["execution_models"][0])
        learned.update(id="e1", sequence=8, learned_terrains=["rough"], evidence_ids=["sample"])
        learned["costs"]["rough"] = learned["upper_costs"]["rough"] = 125
        s["execution_models"].append(learned)
        before = recovery_certificate(s, position=[3, 1], energy=250, cutoff_sequence=7)
        after = recovery_certificate(s, position=[3, 1], energy=250, cutoff_sequence=8)
        self.assertEqual(before["required_energy"], 270)
        self.assertFalse(before["actionable"])
        self.assertEqual(after["required_energy"], 245)
        self.assertTrue(after["actionable"])

    def test_terminal_state_disallows_otherwise_affordable_recovery(self):
        s = state()
        certificate = recovery_certificate(s, position=[3, 1], energy=100, cutoff_sequence=3, status="stranded")
        self.assertTrue(certificate["cost_feasible"])
        self.assertFalse(certificate["actionable"])
        self.assertEqual(certificate["certificate"], "no_established_recovery")

    def test_recovery_must_fit_horizon_and_remaining_cycles(self):
        s = state()
        s["horizon"] = 2
        late = recovery_certificate(s, position=[5, 1], energy=500, cutoff_sequence=3, tick=0)
        self.assertFalse(late["actionable"])
        self.assertIsNone(late["required_energy"])
        s["horizon"] = 3
        possible = recovery_certificate(s, position=[5, 1], energy=500, cutoff_sequence=3, tick=0)
        self.assertTrue(possible["actionable"])
        self.assertEqual(possible["commands"], ["W", "W", "EAT"])
        s["horizon"] = 100
        s["max_cycles"] = 1
        no_cycle = recovery_certificate(s, position=[5, 1], energy=500, cutoff_sequence=3, completed_cycles=1)
        self.assertFalse(no_cycle["actionable"])
        self.assertEqual(no_cycle["control_cycles_remaining"], 0)

    def test_goal_certificate_is_distinguished_from_food(self):
        s = state()
        s["goal"] = [6, 1]
        s["observations"][0]["cells"] = []
        certificate = recovery_certificate(s, position=[5, 1], energy=120, cutoff_sequence=3)
        self.assertTrue(certificate["actionable"])
        self.assertEqual(certificate["destination_kind"], "goal")
        self.assertEqual(certificate["commands"], ["E"])
        arrived = recovery_certificate(s, position=[6, 1], energy=0, cutoff_sequence=3, status="reached_goal")
        self.assertEqual(arrived["required_energy"], 0)
        self.assertTrue(arrived["actionable"])

    def test_shadow_paths_and_literal_feasibility_are_separate(self):
        s = state()
        s["plans"] = [
            {"id": "search", "preparation": "search", "reachable": True, "commands": ["E", "EAT"],
             "world_path": [[5, 1], [6, 1], [6, 1]], "required_food": [{"status": "predicted"}],
             "shadow": {"reachable": False, "commands": [], "world_path": [[5, 1]]},
             "projection_influenced_path": True, "projection_influenced_feasibility": True},
            {"id": "literal", "preparation": "literal", "reachable": True, "commands": ["EAT"],
             "world_path": [[5, 1], [5, 1]], "required_food": [{"status": "predicted"}],
             "shadow": {"reachable": False, "commands": ["EAT"], "world_path": [[5, 1], [5, 1]]},
             "projection_influenced_path": False, "projection_influenced_feasibility": True},
        ]
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"], result["invariant_audit"]["issues"])
        influence = result["planning_influence"]
        self.assertEqual(influence["plans_with_changed_path"], 1)
        self.assertEqual(influence["plans_with_changed_feasibility"], 2)
        self.assertEqual(influence["literal_preparations"], 1)
        s["plans"][0]["projection_influenced_path"] = False
        self.assertIn("plan_projection_influenced_path_mismatch", {i["kind"] for i in evaluate(s)["invariant_audit"]["issues"]})

    def test_native_same_cycle_records_support_independent_late_disclosure_audit(self):
        from anticipatory_agents import navigation_resource_agent as native
        from anticipatory_agents.navigation_resource_cases import get_case

        case = get_case("gap6_regular")
        case.update(id="evaluator-native-corridor", width=12, height=3,
                    grid=["############", "#..........#", "############"], start=[1, 1], goal=[10, 1],
                    food=[[1, 1], [9, 1]], landmarks=[], initial_energy=700)
        s = native.new_state(case=case)
        request = {"packet_id": native.packet(s)["packet_id"], "action": "cycle",
                   "rationale": "Test a forecast committed before same-cycle disclosure.",
                   "anticipation": {"expected": "The projected depot may be disclosed during the batch.",
                                    "could_refute": "The first local receipt can show absence."},
                   "updates": {"integrate": True,
                               "capture": [{"anchor": [1, 1], "offsets": [[0, 0]], "label": "depot"}],
                               "project": [{"pattern_id": "pattern-000", "anchor": [5, 1], "probability": .8}]},
                   "commands": ["E", "E", "E", "E"]}
        s, _ = native.apply_decision(s, request)
        result = evaluate(s)
        self.assertTrue(result["invariant_audit"]["passed"], result["invariant_audit"]["issues"])
        self.assertTrue(result["retrospective_private_scoring"]["receipt_truth_audit"]["passed"])
        self.assertEqual(result["false_food_recoverability"]["supported_at_disclosure_but_not_control_return"], 1)
        detail = result["false_food_recoverability"]["details"][0]
        self.assertEqual(detail["physical_ticks_until_control_return"], 2)
        self.assertEqual(detail["raw_disclosure_immediate_control_hypothetical"]["required_energy"], 220)
        self.assertEqual(detail["control_return"]["reserve_margin"], -160)
        self.assertEqual(result["dispatch_forecasts"]["estimate_basis_movement"]["scorable"], 4)


if __name__ == "__main__":
    unittest.main()
