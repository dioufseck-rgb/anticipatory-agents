"""Package v0.16 only after a relocated candidate passes the release validator.

Usage, from the project root:
    python3 scripts/package_navigation_v016.py

This command is a final release operation, not a live-study runner. It requires
the completed thirty-episode stakes aggregate, final findings/report/review,
and the forty-episode presentation check. It never selects new LLM decisions.
On failure, the candidate workspace and validator logs remain available for
diagnosis. On success, use --keep-work to retain that workspace as well.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
PROJECT = "anticipatory-agents-v0.16"
PRIOR_PROJECT = "anticipatory-agents-v0.15"
PRIOR_ARCHIVE_SHA256 = "d3e74621bc3fb3398a93cd2020e3c75af516e172cc27e7104cb421b38d25d5f9"
PRIOR_FILE_COUNT = 4945
ROOT_REMAP = {
    "README.md": "docs/V015_ROOT_README.md",
    "FINDINGS.md": "docs/V015_ROOT_FINDINGS.md",
    "VALIDATION.json": "docs/V015_ROOT_VALIDATION.json",
    "MANIFEST.json": "docs/V015_ROOT_MANIFEST.json",
}
PORTABILITY = "validation/v016-portability.json"
ALLOWED_FINAL_DELTA = {"VALIDATION.json", "MANIFEST.json", PORTABILITY}
EXCLUDED_PARTS = {"__pycache__", ".git", ".pytest_cache"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".zip"}
EXCLUDED_NAME = "navigation-v0.16-stakes-progress.json"
EXCLUSION_DESCRIPTION = [
    "__pycache__ directories", "*.pyc", "*.pyo", ".git directories",
    ".pytest_cache directories", "nested ZIP archives",
    "interim navigation-v0.16-stakes-progress.json",
]
CHUNK = 1024 * 1024


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def hash_stream(stream):
    value = hashlib.sha256()
    for block in iter(lambda: stream.read(CHUNK), b""):
        value.update(block)
    return value.hexdigest()


def sha(path):
    with Path(path).open("rb") as stream:
        return hash_stream(stream)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json_atomic(path, value):
    """Replace generated metadata only after its complete JSON is written."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=path.name + ".tmp-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def excluded(relative):
    path = PurePosixPath(relative)
    return (bool(set(path.parts) & EXCLUDED_PARTS)
            or path.suffix.lower() in EXCLUDED_SUFFIXES or path.name == EXCLUDED_NAME)


def inventory(*, include_portability):
    """Snapshot included regular-file bytes; reject ambiguous symlink inputs."""
    files = {}
    for directory, subdirs, names in os.walk(ROOT, followlinks=False):
        base = Path(directory)
        kept = []
        for name in sorted(subdirs):
            child = base / name
            relative = child.relative_to(ROOT).as_posix()
            if name in EXCLUDED_PARTS:
                continue
            if child.is_symlink():
                raise ValueError("Release source contains a symlink directory: " + relative)
            kept.append(name)
        subdirs[:] = kept
        for name in sorted(names):
            path = base / name
            relative = path.relative_to(ROOT).as_posix()
            if excluded(relative) or relative == "MANIFEST.json" or (relative == PORTABILITY and not include_portability):
                continue
            if path.is_symlink() or not path.is_file():
                raise ValueError("Release source is not a regular file: " + relative)
            files[relative] = {"sha256": sha(path), "bytes": path.stat().st_size}
    return dict(sorted(files.items()))


def member_relative(name, project):
    """Permit one exact project prefix and portable, nontraversing ZIP paths."""
    path = PurePosixPath(name)
    if ("\\" in name or "\x00" in name or path.is_absolute()
            or any(part in (".", "..") for part in path.parts)
            or len(path.parts) < 2 or path.parts[0] != project
            or path.as_posix() != name):
        raise ValueError("Unsafe or unexpected archive member: " + repr(name))
    return PurePosixPath(*path.parts[1:]).as_posix()


