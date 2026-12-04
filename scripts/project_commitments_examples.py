#!/usr/bin/env python3
"""Show that distinct owned estimates change a fixed proposed work projection.

These are scripted model substitutions, not live controller decisions, learned
estimates, changes to the real work durations, or a performance comparison.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents import commitments_agent as domain
from anticipatory_agents.serialization import digest, write_json


def run():
    state = domain.new_state()
    world = copy.deepcopy(domain.current_world_model(state))
    own = copy.deepcopy(domain.current_self_model(state))
    earlier = copy.deepcopy(world)
    earlier.update(id="example-world-early", expected_inputs_at=2)
    slower = copy.deepcopy(own)
    slower["id"] = "example-self-slower-draft"
    slower["operation_durations"]["draft"] = 2
    sequence = ["reserve_review", "draft", "integrate_inputs", "send_review_packet",
                "wait", "verify", "submit"]
    variants = []
    cases = [
        ("Thursday inputs; one-slot drafting", "No changed estimate", world, own),
        ("Tuesday inputs; one-slot drafting", "Only expected input arrival: 6 to 2", earlier, own),
        ("Tuesday inputs; two-slot drafting", "Only own drafting duration: 1 to 2 relative to the previous row", earlier, slower),
    ]
    for label, changed, wm, sm in cases:
        projection = domain.project_plan(state, {"kind": sequence[0]}, sequence[1:],
                                         world_model=wm, self_model=sm)
        variants.append({"label": label, "changed_estimate": changed,
                         "world_model_id": wm["id"], "self_model_id": sm["id"],
                         "projection": projection})
    # This is an exhibit invariant, not a performance target for live actors.
    if [v["projection"]["feasible_under_declared_estimates"] for v in variants] != [False, True, False]:
        raise ValueError("The fixed model-substitution example no longer has its documented semantics")
    result = {
        "schema": "commitments-model-substitution-v0.12",
        "scope": "Scripted structural demonstration, not live LLM decisions or performance evidence. The altered estimates are hypothetical interventions, not evidence-supported model adoption.",
        "same_public_state_sha256": digest(domain._public_context(state)),
        "candidate_sequence": sequence, "variants": variants,
        "interpretation": "Changing the owned arrival estimate changes whether integration precedes the review deadline. Holding that estimate fixed and increasing the agent's estimated drafting duration makes the same sequence miss the review window. Neither intervention changes actual fixture events or work durations.",
    }
    target = ROOT / "results/commitments/model-substitution.json"
    write_json(target, result)
    print(json.dumps({"path": str(target), "variants": [
        {"label": v["label"], "feasible": v["projection"]["feasible_under_declared_estimates"],
         "finish": v["projection"]["estimated_finish"], "warning_count": len(v["projection"]["warnings"])}
        for v in variants]}, indent=2))
    return result


if __name__ == "__main__":
    run()
