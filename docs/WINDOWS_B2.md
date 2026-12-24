# Run B2 directly in Windows and VS Code

B2 now runs with **Python 3.12 alone**. Docker and an Ubuntu terminal are not
required. The controller makes the OpenAI requests; generated models execute in
separate native Python processes using the pinned PythonPDEVS library.

This covers the B2 construction experiment, not every historical script in the
repository. The model contract, nine public checks, held-out validation and live
call budget are unchanged.

## Setup

Install Python 3.12 with its Windows `py` launcher. Download the latest
[research branch ZIP](https://github.com/dioufseck-rgb/anticipatory-agents/archive/refs/heads/research/model-build-b2.zip),
extract it into a new folder and open that folder in VS Code. Alternatively,
update an existing Git checkout of `research/model-build-b2`.

In the PowerShell terminal, from the folder containing `scripts` and `studies`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_b2_windows.ps1 -Mode Setup
```

Setup creates `.venv`, installs pinned dependencies and runs a native preflight:
nine public reference checks, 862 held-out reference queries, and an environment
filter check. It needs internet access for dependencies but **makes no API calls**.
No virtual-environment activation or Docker installation is needed. The execution
policy option applies to this PowerShell process; it does not change system policy.

For the full offline test suite:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_b2_windows.ps1 -Mode Test
```

In VS Code, select `.venv\Scripts\python.exe` with **Python: Select Interpreter**.

## Run the pilot

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_b2_windows.ps1 -Mode Run
```

The controller prompts privately for your API key if `OPENAI_API_KEY` is not
already set. Paste it at that hidden prompt, not into a command or source file.
The key is not written to run records or passed in the worker environment.

Run mode makes paid API calls: three builders, at most three attempts each,
maximum nine calls. The current B2 settings use a **32,768-token output cap**
(including reasoning) and a **900-second SDK timeout**. The model, medium
reasoning, public feedback, hidden diagnostics, streaming and provider-failure
stopping rule remain the same. There are no automatic API retries.

Results go into a new `runs/b2/windows-YYYYMMDD-HHMMSS/` folder. To name it:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/run_b2_windows.ps1 -Mode Run -Output runs/b2/windows-pilot-001
```

Existing output directories are rejected. `status.json` records completion or
interruption; `freeze.json` records configuration, source hashes and runtime
identity. Each `rep-*` directory holds attempts, assessments and frozen models.
Keep raw live records private until publication review. Behavioral admission
still requires a separate mechanistic source review before research claims.

## What native execution means

Native mode runs generated code with your Windows user's filesystem and network
permissions. **It is not a security sandbox.** A temporary working directory,
filtered environment, Python isolated import mode, and a 35-second worker timeout
reduce accidental interference but do not prevent host access. Windows workers
have no Unix CPU or memory limits. A worker timeout does not guarantee termination
of any descendant processes that generated code might spawn.

The runtime is recorded as `native` with `candidate_sandboxed: false`; the preflight
reports isolation as `not_provided`, not as a passed security test. Timing results
must identify the backend; native, Docker and bubblewrap timings are not directly
interchangeable. CI exercises native Windows Setup and Test, native Linux, and
the optional Docker path without live API calls.

Docker remains available for stronger isolation. If you choose it, install and
start Docker Desktop with Linux containers, then add `-Runtime docker` to each
Setup, Test or Run command. The native default never invokes Docker. Linux's
`--runtime auto` continues to select bubblewrap; native mode is explicit there.

## Direct commands

These are equivalent to the launcher:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r studies/model_build/requirements.txt
.\.venv\Scripts\python.exe -m studies.workshop_b2.preflight --runtime native
.\.venv\Scripts\python.exe -m studies.workshop_b2.build --runtime native --output runs/b2/windows-manual-001 --stream --stop-on-provider-error --prompt-key
```

If `py -3.12` is missing, install Python 3.12 with the launcher. If you still see a
Docker error while using the default commands, you have an older ZIP or script;
download the current branch again. A later API 503 remains a provider/transport
failure: retain that run and use a new output directory for a retry.
