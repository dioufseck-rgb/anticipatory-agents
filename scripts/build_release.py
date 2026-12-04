#!/usr/bin/env python3
"""Package a validated V0.9 tree with a manifest and verified original baseline."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


ROOT = Path(__file__).resolve().parents[1]
BASELINE_SHA256 = "30ccd2232b70dc601aca20ad79f50283bc52f15fc63725cf2c642ed6f69834bc"


def sha256(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def eligible(path):
    relative = path.relative_to(ROOT)
    return (path.is_file() and "__pycache__" not in relative.parts
            and not any(part.startswith(".") for part in relative.parts)
            and path.suffix not in (".pyc", ".pyo", ".tmp"))


def build(destination):
    destination = Path(destination).resolve()
    if ROOT == destination or ROOT in destination.parents:
        raise ValueError("release archive must be outside the packaged tree")
    tests = json.loads((ROOT / "validation/v09-tests.json").read_text())
    equivalence = json.loads((ROOT / "validation/v09-equivalence.json").read_text())
    if not tests["successful"] or not equivalence["matched"] or not equivalence["coverage_complete"]:
        raise ValueError("validation is not successful and complete")
    for name, expected in equivalence["runtime_sources"].items():
        if sha256(ROOT / name) != expected:
            raise ValueError("runtime changed since equivalence validation: " + name)
    baseline = ROOT / "history/anticipatory-agents-v0.8.zip"
    if sha256(baseline) != BASELINE_SHA256:
        raise ValueError("retained baseline archive does not match V0.8")
    summary = {"version": "0.9.0", "tests": tests,
               "historical_equivalence": {key: equivalence[key] for key in (
                   "matched", "historical_session_counts", "accepted_decisions",
                   "rejected_decisions", "exact_checks", "fresh_llm_inference", "runtime_source_sha256")},
               "common_controller_demo": "results-v0.9/summary.json",
               "baseline_archive_sha256": BASELINE_SHA256,
               "scope": "Shared-runtime consolidation, unchanged recorded trajectories; no fresh LLM experiment."}
    (ROOT / "VALIDATION.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    entries = []
    for path in sorted(ROOT.rglob("*")):
        if eligible(path) and path != ROOT / "MANIFEST.json":
            entries.append({"path": path.relative_to(ROOT).as_posix(),
                            "size_bytes": path.stat().st_size, "sha256": sha256(path)})
    manifest = {"version": "0.9.0", "files": entries, "file_count": len(entries),
                "self_excluded": "MANIFEST.json"}
    (ROOT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for entry in entries:
            archive.write(ROOT / entry["path"], ROOT.name + "/" + entry["path"])
        archive.write(ROOT / "MANIFEST.json", ROOT.name + "/MANIFEST.json")
    with ZipFile(destination) as archive:
        if archive.testzip() is not None:
            raise ValueError("archive CRC verification failed")
        expected_names = {ROOT.name + "/" + entry["path"] for entry in entries}
        expected_names.add(ROOT.name + "/MANIFEST.json")
        if set(archive.namelist()) != expected_names:
            raise ValueError("archive member set differs from manifest")
        for entry in entries:
            payload = archive.read(ROOT.name + "/" + entry["path"])
            if len(payload) != entry["size_bytes"] or hashlib.sha256(payload).hexdigest() != entry["sha256"]:
                raise ValueError("archive member differs from validated source: " + entry["path"])
    return {"path": str(destination), "size_bytes": destination.stat().st_size,
            "sha256": sha256(destination), "manifest_entries": len(entries),
            "archive_entries": len(entries) + 1, "verified": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT.parent / (ROOT.name + ".zip"))
    args = parser.parse_args()
    print(json.dumps(build(args.output), sort_keys=True))
