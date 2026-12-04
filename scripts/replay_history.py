#!/usr/bin/env python3
"""Replay all 22 pre-conversation recordings against the current shared runtime.

The exact V0.10 release is retained as one archive. Its nested V0.8 archive
supplies an independent implementation for the original 18 trajectories.
Nothing is extracted over the working package or the recorded sessions.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents import bridge
from anticipatory_agents.serialization import read_json, write_json
from validate_consolidation import validate, V08_ARCHIVE_SHA256


def validate_history():
    original = read_json(ROOT / "validation/v011-original-core.json")
    changed = [name for name, expected in original["unchanged_shared_files"].items()
               if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected]
    if changed:
        raise ValueError("Shared core changed: " + ", ".join(changed))
    direct = ROOT / "history/anticipatory-agents-v0.8.zip"
    retained = ROOT / "history/anticipatory-agents-v0.10.zip"
    with tempfile.TemporaryDirectory(prefix="anticipatory-history-") as temporary:
        if direct.is_file():
            reference = direct
        else:
            if hashlib.sha256(retained.read_bytes()).hexdigest() != original["prior_archive_sha256"]:
                raise ValueError("The retained V0.10 archive is not the frozen original")
            with ZipFile(retained) as archive:
                candidates = [name for name in archive.namelist()
                              if name.endswith("/history/anticipatory-agents-v0.8.zip")]
                if len(candidates) != 1:
                    raise ValueError("Expected one nested V0.8 reference archive")
                data = archive.read(candidates[0])
                if hashlib.sha256(data).hexdigest() != V08_ARCHIVE_SHA256:
                    raise ValueError("The nested V0.8 reference archive changed")
                reference = Path(temporary) / "v0.8.zip"
                reference.write_bytes(data)
            del data
        legacy = validate(reference)
    thermal = {path.name: bridge.replay(path) for path in sorted((ROOT / "live-thermal").glob("session-*"))}
    if len(thermal) != 4:
        raise ValueError("Expected the four recorded V0.10 thermal sessions")
    # The unchanged physical bridge reports mismatches, not a check counter.
    # Its source makes 11 named checks per attempt, 2 initial checks, 6 final
    # state/view checks and one final-result check when any attempt exists.
    for item in thermal.values():
        attempts = item["accepted_decisions"] + item["rejected_decisions"]
        item["exact_checks"] = 11 * attempts + 8 + int(attempts > 0)
        item["check_count_scope"] = "Named checks derived from the unchanged bridge replay source; full successful replay required."
    return {"schema": "anticipatory-historical-replay-v0.11",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "matched": legacy["matched"] and all(item["matched"] for item in thermal.values()),
            "historical_session_count": len(legacy["sessions"]) + len(thermal),
            "exact_checks": legacy["exact_checks"] + sum(item["exact_checks"] for item in thermal.values()),
            "changed_core_files": changed, "legacy": legacy, "thermal": thermal,
            "fresh_llm_inference": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "validation/v011-historical-replay-recheck.json")
    args = parser.parse_args()
    result = validate_history()
    write_json(args.output, result)
    print(json.dumps({key: result[key] for key in ("matched", "historical_session_count", "exact_checks")}))
    raise SystemExit(0 if result["matched"] else 1)
