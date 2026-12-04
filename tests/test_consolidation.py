"""Behavioral contracts exercised through the same configured runtime.

These synthetic fixtures are integration checks, not newly inferred controller
policies. Historical trajectory equivalence is checked independently by
scripts/validate_consolidation.py.
"""

from __future__ import annotations

import copy
from datetime import datetime, timedelta
import importlib
import json
import unittest
from unittest.mock import patch

from anticipatory_agents import kernel
from anticipatory_agents.runtime import AgentRuntime


DOMAINS = ("energy", "navigation", "contact")
ACTIVE = {
    "energy": ("active_world_model_id", "active_execution_model_id"),
    "navigation": ("active_map_model_id", "active_execution_model_id"),
    "contact": ("active_terrain_id", "active_body_id"),
}
CLOCK = {"energy": "clock", "navigation": "clock", "contact": "clock_ms"}


def energy_rows():
    start = datetime(2020, 1, 1)
    return [{"timestamp": (start + timedelta(hours=i)).isoformat(),
             "demand_kwh": .3 + .01 * (i % 24) + .02 * ((i // 24) % 5),
             "source_value": 1000.0 + i} for i in range(528)]


def navigation_case(scenario="clean"):
    return {"id": "private-navigation-sentinel", "layout": "synthetic", "scenario": scenario,
            "grid": ["#########", "#.......#", "#.#####.#", "#.......#", "#########"],
            "start": [1, 1], "goal": [7, 1], "door_cell": [4, 1],
            "change_tick": 2, "horizon": 24}


def contact_case(scenario="clean"):
    return {"id": "private-contact-sentinel", "scenario": scenario,
            "grid": ["......"], "heights_mm": [[0] * 6], "start": [0, 0], "goal": [5, 0],
            "terrain_cells": [[1, 0]], "terrain_offset_mm": -8,
            "body_change_move_index": 2, "body_bias_mm": 8, "horizon_ms": 20_000,
            "private_fixture_metadata": "private-physical-sentinel"}


def fixture(domain, scenario="clean", **overrides):
    runtime = AgentRuntime.from_config(domain)
    if domain == "energy":
        options = {"rows": energy_rows(), "start_origin": 504, "hours": 24, "scenario": scenario}
    elif domain == "navigation":
        options = {"case": navigation_case(scenario)}
    else:
        options = {"case": contact_case(scenario)}
    options.update(overrides)
    return runtime, runtime.new_state(**options)


def act(runtime, state, action, **fields):
    return runtime.apply_decision(state, {"packet_id": runtime.packet(state)["packet_id"],
        "action": action, "rationale": "Cross-domain conformance fixture.", **fields})


def active(state, domain):
    return tuple(state[key] for key in ACTIVE[domain])


def all_keys(value):
    if isinstance(value, dict):
        return set(value).union(*(all_keys(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(all_keys(v) for v in value))
    return set()


class ConfiguredRuntimeConformanceTests(unittest.TestCase):
    def test_all_domains_execute_the_same_transaction_kernel(self):
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                runtime, state = fixture(domain)
                with patch.object(kernel, "run_decision", wraps=kernel.run_decision) as transition:
                    successor, _ = act(runtime, state, "advance", **({"hours": 1} if domain == "energy" else {"steps": 1}))
                self.assertEqual(transition.call_count, 1)
                self.assertEqual(state["decision_index"], 0)
                self.assertEqual(successor["decision_index"], 1)

    def test_private_conditions_do_not_leak_through_common_public_views(self):
        scenarios = {"energy": ("clean", "demand", "delay"),
                     "navigation": ("clean", "closure", "rotation", "both"),
                     "contact": ("clean", "terrain", "body", "both")}
        forbidden = {"case", "scenario", "true_delay", "adapter", "physical_history", "ready_at",
                     "true_delta_mm", "true_bias_mm", "terrain_cells", "terrain_offset_mm",
                     "body_change_move_index", "body_bias_mm", "private_fixture_metadata"}
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                variants = [fixture(domain, scenario) for scenario in scenarios[domain]]
                for projection in ("packet", "public_episode", "organization"):
                    public = [getattr(runtime, projection)(state) for runtime, state in variants]
                    self.assertTrue(all(item == public[0] for item in public))
                    self.assertFalse(forbidden & all_keys(public[0]))
                    self.assertNotIn("private-navigation-sentinel", json.dumps(public[0]))
                    self.assertNotIn("private-contact-sentinel", json.dumps(public[0]))
                    self.assertNotIn("private-physical-sentinel", json.dumps(public[0]))

    def test_diagnostics_collect_evidence_without_adopting_or_replanning(self):
        diagnostic = {"energy": ("analyze_world", {"expression": "mean7 + 0.1", "validation_hours": 24}),
                      "navigation": ("scan_map", {}), "contact": ("scan_heights", {})}
        elapsed = {"energy": 1, "navigation": 1, "contact": 250}
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                runtime, state = fixture(domain)
                before = copy.deepcopy(state)
                action, arguments = diagnostic[domain]
                observed, _ = act(runtime, state, action, **arguments)
                self.assertEqual(active(observed, domain), active(before, domain))
                self.assertEqual(observed["plans"], before["plans"])
                self.assertEqual(observed["active_plan_id"], before["active_plan_id"])
                self.assertEqual(observed["revision_used"], before["revision_used"])
                self.assertEqual(observed["diagnostic_used"], before["diagnostic_used"] + 1)
                self.assertEqual(observed[CLOCK[domain]], before[CLOCK[domain]] + elapsed[domain])
                self.assertEqual(state, before)

    def test_revisions_leave_installed_plans_and_committed_actions_unchanged(self):
        revisions = {"energy": {"world_expression": "mean7 + 0.2", "delay_hours": 1},
                     "navigation": {"map_changes": [{"x": 4, "y": 1, "blocked": True}], "quarter_turns": 1},
                     "contact": {"height_changes": [{"x": 1, "y": 0, "height_mm": -8}], "vertical_bias_mm": 8}}
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                runtime, state = fixture(domain, "delay" if domain == "energy" else "clean")
                if domain == "energy":
                    state, _ = act(runtime, state, "advance", hours=4)
                    state, _ = act(runtime, state, "advance", hours=4)
                    self.assertTrue(state["adapter"]["queue"])
                before = copy.deepcopy(state)
                revised, _ = act(runtime, state, "revise_models", confidence="provisional",
                                 evidence_ids=["setup-000"], **revisions[domain])
                self.assertNotEqual(active(revised, domain), active(before, domain))
                for field in ("plans", "active_plan_id", CLOCK[domain]):
                    self.assertEqual(revised[field], before[field])
                if domain == "energy":
                    self.assertEqual(revised["adapter"], before["adapter"])
                    self.assertEqual(revised["issued_commands"], before["issued_commands"])
                else:
                    self.assertEqual(revised["route_cursor"], before["route_cursor"])
                self.assertEqual(state, before)
                replanned, _ = act(runtime, revised, "replan")
                self.assertNotEqual(replanned["active_plan_id"], revised["active_plan_id"])
                self.assertEqual(replanned["plans"][:-1], revised["plans"])
                self.assertEqual(replanned[CLOCK[domain]], revised[CLOCK[domain]])
                plan = replanned["plans"][-1]
                for identifier in active(replanned, domain):
                    self.assertIn(identifier, plan["dependencies"].values())
                if domain == "energy":
                    self.assertEqual(replanned["adapter"], before["adapter"])

    def test_partial_invalid_revisions_and_stale_packets_are_atomic(self):
        invalid = {"energy": {"world_expression": "mean7 + 0.2", "delay_hours": 2},
                   "navigation": {"map_changes": [{"x": 4, "y": 1, "blocked": True}], "quarter_turns": True},
                   "contact": {"height_changes": [{"x": 1, "y": 0, "height_mm": -8}], "vertical_bias_mm": True}}
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                runtime, state = fixture(domain)
                before = copy.deepcopy(state)
                with self.assertRaises((ValueError, TypeError)):
                    act(runtime, state, "revise_models", confidence="provisional",
                        evidence_ids=["setup-000"], **invalid[domain])
                self.assertEqual(state, before)
                decision = {"packet_id": "stale", "action": "replan", "rationale": "stale fixture"}
                with self.assertRaises(ValueError):
                    runtime.apply_decision(state, decision)
                self.assertEqual(state, before)

    def test_exhausted_operation_budget_cannot_leave_partial_changes(self):
        diagnostic = {"energy": "inspect_execution", "navigation": "scan_map", "contact": "scan_heights"}
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                runtime, state = fixture(domain, diagnostic_budget=0, plan_budget=1, revision_budget=0)
                before = copy.deepcopy(state)
                for action in (diagnostic[domain], "replan"):
                    with self.assertRaisesRegex(ValueError, "budget"):
                        act(runtime, state, action)
                    self.assertEqual(state, before)

    def test_common_self_representation_tracks_active_models_and_stale_plan(self):
        fields = {"energy": {"delay_hours": 1}, "navigation": {"quarter_turns": 1},
                  "contact": {"vertical_bias_mm": 8}}
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                runtime, state = fixture(domain)
                old_plan = copy.deepcopy(state["plans"][-1])
                changed, _ = act(runtime, state, "revise_models", confidence="provisional",
                                 evidence_ids=["setup-000"], **fields[domain])
                organization = runtime.organization(changed)
                text = json.dumps(organization, sort_keys=True)
                self.assertIn(active(changed, domain)[1], text)
                self.assertIn(old_plan["id"], text)
                # The old execution dependency remains inspectable after adoption.
                self.assertIn(active(state, domain)[1], text)
                detached = copy.deepcopy(changed)
                organization.clear()
                self.assertEqual(changed, detached)

    def test_runtime_rejects_state_from_another_domain(self):
        states = {domain: fixture(domain) for domain in DOMAINS}
        for domain, (runtime, state) in states.items():
            for other, (_, wrong_state) in states.items():
                if other == domain:
                    continue
                with self.subTest(domain=domain, other=other):
                    with self.assertRaisesRegex(ValueError, "domain"):
                        runtime.packet(wrong_state)
                    with self.assertRaisesRegex(ValueError, "domain"):
                        runtime.apply_decision(wrong_state, {"action": "replan"})

    def test_prospective_records_exist_before_actual_physics_is_called(self):
        details = {
            "energy": ("facility", "execute_hour", "predictions", "created_at_hour",
                       {"next_command_delay_hours": 0, "reason": "Fixture expectation before execution."}),
            "navigation": ("navigation", "move", "predictions", "created_at_tick",
                           {"position_after_action": [2, 1], "reason": "Fixture expectation before execution."}),
            "contact": ("contact", "execute_step", "expectations", "committed_at_ms",
                        {"next_contact_error_ms": 0, "reason": "Fixture expectation before execution."}),
        }
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                runtime, state = fixture(domain)
                prefix, physics_name, collection, timestamp, anticipation = details[domain]
                module = importlib.import_module("anticipatory_agents." + prefix + "_agent")
                real_advance = module._advance_one
                real_physics = getattr(module, physics_name)
                working = {}
                committed_before_physics = []

                def capture_state(working_state, *args, **kwargs):
                    working["state"] = working_state
                    return real_advance(working_state, *args, **kwargs)

                def capture_physics(*args, **kwargs):
                    current = working["state"]
                    self.assertEqual(len(current[collection]), 1)
                    self.assertEqual(current[collection][0][timestamp], 0)
                    self.assertEqual(current["observations"], [])
                    committed_before_physics.append(copy.deepcopy(current[collection]))
                    return real_physics(*args, **kwargs)

                with patch.object(module, "_advance_one", side_effect=capture_state), \
                     patch.object(module, physics_name, side_effect=capture_physics):
                    advanced, _ = act(runtime, state, "advance", anticipation=anticipation,
                                      **({"hours": 1} if domain == "energy" else {"steps": 1}))
                self.assertEqual(len(committed_before_physics), 1)
                self.assertEqual(advanced[collection], committed_before_physics[0])
                self.assertEqual(state[collection], [])

    def test_hidden_truth_changes_cannot_change_planning_or_organization(self):
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                runtime, state = fixture(domain)
                altered = copy.deepcopy(state)
                if domain == "energy":
                    for row in altered["trace"][altered["cursor"]:]:
                        row["demand_kwh"] = 17.0
                    altered["adapter"]["private_sentinel"] = "unobserved-queue-information"
                elif domain == "navigation":
                    altered["case"]["scenario"] = "both"
                    altered["case"]["grid"][1] = "#########"
                else:
                    altered["case"]["scenario"] = "both"
                    altered["case"]["heights_mm"][0][1] = 35
                    altered["case"]["body_bias_mm"] = -25
                self.assertEqual(runtime.packet(state), runtime.packet(altered))
                self.assertEqual(runtime.organization(state), runtime.organization(altered))
                planned, result = act(runtime, state, "replan")
                altered_planned, altered_result = act(runtime, altered, "replan")
                self.assertEqual(result, altered_result)
                self.assertEqual(runtime.packet(planned), runtime.packet(altered_planned))
                self.assertEqual(runtime.organization(planned), runtime.organization(altered_planned))


if __name__ == "__main__":
    unittest.main()
