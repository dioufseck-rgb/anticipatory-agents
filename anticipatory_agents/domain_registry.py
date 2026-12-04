"""Registered domain components for the common runtime.

Configuration chooses a registered implementation. It cannot import arbitrary
code. The simulator's private scenario is never part of an agent descriptor.
The old domain wire formats remain stable for historical replay.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import importlib
from pathlib import Path
from typing import Callable, Mapping


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class ModelBinding:
    role: str
    records: str
    active: str
    representation: str


@dataclass(frozen=True)
class DomainDefinition:
    name: str
    module_name: str
    state_schema: str
    default_agent_id: str
    budgets: Mapping[str, int]
    scenarios: tuple[str, ...]
    model_bindings: tuple[ModelBinding, ...]
    planner: str
    execution: str
    clock_field: str
    clock_unit: str
    diagnostic_actions: tuple[str, ...]
    scenario_defaults: Mapping = field(default_factory=lambda: {"name": "clean"})
    initialization_defaults: Mapping = field(default_factory=dict)
    initialization_fields: tuple[str, ...] = ()
    initializer: Callable | None = None
    layout_choices: tuple[str, ...] = ()
    diagnostic_max: int = 100
    diagnostic_effect: str = "Acquire evidence without adopting a model or replacing the plan."

    def api(self):
        return importlib.import_module(self.module_name)

    def initialize(self, options):
        api = self.api()
        return self.initializer(api, options) if self.initializer else api.new_state(**options)


_DOMAINS: dict[str, DomainDefinition] = {}


def register_domain(definition: DomainDefinition):
    """Application code registers extensions before loading their configuration."""
    if not isinstance(definition, DomainDefinition):
        raise TypeError("definition must be a DomainDefinition")
    if not definition.name or definition.name in _DOMAINS:
        raise ValueError("domain name is empty or already registered")
    if {binding.role for binding in definition.model_bindings} != {"environment", "execution"}:
        raise ValueError("V0.9 requires environment and execution model roles")
    _DOMAINS[definition.name] = definition


def domain_definition(name):
    if not isinstance(name, str) or name not in _DOMAINS:
        raise ValueError("unknown registered domain: " + repr(name))
    return _DOMAINS[name]


def registered_domains():
    return sorted(_DOMAINS)


def _initialize_energy(api, options):
    options = dict(options)
    if options.get("rows") is None:
        from .facility_data import load_trace
        options["rows"] = load_trace(ROOT / "data/facility/trace.csv")
    return api.new_state(**options)


register_domain(DomainDefinition(
    name="energy", module_name="anticipatory_agents.facility_agent",
    state_schema="facility-agent-v0.6", default_agent_id="facility-agent",
    budgets={"diagnostics": 3, "model_revisions": 8, "plan_installations": 8},
    scenarios=("clean", "demand", "delay"),
    model_bindings=(ModelBinding("environment", "world_models", "active_world_model_id", "bounded demand expression"),
                    ModelBinding("execution", "execution_models", "active_execution_model_id", "command delay and observed pipeline")),
    planner="lexicographic facility LP", execution="accepted FIFO pulses",
    clock_field="clock", clock_unit="hour",
    diagnostic_actions=("analyze_world", "inspect_execution"),
    initialization_defaults={"hours": 24, "start_origin": 1008},
    initialization_fields=("hours", "start_origin", "rows"), initializer=_initialize_energy,
    diagnostic_max=3,
    diagnostic_effect="One hour passes under the installed schedule. Forecast analysis uses the pre-diagnostic history; execution inspection samples returned receipts. Neither adopts a model or cancels accepted pulses.",
))
register_domain(DomainDefinition(
    name="navigation", module_name="anticipatory_agents.navigation_agent",
    state_schema="navigation-agent-v0.7", default_agent_id="navigation-agent",
    budgets={"diagnostics": 4, "model_revisions": 8, "plan_installations": 6},
    scenarios=("clean", "closure", "rotation", "both"),
    model_bindings=(ModelBinding("environment", "map_models", "active_map_model_id", "occupancy grid"),
                    ModelBinding("execution", "execution_models", "active_execution_model_id", "cardinal command rotation")),
    planner="unit-cost Manhattan A*", execution="cardinal movement attempts",
    clock_field="clock", clock_unit="tick",
    diagnostic_actions=("scan_map", "probe_move"),
    scenario_defaults={"name": "clean", "layout": "A"}, layout_choices=("A", "B"),
    initialization_fields=("case",), diagnostic_max=4,
    diagnostic_effect="One tick passes. A map scan samples on return; a movement probe acts without consuming an installed route item. No model or plan is adopted automatically.",
))
register_domain(DomainDefinition(
    name="contact", module_name="anticipatory_agents.contact_agent",
    state_schema="contact-agent-v0.8", default_agent_id="contact-agent",
    budgets={"diagnostics": 4, "model_revisions": 8, "plan_installations": 6},
    scenarios=("clean", "terrain", "body", "both"),
    model_bindings=(ModelBinding("environment", "terrain_models", "active_terrain_id", "terrain height field"),
                    ModelBinding("execution", "body_models", "active_body_id", "vertical actuator bias")),
    planner="duration-weighted Dijkstra", execution="atomic strides with fixed contact feedback",
    clock_field="clock_ms", clock_unit="millisecond",
    diagnostic_actions=("scan_heights", "probe_body"), initialization_fields=("case",),
    diagnostic_effect="250 milliseconds pass. The body probe samples the current attempted-movement boundary. Diagnostics add evidence without revising models or installing a plan.",
))

# V0.10 adds a domain registration; the shared runtime and kernel are unchanged.
register_domain(DomainDefinition(
    name="thermal", module_name="anticipatory_agents.thermal_agent",
    state_schema="thermal-agent-v0.10", default_agent_id="thermal-agent",
    budgets={"diagnostics": 4, "model_revisions": 8, "plan_installations": 32},
    scenarios=("clean", "loss", "heater", "both"),
    model_bindings=(ModelBinding("environment", "world_models", "active_world_model_id", "room heat-loss rate"),
                    ModelBinding("execution", "execution_models", "active_execution_model_id", "heater gain and anchored heat-state estimate")),
    planner="finite-horizon thermal search or current-band thermostat",
    execution="heater power with accumulated heat and known inertia",
    clock_field="clock", clock_unit="thermal interval",
    diagnostic_actions=("inspect_heater", "test_heater"),
    initialization_fields=("case",), diagnostic_max=100,
    diagnostic_effect="One interval passes and energy is charged. Inspection follows the prepared command; a test applies full heater power. Both measure heat before and after that interval, without adopting a model or replacing the plan.",
))

register_domain(DomainDefinition(
    name="conversation", module_name="anticipatory_agents.conversation_agent",
    state_schema="conversation-agent-v0.11", default_agent_id="conversation-agent",
    budgets={"diagnostics": 0, "model_revisions": 12, "plan_installations": 12},
    scenarios=("depth", "variety"), scenario_defaults={"name": "depth"},
    model_bindings=(
        ModelBinding("environment", "partner_models", "active_partner_model_id",
                     "uncertain hypotheses about partner interests, interaction preferences and current thread"),
        ModelBinding("execution", "self_models", "active_self_model_id",
                     "beliefs about conversational knowledge, tendencies and effects on the interaction")),
    planner="LLM-authored exact utterance, prospective reply forecasts and conditional continuation",
    execution="commit an utterance, then await a separate external partner reply",
    clock_field="clock", clock_unit="completed exchange",
    diagnostic_actions=(), diagnostic_max=0,
    initialization_defaults={"mode": "anticipatory"}, initialization_fields=("case", "mode"),
    diagnostic_effect="No privileged partner inspection. Questions and topic probes are ordinary spoken turns.",
))

register_domain(DomainDefinition(
    name="commitments", module_name="anticipatory_agents.commitments_agent",
    state_schema="commitments-agent-v0.12", default_agent_id="commitments-agent",
    budgets={"diagnostics": 0, "model_revisions": 12, "plan_installations": 24},
    scenarios=("normal", "early_inputs", "review_cancelled"),
    scenario_defaults={"name": "normal"},
    model_bindings=(
        ModelBinding("environment", "world_models", "active_world_model_id",
                     "expected input arrival, reviewer availability, and project prerequisites"),
        ModelBinding("execution", "self_models", "active_self_model_id",
                     "estimated work durations, serial capacity, and preparation capabilities")),
    planner="LLM-authored next operation with a tentative continuation and conditional expectations",
    execution="one prepared project operation; versioned artifacts and binding commitment receipts",
    clock_field="clock", clock_unit="half-day work slot",
    diagnostic_actions=(), diagnostic_max=0,
    diagnostic_effect="Project events arrive during ordinary work or waiting; model adoption and replanning remain explicit.",
))
