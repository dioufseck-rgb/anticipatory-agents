#!/usr/bin/env python3
"""Run the same ordinary controller through synchronous configuration profiles.

This is a configuration smoke demonstration, not a new LLM comparison. Both the
controller source identity and every configuration's identity are recorded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from anticipatory_agents.runtime import AgentRuntime, available_profiles
from anticipatory_agents.serialization import digest, write_json
from examples.periodic_controller import choose_decision


def run(output):
    output = Path(output)
    controller_path = ROOT / "examples/periodic_controller.py"
    runs = []
    skipped = []
    for name in available_profiles():
        runtime = AgentRuntime.from_config(name)
        state = runtime.new_state()
        packet = runtime.packet(state)
        if packet.get("requires_external_partner"):
            skipped.append({"domain": name, "reason": "Requires a separate live partner and a language-authored plan; use the conversation dual-actor runner."})
            continue
        if packet.get("requires_language_planner"):
            skipped.append({"domain": name, "reason": "Requires language-authored semantic operations; use the commitments controller protocol and common bridge."})
            continue
        decisions = []
        while not runtime.packet(state)["done"]:
            if len(decisions) >= 200:
                raise RuntimeError("Demonstration exceeded its decision bound")
            packet = runtime.packet(state)
            organization = runtime.organization(state)
            decision = choose_decision(packet, organization)
            state, result = runtime.apply_decision(state, decision)
            decisions.append({"decision": decision, "result": result})
        write_json(output / name / "episode.json", runtime.public_episode(state))
        write_json(output / name / "organization.json", runtime.organization(state))
        write_json(output / name / "decisions.json", decisions)
        runs.append({"domain": name, "configuration_sha256": digest(runtime.config),
                     "accepted_decisions": len(decisions),
                     "summary": runtime.summary(state),
                     "final_state_sha256": digest(state)})
    report = {"schema": "configuration-demonstration-v0.12",
              "controller": "ordinary periodic replanning; no model revision or LLM inference",
              "controller_source_sha256": hashlib.sha256(controller_path.read_bytes()).hexdigest(),
              "scope": "One clean episode per numerical configured domain; external-input and language-planning profiles are explicitly reported as skipped.",
              "runs": runs, "skipped": skipped}
    write_json(output / "summary.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "results-v0.9")
    args = parser.parse_args()
    print(json.dumps(run(args.output), indent=2, allow_nan=False))
