"""All deterministic controls on the same scored native engine as Step 5."""
from __future__ import annotations

from anticipatory_agents import navigation_stakes_agent as agent
from studies.navigation_v015_baselines import PublicPolicy, OraclePolicy
from studies.navigation_v016_baselines import POLICIES, PROJECTORS, ProjectorPolicy


def run_policy(case, name, *, stakes, return_state=False):
    if name not in POLICIES:
        raise ValueError("unknown deterministic control")
    policy = (OraclePolicy(case) if name == "oracle" else ProjectorPolicy(name)
              if name in PROJECTORS else PublicPolicy(name))
    state = agent.new_state(case=case, stakes=stakes, risk_required=False)
    while not (packet := agent.packet(state))["done"]:
        state, _ = agent.apply_decision(state, policy.decide(packet))
    result = agent.summary(state)
    result.update(policy=name, case_id=case["id"], privileged=name=="oracle",
                  feasible_witness=state["success"] if name=="oracle" else None,
                  stop_reason=policy.stop_reason,
                  declarations_scope="No LLM probability declarations for deterministic controls; same computed physical predicates and safe-stop payoff.")
    return (result,state) if return_state else result
