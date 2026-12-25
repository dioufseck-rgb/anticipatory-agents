# ED1: experiments an anticipatory agent can request

This implementation supplies a **model-experiment interface**, not optimal action
values. The agent can compare legal next actions, condition on unresolved
inspection outcomes, choose an event or completion horizon, and allocate paired
replications. Future dispatch follows the declared `fixed_rule_v1`.

The current delivery is an offline-qualified service and fixed experimental
procedure. It contains no live LLM client or autonomous experiment designer.
See [the protocol](../../ED1_EXPERIMENT_DESIGN.md) and
[the offline report](../../results/ed1/offline/REPORT.md).

## Install and run

Python 3.9+; tested here on Python 3.12. Native PythonPDEVS 2.4.2, no Docker.
Run commands from the repository root. A virtual environment is recommended so
the older B2 isolated worker can find its dependencies with Python's `-I` flag.

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r studies/experiment_design_ed1/requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests/experiment_design_ed1 -v
.\.venv\Scripts\python.exe -m studies.experiment_design_ed1.qualify --out results/ed1/offline
```

Linux/macOS:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r studies/experiment_design_ed1/requirements.txt
.venv/bin/python -m unittest discover -s tests/experiment_design_ed1 -v
.venv/bin/python -m studies.experiment_design_ed1.qualify --out results/ed1/offline
```

The qualification is entirely offline. It never reads API credentials. The
broader `tests/workshop_b2` suite additionally expects the `openai` distribution
installed for its mocked builder tests; it makes no paid calls.

## Agent integration

The host owns the settled snapshot, planning seed and budget. Expose only
`submit(request)` as the agent's experiment tool. Keep one service instance for
the whole decision, so multiple experiments share the work and round limits.
Do not expose qualification functions, exact references, or the service's
private random-draw method to the agent.

```python
from studies.experiment_design_ed1.service import ExperimentService, make_request
from studies.workshop_b2.spec import fixture

session = ExperimentService(
    fixture(), planning_seed=101, work_limit=512, max_rounds=3,
    failure_probability=0.3,
)

# The LLM may supply this JSON after seeing the schema, public state and IDs.
request = make_request(
    session,
    roots=['start:A', 'start:B'],
    conditions=[{'job': 'A', 'first_inspection': 'fail'}],
    event_epochs=4,
    replications=2,
    outputs=['event_trace', 'cost', 'readiness', 'remaining_commitments'],
)
evidence = session.submit(request)

# The host passes public state + normalized requests/results to the selector.
# A real action changes the operation outside this read-only service.
# Before exposing the next decision's service:
session.invalidate()
```

Store `session.ledger` with the decision record. It includes rejected requests,
rounds, returned evidence and staleness. Historical responses already copied to
a caller cannot be retracted; the host must keep their snapshot IDs visible and
not reuse them as forecasts for a changed state.

`fixed_experiments(session, case_index=..., decision_index=...)` implements F.
It rotates the root order by the predetermined index sum and allocates one
path per root before moving to the next replication. It does not inspect
action values to allocate the budget. The adaptive designer will call the same
service, up to three rounds, and can reuse earlier results without resubmitting.

The production modules import no optimizer or calendar oracle. The separate
`qualify.py` script may access them for independent checking; its private audit
fields must never be copied into agent prompts.

## Native DEVS semantics

The executable model is the existing autonomous atomic `Workshop`. Its state
contains both machines, their commitments and the shared technician. This is
a native atomic representation of the coupled plant, not a claim of a network
of port-coupled atomic components.

`MeteredWorkshop` adds accounting and observations around the existing internal
transition function. Starts, inspections, completion, failure and rework are
still performed by native DEVS transitions. No schedule is computed outside the
engine and replayed. Each simulator invocation restores a snapshot copy with
absolute deadlines. The wrapper chooses interventions and observation times.

An action commit costs one zero-time transition; its immediate observation
barrier costs another. Advancing to the next release/completion epoch costs a
transition. Simultaneous completions are one transition and one event epoch.
The termination predicate checks the shared budget after every transition.
If only the commit credit remains, the partial branch retains that commitment
and cannot advance its clock without another credit.

This logical accounting is an explicit experimental constraint, not a measured
CPU-cost model. Report elapsed/CPU time and native invocations too. There is no
cache; repeated valid queries execute again and spend their full logical work.

## Interpretation rules

- `accrued_cost` is completed-job cost, even for unfinished paths.
- `terminal_cost` is present only when every job has completed.
- `mean_terminal_cost` and `sample_sd` are withheld unless every requested path
  for that root completed. `completed_subset_mean` is descriptive only: budget
  censoring can bias it.
- `paired_complete_replications` identifies common completed paths across all
  roots. The qualification's sample-mean selection is a numerical diagnostic,
  not an LLM decision or an optimal policy.
- Eight completed replications are eight samples, not an exhaustive analysis
  of the outcome space. One sample provides no estimate of dispersion.
- Draws are indexed by planning stream, snapshot, replication and job. Matching
  replication IDs across actions/queries indicate reused common randomness;
  they are not additional independent evidence.
- `condition_probability` is separate from the costs conditional on that
  scenario. A hypothetical failure is not an observation of the real operation.
- The continuation rule cannot see latent draws or the hypothetical condition
  ahead of an inspection. It responds to simulated results as they arrive.
- Completed jobs and observed first failures cannot be conditioned again.
  Contradictory conditions, unsupported policies, stale IDs and illegal actions
  are rejected before simulation; invalid submissions consume a design round.

## Remaining work

1. Add the bounded LLM designer and common final selector, with persistent
   response-ID recovery, token/time/cost accounting and serialized-prompt audits.
2. Record an ED1-specific spending ceiling before a live calibration.
3. Run the same sequential operation for D/F/A; expire predictions at changed
   interventions and keep failed assignments in the denominators.
4. Freeze new evaluation cases after calibration. Construction and repair
   experiments follow separately; this service uses a supplied correct model.
