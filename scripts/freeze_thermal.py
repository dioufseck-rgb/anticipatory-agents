#!/usr/bin/env python3
"""Create or check the V0.10 prospective source/protocol freeze."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from anticipatory_agents.serialization import digest, read_json, write_json

FREEZE = ROOT / "experiments/thermal_freeze.json"


def source_paths():
    paths = list((ROOT / "anticipatory_agents").glob("*.py"))
    paths += list((ROOT / "tests").glob("*.py"))
    paths += list((ROOT / "configs").glob("*.json"))
    paths += [ROOT / name for name in (
        "examples/periodic_controller.py", "scripts/run_configurations.py",
        "scripts/check_thermal_arithmetic.py", "scripts/run_thermal_experiment.py",
        "scripts/freeze_thermal.py", "scripts/start_thermal_sessions.py", "scripts/validate_consolidation.py",
        "docs/THERMAL_CONTROLLER_INSTRUCTIONS.txt", "docs/THERMAL_DESIGN.md",
        "docs/THERMAL_PRELIVE_AUDIT.md", "experiments/thermal_protocol.json",
        "experiments/thermal_cases.json", "requirements-runtime.txt")]
    return sorted(paths)


def current_hashes():
    return {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source_paths()}


def verify():
    frozen = read_json(FREEZE)
    current = current_hashes()
    differences = sorted(name for name in set(current) | set(frozen["files"])
                         if current.get(name) != frozen["files"].get(name))
    original = read_json(ROOT / "validation/v010-original-core.json")
    changed_core = [name for name, identity in original["unchanged_shared_files"].items()
                    if current.get(name) != identity]
    return {"matched": not differences and not changed_core,
            "freeze_sha256": hashlib.sha256(FREEZE.read_bytes()).hexdigest(),
            "source_set_sha256": digest(current), "frozen_file_count": len(current),
            "changed_frozen_files": differences, "changed_shared_core_files": changed_core,
            "created_at_utc": frozen["created_at_utc"]}


def require_verified():
    result = verify()
    if not result["matched"]:
        raise ValueError("Frozen experimental source changed: " + json.dumps(result))
    return result


def create():
    if FREEZE.exists():
        raise ValueError("A freeze already exists; verify it instead of overwriting provenance")
    if any((ROOT / "live-thermal").glob("*/transcript/attempt-*")):
        raise ValueError("Cannot claim a prelive freeze after recorded controller submissions")
    tests = read_json(ROOT / "validation/v010-prelive-tests.json")
    if not tests.get("wasSuccessful") or tests.get("failures") or tests.get("errors"):
        raise ValueError("Prelive test gate has not passed")
    historical = read_json(ROOT / "validation/v010-historical-equivalence.json")
    if not historical["matched"]:
        raise ValueError("Historical replay gate has not passed")
    from anticipatory_agents.thermal_cases import get_case, SCENARIOS
    write_json(ROOT / "experiments/thermal_cases.json", {name: get_case(name) for name in SCENARIOS})
    identities = current_hashes()
    original = read_json(ROOT / "validation/v010-original-core.json")
    if any(identities[name] != identity for name, identity in original["unchanged_shared_files"].items()):
        raise ValueError("The shared V0.9 core changed")
    payload = {"schema": "thermal-prelive-freeze-v0.10",
               "created_at_utc": datetime.now(timezone.utc).isoformat(),
               "fresh_llm_episodes_started": 0,
               "files": identities, "source_set_sha256": digest(identities),
               "prelive_tests": tests,
               "historical_replay": {key: historical[key] for key in
                   ("matched", "accepted_decisions", "rejected_decisions", "exact_checks", "historical_session_counts")},
               "prior_release_archive_sha256": original["v09_archive_sha256"],
               "notes": ["Declared toy cases and all policies are frozen before fresh contexts.",
                         "Prelive ordinary-control engineering outcomes were inspected.",
                         "Reports and packaging may be authored later; frozen inference/evaluation source may not be changed."]}
    write_json(FREEZE, payload)
    return verify()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify() if args.verify else create()
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(0 if result["matched"] else 1)
