# Run B2 from Windows and VS Code

The controller, OpenAI requests and result files run in native Windows Python.
Generated model code runs in a restricted Linux container through Docker Desktop.
You work in VS Code's PowerShell terminal; no Ubuntu terminal or Linux checkout
is required. Docker Desktop itself uses virtualization (for example its WSL 2
backend); this is not an all-native Windows candidate sandbox.

This support covers the B2 construction experiment. Historical experiment
scripts elsewhere in the repository have not all been ported.

## Install once

Install Git for Windows, Python **3.12** with the `py` launcher, VS Code, and
[Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/).
Start Docker Desktop and select **Linux containers**. Follow Docker's Windows
and virtualization requirements if its engine does not start.

Open a PowerShell terminal in VS Code:

```powershell
git clone --branch research/model-build-b2 https://github.com/dioufseck-rgb/anticipatory-agents.git
cd anticipatory-agents
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_b2_windows.ps1 -Mode Setup
```

For an existing checkout, save your local work, switch to `research/model-build-b2`
and pull its latest changes instead of cloning again. Run the launcher from the
repository directory. `-ExecutionPolicy Bypass` applies to this launched PowerShell
process; it does not change your system execution policy. Managed computers may
still enforce their organization's policy.

Setup creates `.venv`, installs the pinned requirements, builds the container,
and runs the offline preflight. It needs internet access to install packages and
obtain the base image, but **makes no OpenAI API calls**. There is no need to
activate the virtual environment. In VS Code, use **Python: Select Interpreter**
and select `.venv\Scripts\python.exe`.

## Verify without a key

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_b2_windows.ps1 -Mode Test
```

This runs the host tests and then an actual Docker preflight: all nine public
reference checks, 862 held-out reference queries, read-only files/root, no
outbound connectivity in the probe, and no forwarded credential environment.
Some Linux bubblewrap-specific lifecycle tests are skipped on Windows; successful
host tests alone do not establish that Docker works. The separate preflight must
also pass. It prints the exact image ID and `api_calls: 0`.

## Run the live construction pilot

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_b2_windows.ps1 -Mode Run
```

After a public-reference runtime check, the controller asks for your API key in a
hidden prompt if `OPENAI_API_KEY` is not already set. Paste it there, not into a
PowerShell command or a source file. The key is held in the Python controller's
process environment, is not forwarded to candidates, and is not written to the
run records. An unavailable hidden terminal causes the prompt to fail rather
than echo the key.

This command **makes paid API calls**: three independent builders, at most three
attempts each, maximum nine calls. It retains the existing model, medium reasoning,
8,192-token output cap, public feedback and hidden validation protocol. Streaming
is enabled. A provider failure stops collection without an automatic retry.

Results go to `runs/b2/windows-YYYYMMDD-HHMMSS/`. To choose a name:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_b2_windows.ps1 -Mode Run -Output runs/b2/windows-pilot-001
```

Existing output directories are rejected to preserve earlier evidence. `status.json`
records completion or interruption; `freeze.json` records the configuration,
source hashes and immutable Docker image ID. Each `rep-*` directory contains the
attempts, public assessment, frozen source and any hidden assessment. Keep raw
live records private until publication review. Native-call and behavioral checks
do not replace mechanistic source review.

## Direct commands and troubleshooting

The launcher wraps these commands; use them individually if helpful:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r studies/model_build/requirements.txt
docker build -f studies/workshop_b2/Dockerfile -t situated-build-b2:local .
.\.venv\Scripts\python.exe -m studies.workshop_b2.preflight --runtime docker
.\.venv\Scripts\python.exe -m studies.workshop_b2.build --runtime docker --output runs/b2/windows-manual-001 --stream --stop-on-provider-error --prompt-key
```

- If `py -3.12` is missing, install Python 3.12 and its Windows launcher.
- If Docker cannot connect, start Docker Desktop. `docker info --format '{{.OSType}}'`
  must print `linux`. The runner will not fall back to executing generated code
  on your Windows host.
- If the image is missing or worker code changes, rerun Setup to rebuild it.
- If a bind mount is denied, allow Docker access to the checkout's local drive.
  Prefer a local folder to a network share. Spaces and commas in local paths are
  supported by the mount encoding and exercised by preflight.
- A subsequent API 503 remains a provider/transport failure. Moving to Windows
  changes the network route; it does not establish that this will fix the prior
  failures. Keep that run and start a separately named run when retrying.

## Isolation, reproducibility and test scope

Only the candidate source file is mounted, read-only. The container has no external
network, a read-only root, dropped capabilities, no privilege escalation, a
non-root user, a temporary workspace, memory/CPU/process limits, and a worker CPU
limit. The Docker socket, repository, evaluator and API credentials are not mounted
or forwarded. Timed-out containers receive forced cleanup. The build-context
allowlist includes only the pinned PythonPDEVS wheel, worker and Dockerfile.

Linux retains the existing bubblewrap/seccomp backend. Windows defaults to Docker;
`--runtime docker` makes that choice explicit. Docker isolation differs from the
bubblewrap boundary, and container startup contributes to construction latency.
Do not pool timings across backends without labeling them. The container uses the
same pinned PythonPDEVS wheel (its SHA-256 is checked during build); the resolved
image ID and execution backend are frozen per run. The base-image tag may change
between builds, so image IDs can differ.

CI runs native Windows imports, reference/oracle tests and PowerShell syntax
checks, plus full Docker qualification and offline build lifecycle tests on Linux.
This combination is not an end-to-end Docker Desktop test on a physical Windows
machine. The local preflight supplies that final check on your machine.
