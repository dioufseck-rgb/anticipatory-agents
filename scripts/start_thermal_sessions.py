#!/usr/bin/env python3
"""Create the four prescribed live sessions without operating their controllers."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from anticipatory_agents import bridge
from anticipatory_agents.serialization import digest, read_json, write_json
from freeze_thermal import require_verified


def start():
    freeze = require_verified()
    protocol = read_json(ROOT / "experiments/thermal_protocol.json")
    paths = [ROOT / "live-thermal" / row["id"] for row in protocol["sessions"]]
    if any(path.exists() for path in paths):
        raise ValueError("One or more session paths already exist; refusing to overwrite live evidence")
    rows = []
    for assignment, path in zip(protocol["sessions"], paths):
        created = bridge.start(path, config="thermal", overrides={"scenario": assignment["scenario"],
                                **protocol["budgets"]}, provider=protocol["live_provider_label"])
        rows.append({"session": assignment["id"], "private_scenario": assignment["scenario"],
                     "public_request_sha256": digest(read_json(path / "public/request.json")),
                     "public_organization_sha256": digest(read_json(path / "public/organization.json")),
                     "created": created})
    identical = len({row["public_request_sha256"] for row in rows}) == 1
    identical_org = len({row["public_organization_sha256"] for row in rows}) == 1
    result = {"freeze": freeze, "initial_requests_identical": identical,
              "initial_organizations_identical": identical_org, "sessions": rows,
              "fresh_llm_submissions": 0}
    write_json(ROOT / "validation/v010-session-starts.json", result)
    if not identical or not identical_org:
        raise AssertionError("Initial public views distinguish hidden conditions")
    return result


if __name__ == "__main__":
    print(json.dumps(start(), indent=2))
