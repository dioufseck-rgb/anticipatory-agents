"""Thermal information boundaries, prospective records and explicit adoption."""

import copy
import json
import unittest
from unittest import mock

from anticipatory_agents import thermal_agent as agent
from anticipatory_agents.thermal_cases import get_case, validate_case
from anticipatory_agents.kernel import digest


def fixture(scenario="clean", *, steps=24, change_step=8):
    case = get_case(scenario)
    case["id"] = "never-public-thermal-case"
    case["private_fixture_metadata"] = "never-public-fixture-metadata"
    case["public"]["steps"] = steps
    for key in ("outdoor_forecast_c", "occupied", "tariff_per_kwh"):
        case["public"][key] = case["public"][key][:steps]
    case["physical"]["outdoor_actual_c"] = case["physical"]["outdoor_actual_c"][:steps]
    case["physical"]["change_step"] = min(change_step, steps)
    return validate_case(case)


def decision(state, action, **fields):
    return {"packet_id": agent.packet(state)["packet_id"], "action": action,
            "rationale": "Independent thermal fixture decision.", **fields}


def act(state, action, **fields):
    return agent.apply_decision(state, decision(state, action, **fields))


def revise(state, **fields):
    return act(state, "revise_models", confidence="provisional",
               evidence_ids=["setup-000"], **fields)


def all_keys(value):
    if isinstance(value, dict):
        return set(value).union(*(all_keys(child) for child in value.values()))
    if isinstance(value, list):
        return set().union(*(all_keys(child) for child in value))
    return set()


