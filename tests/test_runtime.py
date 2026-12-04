"""Configuration contracts and extension through the public domain registry."""

import copy
from pathlib import Path
import sys
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch

from anticipatory_agents import domain_registry, kernel
from anticipatory_agents.domain_registry import DomainDefinition, ModelBinding, register_domain
from anticipatory_agents.runtime import AgentRuntime, available_profiles, load_config
from anticipatory_agents.serialization import digest, read_json, write_json


def private_contact_case():
    return {"id": "private-config-fixture", "scenario": "body", "grid": ["..."],
            "heights_mm": [[0, 0, 0]], "start": [0, 0], "goal": [2, 0],
            "terrain_cells": [], "terrain_offset_mm": 0, "body_change_move_index": 0,
            "body_bias_mm": 8, "horizon_ms": 2000}


def fourth_domain_module():
    """An independent, tiny extension fixture, not a fourth benchmark study.

    The environment increments a counter; the owned model may underestimate the
    increment. No energy, navigation, or contact API is reused by this module.
    """
    module = ModuleType("tests._runtime_counter_domain")
    slot = kernel.ModelSlot("increment_models", "active_increment")
    module.ACTION_FIELDS = {
        "advance": {"steps"}, "revise_models": {"increment"}, "replan": set(),
    }
    schema = kernel.DecisionSchema(module.ACTION_FIELDS)

    def new_state(*, target=6, plant_increment=1, scenario="clean", agent_id="counter-agent",
                  diagnostic_budget=0, revision_budget=3, plan_budget=3):
        target = kernel.integer(target, "target", 1, 100)
        actual = kernel.integer(plant_increment, "plant_increment", 1, 10)
        return {"schema": "counter-extension-v1", "agent_id": agent_id,
                "clock": 0, "count": 0, "target": target, "private_increment": actual,
                "decision_index": 0, "memory": [], "observations": [], "events": [],
                "invalid_decisions": [], "diagnostic_budget": diagnostic_budget,
                "diagnostic_used": 0, "revision_budget": revision_budget, "revision_used": 0,
                "plan_budget": plan_budget, "plan_used": 1,
                "increment_models": [{"id": "increment-0", "increment": 1}],
                "active_increment": "increment-0",
                "gain_models": [{"id": "gain-0", "gain": 1}], "active_gain": "gain-0",
                "plans": [{"id": "plan-0", "predicted_increment": 1,
                           "dependencies": {"world_model_id": "increment-0", "execution_model_id": "gain-0"}}],
                "active_plan_id": "plan-0"}

    def summary(state, evaluator=False):
        result = {"success": state["count"] >= state["target"], "count": state["count"]}
        if evaluator:
            result["private_increment"] = state["private_increment"]
        return result

    def packet(state):
        result = {"done": state["count"] >= state["target"], "count": state["count"],
                  "target": state["target"], "summary": summary(state)}
        result["packet_id"] = digest(result)
        return result

    def advance(state, decision):
        steps = kernel.integer(decision.get("steps"), "steps", 1, 4)
        for _ in range(steps):
            state["count"] += state["private_increment"]
            state["clock"] += 1
            state["observations"].append({"id": f"observation-{state['clock']}", "count": state["count"]})
            if state["count"] >= state["target"]:
                break
        kernel.append_memory(state, "advanced", clock_key="clock", timestamp_key="event")
        return {"count": state["count"]}

    def revise(state, decision):
        value = kernel.integer(decision.get("increment"), "increment", 1, 10)
        kernel.spend_budget(state, "revision")
        model = kernel.register_model(state, slot, {
            "id": f"increment-{len(state['increment_models'])}", "increment": value,
        })
        kernel.adopt_model(state, slot, model)
        return copy.deepcopy(model)

    def replan(state, decision):
        model = kernel.current_model(state, slot)
        plan = {"id": f"plan-{len(state['plans'])}", "predicted_increment": model["increment"],
                "dependencies": {"world_model_id": model["id"], "execution_model_id": state["active_gain"]}}
        return kernel.install_plan_artifact(state, plan)

    def apply_decision(state, decision):
        return kernel.run_decision(state, decision, packet_fn=packet, schema=schema,
                                   handlers={"advance": advance, "revise_models": revise, "replan": replan})

    def public_episode(state):
        return {"agent_id": state["agent_id"], "observations": copy.deepcopy(state["observations"]),
                "summary": summary(state)}

    module.new_state = new_state
    module.packet = packet
    module.summary = summary
    module.apply_decision = apply_decision
    module.public_episode = public_episode
    return module


