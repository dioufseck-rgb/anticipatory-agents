"""Fail-closed execution of repository tests for the rebuilt v0.21 study.

The actor never receives a shell.  This module is also used for qualification
and timing, so all three use the same pytest invocation and isolation boundary.
Bubblewrap supplies a read-only mount namespace and separate user/PID/IPC/UTS
namespaces.  Network and process creation are denied by seccomp.  The network
namespace is deliberately shared: this host forbids bubblewrap's netlink setup.
Sharing it does not grant sockets; no network descriptors are inherited.

The trusted launcher installs an additional execve/execveat prohibition before
it adds candidate source to Python's import path.  There is no unisolated path.
"""

from __future__ import annotations

from contextlib import contextmanager
import ctypes
import ctypes.util
from dataclasses import asdict, dataclass
import errno
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from typing import Iterator, Sequence
from xml.etree import ElementTree


class IsolationUnavailable(RuntimeError):
    """An enforced execution boundary could not be established."""


@dataclass(frozen=True)
class SandboxConfig:
    python: str = sys.executable
    dependency_paths: tuple[str, ...] = ()
    runtime_roots: tuple[str, ...] = (sys.base_prefix,)
    timeout_seconds: float = 120.0
    queue_timeout_seconds: float = 600.0
    memory_bytes: int = 2 * 1024**3
    temp_bytes: int = 128 * 1024**2
    file_bytes: int = 32 * 1024**2
    capture_bytes: int = 4 * 1024**2
    packet_output_bytes: int = 64 * 1024
    report_bytes: int = 64 * 1024**2
    lock_path: str = "/tmp/anticipatory-steward-pytest.lock"
    source_roots: tuple[str, ...] = ("src",)
    package_names: tuple[str, ...] = ("packaging",)
    test_roots: tuple[str, ...] = ("tests",)
    ignore_paths: tuple[str, ...] = ("tests/property",)

    def validate(self) -> None:
        for name in ("timeout_seconds", "queue_timeout_seconds"):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive and finite")
        for name in ("memory_bytes", "temp_bytes", "file_bytes", "capture_bytes",
                     "packet_output_bytes", "report_bytes"):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        for value in (*self.source_roots, *self.test_roots, *self.ignore_paths):
            p = Path(value)
            if not value or p.is_absolute() or ".." in p.parts:
                raise ValueError("sandbox repository paths must be relative")
        if any(not isinstance(name, str) or not name.isidentifier() for name in self.package_names):
            raise ValueError("package_names must contain top-level Python identifiers")


# io_uring and namespace/mount operations are denied to close alternate access
# routes.  libseccomp resolves the native architecture's syscall numbers.
_DENIED = (
    "socket", "socketpair", "socketcall", "connect", "bind", "listen",
    "accept", "accept4", "sendto", "sendmsg", "sendmmsg", "recvfrom",
    "recvmsg", "recvmmsg", "getsockopt", "setsockopt", "shutdown",
    "clone", "clone3", "fork", "vfork", "unshare", "setns", "mount",
    "umount2", "pivot_root", "chroot", "ptrace", "process_vm_readv",
    "process_vm_writev", "perf_event_open", "bpf", "kexec_load",
    "open_by_handle_at", "name_to_handle_at", "keyctl", "add_key",
    "request_key", "io_uring_setup", "io_uring_enter", "io_uring_register",
    "userfaultfd",
)


def _seccomp_library():
    name = ctypes.util.find_library("seccomp")
    if not name:
        raise IsolationUnavailable("libseccomp is required")
    lib = ctypes.CDLL(name, use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                                   ctypes.c_int, ctypes.c_uint]
    lib.seccomp_rule_add.restype = ctypes.c_int
    lib.seccomp_export_bpf.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.seccomp_export_bpf.restype = ctypes.c_int
    return lib


