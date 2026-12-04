#!/usr/bin/env python3
"""Restore the exact frozen v0.19 baseline fixture from its local gzip copy.

This offline publication helper uses only Python's standard library. It never
changes a valid existing fixture and refuses to overwrite a mismatched target.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parents[1]
RELATIVE_PATH = Path("results/v019/baseline_preflight.json")
EXPECTED_BYTES = 16_609_792
EXPECTED_SHA256 = "bada267357f9f54e4c3bf9482d8624200cdbd0249165f08bd9319a23da2482fe"
GZIP_SHA256 = "c172feb1c9731fd8c3ae214f89f2fe7c657ee45c0f49b66b7c7caaab4c4e683a"


def digest(path: Path) -> tuple[int, str]:
    size = 0
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            value.update(chunk)
    return size, value.hexdigest()


def existing_valid(target: Path) -> bool:
    if target.is_symlink():
        raise ValueError(f"Refusing a symbolic-link target: {target}")
    if not target.exists():
        return False
    if not target.is_file() or digest(target) != (EXPECTED_BYTES, EXPECTED_SHA256):
        raise ValueError(f"Refusing to overwrite an existing mismatched fixture: {target}")
    return True


def restore(root: Path = ROOT) -> dict:
    target = root / RELATIVE_PATH
    result = {"path": str(target), "bytes": EXPECTED_BYTES, "sha256": EXPECTED_SHA256,
              "offline": True, "frozen_source_modified": False}
    if existing_valid(target):
        return {**result, "status": "already_valid"}
    compressed = target.with_suffix(".json.gz")
    if digest(compressed)[1] != GZIP_SHA256:
        raise ValueError(f"Compressed fixture hash mismatch: {compressed}")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=target.parent,
                                         prefix=".baseline-preflight-", suffix=".tmp",
                                         delete=False) as stream:
            temporary = Path(stream.name)
            count = 0
            value = hashlib.sha256()
            with gzip.open(compressed, "rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    count += len(chunk)
                    if count > EXPECTED_BYTES:
                        raise ValueError("Restored fixture exceeds its frozen byte length")
                    value.update(chunk)
                    stream.write(chunk)
            if (count, value.hexdigest()) != (EXPECTED_BYTES, EXPECTED_SHA256):
                raise ValueError("Restored fixture does not match its frozen length and SHA-256")
            stream.flush()
            os.fsync(stream.fileno())
        # A same-directory hard link publishes the complete verified file in
        # one operation, while refusing any concurrently created destination.
        try:
            os.link(temporary, target)
        except FileExistsError:
            if existing_valid(target):
                return {**result, "status": "already_valid"}
            raise
        return {**result, "status": "restored"}
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="Checkout root; defaults to the directory containing this script's parent")
    args = parser.parse_args()
    try:
        result = restore(args.root.resolve())
    except (OSError, ValueError, EOFError) as error:
        parser.exit(1, f"Fixture restoration failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
