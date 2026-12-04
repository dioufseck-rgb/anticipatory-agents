#!/usr/bin/env python3
"""Gate, manifest, package and verify the completed V0.10 release."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from anticipatory_agents.serialization import read_json, write_json
from freeze_thermal import require_verified


def files():
    return [path for path in sorted(ROOT.rglob("*")) if path.is_file()
            and "__pycache__" not in path.parts and not path.name.endswith((".pyc", ".tmp"))
            and not path.name.startswith(".") and path.name != "MANIFEST.json"]


def build():
    freeze = require_verified()
    tests = read_json(ROOT / "validation/v010-prelive-tests.json")
    history = read_json(ROOT / "validation/v010-historical-equivalence.json")
    postrun = read_json(ROOT / "validation/v010-postrun.json")
    figures = read_json(ROOT / "validation/v010-figure-inspection.json")
    report = read_json(ROOT / "validation/v010-report-validation.json")
    if not tests["wasSuccessful"] or tests["failures"] or tests["errors"]:
        raise ValueError("Unit-test release gate failed")
    if not history["matched"] or not postrun["all_replays_matched"] or not postrun["all_arithmetic_matched"]:
        raise ValueError("Replay/arithmetic release gate failed")
    if not figures["inspected"] or not report["passed"]:
        raise ValueError("Report validation gate failed")
    original = read_json(ROOT / "validation/v010-original-core.json")
    for name, identity in original["unchanged_shared_files"].items():
        reference = ROOT / "history/v0.9-shared-core" / name
        if hashlib.sha256(reference.read_bytes()).hexdigest() != identity:
            raise ValueError("Original shared-core evidence differs: " + name)
    llm = read_json(ROOT / "results-v0.10/thermal/summary.json")
    if llm["fresh_llm_episodes"] != 4 or llm["ordinary_and_reference_episodes"] != 16:
        raise ValueError("Incomplete prespecified episode matrix")
    validation = {"version": "0.10.0", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                  "python_version": platform.python_version(),
                  "unit_tests": {key: tests[key] for key in ("testsRun", "failures", "errors", "skipped", "wasSuccessful")},
                  "source_freeze": freeze,
                  "historical_replay": {key: history[key] for key in ("matched", "historical_session_counts", "accepted_decisions", "rejected_decisions", "exact_checks")},
                  "new_thermal_validation": {key: value for key, value in postrun.items() if key not in ("freeze", "replays")},
                  "report_validated": report["passed"], "figures_visually_inspected": figures["inspected"],
                  "shared_core_files_unchanged": list(original["unchanged_shared_files"]),
                  "fresh_llm_episodes": 4, "ordinary_and_privileged_episodes": 16,
                  "limits": llm["limits"]}
    write_json(ROOT / "VALIDATION.json", validation)
    included = files()
    manifest = {"schema": "anticipatory-release-manifest-v0.10", "version": "0.10.0",
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "file_count": len(included),
                "manifest_self_excluded": True,
                "prior_v09_archive_sha256": original["v09_archive_sha256"],
                "prospective_source_freeze_sha256": freeze["freeze_sha256"],
                "files": [{"path": path.relative_to(ROOT).as_posix(),
                           "size_bytes": path.stat().st_size,
                           "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in included]}
    write_json(ROOT / "MANIFEST.json", manifest)
    archive = ROOT.parent / "anticipatory-agents-v0.10.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in included + [ROOT / "MANIFEST.json"]:
            method = ZIP_STORED if path.suffix.lower() in (".zip", ".png") else ZIP_DEFLATED
            bundle.write(path, "anticipatory-agents-v0.10/" + path.relative_to(ROOT).as_posix(), compress_type=method)
    verified = 0
    with ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("Archive CRC check failed")
        for entry in manifest["files"]:
            raw = bundle.read("anticipatory-agents-v0.10/" + entry["path"])
            if len(raw) != entry["size_bytes"] or hashlib.sha256(raw).hexdigest() != entry["sha256"]:
                raise ValueError("Archive content differs: " + entry["path"])
            verified += 1
        if len(bundle.infolist()) != verified + 1:
            raise ValueError("Unexpected archive entries")
    receipt = {"archive": str(archive), "size_bytes": archive.stat().st_size,
               "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
               "verified_content_files": verified, "archive_entries": verified + 1,
               "crc_verified": True, "all_manifest_content_hashes_verified": True,
               "source_freeze_matched": require_verified()["matched"]}
    write_json(ROOT.parent / "anticipatory-agents-v0.10-release.json", receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    build()
