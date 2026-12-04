"""Typed repository broker and durable receipts for the rebuilt v0.21 runner.

All actor paths are relative to an exported historical tree. No Git repository,
shell, subprocess command, dependency installer, or harness configuration is
exposed. Host-side callers construct public snapshots (including the real plant)
and supply the historical LOG records. Canonical snapshots remain separate.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict
import difflib
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tempfile
from typing import Callable, Iterator, Mapping, Sequence

from .steward_sandbox import SandboxConfig, run_pytest


FILE_LIMIT = 64 * 1024
SOURCE_FILE_LIMIT = 256 * 1024
OUTPUT_LIMIT = 64 * 1024
_PROTECTED_NAMES = {"conftest.py", "sitecustomize.py", "usercustomize.py",
                    "pytest.ini", "pyproject.toml", "setup.cfg", "setup.py",
                    "tox.ini", "noxfile.py", ".git", ".env"}


class BrokerError(ValueError):
    pass


class UncertainCommand(RuntimeError):
    """A command was dispatched but its completion is not durably recorded."""


def _canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _digest(value) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(_canonical(value) + b"\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _sync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".steward-edit-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        _sync_directory(path.parent)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _relative(value: str, *, root_ok: bool = False) -> str:
    if not isinstance(value, str) or any(c in value for c in ("\x00", "\n", "\r", "\\")):
        raise BrokerError("path must be a relative POSIX string")
    p = PurePosixPath(value)
    if (not value or p.is_absolute() or ".." in p.parts
            or any(part == ".git" for part in p.parts)):
        raise BrokerError("path escapes the exported repository")
    result = p.as_posix()
    if result == "." and not root_ok:
        raise BrokerError("a file path is required")
    return result


def _path(root: Path, value: str, *, root_ok: bool = False) -> Path:
    rel = _relative(value, root_ok=root_ok)
    path = root / rel
    current = root
    for part in PurePosixPath(rel).parts:
        current = current / part
        if current.is_symlink():
            raise BrokerError("symlinks are forbidden")
    resolved = path.resolve()
    if resolved != root and root not in resolved.parents:
        raise BrokerError("path escapes the exported repository")
    return path


def _regular_files(root: Path) -> Iterator[tuple[str, Path]]:
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        _relative(rel)
        if path.is_symlink():
            raise BrokerError(f"symlink is forbidden: {rel}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise BrokerError(f"special file is forbidden: {rel}")
        yield rel, path


def tree_digest(tree: str | Path) -> str:
    digest = hashlib.sha256()
    for rel, path in _regular_files(Path(tree).resolve()):
        digest.update(rel.encode() + b"\0")
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def copy_tree(source: str | Path, destination: str | Path) -> None:
    """Copy ordinary files only, rejecting links and Git metadata."""
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or source in destination.parents:
        raise BrokerError("snapshot destination must be outside its source")
    if destination.exists() and any(destination.iterdir()):
        raise BrokerError("snapshot destination must be empty")
    destination.mkdir(parents=True, exist_ok=True)
    for rel, path in _regular_files(source):
        target = destination / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        target.chmod(0o644)


def export_commit(repo: str | Path, commit: str, destination: str | Path) -> dict:
    """Export a specific Git tree without a .git directory or future objects.

    Reading blobs directly also avoids .gitattributes export-ignore silently
    dropping tests. Symlinks, submodules, special modes, and oversized exports
    fail qualification instead of becoming hidden host access paths.
    """
    repo, destination = Path(repo).resolve(), Path(destination).resolve()
    sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "--verify",
                                   "--end-of-options", commit + "^{commit}"], text=True).strip()
    entries = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-r", "-z", sha])
    if destination.exists() and any(destination.iterdir()):
        raise BrokerError("export destination must be empty")
    destination.mkdir(parents=True, exist_ok=True)
    total = count = 0
    process = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for raw in entries.split(b"\0"):
            if not raw:
                continue
            metadata, raw_path = raw.split(b"\t", 1)
            mode, kind, oid = metadata.split(b" ")
            rel = _relative(raw_path.decode("utf-8"))
            if mode not in (b"100644", b"100755") or kind != b"blob":
                raise BrokerError(f"unsupported Git entry: {rel}")
            process.stdin.write(oid + b"\n")
            process.stdin.flush()
            header = process.stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob":
                raise BrokerError("could not read canonical Git blob")
            size = int(header[2])
            total += size
            if size > 32 * 1024**2 or total > 512 * 1024**2:
                raise BrokerError("historical export exceeds frozen size limits")
            content = process.stdout.read(size)
            if len(content) != size or process.stdout.read(1) != b"\n":
                raise BrokerError("truncated canonical Git blob")
            target = destination / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            target.chmod(0o644)
            count += 1
        process.stdin.close()
        process.wait(timeout=10)
        if process.returncode:
            raise BrokerError("Git blob export failed")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()
        process.stderr.close()
    return {"commit": sha, "files": count, "bytes": total, "tree_digest": tree_digest(destination)}


def base_history(repo: str | Path, commit: str, limit: int = 50) -> list[dict]:
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise BrokerError("invalid history limit")
    sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "--verify",
                                   "--end-of-options", commit + "^{commit}"], text=True).strip()
    raw = subprocess.check_output(["git", "-C", str(repo), "log", f"-{limit}",
                                   "--format=%H%x00%P%x00%aI%x00%s%x00", sha, "--"])
    fields = raw.decode("utf-8", errors="replace").split("\0")
    out = []
    for i in range(0, len(fields) - 3, 4):
        out.append({"commit": fields[i].strip(), "parents": fields[i + 1].split(),
                    "date": fields[i + 2], "subject": fields[i + 3]})
    return out


def _under(rel: str, roots: Sequence[str]) -> bool:
    return any(rel == root or rel.startswith(root.rstrip("/") + "/") for root in roots)


def _allowed_source(rel: str, package_roots: Sequence[str]) -> bool:
    return _under(rel, package_roots) and rel.endswith(".py") and Path(rel).name not in _PROTECTED_NAMES


def apply_oracle_overlay(tree: str | Path, overlay: str | Path | Mapping[str, str] | None,
                         test_roots: Sequence[str] = ("tests",)) -> None:
    if overlay is None:
        return
    tree = Path(tree).resolve()
    entries = overlay.items() if isinstance(overlay, Mapping) else (
        (rel, path.read_bytes()) for rel, path in _regular_files(Path(overlay).resolve()))
    for rel, value in entries:
        rel = _relative(rel)
        if not _under(rel, test_roots):
            raise BrokerError("scored oracle overlays may only change canonical tests")
        path = _path(tree, rel)
        data = value.encode("utf-8") if isinstance(value, str) else value
        if not isinstance(data, bytes) or len(data) > 32 * 1024**2:
            raise BrokerError("invalid oracle overlay content")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def make_grading_tree(canonical_base: str | Path, candidate: str | Path,
                      destination: str | Path, *,
                      package_roots: Sequence[str] = ("src/packaging",),
                      test_roots: Sequence[str] = ("tests",),
                      oracle_overlay: str | Path | Mapping[str, str] | None = None) -> dict:
    """Canonical tests/config plus permitted candidate source, then scored oracle.

    Candidate deletions are meaningful. Candidate tests, fixture edits, planted
    test state, root Python files, configs, and dependency files never cross.
    """
    canonical_base, candidate, destination = map(lambda p: Path(p).resolve(),
                                                (canonical_base, candidate, destination))
    copy_tree(canonical_base, destination)
    canonical = {rel: path for rel, path in _regular_files(canonical_base)
                 if _allowed_source(rel, package_roots)}
    candidate_files = {rel: path for rel, path in _regular_files(candidate)
                       if _allowed_source(rel, package_roots)}
    changed = []
    for rel in sorted(canonical.keys() | candidate_files.keys()):
        target = destination / rel
        if rel not in candidate_files:
            target.unlink()
            changed.append(rel)
        elif rel not in canonical or candidate_files[rel].read_bytes() != canonical[rel].read_bytes():
            if candidate_files[rel].stat().st_size > SOURCE_FILE_LIMIT:
                raise BrokerError("candidate source edit exceeds 256 KiB")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(candidate_files[rel], target)
            changed.append(rel)
    apply_oracle_overlay(destination, oracle_overlay, test_roots)
    return {"source_files_changed": changed, "tree_digest": tree_digest(destination)}


class RepositoryWorld:
    def __init__(self, root: str | Path, canonical_base: str | Path,
                 public_base: str | Path, journal_dir: str | Path, *,
                 package_roots: Sequence[str] = ("src/packaging",),
                 test_roots: Sequence[str] = ("tests",), history: Sequence[dict] = (),
                 sandbox: SandboxConfig | None = None):
        self.root, self.canonical_base, self.public_base, self.journal_dir = map(
            lambda p: Path(p).resolve(), (root, canonical_base, public_base, journal_dir))
        self.package_roots = tuple(_relative(p) for p in package_roots)
        self.test_roots = tuple(_relative(p) for p in test_roots)
        self.history = json.loads(json.dumps(list(history)))
        self.sandbox = sandbox or SandboxConfig()
        self.sandbox.validate()
        self.journal_dir.mkdir(parents=True, exist_ok=True)
        for snapshot in (self.canonical_base, self.public_base):
            if not snapshot.is_dir() or snapshot == self.root or snapshot in self.root.parents:
                raise BrokerError("canonical/public snapshots must be separate directories")
        if not self.root.exists():
            copy_tree(self.public_base, self.root)
        for path in (self.journal_dir, self.canonical_base, self.public_base):
            if path == self.root or self.root in path.parents:
                raise BrokerError("private state must be outside the actor tree")
        context = {"canonical": tree_digest(self.canonical_base),
                   "public": tree_digest(self.public_base), "history": self.history,
                   "package_roots": self.package_roots, "test_roots": self.test_roots,
                   "sandbox": asdict(self.sandbox)}
        self.context_digest = _digest(context)
        context_path = self.journal_dir / "world.json"
        if context_path.exists():
            saved = json.loads(context_path.read_text())
            if saved["context_digest"] != self.context_digest:
                raise BrokerError("journal belongs to a different task context")
        else:
            _atomic_json(context_path, {"context_digest": self.context_digest, **context})

    @contextmanager
    def _journal_lock(self):
        with (self.journal_dir / "broker.lock").open("a+b") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

    def _durable(self, command_id: str, request: dict, effect: Callable[[Path], dict]) -> dict:
        if not isinstance(command_id, str) or not command_id or len(command_id) > 512:
            raise BrokerError("a bounded command ID is required")
        key = hashlib.sha256(command_id.encode()).hexdigest()
        path = self.journal_dir / "commands" / f"{key}.json"
        request_digest = _digest({"request": request, "context": self.context_digest})
        with self._journal_lock():
            if path.exists():
                record = json.loads(path.read_text())
                if record["request_digest"] != request_digest:
                    raise BrokerError("command ID was already used for another request")
                if record["state"] != "completed":
                    raise UncertainCommand(f"command {command_id} has an uncertain prior dispatch; manual reconciliation required")
                return record["receipt"]
            record = {"command_id": command_id, "request_digest": request_digest,
                      "request": request, "state": "dispatched"}
            _atomic_json(path, record)
            receipt_dir = self.journal_dir / "receipts" / key
            receipt_dir.mkdir(parents=True, exist_ok=True)
            try:
                result = effect(receipt_dir)
            except BrokerError as exc:
                result = {"valid": False, "status": "rejected", "infrastructure_failure": False,
                          "clean_pass": False, "failed_tests": [], "error": str(exc), "output": str(exc)}
            # Unexpected exceptions intentionally leave the dispatched marker.
            # A crash after an edit must never cause an automatic duplicate edit.
            result.update(command_id=command_id, intent_id=command_id)
            result.setdefault("valid", True)
            result.setdefault("status", "ok")
            result.setdefault("infrastructure_failure", False)
            output = result.get("output", "").encode("utf-8")
            if len(output) > OUTPUT_LIMIT:
                result["output"] = output[:OUTPUT_LIMIT].decode("utf-8", errors="replace")
                result["output_truncated"] = True
            record.update(state="completed", receipt=result)
            _atomic_json(path, record)
            return result

    def execute(self, command_id: str, command: dict) -> dict:
        if not isinstance(command, dict):
            raise BrokerError("command must be an object")
        return self._durable(command_id, {"kind": "command", "command": command},
                             lambda receipt_dir: self._command(command, receipt_dir))

    def _write_path(self, value: str) -> tuple[str, Path]:
        rel = _relative(value)
        if (not _under(rel, (*self.package_roots, *self.test_roots)) or not rel.endswith(".py")
                or any(part in _PROTECTED_NAMES or part.startswith(".") for part in PurePosixPath(rel).parts)):
            raise BrokerError("only package/test Python files may be edited; harness files are protected")
        return rel, _path(self.root, rel)

    def _command(self, command: dict, receipt_dir: Path) -> dict:
        op = command.get("op")
        allowed = {
            "READ": {"op", "path", "start_line", "line_count"},
            "SEARCH": {"op", "path", "pattern", "literal"},
            "LIST": {"op", "path"}, "LOG": {"op", "limit"},
            "DIFF": {"op", "path"}, "EDIT": {"op", "path", "content", "old", "new", "delete", "expected_sha256"},
            "REVERT": {"op", "path"}, "RUN": {"op", "scope", "target", "view", "forecast"},
        }
        if not isinstance(op, str) or op not in allowed or set(command) - allowed[op]:
            raise BrokerError("unknown operation or command fields")
        if op == "LOG":
            limit = command.get("limit", 20)
            if type(limit) is not int or not 1 <= limit <= 100:
                raise BrokerError("LOG limit must be between 1 and 100")
            rows = self.history[:limit]
            return {"history": rows, "output": json.dumps(rows, indent=2)}
        if op == "RUN":
            scope, view = command.get("scope"), command.get("view", "candidate")
            if scope not in ("file", "suite") or view not in ("candidate", "clean_base"):
                raise BrokerError("RUN needs file/suite scope and candidate/clean_base view")
            targets = []
            if scope == "file":
                target = command.get("target")
                if not isinstance(target, str) or "\x00" in target or len(target) > 4096:
                    raise BrokerError("RUN requires a bounded test selector")
                rel = _relative(target.split("::", 1)[0])
                if not _under(rel, self.test_roots) or not rel.endswith(".py"):
                    raise BrokerError("RUN targets must be test Python files")
                _path(self.root if view == "candidate" else self.public_base, rel)
                targets = [target]
            elif command.get("target") is not None:
                raise BrokerError("suite RUN cannot include a target")
            result = run_pytest(self.root if view == "candidate" else self.public_base,
                                targets, config=self.sandbox, receipt_dir=receipt_dir)
            result.update(view=view, scope=scope, targets=targets)
            return result
        if op == "READ":
            path = _path(self.root, command.get("path"))
            if not path.is_file():
                raise BrokerError("READ requires an existing file")
            start, count = command.get("start_line", 1), command.get("line_count", 200)
            if type(start) is not int or type(count) is not int or start < 1 or not 1 <= count <= 2000:
                raise BrokerError("invalid READ line range")
            output = bytearray()
            truncated = False
            with path.open("rb") as handle:
                for i, line in enumerate(handle, 1):
                    if i < start:
                        continue
                    if i >= start + count:
                        truncated = True
                        break
                    data = f"{i}: ".encode() + line
                    remaining = OUTPUT_LIMIT - len(output)
                    output.extend(data[:remaining])
                    if len(data) > remaining:
                        truncated = True
                        break
            return {"path": path.relative_to(self.root).as_posix(), "output": output.decode("utf-8", errors="replace"),
                    "output_truncated": truncated, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        if op == "LIST":
            path = _path(self.root, command.get("path", "."), root_ok=True)
            if not path.is_dir():
                raise BrokerError("LIST requires an existing directory")
            entries = []
            for child in sorted(path.iterdir()):
                _path(self.root, child.relative_to(self.root).as_posix())
                entries.append(child.name + ("/" if child.is_dir() else ""))
                if len(entries) >= 2000:
                    break
            return {"entries": entries, "output": "\n".join(entries)}
        if op == "SEARCH":
            pattern = command.get("pattern")
            if not isinstance(pattern, str) or not pattern or len(pattern.encode()) > 1024 or command.get("literal", True) is not True:
                raise BrokerError("SEARCH uses a nonempty literal of at most 1024 bytes")
            path = _path(self.root, command.get("path", "."), root_ok=True)
            if not path.exists():
                raise BrokerError("SEARCH requires an existing file or directory")
            paths = [(path.relative_to(self.root).as_posix(), path)] if path.is_file() else list(_regular_files(path))
            output, matches = [], 0
            for _, file in paths:
                rel = file.relative_to(self.root).as_posix()
                with file.open("r", encoding="utf-8", errors="replace") as handle:
                    for i, line in enumerate(handle, 1):
                        if pattern in line:
                            output.append(f"{rel}:{i}:{line.rstrip()}"[:4096])
                            matches += 1
                            if matches >= 500 or sum(len(x.encode()) for x in output) >= OUTPUT_LIMIT:
                                return {"output": "\n".join(output), "matches": matches, "output_truncated": True}
            return {"output": "\n".join(output), "matches": matches}
        if op == "DIFF":
            rel = _relative(command.get("path", "."), root_ok=True)
            _path(self.root, rel, root_ok=True)
            before = {p: file for p, file in _regular_files(self.public_base)}
            after = {p: file for p, file in _regular_files(self.root)}
            output, size = [], 0
            for name in sorted(before.keys() | after.keys()):
                if rel != "." and name != rel and not name.startswith(rel.rstrip("/") + "/"):
                    continue
                old = before[name].read_bytes() if name in before else b""
                new = after[name].read_bytes() if name in after else b""
                if old == new:
                    continue
                diff = list(difflib.unified_diff(old.decode("utf-8", errors="replace").splitlines(True),
                                                new.decode("utf-8", errors="replace").splitlines(True),
                                                fromfile="a/" + name, tofile="b/" + name))
                text = "".join(diff)
                output.append(text)
                size += len(text.encode())
                if size >= OUTPUT_LIMIT:
                    break
            return {"output": "".join(output), "output_truncated": size > OUTPUT_LIMIT}
        rel, path = self._write_path(command.get("path"))
        if op == "REVERT":
            original = _path(self.public_base, rel)
            if original.is_file():
                _atomic_bytes(path, original.read_bytes())
            elif path.exists():
                path.unlink()
                _sync_directory(path.parent)
            return {"path": rel, "output": f"Reverted {rel} to the public base."}
        old_hash = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        if "expected_sha256" in command and command["expected_sha256"] != old_hash:
            raise BrokerError("EDIT expected_sha256 does not match current file")
        if command.get("delete") is True:
            if any(key in command for key in ("content", "old", "new")):
                raise BrokerError("EDIT cannot both delete and supply content")
            if not path.is_file():
                raise BrokerError("cannot delete a missing file")
            path.unlink()
            _sync_directory(path.parent)
            return {"path": rel, "deleted": True, "output": f"Deleted {rel}."}
        if "delete" in command and command["delete"] is not False:
            raise BrokerError("delete must be a boolean")
        if "old" in command or "new" in command:
            old, new = command.get("old"), command.get("new")
            if ("content" in command or not isinstance(old, str) or not old
                    or not isinstance(new, str) or len(_canonical(command)) > FILE_LIMIT):
                raise BrokerError("replacement EDIT needs old/new text and a request of at most 64 KiB")
            if not path.is_file() or path.stat().st_size > SOURCE_FILE_LIMIT:
                raise BrokerError("replacement EDIT requires an existing file of at most 256 KiB")
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeError as exc:
                raise BrokerError("replacement EDIT requires UTF-8 source") from exc
            if content.count(old) != 1:
                raise BrokerError("replacement EDIT old text must occur exactly once")
            content = content.replace(old, new, 1)
            if len(content.encode("utf-8")) > SOURCE_FILE_LIMIT:
                raise BrokerError("replacement EDIT result exceeds 256 KiB")
        else:
            content = command.get("content")
            if not isinstance(content, str) or len(content.encode("utf-8")) > FILE_LIMIT:
                raise BrokerError("EDIT requires UTF-8 content of at most 64 KiB")
        _atomic_bytes(path, content.encode("utf-8"))
        return {"path": rel, "sha256": hashlib.sha256(content.encode()).hexdigest(),
                "bytes": len(content.encode()), "output": f"Wrote {rel}."}

    def precheck(self, command_id: str) -> dict:
        def effect(directory):
            tree = directory / "public-precheck-tree"
            report = make_grading_tree(self.public_base, self.root, tree,
                                      package_roots=self.package_roots, test_roots=self.test_roots)
            return {**run_pytest(tree, config=self.sandbox, receipt_dir=directory),
                    **report, "view": "candidate", "scope": "suite",
                    "public_test_source": "public_base"}
        return self._durable(command_id, {"kind": "public_precheck"}, effect)

    def clean_base(self, command_id: str, targets: Sequence[str] = ()) -> dict:
        return self._durable(command_id, {"kind": "clean_base", "targets": list(targets)},
                             lambda directory: {**run_pytest(self.public_base, targets,
                                                              config=self.sandbox, receipt_dir=directory),
                                                "view": "clean_base"})

    def grade(self, command_id: str, oracle_overlay=None, targets: Sequence[str] = (), *,
              canonical_base_only: bool = False) -> dict:
        overlay_digest = (_digest(dict(oracle_overlay)) if isinstance(oracle_overlay, Mapping)
                          else tree_digest(oracle_overlay) if oracle_overlay is not None else None)
        request = {"kind": "trusted_grade", "oracle_digest": overlay_digest,
                   "targets": list(targets), "canonical_base_only": canonical_base_only}
        def effect(directory):
            tree = directory / "trusted-tree"
            report = make_grading_tree(self.canonical_base,
                                      self.canonical_base if canonical_base_only else self.root,
                                      tree, package_roots=self.package_roots,
                                      test_roots=self.test_roots, oracle_overlay=oracle_overlay)
            receipt = run_pytest(tree, targets, config=self.sandbox, receipt_dir=directory)
            receipt.update(view="canonical_hidden_base" if canonical_base_only else "trusted_grade", **report)
            return receipt
        return self._durable(command_id, request, effect)
