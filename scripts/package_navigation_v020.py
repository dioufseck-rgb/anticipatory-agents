#!/usr/bin/env python3
"""Create or restore the lossless v0.20 native-session archive, offline."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = Path("artifacts/v020/session_records.tar.gz")
MANIFEST = Path("artifacts/v020/session_records_manifest.json")


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def safe_target(root, name):
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or not name.startswith("runs/v020/"):
        raise ValueError("Invalid native-session archive path: " + name)
    target = root.joinpath(*relative.parts)
    for part in (target, *target.parents):
        if part == root:
            break
        if part.is_symlink():
            raise ValueError("Refusing a symbolic-link target: " + str(part))
    return target


def inspect_archive(root, manifest, *, check_existing=True):
    archive = root / ARCHIVE
    if digest(archive) != manifest["archive_sha256"]:
        raise ValueError("Native-session archive SHA-256 mismatch")
    expected = {row["path"]: row for row in manifest["files"]}
    if len(expected) != len(manifest["files"]):
        raise ValueError("Duplicate paths in native-session manifest")
    seen, present = set(), 0
    with tarfile.open(archive, "r:gz") as stream:
        for member in stream:
            if not member.isfile() or member.name not in expected or member.name in seen:
                raise ValueError("Unexpected or duplicate archive member: " + member.name)
            target = safe_target(root, member.name)
            row = expected[member.name]
            if member.size != row["bytes"]:
                raise ValueError("Archive member length mismatch: " + member.name)
            value = hashlib.sha256()
            reader = stream.extractfile(member)
            for chunk in iter(lambda: reader.read(1024 * 1024), b""):
                value.update(chunk)
            if value.hexdigest() != row["sha256"]:
                raise ValueError("Archive member hash mismatch: " + member.name)
            if check_existing and target.exists():
                if not target.is_file() or target.stat().st_size != row["bytes"] or digest(target) != row["sha256"]:
                    raise ValueError("Refusing to overwrite mismatched retained record: " + str(target))
                present += 1
            seen.add(member.name)
    if seen != set(expected):
        raise ValueError("Archive omits native-session records")
    return {"verified_files": len(seen), "already_present": present,
            "archive_sha256": manifest["archive_sha256"], "offline": True}


def create(root=ROOT):
    sys.path.insert(0, str(root))
    from studies import navigation_v020 as study
    frozen = study.require_freeze()
    assignments = json.loads((root / "runs/v020/study.json").read_text())
    launches = json.loads((root / "runs/v020/context_launches.json").read_text())
    if len(assignments["sessions"]) != 28 or len(launches["launches"]) != 28:
        raise ValueError("Retain all 28 assigned and launched contexts before packaging")
    if any(row["status"] != "finished" for row in launches["launches"]):
        raise ValueError("A live controller is still running")
    archive, destination = root / ARCHIVE, root / MANIFEST
    if archive.exists() or destination.exists():
        raise ValueError("Native-session archive already exists; preserve it")
    files = sorted(path for path in (root / "runs/v020").rglob("*") if path.is_file())
    rows = []
    for path in files:
        name = path.relative_to(root).as_posix()
        safe_target(root, name)
        if path.suffix == ".tmp":
            raise ValueError("Unfinished temporary record present: " + name)
        rows.append({"path": name, "bytes": path.stat().st_size, "sha256": digest(path)})
    archive.parent.mkdir(parents=True, exist_ok=True)
    temporary = archive.with_suffix(".tmp")
    try:
        with temporary.open("wb") as output, gzip.GzipFile(fileobj=output, mode="wb", mtime=0, filename="") as zipped:
            with tarfile.open(fileobj=zipped, mode="w", format=tarfile.PAX_FORMAT) as stream:
                for row in rows:
                    info = tarfile.TarInfo(row["path"])
                    info.size, info.mode, info.mtime = row["bytes"], 0o644, 0
                    with (root / row["path"]).open("rb") as source:
                        stream.addfile(info, source)
        os.link(temporary, archive)
    finally:
        temporary.unlink(missing_ok=True)
    manifest = {
        "schema": "navigation-v0.20-native-session-archive-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "archive": str(ARCHIVE), "archive_bytes": archive.stat().st_size,
        "archive_sha256": digest(archive), "source_freeze_sha256": frozen["freeze_sha256"],
        "contexts": 28, "files": rows, "uncompressed_bytes": sum(row["bytes"] for row in rows),
        "scope": "Lossless native records, all assignments, responses, attempts, public/private snapshots and launch provenance. Restore is offline and refuses mismatched existing records.",
    }
    verification = inspect_archive(root, manifest)
    destination.write_text(json.dumps(manifest, indent=2) + "\n")
    return {"archive": str(archive), "manifest": str(destination), **verification,
            "archive_bytes": manifest["archive_bytes"], "uncompressed_bytes": manifest["uncompressed_bytes"]}


def restore(root=ROOT):
    manifest = json.loads((root / MANIFEST).read_text())
    result = inspect_archive(root, manifest)
    restored = 0
    # Every member and existing destination is verified before publishing any
    # missing file. Existing matching records are left in place.
    with tarfile.open(root / ARCHIVE, "r:gz") as stream:
        for member in stream:
            target = safe_target(root, member.name)
            if target.exists():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".v020-restore-", delete=False) as output:
                    temporary = Path(output.name)
                    source = stream.extractfile(member)
                    for chunk in iter(lambda: source.read(1024 * 1024), b""):
                        output.write(chunk)
                    output.flush()
                    os.fsync(output.fileno())
                os.link(temporary, target)
                restored += 1
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
    return {**result, "restored_files": restored}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("create", "verify", "restore"))
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.mode == "create":
        result = create(root)
    elif args.mode == "restore":
        result = restore(root)
    else:
        result = inspect_archive(root, json.loads((root / MANIFEST).read_text()))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
