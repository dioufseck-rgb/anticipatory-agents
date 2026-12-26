"""Trusted sandbox bootstrap; mounted read-only, never given evaluator inputs.

Executed only inside the bubblewrap filesystem. This is not an in-process Python
sandbox: kernel namespaces and seccomp enforce the boundary.
"""
import base64
import contextlib
import ctypes
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import runpy
import sys
import traceback

MARKER = '\nDEPOT0_RESULT_V1:'


def lock_syscalls():
    """Default-deny Linux filter, loaded before any generated source executes."""
    lib = ctypes.CDLL('/usr/lib/x86_64-linux-gnu/libseccomp.so.2', use_errno=True)
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_rule_add.restype = ctypes.c_int
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_load.restype = ctypes.c_int
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x00050000 | errno.EPERM)
    if not ctx:
        raise RuntimeError('syscall filter unavailable')
    permitted = '''read write readv writev pread64 pwrite64 open openat close
        close_range fstat newfstatat stat lstat statx lseek access faccessat
        faccessat2 getdents64 readlink readlinkat chdir fchdir getcwd mkdir mkdirat
        unlink unlinkat rmdir rename renameat renameat2 fsync fdatasync
        ftruncate truncate umask chmod fchmod fchmodat utimensat utime futimesat
        fcntl dup dup2 dup3 brk mmap munmap mprotect mremap madvise
        rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack
        clock_gettime clock_nanosleep nanosleep gettimeofday time times
        getrusage getpid getppid gettid getuid geteuid getgid getegid getgroups
        uname sched_getaffinity sched_yield getrandom futex futex_waitv
        set_robust_list rseq arch_prctl prlimit64 getrlimit exit exit_group'''.split()
    try:
        for name in permitted:
            number = lib.seccomp_syscall_resolve_name(name.encode())
            if number < 0 or lib.seccomp_rule_add(ctx, 0x7fff0000, number, 0) != 0:
                raise RuntimeError('syscall filter construction failed')
        if lib.seccomp_load(ctx) != 0:
            raise RuntimeError('syscall filter activation failed')
    finally:
        lib.seccomp_release(ctx)


class LimitedWriter(io.StringIO):
    def __init__(self, limit):
        super().__init__()
        self.limit = limit
        self.bytes = 0

    def write(self, value):
        self.bytes += len(value.encode('utf-8', errors='replace'))
        if self.bytes > self.limit:
            raise RuntimeError('output allowance exhausted')
        return super().write(value)


def main():
    config = json.loads(Path('/input/config.json').read_text())
    resources = ((resource.RLIMIT_CPU, config['cpu_seconds']),
                 (resource.RLIMIT_AS, config['memory_bytes']),
                 (resource.RLIMIT_FSIZE, config['max_file_bytes']),
                 (resource.RLIMIT_NOFILE, 48), (resource.RLIMIT_CORE, 0))
    for kind, cap in resources:
        resource.setrlimit(kind, (cap, cap))
    prior = json.loads(Path('/input/prior.json').read_text())
    for name, text in prior.items():
        Path('/work', name).write_text(text, encoding='utf-8')
    # Compile before the filter solely to validate syntax; no generated code runs.
    source = Path('/input/source.py').read_text(encoding='utf-8')
    compiled = compile(source, '/work/submitted.py', 'exec')
    stdout = LimitedWriter(config['max_log_bytes'])
    stderr = LimitedWriter(config['max_log_bytes'])
    lock_syscalls()
    status = 'ok'
    namespace = {'__name__':'__main__','__file__':'/work/submitted.py'}
    # Explicit cwd import path permits the agent's own saved modules only.
    sys.path.insert(0, '/work')
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exec(compiled, namespace, namespace)
    except BaseException as exc:
        status = 'error'
        try:
            stderr.write(type(exc).__name__ + ': ' + str(exc) + '\n')
        except BaseException:
            pass
    artifacts = []
    used = 0
    # Flat, UTF-8 artifacts only. This receipt remains untrusted output: the host
    # revalidates every filename, byte count and hash before future restoration.
    for item in sorted(Path('/work').iterdir()):
        if item.name == 'packet.json' or item.is_symlink() or not item.is_file():
            continue
        if len(artifacts) >= config['max_files']:
            status = 'artifact_limit'
            break
        size = item.stat().st_size
        if size > config['max_file_bytes'] or used + size > config['max_artifact_bytes']:
            status = 'artifact_limit'
            break
        raw = item.read_bytes()
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError:
            continue
        artifacts.append({'name': item.name, 'text': text,
                          'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)})
        used += len(raw)
    receipt = dict(status=status, stdout=stdout.getvalue(), stderr=stderr.getvalue(),
                   artifacts=artifacts, syscall_filter='default-deny-v1')
    # Agent-written output is not trusted to attest security. The host launched
    # this fixed bootstrap and separately checks its namespace/filter profile.
    sys.__stdout__.write(MARKER + json.dumps(receipt, ensure_ascii=True) + '\n')
    sys.__stdout__.flush()


if __name__ == '__main__':
    main()
