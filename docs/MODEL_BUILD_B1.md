# B1: can construction repay its cost?

Implementation date: 23 December 2026. Status: **live development pilot completed**:
three builds, 144 episodes, 538 API calls. See the
[audited live report](../results/model_build_b1/live/B1_Pilot_Report.md) and
[post-freeze source review](MODEL_BUILD_B1_SOURCE_REVIEW.md). All three predictors
passed numerical checks; two precomputed the schedule before native DEVS replay.
Use was faster, but construction made aggregate time 5.1% longer; one build paid
back by case 11. The pre-collection version of this protocol is retained verbatim
in the records archive. The checked-in smoke results use an explicitly
omniscient scripted fixture and a supplied reference model. They verify the
harness, not the research hypothesis. B1 is separate from the prior Use protocol
and its failed 10% numerical-headroom gate.

## Question and comparison

Can an LLM construct a predictive instrument from a public mechanism description,
validate it, and reuse it across decisions with lower total computation time and
no increase in operational cost relative to direct LLM reasoning?

| Arm | What the actor receives | Construction charged |
|---|---|---|
| Worksheet | Rules, typed current state, legal actions, persistent numerical notes | None |
| Built model | Same plus costs derived from its frozen LLM-built PythonPDEVS predictor | Every build attempt and public check |
| Reference model | Same plus costs from the independently checked native PythonPDEVS reference | None; this is a supplied-model ceiling |
| Dispatch rule | Highest weight/duration among released jobs, otherwise wait | None; supplied, not learned |

Every LLM arm uses a fresh call at each decision, including forced actions, with
the same actor model/reasoning/output budget. Worksheet content survives within
an episode, then resets. The built artifact persists across the whole workload.
The builder and actor are separate contexts of the same configured general
model. The actor does not inherit hidden builder reasoning or source text.
Construction is prompted; recognizing when to build remains outside this study.

## Small operational case

Four jobs, one worker, known deterministic releases and durations, weighted
tardiness, no preemption, no setup times, and stable mechanisms. Choices are
start an available job or wait to the next release. Choose again at completion
or that release. Starting a job commits the worker through its completion.
Future releases can make waiting valuable. All generated cases are retained;
there is no screening for cases that favor anticipation or construction.

The generator draws release in 0..8 (first job at 0), duration in 0.5..3.5,
due = release + duration + an integer in 0..7, and weight from {1,2,5,10}.
There are three independent builder contexts, each followed by twelve fresh
generated cases, paired across all four arms. Arm order is seeded and shuffled
within each case. The case is the paired operational unit; the independent
construction replicate is the unit for construction reliability. These are not
hundreds of independent observations just because each case has many decisions.

## Construction and information boundary

The builder receives only `public_contract.md`, public checks and their feedback.
It gets no evaluator implementation, hidden seeds, evaluation jobs, cost tables,
reference model, prior experiment code, or file/search tools. It returns a Python
module implementing `simulate(request)`. A fresh context gets up to three attempts.
A provider failure ends that construction attempt sequence without a retry.

Public checks cover release waiting, contention, nonzero origin, subsets, one
job and repeated calls. All failed attempts remain recorded. On public admission
the exact source is hashed and frozen. Hidden diagnostic checks then compare
96 held-out fixed-order traces against an independent formula. They do not
select, repair, reject or replace the frozen artifact, and their results are
never exposed to builder or actor. Hidden tests measure generalization beyond
construction checks, not real-world adequacy.

Generated code executes only in a network-disabled, read-only Docker container
with no host repository, secrets or evaluator mounts. It sees only its source,
worker, PythonPDEVS and JSON requests. Resource and wall-time limits apply.
The image ID is recorded, and every prediction must call the native simulator.
This instrumentation plus behavioral checks is not a proof that an arbitrary
program implements DEVS faithfully: publication requires source review of each
accepted generated model. A dummy simulator call with formula-derived results
violates the contract even if the engineering detector cannot prove that violation.
No unsafe local fallback is used for generated source.

## Dynamics, search, norm and physical execution

