"""Isolated prediction batches; no unsandboxed live-code fallback."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time
import uuid


class Predictor:
    def __init__(self, source, *, image=None, trusted_fixture=False, timeout=30):
        self.source = Path(source).resolve()
        self.image = image
        self.trusted_fixture = trusted_fixture
        self.timeout = timeout
        if trusted_fixture and self.source != Path(__file__).with_name("reference.py").resolve():
            raise ValueError("local execution is restricted to the checked-in reference")
        if not trusted_fixture and not image:
            raise ValueError("generated models require a verified isolated runtime")

    def batch(self, requests):
        started = time.perf_counter()
        name = "build-b1-" + uuid.uuid4().hex
        seccomp_fd = None
        bubblewrap = bool(self.image and self.image.startswith("bwrap:"))
        if self.trusted_fixture:
            command = [sys.executable, "-I", str(Path(__file__).with_name("worker.py")), str(self.source)]
            env = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT")}
        elif bubblewrap:
            from .isolation import command as isolated_command
            command, seccomp_fd = isolated_command(self.source, Path(__file__).with_name("worker.py").resolve())
            env = {"PATH": "/usr/bin:/bin"}
        else:
            command = ["docker", "run", "--name", name, "--rm", "-i", "--network", "none",
                       "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                       "--memory", "256m", "--cpus", "1", "--pids-limit", "32", "--user", "65534:65534",
                       "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m", "--workdir", "/tmp",
                       "--mount", "type=bind,src="+str(self.source)+",dst=/candidate/model.py,readonly",
                       self.image, "python", "-I", "/app/worker.py", "/candidate/model.py"]
            env = None  # Docker CLI needs its host config; no -e or credential mount enters container.
        try:
            proc = subprocess.run(command, input=json.dumps({"requests": requests}), capture_output=True,
                                  text=True, timeout=self.timeout, env=env,
                                  pass_fds=() if seccomp_fd is None else (seccomp_fd,))
            if proc.returncode != 0 or len(proc.stdout) > 2_000_000:
                raise ValueError("prediction process failed or exceeded output limit")
            result = json.loads(proc.stdout)
            if not result.get("ok"):
                raise ValueError("candidate prediction failed: " + str(result.get("error_type")))
            if len(result["traces"]) != len(requests):
                raise ValueError("prediction batch length mismatch")
            return result["traces"], {"wall_seconds": time.perf_counter()-started,
                                      "worker_seconds": result["worker_seconds"],
                                      "simulation_calls": sum(result["simulation_calls"])}
        finally:
            if seccomp_fd is not None:
                os.close(seccomp_fd)
            if not self.trusted_fixture and not bubblewrap:
                subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10)


def image_id(name):
    proc = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", name],
                          check=True, capture_output=True, text=True, timeout=20)
    identity = proc.stdout.strip()
    if not identity.startswith("sha256:"):
        raise ValueError("Docker image identity unavailable")
    return identity
