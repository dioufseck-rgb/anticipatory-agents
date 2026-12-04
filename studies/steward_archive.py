"""Archive terminal steward sessions with a verified content index.

This is an offline preservation utility. It does not run a model, replay effects,
or modify any session. Only terminal sessions can be archived.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def archive(project, runs_root, positions, output):
    project, runs_root, output = map(lambda p: Path(p).resolve(), (project, runs_root, output))
    if output.exists():
        raise ValueError("refusing to replace an existing archive")
    paths, sessions = [], []
    for position in sorted(set(positions)):
        for arm in ("amnesic", "notes", "two_models"):
            session = runs_root / arm / f"task-{position:02d}"
            state = json.loads((session / "state.json").read_bytes())["state"]
            if state["phase"] not in ("done", "void"):
                raise ValueError(f"session is still active: {session}")
            sessions.append({"path": session.relative_to(project).as_posix(),
                             "arm": arm, "position": position,
                             "phase": state["phase"], "task_id": state["task"]["task_id"]})
            paths.extend(p for p in session.rglob("*") if p.is_file() or p.is_symlink())
    index = {"schema": "steward-terminal-session-archive-v1", "sessions": sessions,
             "files": [], "restore": "Extract paths beneath the project root, preserving symbolic links and modes."}
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".partial")
    try:
        with temporary.open("xb") as stream, gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as tar:
                for path in sorted(paths):
                    name = path.relative_to(project).as_posix()
                    info = tar.gettarinfo(str(path), arcname=name)
                    info.uid = info.gid = info.mtime = 0
                    info.uname = info.gname = ""
                    if path.is_symlink():
                        target = os.readlink(path)
                        index["files"].append({"path": name, "type": "symlink", "target": target})
                        tar.addfile(info)
                    else:
                        data = path.read_bytes()
                        info.size = len(data)
                        index["files"].append({"path": name, "type": "file", "bytes": len(data), "sha256": sha256(data)})
                        tar.addfile(info, io.BytesIO(data))
                data = (json.dumps(index, sort_keys=True, indent=2) + "\n").encode()
                info = tarfile.TarInfo("ARCHIVE_INDEX.json")
                info.size, info.mode, info.mtime = len(data), 0o644, 0
                tar.addfile(info, io.BytesIO(data))
        with tarfile.open(temporary, "r:gz") as tar:
            if json.load(tar.extractfile("ARCHIVE_INDEX.json")) != index:
                raise ValueError("embedded archive index differs")
            if set(tar.getnames()) != {row["path"] for row in index["files"]} | {"ARCHIVE_INDEX.json"}:
                raise ValueError("archive members differ from index")
            for row in index["files"]:
                member = tar.getmember(row["path"])
                if row["type"] == "symlink":
                    if not member.issym() or member.linkname != row["target"]:
                        raise ValueError("archive symlink differs")
                else:
                    data = tar.extractfile(member).read()
                    if len(data) != row["bytes"] or sha256(data) != row["sha256"]:
                        raise ValueError("archive content differs")
                    if sha256((project / row["path"]).read_bytes()) != row["sha256"]:
                        raise ValueError("source changed while archiving")
        temporary.rename(output)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return {"path": str(output), "sha256": sha256(output.read_bytes()),
            "bytes": output.stat().st_size, "files": len(index["files"]),
            "sessions": sessions, "verified": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--runs-root", type=Path, required=True)
    parser.add_argument("--positions", type=int, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(archive(args.project, args.runs_root, args.positions, args.output), indent=2))


if __name__ == "__main__":
    main()
