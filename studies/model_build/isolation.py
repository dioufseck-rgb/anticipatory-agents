"""Linux bubblewrap + seccomp backend, with no credential-bearing mounts.

The host prohibits creating a network namespace. Instead all network socket
syscalls are denied by seccomp; all other namespaces are unshared. Runtime,
source and worker mounts are read-only; only disposable /tmp is writable.
"""
from pathlib import Path
import ctypes
import ctypes.util
import errno
import hashlib
import json
import os
import shutil
import subprocess
import sys


DENIED = ("socket", "socketpair", "connect", "bind", "listen", "accept", "accept4",
          "sendto", "sendmsg", "sendmmsg", "recvfrom", "recvmsg", "recvmmsg",
          "ptrace", "process_vm_readv", "process_vm_writev", "mount", "umount2",
          "pivot_root", "setns", "unshare", "open_by_handle_at", "bpf",
          "io_uring_setup", "io_uring_enter", "io_uring_register", "keyctl",
          "add_key", "request_key", "reboot", "kexec_load")


def filter_fd():
    library = ctypes.util.find_library("seccomp")
    if not library:
        raise RuntimeError("libseccomp is required")
    lib = ctypes.CDLL(library)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_export_bpf.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    context = lib.seccomp_init(0x7fff0000)  # SCMP_ACT_ALLOW
    if not context:
        raise RuntimeError("seccomp initialization failed")
    fd = None
    try:
        for name in DENIED:
            number = lib.seccomp_syscall_resolve_name(name.encode())
            if number >= 0 and lib.seccomp_rule_add(context, 0x50000 | errno.EPERM, number, 0) != 0:
                raise RuntimeError("seccomp rule failed")
        fd = os.memfd_create("b1-syscall-filter", 0)
        if lib.seccomp_export_bpf(context, fd) != 0:
            raise RuntimeError("seccomp export failed")
        os.lseek(fd, 0, 0)
        return fd
    except BaseException:
        if fd is not None:
            os.close(fd)
        raise
    finally:
        lib.seccomp_release(context)


def command(source, worker):
    if not shutil.which("bwrap"):
        raise RuntimeError("bubblewrap is required")
    fd = filter_fd()
    cmd = ["bwrap", "--unshare-all", "--share-net", "--die-with-parent", "--new-session",
           "--clearenv", "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "HOME", "/tmp",
           "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--setenv", "B1_LIMITS", "1"]
    roots = [Path("/usr"), Path("/lib"), Path("/lib64"), Path(os.path.abspath(sys.base_prefix)), Path(os.path.abspath(sys.prefix))]
    mounted = []
    for root in roots:
        if root.exists() and not any(root == p or p in root.parents for p in mounted):
            cmd += ["--ro-bind", str(root), str(root)]
            mounted.append(root)
    cmd += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--chdir", "/tmp",
            "--dir", "/app", "--ro-bind", str(worker), "/app/worker.py",
            "--dir", "/candidate", "--ro-bind", str(source), "/candidate/model.py",
            "--seccomp", str(fd), "--", os.path.abspath(sys.executable), "-I", "/app/worker.py", "/candidate/model.py"]
    return cmd, fd


def identity():
    version = subprocess.run(["bwrap", "--version"], check=True, capture_output=True, text=True).stdout.strip()
    details = {"backend": "bubblewrap-seccomp", "bubblewrap": version,
               "python": sys.version, "denied_syscalls": DENIED,
               "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    return "bwrap:" + hashlib.sha256(json.dumps(details, sort_keys=True).encode()).hexdigest()