class ThermalAgentTests(unittest.TestCase):
    def test_initial_public_packets_are_identical_across_private_conditions(self):
        states = [agent.new_state(fixture(scenario))
                  for scenario in ("clean", "loss", "heater", "both")]
        packets = [agent.packet(state) for state in states]
        self.assertTrue(all(packet == packets[0] for packet in packets))
        forbidden = {"case", "scenario", "physical", "physical_history", "physical_heat_c",
                     "initial_heat_c", "outdoor_actual_c", "change_step", "changed_loss_rate",
                     "changed_gain_c", "private_fixture_metadata", "heat_before_c", "heat_after_c"}
        for state in states:
            for public in (agent.packet(state), agent.public_episode(state), agent.summary(state)):
                self.assertFalse(all_keys(public) & forbidden)
                serialized = json.dumps(public)
                self.assertNotIn("never-public-thermal-case", serialized)
                self.assertNotIn("never-public-fixture-metadata", serialized)
        own = packets[0]["self_model"]
        self.assertEqual(own["id"], own["self_reference"])
        self.assertEqual(own["owns"]["self_model"], own["id"])
        self.assertEqual(own["owns"]["environment_model"], "world-000")
        self.assertEqual(own["owns"]["execution_model"], "execution-000")

    def test_hidden_physics_cannot_change_packet_or_plan_before_observation(self):
        ordinary = agent.new_state(fixture())
        hidden = copy.deepcopy(ordinary)
        hidden["physical_heat_c"] = 2.0
        hidden["case"]["physical"]["loss_rate"] = .1
        hidden["case"]["physical"]["gain_c"] = .6
        hidden["case"]["physical"]["outdoor_actual_c"][0] = 3.0
        self.assertEqual(agent.packet(ordinary), agent.packet(hidden))
        ordinary, normal_plan = act(ordinary, "replan")
        hidden, hidden_plan = act(hidden, "replan")
        self.assertEqual(normal_plan, hidden_plan)
        ordinary, normal_result = act(ordinary, "advance", steps=1)
        hidden, hidden_result = act(hidden, "advance", steps=1)
        self.assertEqual(ordinary["expectations"], hidden["expectations"])
        self.assertNotEqual(normal_result["observations"][0]["temperature_after_c"],
                            hidden_result["observations"][0]["temperature_after_c"])
        for public in (hidden_result, agent.packet(hidden), agent.public_episode(hidden)):
            self.assertFalse(all_keys(public) & {"physical_heat_c", "heat_before_c", "heat_after_c",
                                                "physical_history", "physical", "outdoor_actual_c"})

    def test_paid_diagnostic_identifies_an_interval_without_adopting_or_replanning(self):
        state = agent.new_state(fixture("both", change_step=0))
        old_world = copy.deepcopy(agent.current_world_model(state))
        old_execution = copy.deepcopy(agent.current_execution_model(state))
        old_plan = copy.deepcopy(agent.installed_plan(state))
        measured, result = act(state, "test_heater")
        sample = result["diagnostic"]
        gain = ((sample["heat_after_c"] - sample["rho"] * sample["heat_before_c"])
                / ((1 - sample["rho"]) * sample["power"]))
        loss = ((sample["temperature_after_c"] - sample["temperature_before_c"] - sample["heat_after_c"])
                / (sample["outdoor_c"] - sample["temperature_before_c"]))
        self.assertAlmostEqual(gain, 1.05)
        self.assertAlmostEqual(loss, .075)
        self.assertEqual((sample["step"], sample["return_step"]), (0, 1))
        self.assertEqual(sample["observation_id"], result["observation"]["id"])
        self.assertGreater(result["observation"]["energy_kwh"], 0)
        self.assertEqual((measured["clock"], measured["diagnostic_used"], measured["revision_used"],
                          measured["plan_used"]), (1, 1, 0, 1))
        self.assertEqual(agent.current_world_model(measured), old_world)
        self.assertEqual(agent.current_execution_model(measured), old_execution)
        self.assertEqual(agent.installed_plan(measured), old_plan)
        self.assertEqual((state["clock"], state["diagnostic_used"]), (0, 0))
        self.assertFalse(all_keys(sample) & {"loss_rate", "gain_c", "scenario", "change_step"})
        adopted, _ = act(measured, "revise_models", loss_rate=loss, gain_c=gain,
                         heat_state_c=sample["heat_after_c"], confidence="supported",
                         evidence_ids=[sample["id"]])
        self.assertEqual(agent.estimated_heat(adopted), sample["heat_after_c"])
        self.assertEqual(agent.installed_plan(adopted), old_plan)
        self.assertEqual(adopted["world_belief"]["evidence_ids"], [sample["id"]])

    def test_inspection_uses_plan_but_test_overrides_one_interval_without_rewriting_it(self):
        state = agent.new_state(fixture())
        # A reactive unoccupied interval commands zero at the initial 17 C.
        state, _ = act(state, "replan", policy="thermostat")
        original = copy.deepcopy(agent.installed_plan(state))
        self.assertEqual(original["commands"][0]["power"], 0)
        inspected, inspection = act(state, "inspect_heater")
        tested, test = act(state, "test_heater")
        self.assertEqual(inspection["observation"]["power"], 0)
        self.assertEqual(inspection["observation"]["energy_kwh"], 0)
        self.assertEqual(test["observation"]["power"], 1)
        self.assertIsNone(tested["expectations"][0]["prepared_expectation"])
        self.assertIsNotNone(inspected["expectations"][0]["prepared_expectation"])
        for branch in (inspected, tested):
            self.assertEqual(agent.installed_plan(branch), original)
            self.assertTrue(agent.packet(branch)["installed_plan"]["exhausted"])
        tested, after = act(tested, "advance", steps=1)
        self.assertEqual(after["observations"][0]["power"], 0)
        self.assertGreater(tested["physical_heat_c"], 0)  # Stored heat persists after power ends.

    def test_revising_model_changes_prediction_but_same_prepared_command_still_executes(self):
        state = agent.new_state(fixture())
        original_plan = copy.deepcopy(agent.installed_plan(state))
        revised, _ = revise(state, loss_rate=.12, gain_c=.6)
        self.assertEqual(agent.installed_plan(revised), original_plan)
        self.assertEqual((revised["clock"], revised["plan_used"], revised["revision_used"]), (0, 1, 1))
        baseline, baseline_result = act(state, "advance", steps=1)
        stale, stale_result = act(revised, "advance", steps=1)
        before = baseline_result["observations"][0]
        after = stale_result["observations"][0]
        self.assertEqual(before["power"], after["power"])
        self.assertEqual(before["temperature_after_c"], after["temperature_after_c"])
        self.assertEqual(before["prepared_expected_temperature_c"], after["prepared_expected_temperature_c"])
        self.assertNotEqual(before["current_model_expected_temperature_c"], after["current_model_expected_temperature_c"])
        replanned, _ = act(revised, "replan")
        dependencies = agent.installed_plan(replanned)["dependencies"]
        self.assertEqual(dependencies["world_model_id"], "world-001")
        self.assertEqual(dependencies["execution_model_id"], "execution-001")
        self.assertEqual(replanned["plans"][0], original_plan)
        self.assertEqual(replanned["plan_used"], 2)

    def test_heat_estimate_uses_owned_anchor_and_gain_prospectively(self):
        state = agent.new_state(fixture("heater", change_step=0))
        state, _ = act(state, "advance", steps=2)
        old_estimate = agent.estimated_heat(state)
        self.assertNotEqual(old_estimate, state["physical_heat_c"])
        revised, _ = revise(state, gain_c=.9)
        execution = agent.current_execution_model(revised)
        self.assertEqual(execution["reference_step"], 2)
        self.assertEqual(execution["heat_state_c"], old_estimate)
        self.assertEqual(agent.estimated_heat(revised), old_estimate)
        advanced, result = act(revised, "advance", steps=1)
        power = result["observations"][0]["power"]
        self.assertAlmostEqual(agent.estimated_heat(advanced), .5 * old_estimate + .5 * .9 * power)
        anchored, _ = revise(advanced, heat_state_c=.2)
        self.assertEqual(agent.current_execution_model(anchored)["gain_c"], .9)
        self.assertEqual(agent.current_execution_model(anchored)["reference_step"], 3)
        self.assertEqual(agent.estimated_heat(anchored), .2)
        world_only, _ = revise(anchored, loss_rate=.04)
        self.assertEqual(agent.current_execution_model(world_only), agent.current_execution_model(anchored))
        self.assertEqual(agent.estimated_heat(world_only), .2)

    def test_expectations_and_command_are_committed_before_world_execution(self):
        state = agent.new_state(fixture("both", change_step=0))
        real_execute = agent.execute_step
        captured = []

        def spy(*args, **kwargs):
            self.assertEqual(len(state["expectations"]), 1)
            expectation = state["expectations"][0]
            self.assertEqual(expectation["step"], 0)
            self.assertEqual(expectation["commitment_hash"],
                             digest({key: value for key, value in expectation.items() if key != "commitment_hash"}))
            self.assertEqual(expectation["prepared_expectation"], agent.installed_plan(state)["commands"][0])
            self.assertEqual(state["issued_commands"][0]["expectation_id"], expectation["id"])
            self.assertEqual(state["physical_history"], [])
            self.assertEqual(state["observations"], [])
            captured.append(copy.deepcopy(expectation))
            return real_execute(*args, **kwargs)

        anticipation = {"next_temperature_c": 17.0, "reason": "A prospective temperature prediction."}
        with mock.patch.object(agent, "execute_step", side_effect=spy):
            observation = agent._advance_one(state, anticipation=anticipation)
        self.assertEqual(state["expectations"], captured)
        expected = captured[0]
        predicted_heat = .5 * expected["estimated_heat_before_c"] + .5 * 1.4 * expected["power"]
        predicted_temperature = 17 + .05 * (8 - 17) + predicted_heat
        self.assertAlmostEqual(expected["current_model_expected_temperature_c"], predicted_temperature)
        self.assertAlmostEqual(observation["current_model_residual_c"],
                               observation["temperature_after_c"] - predicted_temperature)
        self.assertAlmostEqual(observation["controller_residual_c"], observation["temperature_after_c"] - 17)
        anticipation["next_temperature_c"] = 99
        self.assertEqual(expected["controller_prediction"]["next_temperature_c"], 17)

    def test_controller_prediction_is_scored_only_for_first_interval_of_batch(self):
        state = agent.new_state(fixture())
        state, result = act(state, "advance", steps=3,
                            anticipation={"next_temperature_c": 18, "reason": "Batch first outcome."})
        rows = result["observations"]
        self.assertIsNotNone(rows[0]["controller_residual_c"])
        self.assertTrue(all(row["controller_residual_c"] is None for row in rows[1:]))
        summary = agent.summary(state)
        self.assertEqual(summary["controller_predictions_submitted"], 1)
        self.assertEqual(summary["controller_prediction_mae_c"], abs(rows[0]["temperature_after_c"] - 18))
        self.assertEqual([row["step"] for row in state["expectations"]], [0, 1, 2])

    def test_invalid_inputs_and_combined_revision_are_atomic(self):
        state = agent.new_state(fixture())
        original = copy.deepcopy(state)
        invalid = [
            decision(state, "advance", steps=True),
            decision(state, "advance", steps=0),
            decision(state, "advance", steps=5),
            decision(state, "advance", steps=1, power=1),
            decision(state, [], steps=1),
            decision(state, "replan", policy="oracle"),
            decision(state, "replan", anticipation={"next_temperature_c": 18, "reason": "x"}),
            decision(state, "test_heater", anticipation={"next_temperature_c": 18, "reason": "x"}),
            decision(state, "advance", steps=1, anticipation={"next_temperature_c": float("nan"), "reason": "x"}),
            decision(state, "advance", steps=1, anticipation={"next_temperature_c": 10**1000, "reason": "x"}),
            decision(state, "advance", steps=1, anticipation={"next_temperature_c": 18, "reason": "x", "extra": 0}),
            decision(state, "revise_models", loss_rate=.1, gain_c=4, confidence="supported", evidence_ids=["setup-000"]),
            decision(state, "revise_models", loss_rate=.1, heat_state_c=-1, confidence="supported", evidence_ids=["setup-000"]),
            decision(state, "revise_models", loss_rate=float("nan"), confidence="supported", evidence_ids=["setup-000"]),
            decision(state, "revise_models", loss_rate=.1, confidence="certain", evidence_ids=["setup-000"]),
            decision(state, "revise_models", loss_rate=.1, confidence="supported", evidence_ids=["future-999"]),
            decision(state, "revise_models", loss_rate=.1, confidence="supported", evidence_ids=[]),
            decision(state, "revise_models", loss_rate=.1, confidence="supported", evidence_ids=["setup-000", "setup-000"]),
            decision(state, "revise_models", confidence="supported", evidence_ids=["setup-000"]),
            {**decision(state, "advance", steps=1), "packet_id": "stale"},
        ]
        for index, payload in enumerate(invalid):
            with self.subTest(index=index), self.assertRaises(ValueError):
                agent.apply_decision(state, payload)
            self.assertEqual(state, original)

    def test_failure_during_second_interval_rolls_back_entire_batch(self):
        state = agent.new_state(fixture())
        original = copy.deepcopy(state)
        real_execute = agent.execute_step

        def fail_second(*args, **kwargs):
            if kwargs["step"] == 1:
                raise ValueError("Injected local simulator failure")
            return real_execute(*args, **kwargs)

        with mock.patch.object(agent, "execute_step", side_effect=fail_second), self.assertRaises(ValueError):
            act(state, "advance", steps=2)
        self.assertEqual(state, original)

    def test_budgets_charge_initial_plan_and_failed_actions_leave_state_unchanged(self):
        state = agent.new_state(fixture(), diagnostic_budget=0, plan_budget=1, revision_budget=0)
        original = copy.deepcopy(state)
        self.assertEqual(state["plan_used"], 1)
        for action, fields in (("inspect_heater", {}), ("test_heater", {}), ("replan", {}),
                               ("revise_models", {"gain_c": 1.0, "confidence": "provisional", "evidence_ids": ["setup-000"]})):
            with self.subTest(action=action), self.assertRaises(ValueError):
                act(state, action, **fields)
            self.assertEqual(state, original)
        packet = agent.packet(state)
        self.assertEqual((packet["diagnostics_remaining"], packet["model_revisions_remaining"],
                          packet["plan_installations_remaining"]), (0, 0, 0))

    def test_end_of_episode_stops_batches_and_allows_final_paid_interval(self):
        state = agent.new_state(fixture(steps=3))
        finished, result = act(state, "advance", steps=4)
        self.assertEqual((finished["clock"], len(result["observations"])), (3, 3))
        self.assertTrue(agent.done(finished))
        self.assertTrue(agent.packet(finished)["done"])
        state, _ = act(state, "advance", steps=2)
        finished_diagnostic, result = act(state, "test_heater")
        self.assertEqual(result["diagnostic"]["return_step"], 3)
        self.assertTrue(agent.done(finished_diagnostic))
        for ended in (finished, finished_diagnostic):
            original = copy.deepcopy(ended)
            with self.assertRaises(ValueError):
                agent.apply_decision(ended, {"packet_id": "expired", "action": "replan", "rationale": "Too late."})
            self.assertEqual(ended, original)

    def test_diagnostic_at_change_boundary_measures_only_its_actual_interval(self):
        state = agent.new_state(fixture("both"))
        state, _ = act(state, "advance", steps=4)
        state, _ = act(state, "advance", steps=3)
        state, prior = act(state, "test_heater")
        state, changed = act(state, "test_heater")
        gains = []
        for result in (prior, changed):
            sample = result["diagnostic"]
            gains.append((sample["heat_after_c"] - .5 * sample["heat_before_c"]) / .5)
        self.assertEqual([prior["diagnostic"]["step"], changed["diagnostic"]["step"]], [7, 8])
        self.assertAlmostEqual(gains[0], 1.4)
        self.assertAlmostEqual(gains[1], 1.05)
        self.assertEqual(agent.current_execution_model(state)["gain_c"], 1.4)

    def test_exhausted_plan_defaults_to_zero_and_retains_model_predictions(self):
        state = agent.new_state(fixture())
        original = copy.deepcopy(agent.installed_plan(state))
        state, _ = act(state, "advance", steps=4)
        state, result = act(state, "advance", steps=4)
        self.assertEqual([row["power"] for row in result["observations"][-2:]], [0, 0])
        self.assertTrue(all(row["prepared_plan_residual_c"] is None for row in result["observations"][-2:]))
        self.assertTrue(all(row["current_model_residual_c"] is not None for row in result["observations"][-2:]))
        self.assertEqual(agent.installed_plan(state), original)
        self.assertEqual(state["plan_used"], 1)
        self.assertEqual(len(state["expectations"]), 8)
        self.assertTrue(agent.packet(state)["installed_plan"]["exhausted"])

    def test_support_is_a_claim_and_public_views_are_detached(self):
        state = agent.new_state(fixture())
        revised, _ = act(state, "revise_models", loss_rate=.19, gain_c=.01,
                         confidence="supported", evidence_ids=["setup-000"])
        self.assertEqual(agent.current_world_model(revised)["loss_rate"], .19)
        self.assertEqual(revised["world_belief"]["confidence"], "supported")
        original = copy.deepcopy(revised)
        packet = agent.packet(revised)
        packet["owned_world_model"]["loss_rate"] = .001
        packet["installed_plan"]["commands"][0]["power"] = 99
        packet["public_task"]["occupied"][0] = True
        public = agent.public_episode(revised)
        public["world_models"][0]["loss_rate"] = .001
        self.assertEqual(revised, original)

    def test_summary_primary_score_counts_all_required_bands(self):
        case = fixture(steps=6)
        case["public"]["initial_temperature_c"] = 15.0
        case["physical"]["gain_c"] = 0.0
        state = agent.new_state(case)
        state, _ = act(state, "advance", steps=4)
        state, _ = act(state, "advance", steps=4)
        summary = agent.summary(state)
        self.assertGreater(summary["occupied_violation_degree_minutes"], 0)
        self.assertGreater(summary["unoccupied_violation_degree_minutes"], 0)
        self.assertAlmostEqual(summary["comfort_violation_degree_minutes"],
                               summary["occupied_violation_degree_minutes"] + summary["unoccupied_violation_degree_minutes"])
        self.assertEqual(summary["score_vector"], [summary["comfort_violation_degree_minutes"], summary["electricity_cost"]])
        self.assertNotIn("final_actual_heat_c", summary)
        self.assertIn("final_actual_heat_c", agent.summary(state, evaluator=True))


if __name__ == "__main__":
    unittest.main()