def assert_prior_preserved(prior_archive, files):
    """Match every original v0.15 byte stream, including remapped root files."""
    prior_archive = Path(prior_archive)
    actual_archive_sha = sha(prior_archive)
    if actual_archive_sha != PRIOR_ARCHIVE_SHA256:
        raise ValueError("The v0.15 reference ZIP does not match its retained release hash")
    seen, targets, mismatches = set(), set(), []
    with zipfile.ZipFile(prior_archive) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            relative = member_relative(info.filename, PRIOR_PROJECT)
            if relative in seen:
                raise ValueError("Duplicate v0.15 archive member: " + relative)
            seen.add(relative)
            target = ROOT_REMAP.get(relative, relative)
            if target in targets:
                raise ValueError("v0.15 preservation mapping collides: " + target)
            targets.add(target)
            with archive.open(info) as stream:
                expected = hash_stream(stream)
            current = files.get(target)
            if current is None or current["sha256"] != expected or current["bytes"] != info.file_size:
                mismatches.append({"original": relative, "preserved_as": target})
    if len(seen) != PRIOR_FILE_COUNT:
        raise ValueError(f"Expected {PRIOR_FILE_COUNT} original files, found {len(seen)}")
    if mismatches:
        raise ValueError("Original v0.15 files were not preserved: " + json.dumps(mismatches))
    return {"matched": True, "original_file_count": len(seen),
            "original_archive_sha256": actual_archive_sha,
            "root_entrypoint_remappings": ROOT_REMAP, "mismatches": []}


def require_final_inputs():
    required = (
        "FINDINGS-v0.16.md", "FINDINGS.md", "README-v0.16.md", "README.md",
        "results/v016/navigation-v0.16-stakes.json", "results/v016/navigation-v0.16-gap9.json",
        "results/v016/navigation-v0.16-report.html", "docs/V016_POSTRUN_REVIEW.md",
        "scripts/validate_navigation_v016_release.py", "validation/v016-inline-presentation.json",
    )
    missing = [name for name in required if not (ROOT / name).is_file() or (ROOT / name).stat().st_size == 0]
    if missing:
        raise ValueError("Final release inputs are missing or empty: " + ", ".join(missing))
    for stem in ("README", "FINDINGS"):
        if (ROOT / f"{stem}.md").read_bytes() != (ROOT / f"{stem}-v0.16.md").read_bytes():
            raise ValueError(f"{stem}.md must be the completed v0.16 entrypoint, identical to {stem}-v0.16.md")
    stakes = read_json(ROOT / "results/v016/navigation-v0.16-stakes.json")
    if (stakes.get("complete_population") is not True or len(stakes.get("runs", [])) != 30
            or stakes.get("summary", {}).get("completed_runs") != 30
            or stakes["summary"].get("exact_replays") != 30):
        raise ValueError("The final stakes aggregate does not contain all thirty completed exact replays")
    manifest = read_json(ROOT / "runs/v016/stakes/study.json")
    declared = {row["session"] for row in manifest["sessions"]}
    actual = {row["session"] for row in stakes["runs"]}
    if len(declared) != 30 or actual != declared:
        raise ValueError("The final stakes aggregate differs from the registered thirty-session population")
    for relative in sorted(declared):
        if not read_json(ROOT / relative / "public/request.json").get("done"):
            raise ValueError("A registered stakes episode is still active: " + relative)
    presentation = read_json(ROOT / "validation/v016-inline-presentation.json")
    if presentation.get("status") != "passed" or len(presentation.get("terminals", [])) != 40:
        raise ValueError("The final presentation checks must pass for all forty retained episodes")
    return {"final_inputs_present": True, "completed_stakes_runs": 30,
            "presentation_episode_count": 40, "root_entrypoints_match_versioned_files": True}


def write_manifest(files, preservation, *, stage):
    """The release validator expects files to be a plain path -> SHA256 map."""
    manifest = {"release": "v0.16", "stage": stage, "created_utc": utc_now(),
                "algorithm": "sha256", "hash_scope": "Uncompressed file bytes; MANIFEST.json excludes itself.",
                "excluded": EXCLUSION_DESCRIPTION + ["MANIFEST.json from its own hash map"],
                "hashed_file_count": len(files), "archive_file_count": len(files) + 1,
                "hashed_payload_bytes": sum(record["bytes"] for record in files.values()),
                "preserved_v015": preservation,
                "files": {name: record["sha256"] for name, record in files.items()}}
    write_json_atomic(ROOT / "MANIFEST.json", manifest)
    return {**files, "MANIFEST.json": {"sha256": sha(ROOT / "MANIFEST.json"),
                                      "bytes": (ROOT / "MANIFEST.json").stat().st_size}}


