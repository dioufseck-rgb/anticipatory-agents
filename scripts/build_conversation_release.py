#!/usr/bin/env python3
"""Gate, manifest, package and verify the completed V0.11 release."""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.serialization import read_json, write_json
from freeze_conversation import require_verified


def content_files():
    return [path for path in sorted(ROOT.rglob("*")) if path.is_file()
            and "__pycache__" not in path.parts
            and not path.name.endswith((".pyc", ".tmp"))
            and not path.name.startswith(".") and path.name != "MANIFEST.json"]


def build():
    frozen = require_verified()
    tests = read_json(ROOT / "validation/v011-prelive-tests.json")
    historical = read_json(ROOT / "validation/v011-historical-replay.json")
    nested_history = read_json(ROOT / "validation/v011-historical-replay-recheck.json")
    result = read_json(ROOT / "results-v0.11/conversation-pilot.json")
    audit = read_json(ROOT / "validation/v011-postrun.json")
    report = read_json(ROOT / "results-v0.11/conversation-report-validation.json")
    figure = read_json(ROOT / "validation/v011-figure-inspection.json")
    if not tests["wasSuccessful"] or tests["failures"] or tests["errors"]:
        raise ValueError("Prelive test gate failed")
    if not historical["matched"] or not nested_history["matched"]:
        raise ValueError("Historical replay gate failed")
    if not result["all_replays_matched"] or not audit["passed"]:
        raise ValueError("Fresh session validation gate failed")
    if len(result["episodes"]) != 4 or result["evaluations"]["episode_count"] != 4:
        raise ValueError("The prespecified conversation matrix is incomplete")
    if not report["matched"] or not figure["inspected"]:
        raise ValueError("Report inspection gate failed")
    if hashlib.sha256((ROOT / "results-v0.11/conversation-report.html").read_bytes()).hexdigest() != report["html_sha256"]:
        raise ValueError("Validated report HTML changed")
    plot = ROOT / "results-v0.11/conversation-forecasts.png"
    if hashlib.sha256(plot.read_bytes()).hexdigest() != figure["sha256"] or figure["sha256"] != report["png_sha256"]:
        raise ValueError("Inspected forecast figure changed")
    original = read_json(ROOT / "validation/v011-original-core.json")
    retained = ROOT / "history/anticipatory-agents-v0.10.zip"
    if hashlib.sha256(retained.read_bytes()).hexdigest() != original["prior_archive_sha256"]:
        raise ValueError("Retained V0.10 archive differs")
    with ZipFile(retained) as archive:
        for name, expected in original["unchanged_shared_files"].items():
            data = archive.read("anticipatory-agents-v0.10/" + name)
            if hashlib.sha256(data).hexdigest() != expected or data != (ROOT / name).read_bytes():
                raise ValueError("Original shared core differs: " + name)
    validation = {
        "version": "0.11.0", "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(), "source_freeze": frozen,
        "unit_tests": {key: tests[key] for key in ("testsRun", "failures", "errors", "skipped", "wasSuccessful")},
        "historical_replay": {key: historical[key] for key in ("matched", "historical_session_count", "exact_checks")},
        "nested_prior_release_replay_matched": nested_history["matched"],
        "shared_core_files_unchanged": list(original["unchanged_shared_files"]),
        "fresh_llm_conversations": 4, "fresh_actor_contexts": 8, "fresh_blind_judge_contexts": 1,
        "live_validation": audit,
        "all_replays_matched": result["all_replays_matched"],
        "completed_exchanges": result["total_exchanges"],
        "rejected_submissions": result["total_rejected_submissions"],
        "live_replay_exact_checks": result["exact_replay_checks"],
        "report_validated": report["matched"], "figure_visually_inspected": figure["inspected"],
        "limits": result["evaluations"]["limits"],
    }
    write_json(ROOT / "VALIDATION.json", validation)
    paths = content_files()
    manifest = {
        "schema": "anticipatory-release-manifest-v0.11", "version": "0.11.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "file_count": len(paths), "manifest_self_excluded": True,
        "prior_v010_archive_sha256": original["prior_archive_sha256"],
        "prospective_source_freeze_sha256": frozen["freeze_sha256"],
        "files": [{"path": p.relative_to(ROOT).as_posix(), "size_bytes": p.stat().st_size,
                   "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
    }
    write_json(ROOT / "MANIFEST.json", manifest)
    target = ROOT.parent / "anticipatory-agents-v0.11.zip"
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path in paths + [ROOT / "MANIFEST.json"]:
            method = ZIP_STORED if path.suffix.lower() in (".zip", ".png") else ZIP_DEFLATED
            archive.write(path, "anticipatory-agents-v0.11/" + path.relative_to(ROOT).as_posix(),
                          compress_type=method)
    verified = 0
    with ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise ValueError("Archive CRC verification failed")
        for entry in manifest["files"]:
            data = archive.read("anticipatory-agents-v0.11/" + entry["path"])
            if len(data) != entry["size_bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("Archive content differs: " + entry["path"])
            verified += 1
        if len(archive.infolist()) != verified + 1:
            raise ValueError("Unexpected archive entries")
    receipt = {
        "archive": str(target), "size_bytes": target.stat().st_size,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "verified_content_files": verified, "archive_entries": verified + 1,
        "crc_verified": True, "all_manifest_content_hashes_verified": True,
        "source_freeze_matched": require_verified()["matched"],
    }
    write_json(ROOT.parent / "anticipatory-agents-v0.11-release.json", receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    build()
