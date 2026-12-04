#!/usr/bin/env python3
"""Freeze V0.12 semantics and controller contract before illustrative runs."""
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

FREEZE = ROOT / "experiments/commitments_freeze.json"


def source_paths():
    names = [
        "anticipatory_agents/__init__.py", "anticipatory_agents/kernel.py",
        "anticipatory_agents/runtime.py", "anticipatory_agents/bridge.py",
        "anticipatory_agents/serialization.py", "anticipatory_agents/__main__.py",
        "anticipatory_agents/domain_registry.py", "configs/commitments.json",
        "docs/COMMITMENTS_CONTROLLER_INSTRUCTIONS.txt",
        "docs/V012_EXPRESSIVENESS_PROTOCOL.md", "scripts/freeze_commitments.py",
        "scripts/project_commitments_examples.py",
    ]
    paths = [ROOT / name for name in names]
    paths += list((ROOT / "anticipatory_agents").glob("commitments*.py"))
    paths += list((ROOT / "tests").glob("test_commitments*.py"))
    return sorted(set(paths))


def hashes():
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in source_paths()}


def verify():
    frozen = read_json(FREEZE)
    current = hashes()
    changed = sorted(name for name in set(current) | set(frozen["files"])
                     if current.get(name) != frozen["files"].get(name))
    original = read_json(ROOT / "validation/v012-original-core.json")
    core_changed = [name for name, sha in original["unchanged_shared_files"].items()
                    if current.get(name) != sha]
    return {"matched": not changed and not core_changed,
            "freeze_sha256": hashlib.sha256(FREEZE.read_bytes()).hexdigest(),
            "source_set_sha256": digest(current), "file_count": len(current),
            "changed_files": changed, "changed_core_files": core_changed,
            "created_at_utc": frozen["created_at_utc"]}


def require_verified():
    result = verify()
    if not result["matched"]:
        raise ValueError("Frozen V0.12 source changed: " + json.dumps(result))
    return result


def create():
    if FREEZE.exists():
        raise ValueError("Freeze already exists; do not overwrite provenance")
    if any((ROOT / "runs/v012").glob("*/transcript/attempt-*")):
        raise ValueError("Live decisions already exist before freeze")
    tests = read_json(ROOT / "validation/v012-prelive-tests.json")
    if not tests["wasSuccessful"] or tests["failures"] or tests["errors"]:
        raise ValueError("Prelive tests failed")
    current = hashes()
    original = read_json(ROOT / "validation/v012-original-core.json")
    if any(current[name] != sha for name, sha in original["unchanged_shared_files"].items()):
        raise ValueError("Shared core differs from V0.11")
    write_json(FREEZE, {
        "schema": "commitments-prelive-freeze-v0.12",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "fresh_llm_episodes_started": 0,
        "files": current, "source_set_sha256": digest(current),
        "unit_tests": tests,
        "scope": "Three illustrative LLM walkthroughs. Domain semantics, cases, controller instructions and rubric frozen first; no performance comparison. Report and release assembly may be authored later.",
    })
    return verify()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify() if args.verify else create()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["matched"] else 1)