def _write_filter(path: Path) -> None:
    lib = _seccomp_library()
    ctx = lib.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not ctx:
        raise IsolationUnavailable("seccomp_init failed")
    try:
        for name in _DENIED:
            number = lib.seccomp_syscall_resolve_name(name.encode())
            if number >= 0 and lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM,
                                                  number, 0) != 0:
                raise IsolationUnavailable(f"seccomp rule failed: {name}")
        with path.open("wb") as handle:
            if lib.seccomp_export_bpf(ctx, handle.fileno()) != 0:
                raise IsolationUnavailable("seccomp BPF export failed")
    finally:
        lib.seccomp_release(ctx)


_PYTEST_CONFIG = """[pytest]
addopts =
xfail_strict = true
filterwarnings = error
markers =
    property: property-based tests excluded from the ordinary suite
"""


# This runs with -I -S; no sitecustomize, user site, repository conftest, package,
# or test executes until resource limits and both seccomp layers are installed.
_LAUNCHER = r'''
import ctypes, errno, importlib.machinery, importlib.util, json, math, os, resource, sys, time, traceback
cfg = json.load(open('/runner/config.json', encoding='utf-8'))
fd = cfg['report_fd']
def emit(value):
    data = (json.dumps(value, ensure_ascii=True) + '\n').encode()
    while data:
        n = os.write(fd, data[:65536])
        data = data[n:]
try:
    resource.setrlimit(resource.RLIMIT_AS, (cfg['memory_bytes'], cfg['memory_bytes']))
    cpu = max(1, math.ceil(cfg['timeout_seconds']))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (cfg['file_bytes'], cfg['file_bytes']))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    resource.setrlimit(resource.RLIMIT_NPROC, (1, 1))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    lib = ctypes.CDLL('libseccomp.so.2', use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7fff0000)
    if not ctx:
        raise RuntimeError('cannot initialize second seccomp layer')
    for name in (b'execve', b'execveat'):
        number = lib.seccomp_syscall_resolve_name(name)
        if number >= 0 and lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, number, 0):
            raise RuntimeError('cannot forbid exec')
    if lib.seccomp_load(ctx):
        raise RuntimeError('cannot load second seccomp layer')
    lib.seccomp_release(ctx)
    sys.dont_write_bytecode = True
    sys.path[:0] = cfg['dependency_mounts']
    if importlib.util.find_spec('pytest') is None:
        raise RuntimeError('pytest missing from declared dependency paths')
    emit({'phase': 'isolated'})
except BaseException:
    emit({'phase': 'setup_error', 'error': traceback.format_exc()})
    sys.exit(125)

class Receipts:
    def __init__(self):
        self.passed = set()
        self.failed = set()
        self.skipped = set()
        self.collected = 0
    def pytest_collection_finish(self, session):
        self.collected = len(session.items)
    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.failed.add(report.nodeid)
        elif report.skipped:
            self.skipped.add(report.nodeid)
        elif report.when == 'call' and report.passed:
            self.passed.add(report.nodeid)
    def pytest_collectreport(self, report):
        if report.failed:
            self.failed.add(report.nodeid)

class CandidatePackages:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.partition('.')[0] not in cfg['package_names']:
            return None
        directories = (['/work/' + p for p in cfg['source_roots']]
                       if path is None else list(path))
        directories = [p for p in directories if p.startswith('/work/')]
        spec = importlib.machinery.PathFinder.find_spec(fullname, directories)
        if spec is None or (spec.origin is not None and not spec.origin.startswith('/work/')):
            raise ModuleNotFoundError('declared candidate package is missing: ' + fullname, name=fullname)
        return spec

emit({'phase': 'candidate_started'})
started = time.monotonic()
plugin = Receipts()
code = 3
failure = None
try:
    # Candidate packages precede installed names before pytest imports them.
    # Root-level actor modules cannot shadow pytest: only declared source roots
    # and immutable dependency mounts enter the path.
    sys.path[:0] = ['/work/' + p for p in cfg['source_roots']]
    sys.meta_path.insert(0, CandidatePackages())
    import pytest
    args = ['-c', '/runner/pytest.ini', '--rootdir=/work', '--import-mode=importlib',
            '-m', 'not property', '--strict-markers', '--strict-config',
            '-p', 'no:cacheprovider', '-p', 'no:logging', '-p', 'no:threadexception',
            '--capture=sys', '-ra', '--junitxml=/tmp/pytest.xml']
    args += ['--ignore=' + p for p in cfg['ignore_paths']]
    args += cfg['targets'] or cfg['test_roots']
    code = int(pytest.main(args, plugins=[plugin]))
except BaseException:
    failure = traceback.format_exc()
    print(failure, file=sys.stderr)
elapsed = time.monotonic() - started
xml = None
try:
    with open('/tmp/pytest.xml', encoding='utf-8') as handle:
        xml = handle.read(cfg['file_bytes'] + 1)
    if len(xml.encode('utf-8')) > cfg['file_bytes']:
        xml = None
except OSError:
    pass
imports = {}
for name in cfg['package_names']:
    module = sys.modules.get(name)
    imports[name] = getattr(module, '__file__', None) if module else None
emit({'phase': 'result', 'exit_code': code, 'pytest_seconds': elapsed,
      'collected': plugin.collected, 'passed_tests': sorted(plugin.passed - plugin.failed),
      'failed_tests': sorted(plugin.failed), 'skipped_tests': sorted(plugin.skipped),
      'xml': xml, 'runner_error': failure, 'package_imports': imports})
sys.exit(code)
'''


