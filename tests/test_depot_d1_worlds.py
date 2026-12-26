"""Offline world correctness, source-boundary and independent-reference tests."""
import json
import unittest
from copy import deepcopy
from random import Random

from studies.depot_entry_d1.worlds import (
    backlog_independent, backlog_trajectory, control_cases, filter_inventory_rollout,
    filter_loss, filter_order, negative_control, operating_evidence, question_cases,
    queue_calendar, queue_native,
)


class DepotWorldChecks(unittest.TestCase):
    def test_fcfs_jobs_are_not_completed_before_their_service(self):
        jobs = [dict(job=j, arrival=0., duration=2.) for j in "ABC"]
        result = queue_native(jobs, {"worker": [(0., 10.)]})
        self.assertEqual(result["done"], {"A": 2., "B": 4., "C": 6.})
        self.assertEqual(result["done"], queue_calendar(jobs, {"worker": [(0., 10.)]})["done"])

    def test_completion_arrival_tie_releases_worker_before_dispatch(self):
        jobs = [dict(job="A", arrival=0., duration=2.), dict(job="B", arrival=2., duration=2.)]
        result = queue_native(jobs, {"worker": [(0., 8.)]})
        bag = [r["event"] for r in result["events"] if r["at"] == 2.]
        self.assertEqual(bag, ["finished", "received", "started"])
        self.assertEqual(result["done"]["B"], 4.)

    def test_nonpreemptive_job_waits_for_a_shift_in_which_it_fits(self):
        jobs = [dict(job="A", arrival=7., duration=2.)]
        calendar = {"worker": [(0., 8.), (24., 32.)]}
        result = queue_native(jobs, calendar)
        self.assertEqual(result["done"], {"A": 26.})
        self.assertEqual(queue_calendar(jobs, calendar)["done"], result["done"])

    def test_unfinished_job_is_retained_when_roster_expires(self):
        result = queue_native([dict(job="A", arrival=7., duration=2.)], {"worker": [(0., 8.)]})
        self.assertTrue(result["finished"])
        self.assertEqual(result["done"], {})
        self.assertEqual(result["queue"], ["A"])

    def test_queue_matches_independent_reference_over_random_cases(self):
        g = Random(901)
        for case in range(24):
            duration = g.choice([.5, 1., 2.])
            jobs = [dict(job=f"J{i}", arrival=g.randrange(0, 16)/2., duration=duration)
                    for i in range(g.randrange(2, 9))]
            calendar = {f"W{i}": [(0., 8.), (24., 32.)] for i in range(g.choice([1, 2]))}
            with self.subTest(case=case):
                self.assertEqual(queue_native(jobs, calendar)["done"], queue_calendar(jobs, calendar)["done"])

    def test_backlog_matches_direct_recurrence_and_conserves_work(self):
        for case in question_cases("Q3", count=12):
            for action in ("retain_plan", "defer_quarter"):
                trajectory = backlog_trajectory(case, action)
                independent = backlog_independent(case, action)
                self.assertAlmostEqual(trajectory["cost"], independent["cost"])
                self.assertAlmostEqual(trajectory["final_backlog"], independent["final_backlog"])
                for row in trajectory["rows"]:
                    self.assertAlmostEqual(row["opening"] + row["scheduled_work"] + row["revisit_work"],
                                           row["completed"] + row["closing"])
                    self.assertLessEqual(row["completed"], row["capacity"])

    def test_no_feedback_control_reduces_to_linear_stock_balance(self):
        case = negative_control(question_cases("Q3", count=1)[0])
        for action in ("retain_plan", "defer_quarter"):
            self.assertEqual(backlog_trajectory(case, action), backlog_trajectory(case, action, omit_feedback=True))

    def test_deferral_means_first_three_months_not_zero_based_four_months(self):
        rows = backlog_trajectory(question_cases("Q3", count=1)[0], "defer_quarter")["rows"]
        self.assertEqual([r["month"] for r in rows if r["capacity"] == 0], [1, 2, 3])

    def test_filter_arithmetic_equals_feasible_rollout_minimum(self):
        for case in question_cases("Q1", count=12):
            quantity = filter_order(case)
            p = case["private"]
            values = list(range(0, p["services"]*p["filters_per_service"] + p["reserve"] + p["pack_size"], p["pack_size"]))
            self.assertEqual(quantity, min(values, key=lambda n: (filter_inventory_rollout(case, n)["cost"], n)))
            self.assertEqual(filter_loss(case, quantity), filter_inventory_rollout(case, quantity)["cost"])

    def test_packet_evidence_excludes_latent_truth_and_evaluator_fields(self):
        for question in ("Q1", "Q3", "Q4", "Q5"):
            case = question_cases(question, count=1)[0]
            evidence = operating_evidence(case)
            text = json.dumps(evidence)
            for forbidden in ("revisit_rate", "private", "model_action", "simple_action", "all_action_costs", "gate_pass", "independent_error"):
                self.assertNotIn(forbidden, text)

    def test_history_is_distinct_from_target_jobs(self):
        for question in ("Q4", "Q5"):
            evidence = operating_evidence(question_cases(question, count=1)[0])
            old_ids = {r["job"] for r in evidence["previous_shift_records"]}
            new_ids = {r["job"] for r in evidence["planned_or_expected_jobs"]}
            self.assertFalse(old_ids & new_ids)
            self.assertNotEqual(len(old_ids), len(new_ids))
            self.assertTrue(all("work_finished" not in r for r in evidence["planned_or_expected_jobs"]))

    def test_annual_reconciliation_accounts_for_current_register(self):
        for case in question_cases("Q3", count=12):
            evidence = operating_evidence(case)
            r = evidence["reconciliation_record"]
            self.assertEqual(evidence["records"][-1]["closing_work"], r["prior_open_work"])
            self.assertAlmostEqual(r["prior_open_work"]+r["newly_logged_work"]-r["closed_work"],
                                   evidence["current_register"]["open_work"])

    def test_controls_preserve_work_and_are_json_serializable(self):
        for case in question_cases("Q5", count=4):
            control = negative_control(case)
            self.assertEqual(sum(j["duration"] for j in case["private"]["jobs"]),
                             sum(j["duration"] for j in control["private"]["jobs"]))
            self.assertEqual(case["private"]["shift_price"], control["private"]["shift_price"])
        self.assertEqual(len(control_cases(count=3)), 6)
        json.dumps(control_cases(count=3), allow_nan=False)


if __name__ == "__main__":
    unittest.main()
