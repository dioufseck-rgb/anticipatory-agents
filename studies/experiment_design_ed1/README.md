# ED1: experiments an anticipatory agent can request

This implementation supplies a **model-experiment interface**, not optimal action
values. The agent can compare legal next actions, condition on unresolved
inspection outcomes, choose an event or completion horizon, and allocate paired
replications. Future dispatch follows the declared `fixed_rule_v1`.

The current delivery includes an offline-qualified service, a bounded designer,
a common selector, a sequential D/F/A runner and a journaled OpenAI adapter.
The complete loop has now run live on one corrected calibration case after a
request-contract failure in the first attempt. All three corrected episodes
completed. The twelve-case live development run is complete: 35/36 episodes
completed, with one direct-arm output-cap failure. On the eleven common completed
cases, fixed simulation assistance lowered mean action regret and episode time;
adaptive design added little at substantially higher API cost. Realized-cost
improvement remains uncertain. See the [development report](../../results/ed1/live/development-001/REPORT.md),
[live calibration report](../../results/ed1/live/calibration-002/REPORT.md) and
[pre-run development freeze](../../results/ed1/live/development_freeze.json).
See [the protocol](../../ED1_EXPERIMENT_DESIGN.md) and
[the model-layer report](../../results/ed1/offline/REPORT.md) plus
[the integration report](../../results/ed1/integration/REPORT.md).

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

## Run the complete loop offline

```bash
python -m studies.experiment_design_ed1.run --out runs/ed1/mock --cases 3
python -m studies.experiment_design_ed1.evaluate --run runs/ed1/mock
```

Use the virtual environment's Python path shown above on Windows. The default
backend is scripted and never reads a key. The mock designer requests two
short experiments then stops; the mock selector deliberately follows the same
rule in every arm. This checks orchestration, not LLM competence or efficiency.

The actual loop observes settled state, investigates where allowed, commits
one action, advances native DEVS to the next event, and decides again. Forced
actions are automatic in all arms. The same selector prompt, model, effort and
output cap apply to D/F/A. Only accepted, normalized experiments reach it;
designer commentary and rejected free text do not. Query IDs must match the
host's round IDs, preventing a free-text recommendation through that field.
Model-work limits are shared across each decision's experiments.

Each arm has a factual worksheet with the same 2000-character limit and the
last eight actual observations. The public current state remains complete.
Optional dated predictions expire on a subsequent intervention; divergence
after a changed action is not scored as a world-model failure.

The separate `evaluate` command computes optimal-continuation action regret
after execution. Its files are private evaluator artifacts, not controller
inputs. Failed/unstarted assignments remain visible; incomplete cost is not
treated as terminal cost. An action-regret sum along a realized path is distinct
from that path's realized cost and from an expected whole-policy value.

## Live calibration and accounting

Live mode is opt-in. Before using it, record an ED1-specific spending ceiling,
configure `OPENAI_API_KEY` privately, and check the current prices for the exact
configured model. Do not paste keys into prompts, commit them or place them in
the run directory. The optional SDK requirements are:

```bash
python -m pip install -r studies/experiment_design_ed1/requirements-live.txt
```

A price-quote JSON file must specify `model`, `checked_on`, and `per_million`
containing numeric `input`, `cached_input`, and `output` prices. There are no
hardcoded prices or provider/model substitutions. After recording approval,
use `--live --max-usd <approved-ceiling> --prices <quote-path> --cases 1
--case-seed 6400000` with a new `--out` directory. The quote is copied to the run
record and cannot silently change on resume. This command is not a report of a
completed live test.

Defaults remain model `gpt-5.4-2026-03-05`, low reasoning for designer and
selector, 2048/4096 output caps, 512 model transitions, three design rounds and
at most 1000 total generation submissions. The input limit is 256,000 UTF-8
bytes; oversize input fails explicitly without silently dropping evidence.

The provider reserves a conservative cost before submitting each call using
UTF-8 byte count plus 4096 framing tokens, the output cap and the recorded price
quote. It reconciles reported input/cached/output usage afterward. Missing usage
keeps its reservation. This is a local spending guard, not an API-side billing
guarantee; quote accuracy and text-token assumptions remain necessary. Mock
calls report no API tokens, rather than inventing token counts.

The journal is written before the POST; known response IDs are saved before
polling. Live calls use `background=True`, `store=True` and SDK retries disabled.
Only visible output text, usage and status are retained, never raw responses or
reasoning traces. The provider will retain stored responses subject to the
account's applicable settings. Check availability of background/stored responses
for the configured model and account during the first live calibration.

## Resume and failure behavior

Run the same command/output directory to resume. Completed or failed episodes
are not rerun. A paused episode is reconstructed deterministically from its
initial state, replaying previously paid responses from the journal. Prompts
exclude runtime timing noise so replay preserves input hashes. Model
experiments may execute again locally during reconstruction; replay does not
buy the same LLM response again. Episode wall time describes the latest attempt;
provider active time is accumulated across attempts.

- A terminal rejection or incomplete generation ends its episode without a
  new generation or fallback rule. Other independent assignments can continue.
- A known pending ID is retrieved before any new generation. GET failure leaves
  it pending. Retrieval does not create another response.
- An uncertain POST, including a transport or 5xx failure without a dependable
  response, stops new generation calls across the run. Do not delete the journal
  and try again. If a response ID is independently recovered, use
  `provider.attach_recovered_id(call_id, response_id)` and resume retrieval.
  If no ID can be recovered, this implementation cannot reconcile the charge
  automatically and the run remains paused.
- A single-writer lock protects journals. A process killed while holding it may
  leave `.writer.lock`; verify that no writer is active before removing that
  lock. Never remove request records as a substitute for recovery.
- Changed code, prompts, prices or assignments require a new run directory.
  A reused call ID with different inputs is rejected.

## Remaining research work

1. Validate the real API path with one bounded calibration case after the key,
   current quote and ED1 ceiling are available.
2. Inspect experiment choices and interpretations, then freeze fresh D/F/A
   evaluation cases and the full failure/accounting protocol.
3. Test competence and total cost; the scripted run establishes neither.
4. Replace the supplied model in subsequent construction/repair studies.
