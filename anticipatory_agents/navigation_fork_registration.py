"""Register the evidence-sensitive fork without changing inherited domains."""
from .domain_registry import DomainDefinition, ModelBinding, register_domain, registered_domains


def register():
    if "navigation-fork" in registered_domains():
        return
    register_domain(DomainDefinition(
        name="navigation-fork", module_name="anticipatory_agents.navigation_fork_agent",
        state_schema="navigation-fork-v0.19", default_agent_id="navigator",
        budgets={"diagnostics": 0, "model_revisions": 100, "plan_installations": 100},
        scenarios=("fork",), scenario_defaults={"name": "fork"},
        model_bindings=(
            ModelBinding("environment", "map_models", "active_map_model_id", "observed food and controller-owned projections on known geometry"),
            ModelBinding("execution", "execution_models", "active_execution_model_id", "native movement expenditure law")),
        planner="inherited native resource search with optional explicit food projections",
        execution="native paid four-command batches; no automatic frontier return",
        clock_field="clock", clock_unit="physical command", diagnostic_actions=(),
        initialization_fields=("case", "recipe", "stakes", "risk_required", "run_prefix"),
        diagnostic_max=100,
        diagnostic_effect="Native scripted observation history precedes the live handoff; all live actions are controller selected."))
