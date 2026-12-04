"""Register the plain-command ablation without changing historic domains."""
from .domain_registry import DomainDefinition, ModelBinding, register_domain, registered_domains


def register():
    if "navigation-plain" in registered_domains():
        return
    register_domain(DomainDefinition(
        name="navigation-plain", module_name="anticipatory_agents.navigation_plain_agent",
        state_schema="navigation-plain-v0.18", default_agent_id="navigator",
        budgets={"diagnostics": 0, "model_revisions": 100, "plan_installations": 100},
        scenarios=("plain",), scenario_defaults={"name": "plain"},
        model_bindings=(
            ModelBinding("environment", "map_models", "active_map_model_id", "public geometry and adopted receipt memory"),
            ModelBinding("execution", "execution_models", "active_execution_model_id", "experienced expenditure estimates")),
        planner="literal command preparation only",
        execution="unchanged native charged movement/eating batches",
        clock_field="clock", clock_unit="physical command", diagnostic_actions=(),
        initialization_fields=("case",), diagnostic_max=100,
        diagnostic_effect="Exact local receipts accompany native commands."))
