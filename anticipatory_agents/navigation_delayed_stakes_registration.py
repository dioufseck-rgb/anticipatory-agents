"""Register delayed disclosure without changing any earlier domain identity."""
from .domain_registry import DomainDefinition, ModelBinding, register_domain, registered_domains


def register():
    if "navigation-delayed-stakes" in registered_domains():
        return
    register_domain(DomainDefinition(
        name="navigation-delayed-stakes",
        module_name="anticipatory_agents.navigation_delayed_stakes_agent",
        state_schema="navigation-delayed-stakes-v0.17", default_agent_id="navigator",
        budgets={"diagnostics": 0, "model_revisions": 100, "plan_installations": 100},
        scenarios=("delayed_stakes",), scenario_defaults={"name": "delayed_stakes"},
        model_bindings=(
            ModelBinding("environment", "map_models", "active_map_model_id", "observed and projected renewable food"),
            ModelBinding("execution", "execution_models", "active_execution_model_id", "experienced expenditure law")),
        planner="unchanged fewest-command resource planner",
        execution="native paid batches plus one separate cost-free forecast before stake disclosure",
        clock_field="clock", clock_unit="physical command", diagnostic_actions=(),
        initialization_fields=("case", "stakes", "risk_required"), diagnostic_max=100,
        diagnostic_effect="Receipts arrive at paid-batch return; the forecast exchange acquires no physical evidence."))

