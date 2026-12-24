# B2: constructing and validating a coupled workshop model

Status: implemented engineering benchmark, not live LLM evidence. B1 remains
unchanged. This stage tests modeling difficulty, not merely larger permutations.

## Primary question

Can an LLM construct and repair a coupled-resource event model that survives
independent checks on unseen states and interventions? The first collection is
three fresh builders, at most three attempts each, using B1's model and medium
builder reasoning. Maximum nine API calls. No performance pass rate or inferential
claim is pre-registered: this remains a development pilot.

Two machines share one technician. Setup occupies both; processing occupies only
the machine; inspection occupies both. A failed first inspection causes one
rework cycle and a second, successful inspection. Machines remain occupied
through inspection and rework. Actions cannot preempt commitments. All mechanisms
are supplied; learning an unannounced change is outside this stage.

## Representation and event semantics

The reference uses native PythonPDEVS 2.4.2, an autonomous atomic model containing
both machines and their shared capacity constraint. This is a coupled physical
process, not a claim of a port-composed DEVS reference. All mutable control state
is in `self.state`; the output function is pure. A zero-time internal transition
applies a pending action, followed by positive-duration phase transitions and a
finite observation barrier. Phase completions tied at the barrier are all
processed before returning control. The wrapper does not compute future traces.

The interface is `advance(snapshot, action, until, outcomes)`. A snapshot retains
absolute deadlines, occupancy, inspection counts and completed jobs. Restarting
an engine at elapsed zero must retain those commitments, not restart durations.
This implements observable state restoration between calls, not migration of a
running PythonPDEVS engine. State changes are confined to engine transitions.

The independent oracle is a separate event-calendar implementation, with no
imports of reference dynamics. Shared fixtures and serialization checks do not
define transitions. Agreement between two implementations is not a proof;
hand-specified mechanisms and deliberately injected defects are also checked.

## Admission and validation of admission

Nine public tests cover setup, shared-technician exclusion, machine retention,
release eligibility, mid-processing continuation, simultaneous completions,
inspection failure, successful release and inspection prerequisites. Invalid
actions must raise ValueError without mutating the supplied snapshot.

Six engineering mutants intentionally restart processing, ignore rework,
ignore interventions, release machines early, release the technician early,
or lose a simultaneous completion. The gate must reject each and accept the
reference. These are chosen mechanism defects, not a statistical estimate of
false-acceptance probability; passing this mutation suite does not validate the
validator against all errors.

Held-out diagnostics generate 40 trajectories of up to 24 intervention queries
each. Those cases are unseen by the builder, but known to benchmark authors.
They include half-minute snapshot boundaries. Exact states and resource
invariants are compared. Additional tests compare a continuous forecast with
segmented restoration and verify input immutability and rework commitments.

Builder attempts receive only the public contract and public expected results,
then public-check feedback. Linux defaults to bubblewrap/seccomp; Windows now
defaults to a native Python subprocess, with Docker optional. Native workers
filter the credential environment but have host user filesystem/network access;
they are not sandboxed. Docker and bubblewrap exclude host evaluator mounts. Every successful
query must execute native PythonPDEVS. Source is frozen before hidden checks;
hidden failures do not trigger repair or artifact exclusion. Failed builds and
all attempted calls remain in the denominator. There are no automatic retries.

Behavioral admission and mechanistic admission are separate fields. Review each
frozen source for transition-based phase progression, resource occupation and
readiness, pure output functions, snapshot continuity, and absence of a
precomputed trace in the wrapper. Native-call counts cannot certify these facts.
The initial source review is by the research assistant; independent expert review
is still needed for publication-level certification.

## Tree exploration

The engineering explorer maintains explicit nodes and action/outcome edges.
It commits an action once and forks its post-action state over first-inspection
pass/fail outcomes at the next event. Prefix states are shared by descendants.
No probabilities are invented. A finite depth/query budget bounds exploration.
Truncated leaves have no asserted terminal value or optimality. It is currently
a structural demonstration, not a scored controller or an optimal-policy baseline.
Action generation is supplied from the public contract. The builder does not
construct the search algorithm or a model of its own future policy.

## Measures and limits

