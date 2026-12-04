"""One configured runtime for the three model–plan–act experiments.

The domain agents supply physical/model semantics and legacy public renderers;
all three now use kernel.py for their shared state-transition machinery.
No simulator state is passed to an external controller by this API.
"""

from __future__ import annotations

import copy
from pathlib import Path
from collections.abc import Mapping

from .domain_registry import ROOT, domain_definition
from .serialization import canonical, read_json


CONFIG_ROOT = ROOT / "configs"
SCHEMA_VERSION = 1
BUDGET_FIELDS = {"diagnostics": "diagnostic_budget", "model_revisions": "revision_budget",
                 "plan_installations": "plan_budget"}


def _mapping(value, label, allowed):
    if not isinstance(value, Mapping):
        raise ValueError(label + " must be an object")
    unknown = set(value) - set(allowed)
    if unknown:
        raise ValueError(label + " has unknown fields: " + ", ".join(sorted(map(str, unknown))))
    return dict(value)


def _integer(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{label} must be an integer from {low} through {high}")
    return value


def available_profiles():
    return sorted(path.stem for path in CONFIG_ROOT.glob("*.json"))


def load_config(name_or_path="contact"):
    """Return a detached, complete config; unknown and unused keys are errors.

Named profiles and JSON files share one schema. A dict is also accepted for
embedding. Scenario and initialization data are private runner configuration.
"""
    if isinstance(name_or_path, Mapping):
        source = copy.deepcopy(dict(name_or_path))
    else:
        path = Path(name_or_path)
        if str(name_or_path) in available_profiles():
            path = CONFIG_ROOT / (str(name_or_path) + ".json")
        source = read_json(path)
    source = _mapping(source, "configuration", {"schema_version", "domain", "agent", "scenario", "initialization"})
    version = source.get("schema_version", SCHEMA_VERSION)
    if type(version) is not int or version != SCHEMA_VERSION:
        raise ValueError("unsupported configuration schema_version")
    domain = domain_definition(source.get("domain"))
    agent = _mapping(source.get("agent", {}), "agent", {"id", "budgets"})
    identifier = agent.get("id", domain.default_agent_id)
    if not isinstance(identifier, str) or not identifier.strip() or len(identifier) > 6000:
        raise ValueError("agent.id must be nonempty text of at most 6000 characters")
    budgets = dict(domain.budgets)
    budgets.update(_mapping(agent.get("budgets", {}), "agent.budgets", BUDGET_FIELDS))
    for key, value in budgets.items():
        _integer(value, key, 1 if key == "plan_installations" else 0,
                 domain.diagnostic_max if key == "diagnostics" else 100)
    scenario = dict(domain.scenario_defaults)
    allowed = {"name"} | ({"layout"} if domain.layout_choices else set())
    declared_scenario = _mapping(source.get("scenario", {}), "scenario", allowed)
    scenario.update(declared_scenario)
    initialization = dict(domain.initialization_defaults)
    initialization.update(_mapping(source.get("initialization", {}), "initialization", domain.initialization_fields))
    case = initialization.get("case")
    if case is not None:
        if not isinstance(case, Mapping):
            raise ValueError("initialization.case must be an object")
        for public_key, case_key in (("name", "scenario"), ("layout", "layout")):
            if case_key not in case or public_key not in allowed:
                continue
            if public_key in declared_scenario and declared_scenario[public_key] != case[case_key]:
                raise ValueError("scenario." + public_key + " contradicts initialization.case." + case_key)
            scenario[public_key] = case[case_key]
    if not isinstance(scenario["name"], str) or scenario["name"] not in domain.scenarios:
        raise ValueError("unknown scenario for " + domain.name)
    if domain.layout_choices and scenario["layout"] not in domain.layout_choices:
        if case is None or scenario["layout"] != case.get("layout"):
            raise ValueError("unknown layout for " + domain.name)
    result = {"schema_version": SCHEMA_VERSION, "domain": domain.name,
              "agent": {"id": identifier, "budgets": budgets},
              "scenario": scenario, "initialization": initialization}
    canonical(result)  # Reject non-JSON and nonfinite values before creating a session.
    return copy.deepcopy(result)


class AgentRuntime:
    """Domain-independent lifecycle; domain code supplies registered semantics."""

    def __init__(self, config):
        self._config = load_config(config)
        self.definition = domain_definition(self._config["domain"])
        self.domain = self.definition.name
        self._api = self.definition.api()

    @classmethod
    def from_config(cls, name_or_path="contact"):
        return cls(name_or_path)

    @property
    def config(self):
        return copy.deepcopy(self._config)

    def new_state(self, **overrides):
        config = self._config
        options = copy.deepcopy(config["initialization"])
        options["scenario"] = config["scenario"]["name"]
        if "layout" in config["scenario"]:
            options["layout"] = config["scenario"]["layout"]
        options["agent_id"] = config["agent"]["id"]
        options.update({BUDGET_FIELDS[key]: value for key, value in config["agent"]["budgets"].items()})
        allowed = set(options) | set(self.definition.initialization_fields)
        if set(overrides) - allowed:
            raise ValueError("unsupported initialization override: " + ", ".join(sorted(set(overrides) - allowed)))
        options.update(copy.deepcopy(overrides))
        case = options.get("case")
        if isinstance(case, Mapping):
            for key in ("scenario", "layout"):
                if key not in case or (key == "layout" and not self.definition.layout_choices):
                    continue
                if key in overrides and overrides[key] != case[key]:
                    raise ValueError("initialization override " + key + " contradicts the supplied case")
                options[key] = case[key]
        state = self.definition.initialize(options)
        self._check_state(state)
        return state

    def _check_state(self, state):
        if not isinstance(state, dict) or state.get("schema") != self.definition.state_schema:
            raise ValueError("state does not belong to the configured domain")

    def packet(self, state):
        self._check_state(state)
        return self._api.packet(state)

    def apply_decision(self, state, decision):
        self._check_state(state)
        return self._api.apply_decision(state, decision)

    def summary(self, state, evaluator=False):
        self._check_state(state)
        return self._api.summary(state, evaluator=evaluator)

    def public_episode(self, state):
        self._check_state(state)
        return self._api.public_episode(state)

    def organization(self, state):
        """A common, detached self-representation built from registered components.

        This explicit allowlist exposes owned estimates, their dependencies and
        declared operations. It never projects the private case, true queue,
        physical history, future demand, or disturbance labels.
        """
        self._check_state(state)
        definition = self.definition
        agent_id = state["agent_id"]
        self_id = f"{agent_id}/organization@{state['decision_index']}"
        model_components = []
        active_ids = {}
        for binding in definition.model_bindings:
            identifier = state[binding.active]
            if not any(record["id"] == identifier for record in state[binding.records]):
                raise ValueError("active model is missing from its owned registry")
            active_ids[binding.role] = identifier
            for record in state[binding.records]:
                model_components.append({"id": record["id"], "role": binding.role + "_model",
                                         "active": record["id"] == identifier,
                                         "representation": binding.representation,
                                         "record": copy.deepcopy(record)})
        plan = next(plan for plan in state["plans"] if plan["id"] == state["active_plan_id"])
        dependencies = copy.deepcopy(plan["dependencies"])
        edges = [{"from": self_id, "to": agent_id, "relation": "represents"},
                 {"from": agent_id, "to": self_id, "relation": "owns"}]
        components = model_components + [
            {"id": plan["id"], "role": "installed_plan", "dependencies": dependencies},
            {"id": agent_id + "/planner", "role": "planner", "implementation": definition.planner},
            {"id": agent_id + "/execution", "role": "execution", "implementation": definition.execution},
            {"id": agent_id + "/controller", "role": "controller", "implementation": "external JSON controller"},
            {"id": agent_id + "/memory", "role": "memory", "event_count": len(state["memory"])},
        ]
        edges.extend({"from": agent_id, "to": component["id"], "relation": "owns"} for component in components)
        # The domain compiler's recorded dependency IDs are authoritative;
        # current models may differ from those used to prepare this plan.
        dependency_ids = {value for key, value in dependencies.items()
                          if key.endswith("model_id") and isinstance(value, str)}
        edges.extend({"from": plan["id"], "to": identifier, "relation": "compiled_from"}
                     for identifier in sorted(dependency_ids))
        operations = [
            {"name": "advance", "category": "execute", "effect": "Execute prepared behavior under the domain's timing and feedback rules."},
            *[{"name": name, "category": "diagnose", "effect": definition.diagnostic_effect}
              for name in definition.diagnostic_actions],
            {"name": "revise_models", "category": "adopt", "effect": "Adopt explicit model revisions; preserve installed commands and already accepted commitments."},
            {"name": "replan", "category": "plan", "effect": "Install commands derived from active models and allowed observations; preserve binding commitments."},
        ]
        fields = getattr(self._api, "ACTION_FIELDS", {})
        for operation in operations:
            operation["input_fields"] = sorted(fields.get(operation["name"], ()))
        return {"schema": "agent-organization-v0.9", "id": self_id, "agent_id": agent_id,
                "domain": definition.name, "self_reference": self_id,
                "decision_index": state["decision_index"],
                "clock": {"value": state[definition.clock_field], "unit": definition.clock_unit},
                "components": components, "relations": edges,
                "active_models": active_ids, "installed_plan_id": plan["id"],
                "operations": operations,
                "budgets": {key: {"limit": state[field], "used": state[field.replace("_budget", "_used")]}
                            for key, field in BUDGET_FIELDS.items()},
                "scope": "Structural self-representation and declared operation effects; no tested predictive model of the modeling process."}
