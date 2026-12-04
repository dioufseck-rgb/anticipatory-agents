"""Explicit extension registration; common runtime and historic domains unchanged."""
from .domain_registry import DomainDefinition, ModelBinding, register_domain, registered_domains


def register():
    if "navigation-resource" in registered_domains():
        return
    register_domain(DomainDefinition(
        name="navigation-resource", module_name="anticipatory_agents.navigation_resource_agent",
        state_schema="navigation-resource-v0.15", default_agent_id="navigator",
        budgets={"diagnostics": 0, "model_revisions": 100, "plan_installations": 100},
        scenarios=("gap6_regular", "gap6_exception", "gap8_regular", "gap8_exception"),
        scenario_defaults={"name": "gap6_regular"},
        model_bindings=(ModelBinding("environment", "map_models", "active_map_model_id", "observed and projected renewable food in known geometry"),
                        ModelBinding("execution", "execution_models", "active_execution_model_id", "experienced terrain expenditure law and reliable bounds")),
        planner="fewest-command resource search with prepared meals and explicit future cycle fees",
        execution="one charged control cycle and up to four prepared movement/eating commands",
        clock_field="clock", clock_unit="physical command", diagnostic_actions=(),
        initialization_fields=("case",), diagnostic_max=100,
        diagnostic_effect="Local receipts accompany commands; evidence adoption and cost learning are explicit inside the charged cycle.",
    ))