class RuntimeConfigurationTests(unittest.TestCase):
    def test_custom_case_and_named_scenario_cannot_silently_disagree(self):
        case = private_contact_case()
        with self.assertRaisesRegex(ValueError, "contradicts"):
            load_config({"domain": "contact", "scenario": {"name": "clean"},
                         "initialization": {"case": case}})
        inferred = load_config({"domain": "contact", "initialization": {"case": case}})
        self.assertEqual(inferred["scenario"]["name"], "body")
        runtime = AgentRuntime.from_config("contact")
        self.assertEqual(runtime.new_state(case=case)["case"]["scenario"], "body")
        with self.assertRaisesRegex(ValueError, "contradicts"):
            runtime.new_state(case=case, scenario="clean")

    def test_profiles_are_detached_standalone_roundtrips(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in available_profiles():
                with self.subTest(profile=name):
                    configuration = load_config(name)
                    original = copy.deepcopy(configuration)
                    runtime = AgentRuntime.from_config(configuration)
                    configuration["agent"]["budgets"]["diagnostics"] = 0
                    self.assertEqual(runtime.config, original)
                    exposed = runtime.config
                    exposed["scenario"]["name"] = "unexpected external mutation"
                    self.assertEqual(runtime.config, original)
                    path = Path(folder) / (name + ".json")
                    write_json(path, original)
                    self.assertEqual(load_config(path), original)
                    self.assertEqual(AgentRuntime.from_config(read_json(path)).config, original)

    def test_misspelled_cross_domain_and_nonfinite_configuration_is_rejected(self):
        failures = [
            {"domain": "contact", "planner": "unregistered override"},
            {"domain": "contact", "module_name": "os"},
            {"domain": "contact", "schema_version": True},
            {"domain": "contact", "schema_version": 2},
            {"domain": "contact", "agent": {"budget": 3}},
            {"domain": "contact", "agent": {"budgets": {"diagnostic": 2}}},
            {"domain": "contact", "agent": {"budgets": {"diagnostics": True}}},
            {"domain": "contact", "agent": {"budgets": {"plan_installations": 0}}},
            {"domain": "contact", "scenario": {"name": "rotation"}},
            {"domain": "contact", "scenario": {"layout": "A"}},
            {"domain": "navigation", "scenario": {"layout": "unknown"}},
            {"domain": "navigation", "initialization": {"hours": 3}},
            {"domain": "energy", "initialization": {"case": {}}},
            {"domain": "contact", "initialization": {"case": {"height": float("inf")}}},
            {"domain": "os"},
        ]
        for configuration in failures:
            with self.subTest(configuration=configuration), self.assertRaises(ValueError):
                load_config(configuration)

    def test_configuration_file_parser_does_not_silently_choose_duplicate_values(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "duplicate.json"
            path.write_text('{"domain":"contact","domain":"energy"}')
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load_config(path)

    def test_custom_case_configuration_selects_the_world_without_publishing_truth(self):
        configuration = load_config("contact")
        configuration["scenario"]["name"] = "body"
        configuration["initialization"]["case"] = private_contact_case()
        runtime = AgentRuntime.from_config(configuration)
        state = runtime.new_state()
        # These two hidden conditions share the same initial owned estimates.
        clean = copy.deepcopy(configuration)
        clean["scenario"]["name"] = "clean"
        clean["initialization"]["case"]["scenario"] = "clean"
        other = AgentRuntime.from_config(clean)
        other_state = other.new_state()
        self.assertEqual(runtime.packet(state), other.packet(other_state))
        self.assertEqual(runtime.organization(state), other.organization(other_state))
        chosen = {"packet_id": runtime.packet(state)["packet_id"], "action": "advance",
                  "steps": 1, "rationale": "A fixed intervention distinguishes the private worlds."}
        disturbed, _ = runtime.apply_decision(state, chosen)
        undisturbed, _ = other.apply_decision(other_state, chosen)
        self.assertEqual(disturbed["observations"][0]["contact_error_ms"], 40)
        self.assertEqual(undisturbed["observations"][0]["contact_error_ms"], 0)
        configuration["initialization"]["case"]["body_bias_mm"] = 0
        self.assertEqual(runtime.config["initialization"]["case"]["body_bias_mm"], 8)

    def test_fourth_registered_domain_works_without_core_branches(self):
        module = fourth_domain_module()
        definition = DomainDefinition(
            name="counter_extension", module_name=module.__name__, state_schema="counter-extension-v1",
            default_agent_id="counter-agent", budgets={"diagnostics": 0, "model_revisions": 3, "plan_installations": 3},
            scenarios=("clean",),
            model_bindings=(ModelBinding("environment", "increment_models", "active_increment", "counter increment"),
                            ModelBinding("execution", "gain_models", "active_gain", "execution gain")),
            planner="constant-increment planner", execution="counter addition",
            clock_field="clock", clock_unit="event", diagnostic_actions=(),
            initialization_defaults={"target": 6, "plant_increment": 1},
            initialization_fields=("target", "plant_increment"),
        )
        with patch.dict(sys.modules, {module.__name__: module}), patch.dict(domain_registry._DOMAINS):
            register_domain(definition)
            runtime = AgentRuntime.from_config({"domain": definition.name,
                                                "initialization": {"plant_increment": 3}})
            state = runtime.new_state()
            organization = runtime.organization(state)
            implementations = {component["role"]: component.get("implementation")
                               for component in organization["components"]}
            self.assertEqual(implementations["planner"], "constant-increment planner")
            self.assertEqual(implementations["execution"], "counter addition")
            self.assertEqual(organization["clock"]["unit"], "event")
            self.assertNotIn("private_increment", str(organization))
            operations = {entry["name"]: entry for entry in organization["operations"]}
            self.assertEqual(operations["advance"]["input_fields"], ["steps"])
            self.assertEqual(operations["revise_models"]["input_fields"], ["increment"])
            chosen = {"packet_id": runtime.packet(state)["packet_id"], "action": "advance",
                      "steps": 2, "rationale": "Exercise the registered extension."}
            changed, result = runtime.apply_decision(state, chosen)
            self.assertEqual(result, {"count": 6})
            self.assertEqual(state["count"], 0)
            self.assertEqual(changed["decision_index"], 1)
            self.assertTrue(runtime.packet(changed)["done"])
            self.assertTrue(runtime.summary(changed)["success"])
            self.assertEqual(runtime.organization(changed)["clock"]["value"], 2)
            # Its model records and operation declarations, not a domain-name
            # branch in the runtime, determine the shared self-representation.
            self.assertEqual(runtime.organization(changed)["active_models"],
                             {"environment": "increment-0", "execution": "gain-0"})


if __name__ == "__main__":
    unittest.main()
