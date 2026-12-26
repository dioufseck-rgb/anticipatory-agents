# Depot-0 generated-code worker

25 December 2026. Implemented and functionally qualified locally; no paid calls.

Depot-0 can run an agent's own Python using OS isolation. It does not rely on
AST filtering, a temporary directory or a timeout as its security boundary.
There is no Docker dependency and no third-party execution service.

## Boundary

The host starts bubblewrap with new user, mount, PID, IPC, UTS and available
cgroup namespaces. Only a minimal read-only system Python runtime, the trusted
bootstrap and a temporary input directory are visible. The input contains the
public packet, the submitted source, fixed limits and that decision session's
own previously saved text artifacts. Repository and evaluator directories are
never mounted. `/proc`, the host home directory and host credentials are absent.
Inherited environment and file descriptors are cleared. The only supplied
environment values are fixed worker settings; bubblewrap also sets `PWD`.

The environment does not permit bubblewrap's network-namespace setup. The worker
therefore explicitly shares the network namespace **but cannot create sockets**:
before generated code executes, the bootstrap installs a libseccomp default-deny
syscall filter. Its allowlist excludes socket/socketpair, connect, fork, clone,
exec, mount, namespace changes, process inspection, BPF and io_uring calls.
Generated code cannot create subprocesses or threads. The filter is a kernel
restriction and applies to direct `ctypes` system calls, not merely Python APIs.
Capabilities are dropped and further user namespaces disabled. The root and
device filesystems are read-only; writable work and temporary storage are capped
private tmpfs mounts.

The qualified runtime is bubblewrap 0.12.0 on x86-64 Linux with system Python
3.13 and libseccomp. Platform checks and bootstrap/filter failures fail closed.
This initial tool exposes the **Python standard library only**: `heapq`, `math`,
`random`, `statistics`, `json`, files and ordinary Python code. It does not expose
NumPy, network installation or PythonPDEVS to the agent. The hidden reference
world may still use PythonPDEVS outside this worker. Agent code must not be
described as DEVS merely because it simulates a queue with ordinary Python.

## Limits and persistence

| Resource | Default per code call |
|---|---:|
| CPU | 3 seconds, hard OS limit |
| Wall time | 6 seconds, host monitor kills process group |
| Address space | 256 MiB, hard OS limit |
| Submitted source | 64 KiB worker cap; controller may set a lower cap |
| Packet | 192 KiB |
| Captured text per stdout/stderr log | 32 KiB |
| Raw process output | 512 KiB, host monitor bound |
| Individual file | 64 KiB, hard OS limit |
| Persisted text artifacts | 128 KiB total, at most 16 files |
| Writable work filesystem | 8 MiB tmpfs |
| Temporary filesystem | 2 MiB tmpfs |
| Open descriptors | 48 |
| Core dumps | Disabled |

Each code call gets a fresh jail. The host restores only validated flat UTF-8
artifacts from the same session into `/work`. Names cannot be paths, reserved
`packet.json` cannot be restored as an artifact, and byte counts and SHA-256
hashes are verified. `/work/packet.json` is a separate read-only mount.
Other sessions see neither those files nor their outputs. A context manager
clears the in-memory artifact map on exit.

The bootstrap's artifact receipt is **untrusted output**, not a security
attestation: generated Python can affect its own in-process state and can print
arbitrary text. The host bounds and validates that output before restoration.
The input source hash is computed by the host, separately from the receipt.
The tool makes no claim that an agent-created artifact is accurate or was used
as described; those are research audit questions. Failed or incomplete receipts
remain failures. Security does not depend on accepting an agent's declaration
that its code was safe.

## API

```python
from studies.depot0.sandbox import CodeSession, preflight

assert preflight()['passed']
with CodeSession(public_packet) as worker:
    result = worker.run("import json; print(json.load(open('packet.json')).keys())")
```

`run` and `execute` are aliases. Results include status, bounded stdout/stderr,
artifact texts/hashes, source and packet hashes, elapsed time and worker-profile
identifier. No evaluator score is accepted or returned. The controller limits
each decision to four code calls; code failures consume that allowance.

## Qualification and limits of the claim

Twelve tests pass locally. They cover:

- Positive standard-library calculation and packet access.
- Read-only packet, root and device mounts.
- Harmless host file/environment canaries absent from the jail.
- Files persisting within one session and absent from another.
- Socket, raw `ctypes` socket syscall, fork and exec denied.
- Hard resource limits cannot be raised by generated code.
- CPU, wall, memory, raw-output and file/artifact bounds.
- Missing worker dependencies fail closed rather than using ordinary host Python.

`preflight()` repeats positive-computation and key isolation checks for a fresh
run. It is a deployment qualification, not a formal proof against hostile-code
attacks or kernel/runtime vulnerabilities. The current experiment assumes a
trusted host kernel, bubblewrap, libseccomp and Python runtime. We do not claim a
general multitenant service, Windows portability, arbitrary native extensions,
parallel code execution or persistence across separate agent decisions.

Run the tests with the repository's research environment:

```bash
python -m unittest tests.test_depot0_sandbox -v
```
