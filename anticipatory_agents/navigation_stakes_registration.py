"""Register the scored extension without changing earlier domain identities."""
from .domain_registry import DomainDefinition, ModelBinding, register_domain, registered_domains


def register():
    if "navigation-stakes" in registered_domains():
        return
    register_domain(DomainDefinition(
        name="navigation-stakes", module_name="anticipatory_agents.navigation_stakes_agent",
        state_schema="navigation-stakes-v0.16", default_agent_id="navigator",
        budgets={"diagnostics": 0, "model_revisions": 100, "plan_installations": 100},
        scenarios=("stakes",), scenario_defaults={"name": "stakes"},
        model_bindings=(
            ModelBinding("environment", "map_models", "active_map_model_id", "observed and projected renewable food"),
            ModelBinding("execution", "execution_models", "active_execution_model_id", "experienced expenditure law")),
        planner="unchanged fewest-command resource planner",
        execution="charged prepared batches with prospective risk declarations and certified safe stopping",
        clock_field="clock", clock_unit="physical command", diagnostic_actions=(),
        initialization_fields=("case", "stakes", "risk_required"), diagnostic_max=100,
        diagnostic_effect="Local receipts arrive at batch return; model adoption is explicit."))
