"""Package V0.7 code, exact evidence, report and the complete prior release."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from anticipatory_agents.navigation_bridge import read_json
from anticipatory_agents.experiment_navigation import check_frozen_plan


def eligible(path):
    relative = path.relative_to(ROOT)
    excluded = any(part in ("__pycache__", ".git") or part.startswith(("verification-", "development-"))
                   for part in relative.parts)
    return (path.is_file() and not path.is_symlink() and not excluded
            and path.suffix not in (".pyc", ".tmp") and relative.as_posix() != "MANIFEST.json"
            and relative.name != "BUILD_CONTRACT.md")


def package(output):
    output = Path(output).resolve()
    if output == ROOT or ROOT in output.parents:
        raise ValueError("Place the release archive outside its project directory")
    check_frozen_plan(read_json(ROOT / "experiment_plan_v07.json"))
    if not read_json(ROOT / "VALIDATION.json")["successful"]:
        raise ValueError("Complete release validation first")
    for name in ("README.md", "FINDINGS.md", "docs/V07_POSTRUN_AUDIT.md", "navigation-v0.7-report.html",
                 "results-navigation/navigation-results-v0.7.png", "results-navigation/navigation-trajectories-v0.7.png"):
        if not (ROOT / name).is_file():
            raise ValueError("Missing release deliverable: " + name)
    files = sorted(path for path in ROOT.rglob("*") if eligible(path))
    manifest = {"release": "0.7.0", "files": {
        path.relative_to(ROOT).as_posix(): {"bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in files}}
    manifest_path = ROOT / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    files.append(manifest_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(files):
            info = zipfile.ZipInfo("anticipatory-agents-v0.7/" + path.relative_to(ROOT).as_posix(),
                                   date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(output) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError("Archive CRC mismatch: " + bad)
        for relative, record in manifest["files"].items():
            data = archive.read("anticipatory-agents-v0.7/" + relative)
            if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
                raise ValueError("Archived manifest mismatch: " + relative)
    return {"archive": str(output), "files": len(files), "manifest_entries": len(manifest["files"]),
            "bytes": output.stat().st_size, "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "crc_and_all_manifest_hashes_verified": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.output), indent=2))
