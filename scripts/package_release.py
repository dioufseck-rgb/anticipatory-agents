"""Create a deterministic V0.6 source, data and evidence archive with manifest."""

from pathlib import Path
import argparse
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def eligible(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    excluded = any(part in ("__pycache__", ".git")
                   or part.startswith(("verification-", "development-"))
                   for part in relative.parts)
    return (path.is_file() and not path.is_symlink() and not excluded
            and path.suffix not in (".pyc", ".tmp")
            and relative.name != "BUILD_CONTRACT.md"
            and relative.as_posix() != "MANIFEST.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output == ROOT or ROOT in output.parents:
        raise SystemExit("Place the archive outside the project to avoid recursive packaging")
    files = sorted(path for path in ROOT.rglob("*") if eligible(path))
    manifest = {"release": "0.6.0", "files": {
        path.relative_to(ROOT).as_posix(): {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        } for path in files
    }}
    manifest_path = ROOT / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    files.append(manifest_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(files):
            info = zipfile.ZipInfo("anticipatory-agents-v0.6/" + path.relative_to(ROOT).as_posix(),
                                   date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(output) as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit("Archive failed CRC verification: " + bad)
    print(json.dumps({"archive": str(output), "files": len(files),
                      "bytes": output.stat().st_size,
                      "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