@contextmanager
def execution_lock(config: SandboxConfig) -> Iterator[float]:
    """Queue time is outside pytest's elapsed time and timeout budget."""
    path = Path(config.lock_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with path.open("a+b") as handle:
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() - start >= config.queue_timeout_seconds:
                    raise IsolationUnavailable("execution queue timed out")
                time.sleep(0.025)
        try:
            yield time.monotonic() - start
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def _safe_tree(tree: Path) -> None:
    if not tree.is_dir() or tree.is_symlink():
        raise ValueError("repository tree must be a real directory")
    for path in tree.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"symlinks are forbidden in execution trees: {path.relative_to(tree)}")
        if not path.is_file() and not path.is_dir():
            raise ValueError("special files are forbidden in execution trees")
        if ".git" in path.relative_to(tree).parts:
            raise ValueError("Git objects are forbidden in execution trees")


def _mount_runtime(config: SandboxConfig) -> list[str]:
    roots = [Path("/usr"), Path("/lib"), Path("/lib64")]
    roots.extend(Path(p).resolve() for p in config.runtime_roots)
    python = Path(config.python).resolve()
    if not python.is_file():
        raise IsolationUnavailable("declared Python executable is unavailable")
    if not any(python == p or p in python.parents for p in roots):
        raise IsolationUnavailable("declared Python is outside declared runtime roots")
    args: list[str] = []
    seen: set[str] = set()
    for root in roots:
        if not root.exists():
            continue
        if str(root) in ("/", "/workspace", "/home", "/tmp", "/etc"):
            raise ValueError("broad host data directories cannot be runtime mounts")
        if str(root) not in seen:
            args += ["--ro-bind", str(root), str(root)]
            seen.add(str(root))
    return args


def _capture(process: subprocess.Popen, report_fd: int, config: SandboxConfig):
    """Drain all pipes, retain bounded captures, and kill the whole sandbox."""
    selector = selectors.DefaultSelector()
    streams = {"stdout": process.stdout, "stderr": process.stderr, "report": report_fd}
    buffers = {name: bytearray() for name in streams}
    truncated = {name: False for name in streams}
    for name, stream in streams.items():
        fd = stream if isinstance(stream, int) else stream.fileno()
        os.set_blocking(fd, False)
        selector.register(fd, selectors.EVENT_READ, name)
    start = time.monotonic()
    timed_out = False
    while selector.get_map():
        if time.monotonic() - start > config.timeout_seconds and process.poll() is None:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
        for key, _ in selector.select(0.05):
            try:
                chunk = os.read(key.fd, 65536)
            except BlockingIOError:
                continue
            if not chunk:
                selector.unregister(key.fd)
                continue
            name = key.data
            limit = config.report_bytes if name == "report" else config.capture_bytes
            remaining = max(0, limit - len(buffers[name]))
            buffers[name].extend(chunk[:remaining])
            if len(chunk) > remaining:
                truncated[name] = True
                if name == "report" and process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
        # A process that exited cannot leave descendants holding these pipes:
        # seccomp denies creation and bubblewrap dies with its parent.
    selector.close()
    process.wait()
    return buffers, truncated, timed_out, time.monotonic() - start


