# Depot-0: offline build and qualification

25 December 2026. **Zero live LLM runs; zero paid inference.**

Depot-0 is implemented as a separate, single-decision pilot. It does not require
building the full depot. The intended comparison is exactly four fixed
problems, two arms and five fresh repetitions: 40 runs. A separate four-run
pricing plan is prepared, but neither plan is approved for paid execution.

## What is built

- Two hidden worlds: a finite-mixture queue and monthly maintenance accumulation.
- Four frozen evidence packets. Within each matched pair, only the `records`
  field changes. Questions, procedures, targets, costs, resources, planning
  requests and choices are byte-equivalent after excluding records. Public
  packets contain no condition ID, modeling instruction or reference answer.
- Constitution version 1, unchanged. It is the only system-instruction addition
  in the treatment arm. The control may build and use models too.
- A manager-decision controller with optional Python execution, six generation
  turns and four code calls maximum. Tool limits are stated to both arms.
- A qualified local Linux code worker, with no Docker dependency.
- Final-action scoring, retained failures/fallbacks, token/cost accounting and
  frozen plans for the four pricing runs and the subsequent 40-run pilot.
- A behavior-coding guide for reviewing visible artifacts without demanding a
  preferred formalism or private reasoning.

## Checked business decisions

These are evaluator reference costs, not agent results. Costs are expected over
all four hidden queue scenarios, or calculated over the twelve-month maintenance
horizon. The optimum is over the two authorized alternatives only.

| Manager question / records | Choice 1 | Cost | Choice 2 | Cost | Best available |
|---|---|---:|---|---:|---|
| Second technician / dispersed work | Keep one | 0 | Add second | 24 | Keep one |
| Second technician / clustered arrivals | Keep one | 96.875 | Add second | 29 | Add second |
| Defer maintenance / work simply waits | Retain plan | 288 | Defer quarter | 235.1 | Defer |
| Defer maintenance / additional corrective work | Retain plan | 288.15 | Defer quarter | 375.5310 | Retain |

Both staffing conditions have eight one-hour jobs and twelve technician-hours.
The agent sees past records and expected workload, not the coming shift's exact
arrivals or hidden scenario probabilities. Both maintenance conditions have the
same opening register, scheduled work, purchased capacity and cost schedule.
Only historical records reveal the relation between open work and new corrective
work. Some relations are deliberately clean in this smallest test.

Queue references run native PythonPDEVS and agree with an independent calendar
calculation on every scenario/action. Maintenance trajectories agree with a
separate recurrence. Maximum reference discrepancy is below 6e-14. Removing the
5% progression gate remains in effect; there is no minimum improvement gate.

These contrasts establish that the records can change the economically preferred
action. They do **not** establish that simulation is necessary. An adequate
analytical or direct answer is a success and remains part of the interpretation.

## The generated-code boundary

The worker uses bubblewrap user/mount/PID isolation and a default-deny seccomp
filter before submitted code executes. It receives only the public packet, the
submitted source and that run's own bounded text artifacts. The repository,
hidden world, evaluator, host home and credentials are absent. Host environment
and descriptors are cleared. Socket, process-creation and exec calls are denied.

Network namespaces are unavailable here; network access is blocked by the
syscall filter instead. This distinction is documented. The boundary has been
functionally tested, including direct socket syscalls, rather than inferred from
an AST scanner or temporary working directory. It is not a formal security proof
or a general multitenant execution service.

Per call: 3 CPU seconds, 6 wall seconds, 256 MiB address space, bounded output,
files and tmpfs. A run may preserve up to 16 flat text files totaling 128 KiB across
its calls. Separate runs cannot see each other's files. Missing isolation halts
the batch; it never falls back to unrestricted host execution.

The agent tool offers Python 3.13's standard library only. The hidden reference
uses PythonPDEVS; an agent's ordinary queue code is not automatically described
as a DEVS model. This runtime distinction is explicit and identical across arms.

## Offline qualification actually performed

