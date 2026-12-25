# Situated-agent architecture

Phase A implementation for the [research roadmap](../../docs/SITUATED_RESEARCH_PLAN.md).
The supplied B2/ED1/L1 components remain available unchanged. This package adds
explicit interfaces, a computed selector, native decision-clock semantics and
offline qualification. It does not yet implement live model maintenance.

## Components

| File | Responsibility |
|---|---|
| `contracts.py` | Versioned model, report, prediction, experiment, decision and trace contracts |
| `adapters.py` | Native B2 model copies, unchanged ED1 experiment queries, admitted L1 model reuse |
| `decision.py` | Fixed experiment design and selection over complete paired futures |
| `scheduler.py` | Shared report handling; idle, computation and output phases; reactive, periodic, model and rule clocks |
| `workshop_run.py` | Computed controller integrated into the existing workshop episode driver |
| `replay.py` | ED1 initial-input parity, L1 admission and optional archived-query replay |
| `clock_case.py` | Small coupled DEVS timing world and supplied one-transition readiness model |
| `clock_oracle.py` | Independent algebraic check, kept outside the controller |
| `clock_experiment.py` | Predeclared offline timing sweep, tuning and evidence retention |
| `workshop_world.py` | Native coupled-workshop world, selective reports and versioned action admission |
| `workshop_clock.py` | Running-clock integration, known-state projection and inspection uncertainty barriers |
| `workshop_clock_audit.py` | Independent physical, information-timing, cost and legacy-equivalence checks |
| `workshop_clock_experiment.py` | Workshop timing probe with separate tuning cases and per-assignment evidence checkpoints |

The computed selector uses a supplied continuation rule, not exact optimal
continuation. Every requested root must have the same full set of completed
planning futures. It either ranks that complete set or explicitly rejects/falls
back on incomplete evidence. The workshop engineering runner uses strict mode.

The scheduler sends versioned **proposals**. The world admits them against its
current observations and physical legality. Parallel DEVS output precedes
confluent transitions; mapping a simultaneous report cannot retroactively
retract an already-emitted output. See the exact boundary in the
[formal specification](../../docs/AGENT_DEVS_SPEC.md).

## Run offline

Python 3.12, the repository's vendored PythonPDEVS wheel and `jsonschema` are
sufficient for the new offline runners. The command below also installs the
OpenAI SDK needed by parts of the historical test suite; installing it makes
no API call. From the repository root:

```bash
python -m pip install studies/model_build/vendor/pypdevs-2.4.2-py3-none-any.whl jsonschema pytest openai
python -m pytest --import-mode=importlib tests/workshop_b2 tests/workshop_b2_use tests/experiment_design_ed1 tests/model_lifetime_l1 tests/situated_agent -q
python -m studies.situated_agent.replay --out results/architecture/parity-local.json
python -m studies.situated_agent.workshop_run --out results/architecture/workshop-local
python -m studies.situated_agent.clock_experiment --out results/architecture/clock-local
python -m studies.situated_agent.workshop_clock_experiment --out results/architecture/workshop-clock-local
python scripts/audit_workshop_clock_archive.py results/architecture/workshop-clock-local
```

The same `python -m` commands run in Windows PowerShell; Docker and an API key
are not required. Run in the project's activated virtual environment. Use fresh
output directories: the experiment runners refuse to overwrite earlier runs.

To additionally replay the private retained L1 query journals, supply
`--l1-run runs/l1/live-001` to `replay`. A public checkout without those journals
can still run admission, initial-query parity and all new offline experiments.
The ED1 initial-state checks are not a replay of every historical live query.

## Scope

The clock experiment is a scheduler qualification. A supplied simple alarm is
expected to match the model timer on its one-job mechanism. It is not workshop
E3, a fresh LLM build, a latency calibration, or a lifetime break-even result.
The original `workshop_run` bridge retains its historical event-driven clock.
The separate `workshop_clock` system connects the full workshop to the running
scheduler. Its primary probe uses the same supplied priority rule for every
clock policy; four small computed-selector diagnostics are reported separately.
The world evolves during every declared deliberation interval. Deterministic
projections stop at unresolved inspection results until their reports arrive.
Neither probe establishes the value of live LLM construction or repair.

The [claims table](../../docs/CLAIMS.md) and
[clock protocol](../../docs/C2_CLOCK_PROTOCOL.md) separate these checks from
the later experiments on mapping, evaluation, repair and construction.
The [workshop protocol](../../docs/C2_WORKSHOP_CLOCK_PROTOCOL.md) and
[workshop DEVS specification](../../docs/WORKSHOP_CLOCK_SPEC.md) define the
running-clock experiment, its strong simple-timer baseline and failure accounting.
The [retained workshop results](../../results/architecture/workshop-clock-001/REPORT.md)
cover all 1,456 assignments. The archive verifier checks their exact trace hashes,
physical evolution, costs, tuning choices and summary tables without new policy
evaluation or API calls.

## Preparing for a pending result (C2-WORKSHOP-2)

`workshop_contingent.py` lets an agent prepare one action per possible inspection
result before that result is known. `contingent_audit.py` recomputes every window,
prepared action and selection from public reports. The design is frozen in the
[protocol](../../docs/C2_WORKSHOP_CONTINGENT_PROTOCOL.md); the main run is pending.

```bash
python -m studies.situated_agent.workshop_contingent_experiment --smoke --out /tmp/c2w2-smoke
python scripts/audit_workshop_contingent_archive.py /tmp/c2w2-smoke
```
