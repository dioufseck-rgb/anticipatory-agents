"""Replay archived self-model paths with their exact saved source package.

The historical audit.json and saved source files remain untouched. The audit's
normal output is redirected by providing a temporary symlinked evidence view,
not by altering the saved audit code or its checks.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(out: Path) -> dict:
    out = out.resolve()
    snapshot = out / "source_snapshot"
    manifest = json.loads((out / "manifest.json").read_text())
    original_audit_digest = digest(out / "audit.json")
    for name, expected in manifest["source_sha256"].items():
        if digest(snapshot / name) != expected:
            raise ValueError(f"Archived source hash differs: {name}")
    package = "depot2_archived_self_replay"
    if package in sys.modules:
        raise RuntimeError("Run snapshot replay in a fresh Python process")
    sys.dont_write_bytecode = True
    with TemporaryDirectory(prefix="depot2-self-replay-") as temporary:
        staging = Path(temporary) / "evidence"
        staging.mkdir()
        for child in out.iterdir():
            if child.name not in ("audit.json", "snapshot_replay_audit.json"):
                (staging / child.name).symlink_to(child, target_is_directory=child.is_dir())
        # Keep JIT cache files outside the immutable archived package.
        os.environ["NUMBA_CACHE_DIR"] = str(Path(temporary) / "numba-cache")
        spec = importlib.util.spec_from_file_location(
            package, snapshot / "__init__.py", submodule_search_locations=[str(snapshot)])
        if spec is None or spec.loader is None:
            raise RuntimeError("Cannot load archived source package")
        module = importlib.util.module_from_spec(spec)
        sys.modules[package] = module
        spec.loader.exec_module(module)
        auditor = importlib.import_module(package + ".self_model_audit")
        result = auditor.audit(staging)
    if digest(out / "audit.json") != original_audit_digest:
        raise AssertionError("Historical audit receipt changed")
    for name, expected in manifest["source_sha256"].items():
        if digest(snapshot / name) != expected:
            raise AssertionError(f"Archived source changed during replay: {name}")
    current = Path(__file__).resolve().parents[1] / "studies" / "depot2_rebuild"
    differences = [name for name, expected in manifest["source_sha256"].items()
                   if not (current / name).is_file() or digest(current / name) != expected]
    result.update({"replay_source": "exact archived source_snapshot package",
                   "historical_audit_sha256": original_audit_digest,
                   "historical_audit_preserved": True,
                   "current_package_differences": differences,
                   "source_snapshot_unchanged_after_replay": True})
    (out / "snapshot_replay_audit.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    print(json.dumps(replay(parser.parse_args().out), indent=2))