def run_pytest(tree: str | Path, targets: Sequence[str] = (), *,
               config: SandboxConfig | None = None,
               receipt_dir: str | Path) -> dict:
    """Run real pytest; candidate failures remain scored failures.

    ``targets`` are already broker-validated file/node selectors. This public
    function additionally rejects options and traversal, as qualification and
    benchmark callers bypass the actor broker. Captures and JUnit XML are kept
    in ``receipt_dir``; only a bounded summary enters ``output``.
    """
    config = config or SandboxConfig()
    config.validate()
    tree = Path(tree).resolve()
    receipt_dir = Path(receipt_dir).resolve()
    receipt_dir.mkdir(parents=True, exist_ok=True)
    for target in targets:
        if not isinstance(target, str):
            raise ValueError("unsafe pytest target")
        path = target.split("::", 1)[0]
        if (not target or target.startswith("-") or "\x00" in target
                or Path(path).is_absolute() or ".." in Path(path).parts):
            raise ValueError("unsafe pytest target")
    _safe_tree(tree)
    base = {"valid": True, "infrastructure_failure": False, "clean_pass": False,
            "failed_tests": [], "exit_code": None, "queue_seconds": 0.0,
            "execution_seconds": 0.0, "pytest_seconds": None,
            "isolation": {"bubblewrap": True, "seccomp": True,
                          "network": "socket syscalls denied; network namespace shared",
                          "processes": "fork/clone/exec denied before candidate import",
                          "repository": "read-only", "timeout_seconds": config.timeout_seconds},
            "config_digest": hashlib.sha256(json.dumps(asdict(config), sort_keys=True).encode()).hexdigest()}
    try:
        bwrap = shutil.which("bwrap")
        if not bwrap:
            raise IsolationUnavailable("bubblewrap is required")
        runtime_args = _mount_runtime(config)
        with execution_lock(config) as queue_seconds:
            base["queue_seconds"] = queue_seconds
            with tempfile.TemporaryDirectory(prefix="steward-sandbox-") as temp:
                temp = Path(temp)
                (temp / "launcher.py").write_text(_LAUNCHER, encoding="utf-8")
                (temp / "pytest.ini").write_text(_PYTEST_CONFIG, encoding="utf-8")
                _write_filter(temp / "filter.bpf")
                read_fd, write_fd = os.pipe()
                cfg = asdict(config)
                cfg.update(report_fd=write_fd, targets=list(targets),
                           dependency_mounts=[f"/deps/{i}" for i in range(len(config.dependency_paths))])
                (temp / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
                cmd = [bwrap, "--unshare-all", "--unshare-user", "--share-net", "--disable-userns",
                       "--assert-userns-disabled", "--die-with-parent", "--new-session",
                       "--cap-drop", "ALL", "--clearenv"] + runtime_args
                cmd += ["--ro-bind", str(tree), "/work", "--ro-bind", str(temp), "/runner",
                        "--proc", "/proc", "--remount-ro", "/proc", "--dev", "/dev",
                        "--size", str(config.temp_bytes), "--tmpfs", "/tmp",
                        "--dir", "/home", "--dir", "/home/actor", "--dir", "/etc"]
                if Path("/etc/ld.so.cache").exists():
                    cmd += ["--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache"]
                for i, dependency in enumerate(config.dependency_paths):
                    dep = Path(dependency).resolve()
                    if not dep.is_dir() or str(dep) in ("/", "/workspace", "/home", "/tmp"):
                        raise IsolationUnavailable("invalid declared dependency directory")
                    cmd += ["--ro-bind", str(dep), f"/deps/{i}"]
                for name, value in {"HOME": "/home/actor", "TMPDIR": "/tmp", "LANG": "C.UTF-8",
                                    "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1",
                                    "PYTHONHASHSEED": "0", "HYPOTHESIS_STORAGE_DIRECTORY": "/tmp/hypothesis",
                                    "PATH": "/usr/bin:/bin"}.items():
                    cmd += ["--setenv", name, value]
                with (temp / "filter.bpf").open("rb") as bpf:
                    cmd += ["--seccomp", str(bpf.fileno()), "--remount-ro", "/", "--chdir", "/work",
                            "--", str(Path(config.python).resolve()), "-I", "-S", "/runner/launcher.py"]
                    try:
                        process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                   pass_fds=(bpf.fileno(), write_fd), start_new_session=True)
                    except BaseException:
                        os.close(read_fd)
                        os.close(write_fd)
                        raise
                    os.close(write_fd)
                    try:
                        buffers, truncated, timed_out, elapsed = _capture(process, read_fd, config)
                    except BaseException:
                        if process.poll() is None:
                            os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
                        raise
                    finally:
                        os.close(read_fd)
                        process.stdout.close()
                        process.stderr.close()
            base["execution_seconds"] = elapsed
        for name in ("stdout", "stderr"):
            path = receipt_dir / f"pytest.{name}.txt"
            path.write_bytes(buffers[name])
            base[f"{name}_path"] = str(path)
            base[f"{name}_truncated"] = truncated[name]
        packet = bytes(buffers["stdout"]) + bytes(buffers["stderr"])
        base["output"] = packet[:config.packet_output_bytes].decode("utf-8", errors="replace")
        base["output_truncated"] = len(packet) > config.packet_output_bytes
        base["exit_code"] = process.returncode
        messages = []
        try:
            messages = [json.loads(line) for line in buffers["report"].splitlines()]
        except (ValueError, UnicodeError):
            pass
        candidate_started = any(m.get("phase") == "candidate_started" for m in messages)
        result = next((m for m in reversed(messages) if m.get("phase") == "result"), None)
        if not candidate_started:
            base.update(status="infrastructure_error", valid=False,
                        infrastructure_failure=True, clean_pass=None,
                        error="isolation or declared runtime setup failed")
            base["setup_messages"] = messages
        elif timed_out:
            base.update(status="timeout", error="candidate exceeded execution timeout")
        elif not result or truncated["report"]:
            base.update(status="candidate_error", error="candidate ended without a complete pytest receipt")
        else:
            xml = result.pop("xml", None)
            xml_valid = False
            junit_counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
            if xml is not None:
                xml_path = receipt_dir / "pytest.xml"
                xml_path.write_text(xml, encoding="utf-8")
                base["xml_path"] = str(xml_path)
                try:
                    if "<!DOCTYPE" in xml or "<!ENTITY" in xml:
                        raise ValueError("nonstandard JUnit declarations")
                    document = ElementTree.fromstring(xml)
                    suites = list(document.iter("testsuite"))
                    for suite in suites:
                        for name in junit_counts:
                            junit_counts[name] += int(suite.get(name, "0"))
                    xml_valid = bool(suites)
                except (ValueError, ElementTree.ParseError):
                    pass
            result.pop("phase", None)
            base.update(result)
            base["xml_valid"] = xml_valid
            base["junit_counts"] = junit_counts
            base["status"] = {0: "pass", 1: "fail", 2: "collection_error", 3: "candidate_error",
                              4: "usage_error", 5: "no_tests"}.get(base["exit_code"], "candidate_error")
            base["clean_pass"] = bool(base["exit_code"] == 0 and xml_valid
                                      and not junit_counts["failures"] and not junit_counts["errors"]
                                      and not base["failed_tests"] and not base["runner_error"])
            if base["exit_code"] == 0 and not base["clean_pass"]:
                base["status"] = "candidate_error"
        return base
    except (IsolationUnavailable, OSError) as exc:
        base.update(status="infrastructure_error", valid=False, infrastructure_failure=True,
                    clean_pass=None, error=str(exc), output="")
        return base