The generated model predicts completion trajectories for supplied fixed orders.
It does not select actions or calculate costs. A common exhaustive planner
enumerates remaining orders and the continuations after waiting. A shared norm
scores weighted tardiness. The actor receives the resulting next-action costs.
Thus this tests construction of a dynamics predictor within supplied planning
scaffolding, not autonomous invention of the planner or objective.

The physical environment runs the native reference PythonPDEVS model. The
independent analytical evaluator computes exact regret only after commitment;
its values never enter actor packets. Models restart only at idle decision
boundaries, when no work is in flight. Hot-state migration is not tested.
The same stated mechanisms define predictor and world; structural change,
noisy reports, model discovery from data and real-world transfer are excluded.

## DEVS specification of the reference

The scheduling atomic model has no input ports and one completion output port.
State is `(index, operational_time, phase, start)`, with phase waiting or busy.
While waiting, `ta = max(0, release[index] - operational_time)`; the internal
transition advances to the release if necessary and enters busy. While busy,
`ta = duration[index]`; output emits the completion record before the internal
transition advances time/index and returns to waiting. At exhaustion, `ta=inf`.
There are at most two internal transitions per job, so zero-time waiting phases
cannot create an infinite loop. Positive durations enforce non-preemptive work.
`outputFnc` is pure. There are no external or confluent transitions on this
autonomous source. The passive sink has `ta=inf`; external transitions append
completion bags. An explicit coupled-model port connects source and sink.

Each simulator starts at elapsed time zero; `request.now` supplies the absolute
operational origin. Only integer and half-minute values are used in B1, avoiding
rounding-sensitive ties. Waiting in the physical world is a separate one-event
native atomic model. Simulations terminate by public conditions after collection.
Parallel DEVS is selected explicitly with `setClassicDEVS(False)`.

Pinned engine: PythonPDEVS 2.4.2, ssm-lab fork commit
`20c0a6d0f209638fac20a95df88e9925da9626cd`. Bundled wheel SHA-256:
`d11e66034f2bf278ebee7fae2297b7e87c706cbd50493bb2b0195701fb9479cb`.
Upstream license and notice are retained. Its runtime is not a home-grown DEVS loop.

## Measurement and failures

Primary descriptive outcomes: public build-admission rate; hidden trace accuracy;
realized cost and regret; total construction-plus-use wall time; inference tokens;
invalid decisions; query failures; first and sustained break-even workloads.
Break-even requires an admitted build, cumulative time no greater than worksheet,
and cumulative operational cost no greater than worksheet. A crossing can reverse,
so the first crossing and sustained crossing through the observed workload are
reported separately. No crossing is reported as null, not extrapolated.

Construction time includes all API attempts and public checks. Use time includes
order enumeration, container startup, simulator execution, cost evaluation and
the actor API call. Exact evaluation, physical execution, hidden diagnostic
checks and result serialization are research overhead and excluded from that
decision clock; the full run elapsed time is separately reported. Public-check
costs are paid; evaluator-only diagnostic costs are not a deployable prerequisite.
Docker image provisioning is a shared infrastructure cost outside both arms.

API tokens and provider latency are recorded per request and phase. Dollar cost
is null unless an explicit `price_per_million` table is frozen in the config;
unknown provider-failure charges are not imputed. No automatic retry. The hard
call limit is 900, above the 873 maximum planned calls (three builds with three
attempts plus three LLM arms × 36 cases × at most eight decisions).

Failed builds remain in their assigned arm: the actor receives no predictions
and continues with its worksheet. Failed model queries likewise remove the aid
for that decision without repairing the model. An invalid/missing actor commit
executes the supplied dispatch rule and remains an invalid decision, never an
optimal successful commit. Unfinished infrastructure runs retain a status file
and raw completed records; they are not reported as complete samples.

Deliberation does not advance operational time in B1: this isolates computational
amortization. Charging real-time deliberation against closing windows is a later
experiment. Completion speed here cannot establish operational superiority under
latency-sensitive dynamics or general intelligence.

## Run and reproduce

From repository root:

