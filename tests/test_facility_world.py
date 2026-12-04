import copy
from dataclasses import replace
import math
import unittest

from anticipatory_agents.facility_world import (
    FacilityConfig, accept_command, execute_hour, idle_command,
    new_adapter, new_jobs, tick_adapter,
)


def jobs(*specifications):
    return new_jobs([{"id": name, "release_hour": release, "deadline_hour": deadline,
                      "energy_kwh": energy, "max_power_kw": rate}
                     for name, release, deadline, energy, rate in specifications])


class FacilityWorldTests(unittest.TestCase):
    def test_default_work_quantities_and_frozen_configuration(self):
        work = new_jobs()
        self.assertEqual(sum(j["energy_kwh"] for j in work), 18)
        self.assertEqual([(j["release_hour"], j["deadline_hour"]) for j in work], [(0, 8), (4, 14), (10, 22)])
        self.assertEqual(FacilityConfig().grid_hard_limit_kw, 1.8)
        with self.assertRaises(Exception):
            FacilityConfig().capacity_kwh = 10

    def test_shared_capacity_serves_background_then_earliest_deadline(self):
        work = jobs(("later", 0, 6, 2, 1), ("early", 0, 4, 2, 1))
        out = execute_hour(1.2, {"battery_kw": 0, "jobs": {"later": .5, "early": .5}}, work, 2, 0)
        self.assertAlmostEqual(out["background_served_kwh"], 1.2)
        self.assertAlmostEqual(out["job_service_kwh"]["early"], .5)
        self.assertAlmostEqual(out["job_service_kwh"]["later"], .1)
        self.assertAlmostEqual(out["grid_import_kwh"], 1.8)
        self.assertAlmostEqual(out["job_service_curtailed_kwh"], .4)

    def test_battery_discharge_supports_service_without_violating_feeder(self):
        work = jobs(("A", 0, 5, 2, 1))
        out = execute_hour(1.5, {"battery_kw": -1, "jobs": {"A": 1}}, work, 2, 0)
        self.assertAlmostEqual(out["job_service_total_kwh"], 1)
        self.assertAlmostEqual(out["grid_import_kwh"], 1.5)
        self.assertAlmostEqual(out["soc_after"], 2 - 1/.95)
        self.assertAlmostEqual(out["ac_discharge_kwh"], 1)

    def test_background_shortfall_is_explicit_with_no_over_cap_supply(self):
        work = jobs(("A", 0, 5, 2, 1))
        out = execute_hour(3.5, {"battery_kw": -1, "jobs": {"A": 1}}, work, .475, 0)
        self.assertAlmostEqual(out["ac_discharge_kwh"], .475*.95)
        self.assertAlmostEqual(out["background_unserved_kwh"], 3.5-1.8-.475*.95)
        self.assertEqual(out["job_service_total_kwh"], 0)
        self.assertAlmostEqual(out["grid_import_kwh"], 1.8)
        self.assertAlmostEqual(out["soc_after"], 0)

    def test_service_has_priority_over_battery_charge(self):
        work = jobs(("A", 0, 5, 2, 1))
        out = execute_hour(.6, {"battery_kw": 1, "jobs": {"A": 1}}, work, 2, 0)
        self.assertAlmostEqual(out["job_service_total_kwh"], 1)
        self.assertAlmostEqual(out["ac_charge_kwh"], .2)
        self.assertAlmostEqual(out["soc_after"], 2+.2*.95)
        self.assertAlmostEqual(out["grid_import_kwh"], 1.8)

    def test_empty_and_full_battery_limits_and_no_export(self):
        empty = execute_hour(.2, {"battery_kw": -1, "jobs": {}}, [], 0, 0)
        self.assertEqual(empty["ac_discharge_kwh"], 0)
        full = execute_hour(.2, {"battery_kw": 1, "jobs": {}}, [], 4, 0)
        self.assertEqual(full["ac_charge_kwh"], 0)
        little_load = execute_hour(.2, {"battery_kw": -1, "jobs": {}}, [], 2, 0)
        self.assertEqual(little_load["grid_import_kwh"], 0)
        self.assertAlmostEqual(little_load["ac_discharge_kwh"], .2)

    def test_release_rate_and_remaining_work_limit_service(self):
        work = jobs(("future", 1, 3, 2, 1), ("slow", 0, 3, .3, .2))
        out = execute_hour(.1, {"battery_kw": -1, "jobs": {"future": .5, "slow": .5}}, work, 2, 0)
        self.assertEqual(out["job_service_kwh"]["future"], 0)
        self.assertAlmostEqual(out["job_service_kwh"]["slow"], .2)
        out2 = execute_hour(.1, {"battery_kw": 0, "jobs": {"slow": 1}}, out["jobs_after"], out["soc_after"], 1)
        self.assertAlmostEqual(out2["job_service_kwh"]["slow"], .1)
        self.assertEqual(out2["jobs_after"][1]["completed_at"], 2)

    def test_deadline_scores_after_the_last_on_time_interval(self):
        work = jobs(("A", 0, 2, 2, 1))
        first = execute_hour(0, {"battery_kw": 0, "jobs": {"A": 1}}, work, 2, 0)
        self.assertIsNone(first["jobs_after"][0]["deadline_shortfall_kwh"])
        self.assertEqual(first["deadline_events"], [])
        second = execute_hour(0, {"battery_kw": 0, "jobs": {"A": 1}}, first["jobs_after"], 2, 1)
        self.assertEqual(second["jobs_after"][0]["deadline_shortfall_kwh"], 0)
        self.assertEqual(second["jobs_after"][0]["completed_at"], 2)
        self.assertFalse(second["deadline_events"][0]["missed"])

    def test_late_completion_preserves_shortfall_and_integrates_backlog(self):
        work = jobs(("A", 0, 1, 2, 1))
        deadline = execute_hour(0, {"battery_kw": 0, "jobs": {"A": .5}}, work, 2, 0)
        self.assertEqual(deadline["late_backlog_kwh_hours"], 0)
        self.assertAlmostEqual(deadline["jobs_after"][0]["deadline_shortfall_kwh"], 1.5)
        late = execute_hour(0, {"battery_kw": 0, "jobs": {"A": 1}}, deadline["jobs_after"], 2, 1)
        self.assertAlmostEqual(late["late_backlog_kwh_hours"], 1)
        done = execute_hour(0, {"battery_kw": 0, "jobs": {"A": 1}}, late["jobs_after"], 2, 2)
        self.assertAlmostEqual(done["late_backlog_kwh_hours"], .25)
        self.assertEqual(done["jobs_after"][0]["completed_at"], 3)
        self.assertEqual(done["jobs_after"][0]["deadline_shortfall_kwh"], 1.5)
        self.assertEqual(done["deadline_events"], [])

    def test_tariff_calendar_and_cost_components_reconcile(self):
        cheap = execute_hour(1.5, idle_command(), [], 2, 24)
        peak = execute_hour(1.5, idle_command(), [], 2, 24, calendar_hour=17)
        self.assertEqual(cheap["tariff"], .1)
        self.assertEqual(peak["tariff"], .3)
        self.assertAlmostEqual(peak["total_cost"], peak["energy_cost"]+peak["exceedance_cost"]+peak["throughput_cost"])
        self.assertAlmostEqual(peak["exceedance_cost"], .3*.75)

    def test_energy_conservation_across_demand_soc_and_commands(self):
        for load in (0, .3, 1.5, 3, 5):
            for soc in (0, .1, 2, 3.9, 4):
                for b in (-1, -.3, 0, .5, 1):
                    work = jobs(("A", 0, 1, 2, 1))
                    out = execute_hour(load, {"battery_kw": b, "jobs": {"A": .75}}, work, soc, 0)
                    self.assertLessEqual(abs(out["energy_balance_residual_kwh"]), 1e-12)
                    self.assertLessEqual(abs(out["soc_balance_residual_kwh"]), 1e-12)
                    self.assertLessEqual(out["grid_import_kwh"], 1.8+1e-12)
                    self.assertGreaterEqual(out["grid_import_kwh"], 0)
                    self.assertTrue(0 <= out["soc_after"] <= 4)
                    self.assertAlmostEqual(out["background_served_kwh"]+out["background_unserved_kwh"], load)

    def test_inputs_detached_and_execution_deterministic(self):
        work = new_jobs()
        command = {"battery_kw": .2, "jobs": {"job-A": .8}}
        frozen_work, frozen_command = copy.deepcopy(work), copy.deepcopy(command)
        a = execute_hour(.5, command, work, 2, 0)
        b = execute_hour(.5, command, work, 2, 0)
        self.assertEqual(a, b)
        self.assertEqual(work, frozen_work)
        self.assertEqual(command, frozen_command)
        a["requested_command"]["jobs"]["job-A"] = 99
        a["jobs_after"][0]["remaining_kwh"] = 99
        self.assertEqual(work, frozen_work)
        self.assertEqual(command, frozen_command)

    def test_invalid_inputs_rejected_and_small_solver_roundoff_absorbed(self):
        work = new_jobs()
        for value in (True, float("nan"), float("inf"), -1):
            with self.assertRaises(ValueError):
                execute_hour(value, idle_command(), work, 2, 0)
        invalid_commands = [
            {"battery_kw": 2, "jobs": {}}, {"battery_kw": True, "jobs": {}},
            {"battery_kw": 0, "jobs": {"unknown": .1}},
            {"battery_kw": 0, "jobs": {"job-A": .7, "job-B": .7}},
            {"battery_kw": 0, "jobs": {}, "hidden": 1},
        ]
        for command in invalid_commands:
            with self.assertRaises(ValueError):
                execute_hour(.2, command, work, 2, 0)
        near = execute_hour(.2, {"battery_kw": 1+1e-8, "jobs": {"job-A": 1+1e-8}}, work, 2, 0)
        self.assertLessEqual(near["requested_command"]["battery_kw"], 1)
        self.assertLessEqual(sum(near["requested_command"]["jobs"].values()), 1)
        with self.assertRaises(ValueError):
            FacilityConfig(charge_efficiency=True)
        with self.assertRaises(ValueError):
            new_jobs([{"id":"A","release_hour":0,"deadline_hour":0,"energy_kwh":1,"max_power_kw":1}])
        with self.assertRaises(ValueError):
            execute_hour(.2, idle_command(), work, 2, True)


