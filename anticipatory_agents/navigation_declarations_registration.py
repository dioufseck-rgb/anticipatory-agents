"""Register prospective declaration measurement on the original physics."""
from .domain_registry import DomainDefinition, ModelBinding, register_domain, registered_domains


def register():
    if "navigation-declarations" in registered_domains():
        return
    register_domain(DomainDefinition(
        name="navigation-declarations", module_name="anticipatory_agents.navigation_declarations_agent",
        state_schema="navigation-declarations-v0.18", default_agent_id="navigator",
        budgets={"diagnostics": 0, "model_revisions": 100, "plan_installations": 100},
        scenarios=("declarations",), scenario_defaults={"name": "declarations"},
        model_bindings=(
            ModelBinding("environment", "map_models", "active_map_model_id", "observed and projected renewable food"),
            ModelBinding("execution", "execution_models", "active_execution_model_id", "experienced expenditure law")),
        planner="unchanged native resource planner",
        execution="unchanged charged resource batches with prospective declarations",
        clock_field="clock", clock_unit="physical command", diagnostic_actions=(),
        initialization_fields=("case",), diagnostic_max=100,
        diagnostic_effect="Local receipts arrive at batch return; computed declarations remain private."))
