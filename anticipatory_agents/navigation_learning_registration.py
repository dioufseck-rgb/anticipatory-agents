"""Explicit opt-in registration; historical domains and core stay unchanged."""
from .domain_registry import DomainDefinition, ModelBinding, register_domain, registered_domains


def register():
    if "navigation-learning" in registered_domains():
        return
    register_domain(DomainDefinition(
        name="navigation-learning",
        module_name="anticipatory_agents.navigation_learning_agent",
        state_schema="navigation-learning-v0.14",
        default_agent_id="navigator",
        budgets={"diagnostics": 16, "model_revisions": 100, "plan_installations": 100},
        scenarios=("regular_upper", "regular_lower", "exception_upper", "exception_lower"),
        scenario_defaults={"name": "regular_upper"},
        model_bindings=(
            ModelBinding("environment", "map_models", "active_map_model_id",
                         "observed occupancy, captured partial patterns, and explicit projections"),
            ModelBinding("execution", "execution_models", "active_execution_model_id",
                         "calibrated cardinal command mapping")),
        planner="weighted Manhattan A* over declared observed/predicted/unknown policy",
        execution="persistent cardinal commands with passive local observations",
        clock_field="clock", clock_unit="movement tick",
        diagnostic_actions=("probe_move",),
        initialization_fields=("case",), diagnostic_max=100,
        diagnostic_effect="One movement tick with a local observation; no automatic model adoption or route replacement.",
    ))