class FacilityAdapterTests(unittest.TestCase):
    def accept(self, adapter, hour, delay=0, identifier=None, plan="plan-0"):
        return accept_command(adapter, {"battery_kw": 0, "jobs": {"job-A": .5}}, hour, delay,
                              identifier or f"command-{hour}", plan)

    def test_immediate_and_delayed_pulses_are_delivered_once(self):
        adapter, accepted = self.accept(new_adapter(), 0)
        adapter, receipt = tick_adapter(adapter, 0)
        self.assertEqual(receipt["accepted_at"], receipt["delivered_at"])
        adapter, accepted = self.accept(adapter, 1, delay=1)
        adapter, receipt = tick_adapter(adapter, 1)
        self.assertIsNone(receipt)
        adapter, receipt = tick_adapter(adapter, 2)
        self.assertEqual(receipt["accepted_at"], 1)
        self.assertEqual(receipt["ready_at"], 2)
        self.assertEqual(receipt["delivered_at"], 2)
        adapter, receipt = tick_adapter(adapter, 3)
        self.assertIsNone(receipt)
        self.assertEqual(len(adapter["receipts"]), 2)

    def test_delay_transition_creates_one_idle_interval_then_pipeline(self):
        adapter = new_adapter()
        deliveries = []
        for hour in range(10):
            adapter, _ = self.accept(adapter, hour, delay=0 if hour < 6 else 1)
            adapter, receipt = tick_adapter(adapter, hour)
            deliveries.append(receipt["accepted_at"] if receipt else None)
        self.assertEqual(deliveries, [0,1,2,3,4,5,None,6,7,8])
        self.assertEqual(adapter["queue"][0]["accepted_at"], 9)

    def test_plan_replacement_cannot_change_previously_accepted_command(self):
        adapter, old = self.accept(new_adapter(), 0, delay=1, plan="old")
        adapter, _ = tick_adapter(adapter, 0)
        adapter, new = self.accept(adapter, 1, delay=1, plan="new")
        adapter, delivered = tick_adapter(adapter, 1)
        self.assertEqual(delivered["plan_id"], "old")
        self.assertEqual(delivered["command"], old["command"])
        self.assertEqual(adapter["queue"][0]["plan_id"], "new")

    def test_fifo_blocks_newer_ready_command_and_limits_one_delivery(self):
        adapter, _ = self.accept(new_adapter(), 0, delay=1, identifier="first")
        adapter, _ = self.accept(adapter, 0, delay=0, identifier="second")
        adapter, receipt = tick_adapter(adapter, 0)
        self.assertIsNone(receipt)
        adapter, receipt = tick_adapter(adapter, 1)
        self.assertEqual(receipt["command_id"], "first")
        adapter, receipt = tick_adapter(adapter, 2)
        self.assertEqual(receipt["command_id"], "second")
        self.assertEqual(receipt["ready_at"], 0)
        self.assertEqual(receipt["delivered_at"], 2)

    def test_adapter_inputs_and_records_do_not_share_mutable_payloads(self):
        original = new_adapter()
        command = {"battery_kw": 0, "jobs": {"job-A": .5}}
        updated, record = accept_command(original, command, 0, 1, "c", "p")
        command["jobs"]["job-A"] = 9
        record["command"]["jobs"]["job-A"] = 8
        self.assertEqual(original, new_adapter())
        self.assertEqual(updated["queue"][0]["command"]["jobs"]["job-A"], .5)
        updated["accepted"][0]["command"]["jobs"]["job-A"] = .1
        self.assertEqual(updated["queue"][0]["command"]["jobs"]["job-A"], .5)

    def test_invalid_delay_ids_ordering_and_repeated_ticks_are_rejected(self):
        for delay in (True, -1, 2, .5):
            with self.assertRaises(ValueError):
                self.accept(new_adapter(), 0, delay=delay)
        adapter, _ = self.accept(new_adapter(), 1, identifier="same")
        with self.assertRaises(ValueError):
            self.accept(adapter, 1, identifier="same")
        with self.assertRaises(ValueError):
            self.accept(adapter, 0, identifier="older")
        adapter, _ = tick_adapter(adapter, 1)
        with self.assertRaises(ValueError):
            tick_adapter(adapter, 1)
        with self.assertRaises(ValueError):
            self.accept(adapter, 1, identifier="too-late")


if __name__ == "__main__":
    unittest.main()
