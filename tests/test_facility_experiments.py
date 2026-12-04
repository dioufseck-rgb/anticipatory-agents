import copy
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

from anticipatory_agents import facility_agent as agent
from anticipatory_agents import facility_experiments as experiments
from anticipatory_agents.facility_world import FacilityConfig, execute_hour, new_jobs


def synthetic_rows(hours=528):
    start = datetime(2020, 1, 1)
    return [{"timestamp": (start + timedelta(hours=hour)).isoformat(),
             "demand_kwh": .4 + (.3 if 16 <= hour % 24 <= 20 else 0)}
            for hour in range(hours)]


class FacilityExperimentsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Synthetic data only. The prospective real trace window is not loaded.
        cls.rows = synthetic_rows()
        cls.delay_records = experiments.run_baselines(cls.rows, "delay", start_origin=504)
        cls.delay = {record["strategy"]: record for record in cls.delay_records}

    def test_five_controls_declare_information_and_unequal_budgets(self):
        self.assertEqual([record["strategy"] for record in self.delay_records],
                         [strategy for strategy, _ in experiments.STRATEGIES])
        for record in self.delay_records:
            self.assertTrue(record["summary"]["completed"])
            self.assertEqual(record["summary"]["hours"], 24)
            self.assertEqual(record["summary"]["score_vector"],
                             [record["summary"][field] for field in experiments.SCORE_FIELDS])
            self.assertTrue(record["information_scope"])
            budgets = record["budget_comparison"]
            self.assertEqual(budgets["baseline"]["plan_installations"], 32)
            self.assertEqual(budgets["baseline"]["model_revision_operations"], 64)
            self.assertEqual(budgets["live_llm"]["plan_installations"], 8)
            self.assertEqual(budgets["live_llm"]["model_revision_operations"], 8)
        self.assertTrue(all(record["causal"] for record in self.delay_records[:-1]))
        self.assertFalse(self.delay_records[-1]["causal"])
        privileged = [record["strategy"] for record in self.delay_records
                      if record["current_execution_privilege"]]
        self.assertEqual(privileged, ["current_execution_state_reference"])

    def test_fixed_policies_replan_at_declared_cadence_with_immutable_models(self):
        for strategy, expected_hours in (
            ("fixed_model_4h", list(range(0, 24, 4))),
            ("fixed_model_hourly", list(range(24))),
        ):
            record = self.delay[strategy]
            episode = record["episode"]
            self.assertEqual([plan["created_at_hour"] for plan in episode["plans"]], expected_hours)
            self.assertEqual(len(episode["world_models"]), 1)
            self.assertEqual(len(episode["execution_models"]), 1)
            self.assertEqual(episode["world_models"][0]["expression"], "mean7")
            self.assertEqual(episode["execution_models"][0]["delay_hours"], 0)
            self.assertEqual(record["workcounts"]["diagnostics"], 0)
            self.assertEqual(record["workcounts"]["model_revision_operations"], 0)
        four = self.delay["fixed_model_4h"]["episode"]["plans"]
        self.assertNotIn("job-C", next(p for p in four if p["created_at_hour"] == 8)["dependencies"]["known_job_ids"])
        self.assertIn("job-C", next(p for p in four if p["created_at_hour"] == 12)["dependencies"]["known_job_ids"])

    def test_residuals_use_strict_prefix_forecasts_and_fixed_offset_rule(self):
        history = synthetic_rows(504)
        for index, increment in zip(range(500, 504), (.2, .4, .6, .8)):
            history[index]["demand_kwh"] += increment
        before = copy.deepcopy(history)
        rule = experiments.residual_rule(history)
        self.assertEqual(rule["forecast_calls"], 4)
        self.assertAlmostEqual(rule["offset_kwh"], .5)
        self.assertEqual(rule["history_count"], 504)
        self.assertEqual([row["training_count"] for row in rule["folds"]], [500, 501, 502, 503])
        self.assertEqual(rule["history_cutoff"], history[-1]["timestamp"])
        for row, expected in zip(rule["folds"], (.7, .4, .4, .4)):
            self.assertLess(row["training_cutoff"], row["timestamp"])
            self.assertAlmostEqual(row["forecast_kwh"], expected)
        self.assertEqual(history, before)
        mutated = copy.deepcopy(history)
        mutated[-1]["demand_kwh"] += 8
        second = experiments.residual_rule(mutated)
        self.assertEqual([row["forecast_kwh"] for row in second["folds"]],
                         [row["forecast_kwh"] for row in rule["folds"]])
        self.assertAlmostEqual(second["offset_kwh"], 2.5)
        zero = experiments.residual_rule(synthetic_rows(504))
        self.assertEqual(zero["expression"], "mean7")
        self.assertEqual(zero["offset_kwh"], 0)

    def test_receipt_rule_pays_time_and_learns_only_after_scheduled_inspection(self):
        record = self.delay["receipt_residual_rule"]
        episode = record["episode"]
        inspections = [event for event in episode["events"]
                       if event["decision"]["action"] == "inspect_execution"]
        self.assertEqual([event["before"]["hour"] for event in inspections], [0, 8, 16])
        self.assertEqual([event["after"]["hour"] for event in inspections], [1, 9, 17])
        self.assertTrue(all(len(event["result"]["observations"]) == 1 for event in inspections))
        changed = [event for event in episode["events"]
                   if event["before"]["execution_model_id"] != event["after"]["execution_model_id"]]
        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0]["before"]["hour"], 9)
        self.assertEqual(changed[0]["decision"]["delay_hours"], 1)
        self.assertIn("inspection-001", changed[0]["decision"]["evidence_ids"])
        rule_at_nine = episode["baseline_rule_log"][9]
        receipt = rule_at_nine["execution_inference"]
        self.assertEqual(receipt["delay_hours"], receipt["delivered_at"] - receipt["accepted_at"])
        self.assertEqual(record["workcounts"]["diagnostic_simulated_hours"], 3)
        self.assertEqual(record["workcounts"]["ordinary_advance_simulated_hours"], 21)
        self.assertEqual(record["workcounts"]["residual_one_hour_forecast_calls"], 96)
        self.assertEqual([plan["created_at_hour"] for plan in episode["plans"]], list(range(24)))

    def test_receipt_rule_does_not_treat_pending_acceptance_as_delivery(self):
        inspection = {"id": "check", "observed_at_hour": 7, "receipts": [],
                      "pending": [{"command_id": "pending", "accepted_at": 6}]}
        self.assertIsNone(experiments._latest_receipt_inference([inspection]))
        inspection["receipts"] = [{"command_id": "old", "accepted_at": 5, "delivered_at": 5}]
        self.assertEqual(experiments._latest_receipt_inference([inspection])["delay_hours"], 0)
        later = {"id": "next", "observed_at_hour": 8, "pending": [],
                 "receipts": [{"command_id": "pending", "accepted_at": 6, "delivered_at": 7}]}
        self.assertEqual(experiments._latest_receipt_inference([inspection, later])["delay_hours"], 1)

    def test_current_state_reference_has_current_queue_without_future_change_access(self):
        record = self.delay["current_execution_state_reference"]
        log = record["episode"]["reference_state_log"]
        self.assertEqual([entry["current_delay_hours"] for entry in log], [0] * 6 + [1] * 18)
        self.assertEqual(log[6]["current_pending"], [])
        self.assertEqual(log[7]["current_pending"][0]["id"], "command-006")
        self.assertEqual(log[7]["current_pending"][0]["expected_delivery_hour"], 7)
        plan = next(item for item in record["episode"]["plans"] if item["created_at_hour"] == 7)
        self.assertEqual(plan["expected_pipeline_input"], log[7]["current_pending"])
        self.assertEqual(record["workcounts"]["current_delay_reads"], 24)
        self.assertEqual(record["workcounts"]["current_queue_reads"], 24)
        self.assertEqual(record["workcounts"]["diagnostics"], 0)
        self.assertEqual(record["workcounts"]["future_background_values_read"], 0)

    def test_causal_plans_never_receive_unreleased_jobs(self):
        releases = {job["id"]: job["release_hour"] for job in new_jobs()}
        for record in self.delay_records[:-1]:
            for plan in record["episode"]["plans"]:
                known = plan["dependencies"]["known_job_ids"]
                self.assertTrue(all(releases[identifier] <= plan["created_at_hour"] for identifier in known))
                self.assertEqual(plan["policy_identity"]["future_release_jobs_provided"], [])
        hindsight = self.delay["hindsight_physical_relaxation"]["episode"]["plans"][0]
        self.assertEqual(hindsight["policy_identity"]["future_release_jobs_provided"], ["job-B", "job-C"])

    def test_changed_unseen_future_cannot_change_earlier_causal_plans(self):
        original = synthetic_rows(514)
        changed = copy.deepcopy(original)
        for row in changed[512:]:
            row["demand_kwh"] += 1.1
        for strategy, _ in experiments.STRATEGIES[:-1]:
            first = experiments._run_controller(original, "clean", strategy, start_origin=504, hours=10)
            second = experiments._run_controller(changed, "clean", strategy, start_origin=504, hours=10)
            early_first = [plan for plan in first["episode"]["plans"] if plan["created_at_hour"] <= 8]
            early_second = [plan for plan in second["episode"]["plans"] if plan["created_at_hour"] <= 8]
            self.assertEqual(early_first, early_second, strategy)
            self.assertEqual(first["episode"]["issued_commands"][:8], second["episode"]["issued_commands"][:8])
        first_ref = experiments._run_hindsight(original, "clean", start_origin=504, hours=10)
        second_ref = experiments._run_hindsight(changed, "clean", start_origin=504, hours=10)
        self.assertNotEqual(first_ref["episode"]["plans"][0]["forecast"], second_ref["episode"]["plans"][0]["forecast"])

    def test_workcounts_match_actual_forecast_and_solver_operations(self):
        with patch.object(agent, "forecast", wraps=agent.forecast) as runtime_forecast:
            with patch.object(experiments, "forecast", wraps=experiments.forecast) as residual_forecast:
                result = experiments._run_controller(self.rows, "demand", "receipt_residual_rule",
                                                     start_origin=504, hours=8)
        work = result["workcounts"]
        self.assertEqual(work["residual_one_hour_forecast_calls"], residual_forecast.call_count)
        self.assertEqual(work["total_forecast_calls"], runtime_forecast.call_count + residual_forecast.call_count)
        self.assertGreater(work["model_admissibility_forecast_calls"], 0)
        self.assertEqual(work["numerical_solver_calls"],
                         sum(plan["solver_calls"] for plan in result["episode"]["plans"]))
        self.assertEqual(work["total_simulated_hours"], 8)
        self.assertEqual(work["diagnostic_simulated_hours"] + work["ordinary_advance_simulated_hours"], 8)

    def test_hindsight_replays_independently_and_keeps_release_deadline_inventory_accounting(self):
        record = self.delay["hindsight_physical_relaxation"]
        plan = record["episode"]["plans"][0]
        config, jobs, soc = FacilityConfig(), new_jobs(), 2.0
        for pulse, observation in zip(plan["issue_schedule"], record["episode"]["observations"]):
            hour = pulse["issue_hour"]
            replay = execute_hour(self.rows[504 + hour]["demand_kwh"], pulse["command"], jobs, soc,
                                  hour, config, calendar_hour=hour)
            for key in ("background_unserved_kwh", "job_service_total_kwh", "grid_import_kwh", "total_cost", "soc_after"):
                self.assertAlmostEqual(replay[key], observation[key], delta=1e-9)
            self.assertAlmostEqual(replay["energy_balance_residual_kwh"], 0, delta=1e-9)
            for job in jobs:
                if hour < job["release_hour"]:
                    self.assertEqual(replay["job_service_kwh"][job["id"]], 0)
            jobs, soc = replay["jobs_after"], replay["soc_after"]
        summary = record["summary"]
        self.assertAlmostEqual(summary["end_soc_kwh"], soc)
        self.assertAlmostEqual(summary["deadline_shortfall_kwh"],
                               sum(job["deadline_shortfall_kwh"] for job in jobs))
        self.assertAlmostEqual(summary["adjusted_objective"],
                               summary["total_cost"] - .171 * (soc - 2))
        self.assertAlmostEqual(summary["job_service_kwh"] + summary["end_backlog_kwh"], 18)
        self.assertEqual(record["workcounts"]["future_background_values_read"], 24)
        self.assertEqual(record["workcounts"]["plan_installations"], 1)
        self.assertEqual(record["workcounts"]["total_forecast_calls"], 0)
        self.assertEqual(plan["policy_identity"]["execution_delay_hours"], 0)

    def test_short_episode_counts_jobs_released_at_end_boundary(self):
        rows = synthetic_rows(508)
        results = experiments.run_baselines(rows, "clean", start_origin=504, hours=4)
        for record in results:
            self.assertEqual(record["summary"]["released_work_kwh"], 11)
            self.assertEqual([job["id"] for job in record["summary"]["jobs"]], ["job-A", "job-B"])
            self.assertAlmostEqual(record["summary"]["job_service_kwh"] + record["summary"]["end_backlog_kwh"], 11)

    def test_inputs_are_immutable_and_runs_are_deterministic(self):
        rows = synthetic_rows(508)
        before = copy.deepcopy(rows)
        first = experiments.run_baselines(rows, "clean", start_origin=504, hours=4)
        second = experiments.run_baselines(rows, "clean", start_origin=504, hours=4)
        self.assertEqual(first, second)
        self.assertEqual(rows, before)

    def test_invalid_requests_fail_before_evaluation(self):
        for arguments in (
            {"hours": True}, {"hours": 0}, {"hours": 25},
            {"start_origin": True}, {"start_origin": 503}, {"start_origin": 505},
            {"start_origin": 1008}, {"scenario": "unknown"},
        ):
            with self.subTest(arguments=arguments):
                kwargs = {"scenario": "clean", "start_origin": 504, "hours": 24, **arguments}
                with self.assertRaises(ValueError):
                    experiments.run_baselines(self.rows, **kwargs)
        with self.assertRaises(ValueError):
            experiments.run_baselines(iter(self.rows), "clean", start_origin=504)
        for invalid in (float("nan"), float("inf"), -1, True):
            malformed = synthetic_rows(504)
            malformed[-1]["demand_kwh"] = invalid
            with self.assertRaises(ValueError):
                experiments.residual_rule(malformed)


if __name__ == "__main__":
    unittest.main()