Report first-attempt and eventual behavioral admission, source-review outcome,
held-out state accuracy, defect-detection matrix, repair attempts, native calls,
construction time and API usage. Next-action ranking, realized operational cost,
and end-to-end amortization require a subsequent controlled actor comparison;
they are not measured by the offline qualification or the construction-only run.
No numerical superiority or LLM construction ability follows from engineering
tests of the supplied reference. The [first live attempt](../results/workshop_b2/pilot-001/B2_Build_Report.md)
made three assigned requests, all ending in HTTP 503 provider failures before
source was returned. No repairs, hidden evaluations or mechanistic source reviews
were possible. A future collection must use a new run directory and preserve
these infrastructure failures; it must not replace them with successful trials.

## Commands

```bash
python -m unittest discover -s tests/workshop_b2 -v
python -m studies.workshop_b2 --output runs/b2/qualification-new
# Explicit paid construction, after private credential configuration:
python -m studies.workshop_b2.build --output runs/b2/build-pilot-new
```

Use the B1 pinned requirements and native engine. The local candidate sandbox
uses bubblewrap/libseccomp by default on Linux. Windows needs only Python 3.12
and defaults to native subprocesses; Docker isolation is optional. See the
[Windows / VS Code guide](WINDOWS_B2.md). Backend, runtime identity and whether
candidate execution is sandboxed are frozen per run. Report timing separately
by backend. Native preflight checks behavior and environment filtering, not
filesystem or network isolation.
Keep raw live records private until a publication audit. The committed
qualification records are synthetic engineering outputs only.

## Retry after provider failures

A short diagnostic using the same credential and model succeeded in 4.65 seconds
after pilot-001 returned three 503 errors. Pilot-002 uses a new directory and the
same builder prompt, model, reasoning setting, output budget and checks. Its
administrative stopping rule is stricter: `--stop-on-provider-error` retains the
first provider failure and stops the whole collection before another assignment.
Unattempted assignments are not counted as model failures. This flag is frozen
with the run and tested offline. There are still no automatic API retries.

Pilot-002 stopped after its first request again returned 503, at 94.97 seconds.
Pilot-003 changes only the API transport to SDK streaming (`--stream`) and keeps
the fail-fast rule. The model, prompts, reasoning, output budget, admission and
hidden checks are unchanged. This probes a possible intermediary timeout; that
cause is not established by the 503 records. Stream event content is never
recorded; only first-event latency, count, total latency and terminal status are
retained, alongside the usual final response. Transport is frozen in config.

Outcome: pilot-003 received its first event at 5.05 seconds and 131 events in
total, then ended with RuntimeError at 113.55 seconds without a final model
response. The exact exception message was not retained, so a missing completion
event is only a possible diagnosis based on SDK inspection. The batch stopped
after this first request; two assignments were not attempted. No additional paid
calls were made after that failure. Both retry records are retained separately.

Offline request inspection found 10,778 prompt characters and 12,256 bytes in
the serialized journal request, with nine public examples. The output cap was
8,192 tokens including reasoning. Input size does not look unusually large;
output exhaustion remains a possible explanation for the streamed outcome.
The SDK final-response helper requires a completed event even when the stream
has explicitly ended incomplete or failed. The old adapter did not retain these
terminal details, so its RuntimeError is not proof of a connection failure.
The adapter now retains terminal status/reason, error code and event-type counts
without event contents. It passes incomplete responses back for correct status
accounting and reports explicit failed responses as provider failures. Offline
tests exercise these cases. No new paid request accompanied this correction.

## Output-budget and timeout amendment (24 December 2026)

New B2 runs override the inherited B1 defaults with
`builder_output_tokens=32768` and `api_timeout_seconds=900`, up from 8,192 tokens
and 180 seconds. Both streaming and non-streaming clients use this timeout;
the build request uses the larger output cap. The effective settings are frozen
in each new run's `freeze.json`, and the request journal retains the output cap.
B1 configuration and earlier frozen runs remain unchanged.

This is a development-pilot amendment, not a demonstrated remedy. The output
cap includes reasoning, so a larger budget may allow the model to finish its
source. A longer SDK timeout may permit a slower response; it cannot override
a server/proxy timeout or prevent HTTP 503. The SDK timeout is not a guaranteed
900-second total wall-clock deadline for a stream. The previous stream lacked
the terminal details needed to establish output exhaustion retrospectively.

The model, reasoning level, prompts, public/hidden checks, nine-call limit and
fail-fast rule are unchanged. A new run must use a fresh output directory and
be reported separately from the earlier attempts. The increased output allowance
can increase cost. Offline verification of the amendment makes no paid API calls
and supplies no new evidence about LLM construction success.
