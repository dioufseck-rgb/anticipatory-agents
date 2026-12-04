"""Synthetic integration checks for the V0.6 agent's causal boundaries.

No real facility trace is loaded and these decisions are test fixtures, not an
LLM strategy or a prospective evaluation.
"""

import copy
from datetime import datetime, timedelta
import math
import statistics
import unittest
from unittest.mock import patch

from anticipatory_agents import facility_agent as agent
from anticipatory_agents.energy_models import forecast


def fixture():
    beginning = datetime(2020, 1, 1)
    return [{"timestamp": (beginning + timedelta(hours=i)).isoformat(),
             "demand_kwh": .3 + .01 * (i % 24) + .02 * ((i // 24) % 5),
             "source_value": 1000.0 + i}
            for i in range(528)]


def new_state(**kwargs):
    return agent.new_state(fixture(), start_origin=504, hours=24,
                           agent_id="synthetic-agent", **kwargs)


def decision(state, action, **fields):
    return {"packet_id": agent.packet(state)["packet_id"], "action": action,
            "rationale": "Synthetic integration verification.", **fields}


def act(state, action, **fields):
    return agent.apply_decision(state, decision(state, action, **fields))


def advance_to(state, hour):
    while state["clock"] < hour:
        state, _ = act(state, "advance", hours=min(4, hour - state["clock"]))
    return state


def nested_keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from nested_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from nested_keys(item)


class FacilityAgentTests(unittest.TestCase):
    def assert_no_private_scores(self, value):
        forbidden = {"scenario", "true_delay", "adapter", "physical_history",
                     "ready_at", "outcome_predictions", "prediction_check_statuses",
                     "final_delay_model_correct", "model_revision_plan_repair"}
        self.assertFalse(forbidden.intersection(nested_keys(value)))

    def assert_atomic_rejection(self, state, invalid, message=None):
        before = agent.canonical(state).encode("utf-8")
        if message is None:
            with self.assertRaises((ValueError, TypeError)):
                agent.apply_decision(state, invalid)
        else:
            with self.assertRaisesRegex(ValueError, message):
                agent.apply_decision(state, invalid)
        self.assertEqual(agent.canonical(state).encode("utf-8"), before)

    def test_scenarios_have_identical_public_states_before_intervention(self):
        states = [new_state(scenario=name) for name in ("clean", "demand", "delay")]

        def compare_public():
            for projection in (agent.packet, agent.public_episode, agent.history, agent.summary):
                values = [agent.canonical(projection(state)) for state in states]
                self.assertEqual(values[0], values[1])
                self.assertEqual(values[0], values[2])
                self.assert_no_private_scores(projection(states[0]))

        compare_public()
        # The job at hour 4 may be learned and planned for in every case; no
        # intervention is applied until interval 6 actually executes.
        for action, fields in (("advance", {"hours": 4}), ("replan", {}),
                               ("advance", {"hours": 2})):
            transitions = [act(state, action, **fields) for state in states]
            states = [item[0] for item in transitions]
            self.assertEqual(transitions[0][1], transitions[1][1])
            self.assertEqual(transitions[0][1], transitions[2][1])
            compare_public()
        self.assertEqual([state["clock"] for state in states], [6, 6, 6])

    def test_unseen_values_and_true_queue_do_not_influence_packet_or_planner(self):
        state = advance_to(new_state(scenario="delay"), 8)
        self.assertTrue(state["adapter"]["queue"])
        changed_future = copy.deepcopy(state)
        for index in range(changed_future["cursor"], len(changed_future["trace"])):
            changed_future["trace"][index]["demand_kwh"] = 12.0 + index % 3
            changed_future["trace"][index]["source_value"] = 90000.0 + index
        changed_queue = copy.deepcopy(state)
        changed_queue["adapter"]["queue"][0].update(
            command_id="private-queue-sentinel", ready_at=900,
            command={"battery_kw": 0.0, "jobs": {}})
        changed_both = copy.deepcopy(changed_future)
        changed_both["adapter"] = copy.deepcopy(changed_queue["adapter"])

        for changed in (changed_future, changed_queue, changed_both):
            for projection in (agent.packet, agent.public_episode, agent.history,
                               agent.expected_pipeline):
                self.assertEqual(projection(state), projection(changed))

        # Capture the numerical planner's actual call, rather than checking
        # only its output: future demand and the true queue are not inputs.
        with patch.object(agent, "plan_facility", wraps=agent.plan_facility) as planner:
            ordinary, ordinary_result = act(state, "replan")
            changed, changed_result = act(changed_both, "replan")
        self.assertEqual(planner.call_count, 2)
        self.assertEqual(planner.call_args_list[0], planner.call_args_list[1])
        self.assertEqual(ordinary_result, changed_result)
        self.assertEqual(agent.packet(ordinary), agent.packet(changed))
        self.assertEqual(agent.public_episode(ordinary), agent.public_episode(changed))
        self.assertNotEqual(ordinary["adapter"], changed["adapter"])

    def test_jobs_are_unknown_until_release_and_plan_knowledge_is_persistent(self):
        state = new_state()
        for value in (agent.packet(state), agent.public_episode(state), agent.installed_plan(state)):
            serialized = agent.canonical(value)
            self.assertNotIn("job-B", serialized)
            self.assertNotIn("job-C", serialized)
        plan_before = agent.canonical(agent.installed_plan(state))
        self.assertEqual(agent.installed_plan(state)["dependencies"]["known_job_ids"], ["job-A"])

        state = advance_to(state, 3)
        self.assertNotIn("job-B", agent.canonical(agent.packet(state)))
        state = advance_to(state, 4)
        self.assertEqual([job["id"] for job in agent.packet(state)["released_jobs"]],
                         ["job-A", "job-B"])
        self.assertNotIn("job-C", agent.canonical(agent.public_episode(state)))
        self.assertEqual(agent.canonical(agent.installed_plan(state)), plan_before)
        state, _ = act(state, "replan")
        self.assertEqual(agent.installed_plan(state)["dependencies"]["known_job_ids"],
                         ["job-A", "job-B"])
        self.assertNotIn("job-C", agent.canonical(agent.installed_plan(state)))

    def test_revision_changes_owned_beliefs_without_replacing_plan_or_pending_pulses(self):
        state = advance_to(new_state(scenario="delay"), 8)
        state, _ = act(state, "inspect_execution")
        self.assertTrue(state["adapter"]["queue"])
        old_plans = agent.canonical(state["plans"]).encode("utf-8")
        old_adapter = agent.canonical(state["adapter"]).encode("utf-8")
        old_issued = copy.deepcopy(state["issued_commands"])
        old_dependencies = copy.deepcopy(agent.installed_plan(state)["dependencies"])

        revised, result = act(state, "revise_models", world_expression="mean7 + 0.2",
                              delay_hours=1, confidence="supported",
                              evidence_ids=["observation-007", "inspection-000"])
        self.assertEqual(revised["clock"], state["clock"])
        self.assertEqual(revised["cursor"], state["cursor"])
        self.assertEqual(agent.canonical(revised["plans"]).encode("utf-8"), old_plans)
        self.assertEqual(agent.canonical(revised["adapter"]).encode("utf-8"), old_adapter)
        self.assertEqual(revised["issued_commands"], old_issued)
        self.assertNotEqual(revised["active_world_model_id"], state["active_world_model_id"])
        self.assertNotEqual(revised["active_execution_model_id"], state["active_execution_model_id"])
        self.assertEqual(result["installed_plan_id"], state["active_plan_id"])
        public = agent.packet(revised)
        self.assertEqual(public["self_model"]["owns"]["environment_model"], revised["active_world_model_id"])
        self.assertEqual(public["self_model"]["owns"]["execution_model"], revised["active_execution_model_id"])
        self.assertEqual(public["self_model"]["installed_plan_dependencies"], old_dependencies)

        replanned, result = act(revised, "replan")
        dependencies = result["plan"]["dependencies"]
        self.assertNotEqual(replanned["active_plan_id"], revised["active_plan_id"])
        self.assertEqual(dependencies["world_model_id"], revised["active_world_model_id"])
        self.assertEqual(dependencies["execution_model_id"], revised["active_execution_model_id"])
        self.assertEqual(dependencies["assumed_delay_hours"], 1)
        self.assertEqual(dependencies["observed_history_count"], 504 + revised["clock"])
        self.assertEqual(dependencies["known_job_ids"], ["job-A", "job-B"])
        self.assertEqual(replanned["clock"], revised["clock"])
        self.assertEqual(agent.canonical(replanned["adapter"]).encode("utf-8"), old_adapter)
        self.assertEqual(agent.canonical(replanned["plans"][:-1]).encode("utf-8"), old_plans)
        pending = revised["inspections"][-1]["pending"][0]
        self.assertEqual(result["plan"]["expected_pipeline_input"][0]["id"], pending["command_id"])
        self.assertEqual(result["plan"]["predicted_hourly"][0]["command"], pending["command"])

    def test_world_diagnostic_uses_only_prefix_before_its_one_hour_cost(self):
        state = advance_to(new_state(), 4)
        observed_before = agent.history(state)
        changed = copy.deepcopy(state)
        for row in changed["trace"][changed["cursor"]:]:
            row["demand_kwh"] = 7.0
        original_plan = agent.canonical(agent.installed_plan(state))
        diagnosed, result = act(state, "analyze_world", expression="lag24", validation_hours=6)
        other, other_result = act(changed, "analyze_world", expression="lag24", validation_hours=6)
        validation = result["validation"]
        self.assertEqual(validation, other_result["validation"])
        self.assertNotEqual(result["observations"][0]["base_demand_kwh"],
                            other_result["observations"][0]["base_demand_kwh"])
        self.assertEqual(validation["started_at_hour"], 4)
        self.assertEqual(validation["returned_at_hour"], 5)
        self.assertEqual(validation["history_count"], len(observed_before))
        self.assertEqual(validation["history_cutoff"], observed_before[-1]["timestamp"])
        self.assertEqual(validation["validation_end_index_exclusive"], len(observed_before))
        self.assertEqual(validation["origin_start"], len(observed_before) - 6)
        newly_observed_time = result["observations"][0]["timestamp"]
        for label in ("candidate", "incumbent"):
            record = validation[label]
            errors = []
            for fold in record["folds"]:
                origin = fold["origin_index"]
                expected = forecast(record["expression"], observed_before[:origin], 1)[0]
                self.assertLess(origin, len(observed_before))
                self.assertEqual(fold["timestamp"], observed_before[origin]["timestamp"])
                self.assertNotEqual(fold["timestamp"], newly_observed_time)
                self.assertEqual(fold["training_cutoff"], observed_before[origin - 1]["timestamp"])
                self.assertEqual(fold["forecast"], expected)
                self.assertEqual(fold["actual"], observed_before[origin]["demand_kwh"])
                errors.append(expected - fold["actual"])
            self.assertAlmostEqual(record["mae"], statistics.fmean(abs(error) for error in errors))
            self.assertAlmostEqual(record["bias"], statistics.fmean(errors))
            self.assertAlmostEqual(record["rmse"], math.sqrt(statistics.fmean(error * error for error in errors)))
        self.assertEqual(diagnosed["diagnostic_used"], state["diagnostic_used"] + 1)
        self.assertEqual(diagnosed["clock"], state["clock"] + 1)
        self.assertEqual(diagnosed["active_world_model_id"], state["active_world_model_id"])
        self.assertEqual(agent.canonical(agent.installed_plan(diagnosed)), original_plan)
        self.assertEqual(len(diagnosed["issued_commands"]), len(state["issued_commands"]) + 1)
        self.assertEqual(other["clock"], diagnosed["clock"])

    def test_execution_receipts_require_paid_inspection(self):
        state = advance_to(new_state(scenario="delay"), 8)
        for value in (agent.packet(state), agent.public_episode(state), agent.history(state), agent.summary(state)):
            self.assert_no_private_scores(value)
            self.assertFalse({"delivered_at", "ready_at", "receipts", "pending"}.intersection(nested_keys(value)))
        inspected, result = act(state, "inspect_execution")
        self.assertEqual(inspected["clock"], state["clock"] + 1)
        self.assertEqual(inspected["diagnostic_used"], state["diagnostic_used"] + 1)
        self.assertEqual(inspected["active_plan_id"], state["active_plan_id"])
        record = result["inspection"]
        self.assertEqual(record["observed_at_hour"], inspected["clock"])
        self.assertTrue(record["receipts"])
        self.assertTrue(record["pending"])
        self.assertTrue(any(r["delivered_at"] - r["accepted_at"] == 1 for r in record["receipts"]))
        self.assertEqual(set(record["receipts"][0]),
                         {"command_id", "plan_id", "accepted_at", "delivered_at", "command"})
        self.assertEqual(set(record["pending"][0]), {"command_id", "plan_id", "accepted_at", "command"})
        self.assertIn(record["id"], agent.packet(inspected)["available_evidence_ids"])
        self.assertIn(record, agent.public_episode(inspected)["inspections"])
        self.assert_no_private_scores(result)
        # Paying for an inspection does not broaden ordinary meter telemetry.
        self.assertFalse({"delivered_at", "ready_at", "receipts", "pending"}.intersection(
            nested_keys(result["observations"])))

    def test_predictions_precede_action_and_scoring_is_private_with_unresolved_final_pulse(self):
        state = advance_to(new_state(scenario="delay"), 6)
        old_state = agent.canonical(state)
        before_action = []
        advance = agent._advance_one

        def observe_registration(working):
            prediction = working["predictions"][-1]
            before_action.append(copy.deepcopy(prediction))
            self.assertEqual(prediction["created_at_hour"], working["clock"])
            self.assertEqual(prediction["created_at_decision"], working["decision_index"])
            self.assertEqual(prediction["plan_id"], working["active_plan_id"])
            self.assertEqual(prediction["world_model_id"], working["active_world_model_id"])
            self.assertEqual(prediction["execution_model_id"], working["active_execution_model_id"])
            self.assertNotIn(prediction["next_command_id"],
                             {command["command_id"] for command in working["issued_commands"]})
            return advance(working)

        anticipation = {"next_command_delay_hours": 0,
                        "job_completion_by": [{"job_id": "job-B", "hour": 8}],
                        "reason": "Deliberately fallible predictions in a synthetic test."}
        with patch.object(agent, "_advance_one", side_effect=observe_registration):
            pending, result = act(state, "advance", hours=1, anticipation=anticipation)
        self.assertEqual(agent.canonical(state), old_state)
        self.assertEqual(len(before_action), 1)
        self.assertEqual(pending["predictions"][0], before_action[0])
        private = agent.summary(pending, evaluator=True)["outcome_predictions"][0]
        self.assertEqual([check["status"] for check in private["checks"]], ["unresolved", "unresolved"])

        resolved, _ = act(pending, "advance", hours=1)
        private = agent.summary(resolved, evaluator=True)["outcome_predictions"][0]
        self.assertEqual(private["checks"][0]["actual"], 1)
        self.assertEqual([check["status"] for check in private["checks"]], ["contradicted", "contradicted"])
        self.assertEqual(resolved["predictions"], pending["predictions"])
        for value in (result, agent.packet(resolved), agent.public_episode(resolved), agent.summary(resolved)):
            self.assert_no_private_scores(value)
        self.assertNotIn("checks", agent.public_episode(resolved)["predictions"][0])
        with patch.object(agent, "evaluate_predictions", side_effect=AssertionError("private scorer called")):
            agent.packet(resolved)
            agent.public_episode(resolved)
            agent.summary(resolved)

        state = advance_to(resolved, 23)
        with patch.object(agent, "_advance_one", side_effect=observe_registration):
            final, result = act(state, "advance", hours=1, anticipation={
                "next_command_delay_hours": 1, "reason": "The last pulse may remain outside the episode."})
        final_prediction = final["predictions"][-1]
        self.assertEqual(final_prediction["created_at_hour"], 23)
        self.assertEqual(final_prediction["next_command_id"], "command-023")
        self.assertIn("command-023", {command["command_id"] for command in final["adapter"]["queue"]})
        self.assertNotIn("command-023", {receipt["command_id"] for receipt in final["adapter"]["receipts"]})
        check = agent.summary(final, evaluator=True)["outcome_predictions"][-1]["checks"][0]
        self.assertEqual(check["status"], "unresolved")
        self.assertIsNone(check["actual"])
        self.assertTrue(agent.packet(final)["done"])
        for value in (result, agent.packet(final), agent.public_episode(final), agent.summary(final)):
            self.assert_no_private_scores(value)

    def test_invalid_schema_formulas_and_partial_revisions_are_atomic(self):
        state = new_state()
        valid = decision(state, "advance", hours=1)
        invalid = [None, [], {**valid, "packet_id": "stale"},
                   {**valid, "action": "unknown"}, {**valid, "private_truth": True},
                   {key: value for key, value in valid.items() if key != "rationale"},
                   {**valid, "rationale": ""}]
        invalid.extend({**valid, "hours": value} for value in (0, 5, True, 1.5, None))
        invalid.extend([
            decision(state, "inspect_execution", hours=1),
            decision(state, "replan", anticipation={"next_command_delay_hours": 0, "reason": "Invalid action."}),
            {**valid, "anticipation": {"next_command_delay_hours": True, "reason": "Invalid type."}},
            {**valid, "anticipation": {"job_completion_by": [{"job_id": "job-B", "hour": 8}], "reason": "Unreleased job."}},
            {**valid, "anticipation": {"job_completion_by": [{"job_id": "job-A", "hour": 0}], "reason": "Nonprospective hour."}},
            {**valid, "hours": 0, "anticipation": {"next_command_delay_hours": 0, "reason": "Rollback a registered prediction."}},
            decision(state, "revise_models", delay_hours=1, confidence="supported", evidence_ids=[]),
            decision(state, "revise_models", delay_hours=1, confidence="provisional", evidence_ids=["missing"]),
            decision(state, "revise_models", delay_hours=1, confidence="provisional", evidence_ids=["setup-000", "setup-000"]),
            decision(state, "revise_models", world_expression="mean7 + 0.1", delay_hours=2,
                     confidence="provisional", evidence_ids=["setup-000"]),
            decision(state, "analyze_world", expression="lag24", validation_hours=5),
        ])
        for expression in ("__import__('os')", "1 / 0", "21", "-1", "mean7 if"):
            invalid.append(decision(state, "revise_models", world_expression=expression,
                                    confidence="provisional", evidence_ids=["setup-000"]))
            invalid.append(decision(state, "analyze_world", expression=expression, validation_hours=6))
        for number, value in enumerate(invalid):
            with self.subTest(case=number):
                self.assert_atomic_rejection(state, value)

    def test_exhausted_budgets_reject_atomically_even_after_prediction_registration(self):
        state = new_state(diagnostic_budget=1, plan_budget=2, revision_budget=1)
        state, _ = act(state, "inspect_execution")
        state, _ = act(state, "revise_models", world_expression="mean7 + 0.1",
                       confidence="provisional", evidence_ids=["observation-000"])
        state, _ = act(state, "replan")
        public = agent.packet(state)
        for key in ("diagnostics_remaining", "plan_installations_remaining", "model_revisions_remaining"):
            self.assertEqual(public[key], 0)
        anticipation = {"next_command_delay_hours": 0, "reason": "Must roll back when the budget is exhausted."}
        invalid = [decision(state, "inspect_execution", anticipation=anticipation),
                   decision(state, "analyze_world", expression="lag24", validation_hours=6, anticipation=anticipation),
                   decision(state, "revise_models", delay_hours=1, confidence="provisional", evidence_ids=[]),
                   decision(state, "replan")]
        for value in invalid:
            with self.subTest(action=value["action"]):
                self.assert_atomic_rejection(state, value, "budget exhausted")


if __name__ == "__main__":
    unittest.main()
