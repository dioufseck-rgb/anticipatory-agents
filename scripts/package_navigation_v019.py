#!/usr/bin/env python3
"""Package the complete release while checking inherited archive preservation."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studies.navigation_v019 import require_freeze

ROOT_REPLACEMENTS = ("README.md", "FINDINGS.md", "VALIDATION.json", "MANIFEST.json")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def inherited_audit(source):
    rows = []
    with zipfile.ZipFile(source) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            relative = Path(*Path(member.filename).parts[1:])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe inherited member")
            original = archive.read(member)
            current = ROOT / relative
            preserved = current
            if relative.as_posix() in ROOT_REPLACEMENTS and current.read_bytes() != original:
                preserved = ROOT / "docs" / ("V018_ROOT_" + relative.name)
            if not preserved.is_file() or preserved.read_bytes() != original:
                raise ValueError("Inherited bytes changed without preservation: " + relative.as_posix())
            rows.append({"original": relative.as_posix(),
                         "preserved_at": preserved.relative_to(ROOT).as_posix(),
                         "sha256": sha(original)})
    return {"source_filename": Path(source).name, "source_sha256": sha(Path(source).read_bytes()),
            "inherited_file_count": len(rows), "all_original_bytes_preserved": True,
            "relocated_root_files": [row for row in rows if row["original"] != row["preserved_at"]]}


def files():
    return sorted(path for path in ROOT.rglob("*") if path.is_file()
                  and "__pycache__" not in path.parts and path.suffix != ".pyc"
                  and not any(part.startswith(".") for part in path.relative_to(ROOT).parts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkpoint", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("Keep the archive outside its own source tree")
    if output.exists():
        raise ValueError("Refusing to overwrite an existing archive")
    frozen = require_freeze()
    inherited = inherited_audit(args.source)
    if not args.checkpoint:
        manifest = {"release": "v0.19", "created_utc": datetime.now(timezone.utc).isoformat(),
                    "source_freeze": frozen, "inherited_archive": inherited,
                    "manifest_self_excluded": True,
                    "files": {p.relative_to(ROOT).as_posix(): sha(p.read_bytes())
                              for p in files() if p != ROOT / "MANIFEST.json"}}
        write_json(ROOT / "MANIFEST.json", manifest)
        inherited = inherited_audit(args.source)
    output.parent.mkdir(parents=True, exist_ok=True)
    expected = {}
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files():
            name = "anticipatory-agents-v0.19/" + path.relative_to(ROOT).as_posix()
            data = path.read_bytes()
            archive.writestr(name, data)
            expected[name] = sha(data)
    with zipfile.ZipFile(output) as archive:
        if len(archive.infolist()) != len(expected):
            raise ValueError("Archive member count mismatch")
        for name, digest in expected.items():
            if sha(archive.read(name)) != digest:
                raise ValueError("Archive content verification failed: " + name)
    receipt = {"filename": output.name, "size_bytes": output.stat().st_size,
               "sha256": sha(output.read_bytes()), "members": len(expected),
               "all_archive_bytes_verified": True, "checkpoint": args.checkpoint,
               "source_freeze": frozen, "inherited_archive": inherited}
    write_json(output.with_suffix(".integrity.json"), receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
