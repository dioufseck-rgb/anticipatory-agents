#!/usr/bin/env python3
"""Package the V0.12 implementation, illustrative records, and exact prior release."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.serialization import read_json, write_json
from freeze_commitments import require_verified


def build():
    frozen = require_verified()
    validation = read_json(ROOT / "VALIDATION.json")
    if validation.get("version") != "0.12.0":
        raise ValueError("Current V0.12 validation missing")
    if not validation["unit_tests"]["wasSuccessful"]:
        raise ValueError("Unit tests did not pass")
    if not validation["all_replays_matched"] or validation["recorded_walkthroughs"] != 3:
        raise ValueError("Three replayable walkthroughs required; their task outcomes need not succeed")
    if not validation["initial_public_packets_identical"]:
        raise ValueError("Initial public information differs across private cases")
    if not validation["report_validation"]["passed"]:
        raise ValueError("Report validation incomplete")
    for name, key in (("results/commitments/index.html", "html_sha256"),
                      ("results/commitments/expressiveness.json", "json_sha256")):
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != validation["report_validation"][key]:
            raise ValueError("Validated report changed: " + name)
    original = read_json(ROOT / "validation/v012-original-core.json")
    prior = ROOT / "history/anticipatory-agents-v0.11.zip"
    if hashlib.sha256(prior.read_bytes()).hexdigest() != original["prior_archive_sha256"]:
        raise ValueError("Retained prior release differs")
    with ZipFile(prior) as archive:
        for name, expected in original["unchanged_shared_files"].items():
            data = archive.read("anticipatory-agents-v0.11/" + name)
            if hashlib.sha256(data).hexdigest() != expected or data != (ROOT / name).read_bytes():
                raise ValueError("Shared core differs: " + name)
    paths = [p for p in sorted(ROOT.rglob("*")) if p.is_file()
             and "__pycache__" not in p.parts and not p.name.endswith((".pyc", ".tmp"))
             and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)
             and p != ROOT / "MANIFEST.json"]
    manifest = {
        "schema": "anticipatory-release-manifest-v0.12", "version": "0.12.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "file_count": len(paths), "manifest_self_excluded": True,
        "prior_v011_archive_sha256": original["prior_archive_sha256"],
        "prospective_source_freeze_sha256": frozen["freeze_sha256"],
        "files": [{"path": p.relative_to(ROOT).as_posix(), "size_bytes": p.stat().st_size,
                   "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
    }
    write_json(ROOT / "MANIFEST.json", manifest)
    target = ROOT.parent / "anticipatory-agents-v0.12.zip"
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in paths + [ROOT / "MANIFEST.json"]:
            method = ZIP_STORED if path.suffix.lower() in (".zip", ".png") else ZIP_DEFLATED
            archive.write(path, "anticipatory-agents-v0.12/" + path.relative_to(ROOT).as_posix(),
                          compress_type=method)
    with ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise ValueError("Archive CRC verification failed")
        for entry in manifest["files"]:
            data = archive.read("anticipatory-agents-v0.12/" + entry["path"])
            if len(data) != entry["size_bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("Archive content differs: " + entry["path"])
        if len(archive.infolist()) != len(paths) + 1:
            raise ValueError("Unexpected archive entries")
    receipt = {
        "archive": str(target), "size_bytes": target.stat().st_size,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "verified_content_files": len(paths), "archive_entries": len(paths) + 1,
        "crc_verified": True, "all_manifest_content_hashes_verified": True,
        "source_freeze_matched": require_verified()["matched"],
    }
    write_json(ROOT.parent / "anticipatory-agents-v0.12-release.json", receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    build()