def build_zip(destination, files):
    """Write a fixed-prefix archive without relying on source ZIP metadata."""
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9,
                         allowZip64=True) as archive:
        for relative in sorted(files):
            info = zipfile.ZipInfo(PROJECT + "/" + relative, date_time=(2026, 12, 3, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            with (ROOT / relative).open("rb") as source, archive.open(info, "w", force_zip64=True) as target:
                shutil.copyfileobj(source, target, length=CHUNK)


def verify_zip(path):
    """Verify hashes and exact membership, including absence of extra files."""
    with zipfile.ZipFile(path) as archive:
        actual, infos = {}, {}
        for info in archive.infolist():
            if info.is_dir():
                raise ValueError("Archive unexpectedly contains directory entries")
            relative = member_relative(info.filename, PROJECT)
            if relative in actual or excluded(relative):
                raise ValueError("Duplicate or excluded archive member: " + relative)
            if stat.S_IFMT(info.external_attr >> 16) != stat.S_IFREG:
                raise ValueError("Archive member is not a regular file: " + relative)
            with archive.open(info) as stream:
                actual[relative] = {"sha256": hash_stream(stream), "bytes": info.file_size}
            infos[relative] = info
        if "MANIFEST.json" not in infos:
            raise ValueError("Archive manifest is missing")
        manifest = json.loads(archive.read(infos["MANIFEST.json"]))
        declared = manifest.get("files")
        if not isinstance(declared, dict) or set(actual) != set(declared) | {"MANIFEST.json"}:
            raise ValueError("Archive membership differs from its manifest")
        if "MANIFEST.json" in declared:
            raise ValueError("Manifest must not include its own hash")
        bad = [name for name, expected in declared.items()
               if not isinstance(expected, str) or actual[name]["sha256"] != expected]
        if bad:
            raise ValueError("Archive payload hash mismatch: " + repr(bad))
        if manifest.get("archive_file_count") != len(actual) or manifest.get("hashed_file_count") != len(declared):
            raise ValueError("Archive manifest counts differ")
    return actual, {"matched": True, "files": len(actual), "manifest_hashed_files": len(declared),
                    "manifest_sha256": actual["MANIFEST.json"]["sha256"], "mismatches": []}


def extract_zip(archive_path, destination):
    destination.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive_path) as archive:
        for info in archive.infolist():
            relative = member_relative(info.filename, PROJECT)
            target = destination / PROJECT / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output, length=CHUNK)
    return destination / PROJECT


def payload_delta(candidate, final):
    added = sorted(set(final) - set(candidate))
    removed = sorted(set(candidate) - set(final))
    changed = sorted(name for name in set(candidate) & set(final) if candidate[name] != final[name])
    touched = set(added) | set(removed) | set(changed)
    if touched - ALLOWED_FINAL_DELTA or removed or added != [PORTABILITY] or set(changed) != {"VALIDATION.json", "MANIFEST.json"}:
        raise ValueError("Final payload differs beyond the permitted metadata update: " + json.dumps({
            "added": added, "removed": removed, "changed": changed}))
    return {"matched_allowed_delta": True, "added": added, "removed": removed, "changed": changed,
            "unchanged_files": len(set(candidate) & set(final)) - len(changed),
            "allowed_paths": sorted(ALLOWED_FINAL_DELTA),
            "hashes": {name: {"candidate": candidate.get(name), "final": final.get(name)} for name in sorted(touched)}}


