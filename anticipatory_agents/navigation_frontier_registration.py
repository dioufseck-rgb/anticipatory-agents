"""Register v0.18 frontier disclosure while preserving older domain modules."""
from .domain_registry import DomainDefinition, ModelBinding, register_domain, registered_domains


def register():
    if "navigation-frontier" in registered_domains():
        return
    register_domain(DomainDefinition(
        name="navigation-frontier", module_name="anticipatory_agents.navigation_frontier_agent",
        state_schema="navigation-frontier-v0.18", default_agent_id="navigator",
        budgets={"diagnostics": 0, "model_revisions": 100, "plan_installations": 100},
        scenarios=("frontier",), scenario_defaults={"name": "frontier"},
        model_bindings=(
            ModelBinding("environment", "map_models", "active_map_model_id", "observed food and explicit food projections with public station markers"),
            ModelBinding("execution", "execution_models", "active_execution_model_id", "owned expenditure law")),
        planner="unchanged resource search with optional explicit projections",
        execution="native paid batches; first retreat-frontier boundary automatically returns control and discloses S",
        clock_field="clock", clock_unit="physical command", diagnostic_actions=(),
        initialization_fields=("case", "recipe", "stakes", "risk_required"), diagnostic_max=100,
        diagnostic_effect="Local receipts return with paid batches; the pre-disclosure probability belongs to the batch arriving at the frontier."))