```bash
python3 -m venv .venv-b1
.venv-b1/bin/python -m pip install -r studies/model_build/requirements.txt
.venv-b1/bin/python -m unittest discover -s tests/model_build -v
.venv-b1/bin/python -m studies.model_build smoke --output runs/b1/smoke-new
.venv-b1/bin/python -m studies.model_build verify --output runs/b1/smoke-new

docker build -t situated-build-b1:local studies/model_build
# Set OPENAI_API_KEY privately in the shell; never include it in source or chat.
.venv-b1/bin/python -m studies.model_build live --output runs/b1/pilot-001
.venv-b1/bin/python -m studies.model_build verify --output runs/b1/pilot-001
```

The output directory must be new. Freeze snapshots contain actual dependency
bytes and hashes, config, image identity, engine and SDK versions. Every accepted
candidate has its own freeze before hidden evaluation. Raw API requests, visible
output text, usage, timings, public feedback and every decision are journaled.
No hidden chain of thought is requested or recorded. Live records stay ignored
by Git until an explicit publication audit. The repository carries source,
protocol, tests and clearly labeled engineering results.

This pilot is descriptive. It has no confirmatory pass/fail threshold and does
not reuse the earlier Use go rule. Before confirmatory collection, freeze an
independent population, sample size, noninferiority margin and statistical plan.
Do not treat implementation tests or smoke timings as empirical Build evidence.

## Hosted execution

The `Model Build B1 live pilot` workflow provides the isolated Docker runtime.
It requires a repository Actions secret named `OPENAI_API_KEY`; the key is
available only to the credential check, API controller, and output credential
scan. It is never mounted or passed into generated-model containers. The launch
manifest pins the exact existing pilot configuration. Editing unrelated files
does not launch another paid run.

The workflow checks the frozen records and saves experiment files as an Actions
artifact on completion or recoverable failure, after a credential scan. On this
public repository those artifacts are intended research records, not private
storage; no personal input data is included. Raw records remain outside Git and
still require scientific review before inclusion in a results release. The
artifact is retained for 90 days and should be archived before expiry.

There is no automatic rerun. A missing-secret failure occurs before any API call
and can safely be rerun after configuration. If inference has begun, inspect the
retained attempt before deciding how to resume or conduct a distinct replication.

## Pre-collection runtime amendment: local isolation

Before any B1 model call, the user requested direct use of their API credential.
The hosted launch stopped at its missing-secret check with zero API calls. The
local host has no Docker daemon but supports bubblewrap filesystem/user/PID
namespaces. `--runtime bwrap` therefore provides an alternate isolated backend.
All network socket syscalls are denied using libseccomp (the host prohibits
creating a network namespace). Credential-bearing environment variables are
removed; the host repository, evaluator, and other files are not mounted.
Only the Python runtime, virtual environment, worker and candidate source are
mounted read-only. Disposable `/tmp` is writable. CPU, address-space, process
and file-descriptor limits apply. No unsandboxed candidate execution is allowed.

The worker disables the upstream network syslog handler by setting the simulator
logging level to None before native simulation. The pinned public logging setter
raises AttributeError, so this is a documented logging-only adapter change;
transition functions, time advance and simulator scheduling are untouched.
Isolation tests check native output parity, denied networking, absent host
credentials/files, read-only source and timeout of an infinite candidate.

Model, reasoning budgets, generated population, construction feedback, arms and
scoring remain unchanged. Runtime startup cost remains included in query time.
Do not pool latency measurements from the two runtime backends. The local
runtime fingerprint and exact adapter source are retained in each run freeze.
Authentication, configuration, permission and rate/quota failures (HTTP
400/401/403/404/429) are journaled and stop the run without retry. This prevents
turning an unusable API configuration into hundreds of failed decision samples.

The first local launch stopped during SDK initialization because the host proxy
requires `socksio`, before any API request or construction attempt. That empty
run is retained as `pilot-local-001`; the dependency was added before restarting
in a fresh directory. It is an infrastructure preflight failure, not a failed
LLM build or a discarded observation.