def run_validator(extracted_root, work, timeout):
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    started = utc_now()
    try:
        result = subprocess.run(
            [sys.executable, "scripts/validate_navigation_v016_release.py"],
            cwd=extracted_root, env=environment, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        for name, content in (("validator.stdout.json", error.stdout), ("validator.stderr.txt", error.stderr)):
            if isinstance(content, bytes):
                content = content.decode("utf-8", errors="replace")
            (work / name).write_text(content or "", encoding="utf-8")
        raise ValueError(f"Extracted validation exceeded {timeout} seconds; inspect logs in {work}") from error
    (work / "validator.stdout.json").write_text(result.stdout, encoding="utf-8")
    (work / "validator.stderr.txt").write_text(result.stderr, encoding="utf-8")
    if result.returncode:
        raise ValueError(f"Extracted validator exited {result.returncode}; inspect logs in {work}")
    checks = json.loads(result.stdout)
    if (checks.get("status") != "passed" or Path(checks.get("relocated_root", "")).resolve() != extracted_root.resolve()
            or checks.get("exact_replays") != 40 or checks.get("new_live_exact_replays") != 36
            or checks.get("preserved_v015_exact_replays") != 4
            or len(checks.get("replays", [])) != 40
            or not all(row["result"]["matched"] for row in checks["replays"])
            or checks.get("navigation_tests", {}).get("exit_code") != 0
            or checks["navigation_tests"].get("count", 0) < 1
            or not all(record["matched"] for record in checks.get("source_freezes", {}).values())
            or set(checks.get("source_freezes", {})) != {"v015", "deterministic", "gap9", "stakes"}
            or checks.get("fresh_llm_inference") is not False):
        raise ValueError("Extracted validator did not return the complete declared passing checks")
    return checks, {"exit_code": result.returncode, "started_utc": started, "completed_utc": utc_now(),
                    "stdout_sha256": sha(work / "validator.stdout.json"),
                    "stderr_sha256": sha(work / "validator.stderr.txt")}


def package(*, prior_archive, output, keep_work=False, validator_timeout=1800):
    prerequisites = require_final_inputs()
    before = inventory(include_portability=False)
    preservation = assert_prior_preserved(prior_archive, before)
    output = Path(output).resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError("Release ZIP must be outside the project being packaged")
    if output.suffix.lower() != ".zip":
        raise ValueError("Release output must be a ZIP file")
    work = Path(tempfile.mkdtemp(prefix="v016-release-candidate-", dir=ROOT.parent))
    succeeded = False
    try:
        # The candidate states exactly which check has not run yet. The final
        # validation record is written only after successful extracted checks.
        write_json_atomic(ROOT / "VALIDATION.json", {
            "release": "v0.16", "status": "candidate_awaiting_relocated_validation",
            "created_utc": utc_now(), "prerequisites": prerequisites,
            "preserved_v015": preservation, "fresh_llm_inference": False,
            "scope": "Candidate metadata only; this is not a passed release validation."})
        files = inventory(include_portability=False)
        candidate_inputs = write_manifest(files, preservation, stage="candidate")
        candidate_zip = work / (PROJECT + "-candidate.zip")
        build_zip(candidate_zip, candidate_inputs)
        candidate_payload, candidate_verification = verify_zip(candidate_zip)
        if candidate_payload != candidate_inputs:
            raise ValueError("Source bytes changed while the candidate was being archived")
        candidate_info = {"sha256": sha(candidate_zip), "bytes": candidate_zip.stat().st_size,
                          "files": len(candidate_payload), "manifest": candidate_verification}
        extracted_root = extract_zip(candidate_zip, work / "extracted")
        checks, subprocess_receipt = run_validator(extracted_root, work, validator_timeout)
        if checks["manifest"]["files"] != len(candidate_payload) - 1:
            raise ValueError("Extracted validator checked a different candidate manifest size")
        # Re-read the extracted payload after tests/replays to detect any
        # unintended mutation of a source or retained evidence file by a test.
        changed_extracted = [name for name, record in candidate_payload.items()
                             if not (extracted_root / name).is_file() or sha(extracted_root / name) != record["sha256"]]
        if changed_extracted:
            raise ValueError("Relocated validation modified included files: " + repr(changed_extracted))
        final_validation = {"release": "v0.16", "status": "passed", "created_utc": utc_now(),
                            "validated_stage": "relocated_candidate", "candidate_archive": candidate_info,
                            "preserved_v015": preservation, "prerequisites": prerequisites,
                            "validator_subprocess": subprocess_receipt, "checks": checks,
                            "final_payload_rule": {"allowed_metadata_changes": sorted(ALLOWED_FINAL_DELTA),
                                                   "actual_final_archive_verification": "Recorded in the external anticipatory-agents-v0.16-release.json receipt."},
                            "fresh_llm_inference": False,
                            "scope": "The candidate's source, evidence, reports and tests were checked after extraction. Only the generated validation/manifest/portability metadata may differ in the final archive."}
        write_json_atomic(ROOT / "VALIDATION.json", final_validation)
        write_json_atomic(ROOT / PORTABILITY, {
            "release": "v0.16", "status": "passed", "created_utc": utc_now(),
            "scope": "Actual relocated-candidate validation; final archive hash belongs only in the external release receipt.",
            "candidate_archive": candidate_info, "relocated_root": str(extracted_root),
            "source_freezes": checks["source_freezes"], "navigation_tests": checks["navigation_tests"],
            "exact_replays": checks["exact_replays"], "new_live_exact_replays": checks["new_live_exact_replays"],
            "preserved_v015_exact_replays": checks["preserved_v015_exact_replays"],
            "primary_deterministic_rollouts": checks["primary_deterministic_rollouts"],
            "presentation": checks["presentation"], "preserved_v015": preservation,
            "full_check_record": "VALIDATION.json", "full_check_record_sha256": sha(ROOT / "VALIDATION.json"),
            "allowed_final_metadata_delta": sorted(ALLOWED_FINAL_DELTA), "fresh_llm_inference": False,
            "limits": checks.get("limits", [])})
        final_files = inventory(include_portability=True)
        assert_prior_preserved(prior_archive, final_files)
        final_inputs = write_manifest(final_files, preservation, stage="final")
        # Check before compression, then verify the actual ZIP payload too.
        payload_delta(candidate_payload, final_inputs)
        final_temporary = work / (PROJECT + ".zip")
        build_zip(final_temporary, final_inputs)
        final_payload, final_verification = verify_zip(final_temporary)
        if final_payload != final_inputs:
            raise ValueError("Source bytes changed while the final ZIP was being archived")
        delta = payload_delta(candidate_payload, final_payload)
        archive_sha256 = sha(final_temporary)
        archive_bytes = final_temporary.stat().st_size
        output.parent.mkdir(parents=True, exist_ok=True)
        os.replace(final_temporary, output)
        if sha(output) != archive_sha256 or output.stat().st_size != archive_bytes:
            raise ValueError("Published ZIP differs from the verified final ZIP")
        receipt_path = output.with_name(PROJECT + "-release.json")
        receipt = {"release": "v0.16", "status": "passed", "created_utc": utc_now(),
                   "archive": {"name": output.name, "path": str(output), "sha256": archive_sha256,
                               "bytes": archive_bytes, "files": len(final_payload)},
                   "candidate_archive": candidate_info, "final_manifest_verification": final_verification,
                   "final_payload_delta": delta, "preserved_v015": preservation,
                   "checks": checks, "validator_subprocess": subprocess_receipt,
                   "candidate_workspace": str(work) if keep_work else None,
                   "archive_hash_scope": "The final ZIP hash is external to the archive; it is not a self-referential in-archive claim.",
                   "fresh_llm_inference": False}
        write_json_atomic(receipt_path, receipt)
        succeeded = True
        return {"status": "passed", "archive": receipt["archive"], "release_receipt": str(receipt_path),
                "navigation_tests": checks["navigation_tests"]["count"], "exact_replays": checks["exact_replays"],
                "preserved_v015_files": preservation["original_file_count"],
                "final_payload_delta": {key: delta[key] for key in ("added", "removed", "changed", "unchanged_files")},
                "retained_workspace": str(work) if keep_work else None}
    except BaseException:
        print("Packaging failed; candidate workspace retained at " + str(work), file=sys.stderr)
        raise
    finally:
        if succeeded and not keep_work:
            shutil.rmtree(work)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v015-archive", type=Path, default=ROOT.parent / "restore/anticipatory-agents-v0.15.zip")
    parser.add_argument("--output", type=Path, default=ROOT.parent / "deliverables/anticipatory-agents-v0.16.zip")
    parser.add_argument("--validator-timeout", type=int, default=1800, help="Maximum seconds for extracted validation (default: 1800).")
    parser.add_argument("--keep-work", action="store_true", help="Retain the extracted candidate and validator logs after success.")
    args = parser.parse_args()
    if args.validator_timeout <= 0:
        parser.error("--validator-timeout must be positive")
    result = package(prior_archive=args.v015_archive, output=args.output, keep_work=args.keep_work,
                     validator_timeout=args.validator_timeout)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
