import copy
import unittest
from unittest.mock import patch

from anticipatory_agents.facility_planner import plan_facility
from anticipatory_agents.facility_world import (
    FacilityConfig, new_jobs, execute_hour, new_adapter, accept_command, tick_adapter,
    idle_command,
)


def job(identifier="work", release=0, deadline=8, energy=3.0, max_power=1.0):
    return new_jobs([{"id": identifier, "release_hour": release, "deadline_hour": deadline,
                      "energy_kwh": energy, "max_power_kw": max_power}])[0]


class FacilityPlannerTests(unittest.TestCase):
    def assert_world_matches(self, plan, jobs, soc, config=None):
        config = FacilityConfig() if config is None else config
        working = copy.deepcopy(jobs)
        observed = []
        keys = ("background_unserved_kwh", "background_served_kwh", "job_service_total_kwh",
                "soc_before", "soc_after", "ac_charge_kwh", "ac_discharge_kwh",
                "grid_import_kwh", "energy_cost", "exceedance_cost", "throughput_cost",
                "total_cost", "late_backlog_kwh_hours")
        for predicted in plan["predicted_hourly"]:
            actual = execute_hour(predicted["base_demand_kwh"], predicted["command"], working,
                                  soc, predicted["hour"], config,
                                  calendar_hour=predicted["calendar_hour"])
            for key in keys:
                self.assertAlmostEqual(actual[key], predicted[key], delta=2e-6,
                                       msg=f"hour {predicted['hour']} {key}")
            for a, p in zip(actual["jobs_after"], predicted["jobs_after"]):
                self.assertEqual(a["id"], p["id"])
                self.assertAlmostEqual(a["remaining_kwh"], p["remaining_kwh"], delta=2e-6)
                self.assertEqual(a["completed_at"], p["completed_at"])
                if a["deadline_shortfall_kwh"] is None:
                    self.assertIsNone(p["deadline_shortfall_kwh"])
                else:
                    self.assertAlmostEqual(a["deadline_shortfall_kwh"], p["deadline_shortfall_kwh"], delta=2e-6)
            self.assertLessEqual(actual["grid_import_kwh"], config.grid_hard_limit_kw + 1e-9)
            self.assertGreaterEqual(actual["soc_after"], 0)
            self.assertLessEqual(actual["soc_after"], config.capacity_kwh)
            self.assertAlmostEqual(actual["energy_balance_residual_kwh"], 0, delta=1e-9)
            working, soc = actual["jobs_after"], actual["soc_after"]
            observed.append(actual)
        self.assertAlmostEqual(plan["summary"]["total_cost"], sum(row["total_cost"] for row in observed), delta=2e-6)
        self.assertAlmostEqual(plan["summary"]["end_soc_kwh"], soc, delta=2e-6)
        self.assertEqual(plan["predicted_completion_hours"], {j["id"]: j["completed_at"] for j in working})
        return observed

    def test_nominal_plan_matches_independent_physics_and_accounting(self):
        jobs = new_jobs()[:1]
        loads = [.25, .3, .2, .4, .4, .3, .7, 1.2, .8, .3, 1.0, .4]
        plan = plan_facility(loads, jobs, 2, start_hour=0)
        self.assert_world_matches(plan, jobs, 2)
        self.assertEqual(plan["solver_calls"], 5)
        self.assertEqual(len(plan["solver_stages"]), 5)
        self.assertLess(plan["summary"]["new_deadline_shortfall_kwh"], 1e-6)
        credit = .171 * (plan["summary"]["end_soc_kwh"] - 2)
        self.assertAlmostEqual(plan["summary"]["terminal_credit"], credit)
        self.assertAlmostEqual(plan["summary"]["adjusted_objective"], plan["summary"]["total_cost"] - credit)

    def test_constant_delay_schedule_matches_actual_adapter_delivery(self):
        jobs = [job(deadline=5, energy=3)]
        loads = [.3] * 8
        for delay in (0, 1):
            plan = plan_facility(loads, jobs, 2, start_hour=0, execution_delay_hours=delay)
            adapter = new_adapter()
            working, soc = copy.deepcopy(jobs), 2
            for item, predicted in zip(plan["issue_schedule"], plan["predicted_hourly"]):
                hour = item["issue_hour"]
                adapter, _ = accept_command(adapter, item["command"], hour, delay,
                                            f"issued-{hour}", "plan")
                adapter, delivered = tick_adapter(adapter, hour)
                command = delivered["command"] if delivered else idle_command()
                self.assertEqual(command, predicted["command"])
                actual = execute_hour(loads[hour], command, working, soc, hour)
                self.assertAlmostEqual(actual["soc_after"], predicted["soc_after"], delta=2e-6)
                working, soc = actual["jobs_after"], actual["soc_after"]
            self.assertEqual(plan["fixed_prefix_hours"], delay)
            if delay:
                self.assertEqual(plan["issue_schedule"][-1]["command"], idle_command())
                self.assertEqual(plan["issue_schedule"][-1]["expected_delivery_hour"], 8)

    def test_binding_pending_pulse_is_preserved_and_clipped_independently(self):
        jobs = [job(deadline=8, energy=3)]
        jobs[0]["remaining_kwh"] = 1.0
        pending = [{"id": "accepted-5", "expected_delivery_hour": 6,
                    "command": {"battery_kw": 1.0, "jobs": {"work": .6}}}]
        plan = plan_facility([1.6, .4, .4, .4], jobs, 3.9, start_hour=6,
                             execution_delay_hours=1, expected_pending=pending)
        self.assert_world_matches(plan, jobs, 3.9)
        self.assertEqual(plan["predicted_hourly"][0]["command"], pending[0]["command"])
        self.assertAlmostEqual(plan["predicted_hourly"][0]["job_service_total_kwh"], .2)
        self.assertAlmostEqual(plan["predicted_hourly"][0]["ac_charge_kwh"], 0)
        self.assertEqual(plan["issue_schedule"][0]["expected_delivery_hour"], 7)
        self.assertEqual(plan["fixed_prefix_hours"], 1)

    def test_unmodeled_delay_transition_creates_gap_with_exact_demand_forecast(self):
        jobs = [job(deadline=2, energy=2)]
        loads = [.3] * 4
        plan = plan_facility(loads, jobs, 0, start_hour=0,
                             execution_delay_hours=0)
        adapter, working, soc, observed = new_adapter(), copy.deepcopy(jobs), 0, []
        for item in plan["issue_schedule"]:
            hour = item["issue_hour"]
            true_delay = 0 if hour == 0 else 1
            adapter, _ = accept_command(adapter, item["command"], hour, true_delay,
                                        f"issued-{hour}", "stale-plan")
            adapter, delivered = tick_adapter(adapter, hour)
            command = delivered["command"] if delivered else idle_command()
            actual = execute_hour(loads[hour], command, working, soc, hour)
            observed.append(actual)
            working, soc = actual["jobs_after"], actual["soc_after"]
        self.assertLess(plan["predicted_deadline_shortfalls"]["work"], 1e-6)
        self.assertAlmostEqual(observed[1]["job_service_total_kwh"], 0, delta=1e-9)
        self.assertAlmostEqual(working[0]["deadline_shortfall_kwh"], 1, delta=1e-6)
        self.assertEqual(plan["predicted_completion_hours"]["work"], 2)
        self.assertEqual(working[0]["completed_at"], 3)
        corrected = plan_facility(loads[1:], observed[0]["jobs_after"],
                                  observed[0]["soc_after"], start_hour=1,
                                  execution_delay_hours=1)
        self.assertAlmostEqual(corrected["predicted_deadline_shortfalls"]["work"], 1,
                               delta=1e-6)
        self.assertEqual(corrected["predicted_completion_hours"]["work"], 3)
        self.assert_world_matches(corrected, observed[0]["jobs_after"], observed[0]["soc_after"])

    def test_pending_fifo_estimates_serialize_before_new_commands(self):
        pending = [{"id": "first", "expected_delivery_hour": 2,
                    "command": {"battery_kw": -.2, "jobs": {}}},
                   {"id": "second", "expected_delivery_hour": 2,
                    "command": {"battery_kw": .2, "jobs": {}}}]
        plan = plan_facility([.3]*6, [], 2, start_hour=0, expected_pending=pending)
        self.assertEqual(plan["fixed_prefix_hours"], 4)
        self.assertEqual(plan["predicted_hourly"][0]["command"], idle_command())
        self.assertEqual(plan["predicted_hourly"][1]["command"], idle_command())
        self.assertEqual(plan["predicted_hourly"][2]["command"], pending[0]["command"])
        self.assertEqual(plan["predicted_hourly"][3]["command"], pending[1]["command"])
        self.assertEqual(plan["issue_schedule"][0]["expected_delivery_hour"], 4)
        self.assert_world_matches(plan, [], 2)

    def test_one_hour_delay_leaves_no_controllable_slot_in_one_hour_horizon(self):
        jobs = [job(deadline=1, energy=1)]
        plan = plan_facility([.3], jobs, 2, start_hour=0, execution_delay_hours=1)
        self.assertEqual(plan["solver_calls"], 0)
        self.assertEqual(plan["fixed_prefix_hours"], 1)
        self.assertEqual(plan["predicted_completion_hours"]["work"], None)
        self.assertEqual(plan["predicted_deadline_shortfalls"]["work"], 1)
        self.assertEqual(plan["issue_schedule"][0]["command"], idle_command())
        self.assert_world_matches(plan, jobs, 2)

    def test_deadlines_are_prioritized_before_cheap_later_service(self):
        jobs = [job(deadline=2, energy=2)]
        plan = plan_facility([.8]*8, jobs, 0, start_hour=0, calendar_start_hour=17)
        self.assertAlmostEqual(sum(row["job_service_total_kwh"] for row in plan["predicted_hourly"][:2]), 2, delta=1e-6)
        self.assertLess(plan["predicted_deadline_shortfalls"]["work"], 1e-6)
        self.assertLessEqual(plan["predicted_completion_hours"]["work"], 2)
        self.assert_world_matches(plan, jobs, 0)

    def test_background_priority_prevents_fictional_job_service_during_shortage(self):
        jobs = [job(deadline=1, energy=1)]
        plan = plan_facility([3.0], jobs, 0, start_hour=0)
        self.assertAlmostEqual(plan["summary"]["background_unserved_kwh"], 1.2, delta=1e-6)
        self.assertAlmostEqual(plan["summary"]["job_service_total_kwh"], 0, delta=1e-6)
        self.assertAlmostEqual(plan["summary"]["new_deadline_shortfall_kwh"], 1, delta=1e-6)
        self.assert_world_matches(plan, jobs, 0)

    def test_finite_nonnegative_load_has_no_arbitrary_forecast_ceiling(self):
        plan = plan_facility([25.0], [], 0, start_hour=0)
        self.assertAlmostEqual(plan["summary"]["background_unserved_kwh"], 23.2,
                               delta=1e-6)
        self.assert_world_matches(plan, [], 0)

    def test_late_work_continues_without_rewriting_deadline_snapshot(self):
        jobs = [job(identifier="late", deadline=1, energy=2),
                job(identifier="current", deadline=3, energy=1)]
        jobs[0]["deadline_shortfall_kwh"] = 2.0
        plan = plan_facility([.3]*4, jobs, 2, start_hour=1)
        self.assertEqual(plan["predicted_deadline_shortfalls"]["late"], 2)
        self.assertLess(plan["predicted_deadline_shortfalls"]["current"], 1e-6)
        self.assertLess(plan["summary"]["end_backlog_kwh"], 1e-6)
        self.assertIsNotNone(plan["predicted_completion_hours"]["late"])
        self.assertGreater(plan["summary"]["late_backlog_kwh_hours"], 0)
        rows = self.assert_world_matches(plan, jobs, 2)
        self.assertAlmostEqual(plan["summary"]["late_backlog_kwh_hours"],
                               sum(r["late_backlog_kwh_hours"] for r in rows), delta=1e-7)

    def test_future_jobs_are_explicitly_privileged_and_never_served_before_release(self):
        jobs = [job(release=4, deadline=5, energy=1)]
        plan = plan_facility([.3]*6, jobs, 2, start_hour=0)
        self.assertEqual(plan["policy_identity"]["future_release_jobs_provided"], ["work"])
        self.assertEqual(sum(row["job_service_total_kwh"] for row in plan["predicted_hourly"][:4]), 0)
        self.assertAlmostEqual(plan["predicted_hourly"][4]["job_service_total_kwh"], 1, delta=1e-6)
        self.assert_world_matches(plan, jobs, 2)

    def test_no_export_and_no_material_simultaneous_cycle(self):
        plan = plan_facility([0.0]*6, [], 4, start_hour=0)
        self.assert_world_matches(plan, [], 4)
        for row in plan["predicted_hourly"]:
            self.assertGreaterEqual(row["grid_import_kwh"], 0)
            self.assertAlmostEqual(row["ac_discharge_kwh"], 0, delta=1e-7)
            self.assertLessEqual(min(row["ac_charge_kwh"], row["ac_discharge_kwh"]), 1e-7)

    def test_empty_and_complete_jobs_are_supported(self):
        completed = job(deadline=2)
        completed.update(remaining_kwh=0.0, completed_at=1, deadline_shortfall_kwh=0.0)
        for jobs in ([], [completed]):
            plan = plan_facility([.3, 1.5], jobs, 2, start_hour=2)
            self.assert_world_matches(plan, jobs, 2)
            self.assertAlmostEqual(plan["summary"]["job_service_total_kwh"], 0)

    def test_calendar_origin_controls_tariff_across_midnight(self):
        plan = plan_facility([.3]*4, [], 0, start_hour=2, calendar_start_hour=20)
        self.assertEqual([row["calendar_hour"] for row in plan["predicted_hourly"]], [22,23,0,1])
        self.assertEqual([row["tariff"] for row in plan["predicted_hourly"]], [.18,.18,.10,.10])
        self.assert_world_matches(plan, [], 0)

    def test_identity_covers_models_pipeline_inputs_and_configuration(self):
        base = plan_facility([.3]*3, [], 2, start_hour=0)
        alternatives = [plan_facility([.4]*3, [], 2, start_hour=0),
                        plan_facility([.3]*3, [], 1, start_hour=0),
                        plan_facility([.3]*3, [], 2, start_hour=0, execution_delay_hours=1),
                        plan_facility([.3]*3, [], 2, start_hour=0,
                                      config=FacilityConfig(grid_hard_limit_kw=2))]
        self.assertEqual(len({base["policy_hash"], *(p["policy_hash"] for p in alternatives)}), 5)
        self.assertEqual(base["policy_identity"]["solver"], "scipy.optimize.linprog/highs-ds")
        self.assertEqual(len(base["policy_identity"]["planner_source_sha256"]), 64)

    def test_planner_does_not_call_physical_simulator(self):
        with patch("anticipatory_agents.facility_world.execute_hour", side_effect=AssertionError("world called")):
            plan = plan_facility([.3]*4, [job(deadline=3,energy=2)], 2, start_hour=0)
        self.assertEqual(len(plan["predicted_hourly"]), 4)

    def test_inputs_are_unchanged_and_repeated_plan_is_deterministic(self):
        loads, jobs = [.2,.4,.9,.3], [job(deadline=4,energy=2)]
        pending = [{"id":"old","expected_delivery_hour":0,
                    "command":{"battery_kw":0.0,"jobs":{"work":.25}}}]
        before = copy.deepcopy((loads,jobs,pending))
        a = plan_facility(loads,jobs,2,start_hour=0,expected_pending=pending)
        b = plan_facility(loads,jobs,2,start_hour=0,expected_pending=pending)
        self.assertEqual(before,(loads,jobs,pending))
        self.assertEqual(a,b)

    def test_invalid_arguments_are_rejected(self):
        for forecast in ([], [0]*25, [True], [-1], [float("nan")], [float("inf")]):
            with self.assertRaises(ValueError):
                plan_facility(forecast,[],2,start_hour=0)
        for kwargs in ({"start_hour":True}, {"start_hour":-1},
                       {"execution_delay_hours":2}, {"execution_delay_hours":True},
                       {"calendar_start_hour":24}, {"config":{}},
                       {"expected_pending":[{"id":"x","expected_delivery_hour":0,"command":{"battery_kw":2,"jobs":{}}}]},
                       {"expected_pending":[{"id":"x","expected_delivery_hour":0,"command":{"battery_kw":0,"jobs":{"unknown":1}}}]},
                       {"expected_pending":[{"id":"x","expected_delivery_hour":0,"command":idle_command(),"private_truth":1}]}):
            arguments={"start_hour":0,**kwargs}
            with self.assertRaises(ValueError):
                plan_facility([.3],[],2,**arguments)
        for soc in (True,-1,5,float("nan")):
            with self.assertRaises(ValueError):
                plan_facility([.3],[],soc,start_hour=0)


if __name__ == "__main__":
    unittest.main()