**53 tests pass**, including matched-packet/leakage tests, independent references,
final-only scoring, controller budgets/deadlines, isolation/resource limits and
provider reservation/uncertain-submission handling. No test makes a network
request to a language model; billing-path tests use a fake backend.

Eight scripted end-to-end checks—four packets through each arm's instruction
path—completed. A supplied calculation read only the public packet inside the
worker, estimated from records, wrote an artifact and returned a final decision.
All eight selected the best available action in their fixture. These are plumbing
checks with a supplied script, **not eight LLM runs, eight learned models or a
constitution comparison**. Behavior fields remain uncoded pending real outputs.

Invalid decisions and simulated provider failures retain a declared fallback
cost and failure status. An optimal fallback never counts as a valid success.
An uncertain submitted call stays in the ledger with reserved charges; a budget
refusal before any submission is identified separately as unstarted. Late
responses remain archived but are not accepted as timely decisions.

All seven final qualification checks passed: matched pairs, independent
references, worker isolation, scripted pipeline, failure retention, unchanged
packets and unchanged source hashes.

## What remains before pricing

The four-trial plan uses constitution on P104/P217 and control on P308/P429,
with randomized execution order. This balances two runs per arm but cannot
estimate an arm effect; those four trials are excluded from the main 40.
The prepared continuity configuration is `gpt-5.4-2026-03-05`, high reasoning,
32,768 maximum output tokens per generation. This is not a claim that the model
is the newest or that its availability/current prices have been verified.

A run is one business decision and may use several LLM generations: four pricing
runs allow at most 24 generations; 40 pilot runs allow at most 240. The $20 pricing
cap is proposed, not a price estimate or permission to spend. The launcher must
have an explicitly approved exact-plan hash, verified prices, a configured API
key and a fresh worker preflight before it creates a live provider. It does not
automatically progress from pricing to 40 runs.

**The environment currently has no OPENAI_API_KEY.** No old chat credential was
used. Approval templates remain `approved:false`, with prices unset. The next
step is approval/configuration for the four pricing trials, followed by observed
cost/time/failure reporting and a separate decision on the40-run batch.

## Files and reproduction

- `docs/DEPOT0_PROTOCOL.md`: comparison, measures, budgets and interpretation.
- `docs/DEPOT0_BEHAVIOR_CODING.md`: artifact-based model/method coding.
- `docs/DEPOT0_CODE_WORKER.md`: exact isolation profile and limitations.
- `studies/depot0/`: worlds, packets, scorer, controller, worker and runner.
- `results/depot0/offline-002/Depot0_Evidence_Packets.zip`: four public packets only.
- `results/depot0/offline-002/summary.json`: machine-readable qualification.
- `results/depot0/offline-002/pricing-plan/`: frozen four-run plan and unapproved template.
- `results/depot0/offline-002/pilot-plan/`: separate unapproved 40-run plan.

```bash
python -m studies.depot0.qualify --out results/depot0/new-local-check
python -m unittest tests.test_depot0_worlds tests.test_depot0_packets \
  tests.test_depot0_controller tests.test_depot0_sandbox \
  tests.test_depot0_live_guards tests.experiment_design_ed1.test_provider -v
```

Use the research Python environment with PythonPDEVS for the evaluator; the
isolated worker additionally requires the Linux runtime documented in its guide.

`offline-001` is retained as an earlier engineering check. `offline-002` adds
explicit resource-limit documentation in the common agent instructions and a
batch stop when isolation becomes unavailable. The worlds, packet bytes and
reference decisions are unchanged. Neither check contains live observations.
The final plan hashes identify the exact source version for the pricing request.

Packet freeze SHA-256: `7f2cb3e8d53d9e00fdcfab359bfbc5e41fe29c52a009d3af42c32f44619dec39`

Constitution text SHA-256: `0cee878a1a2f8557200551fb899910ee4b4ff2dc0fab01337bd2608a9d29431b`

Pricing plan SHA-256: `bb3209ce1933d76cc5c22e92dd2032c8cc22f7481a6272517625710f73d758ba`
