# Phase A: architecture implemented and first offline experiments completed

25 December 2026. First execution milestone of the situated-agent research plan.
**No LLM calls were made; API expenditure was USD 0.** This is engineering and
experimental-method qualification, not confirmation of the complete research claim.

## What now runs

The new `studies/situated_agent` package supplies explicit model, experiment,
decision and trace interfaces; adapters over the existing B2/ED1/L1 mechanisms;
a fixed experiment designer; computed action selection; and a native phased
PythonPDEVS agent. The historical study implementations remain unchanged.

The computed selector compares complete paired future samples under the
supplied continuation rule. It does not receive exact optimal-continuation
values. Incomplete evidence produces an explicit fallback or an error; the
engineering runner uses the strict setting. The L1 dynamics artifact is loaded
once and reused across operations, with its source identity checked.

The scheduler represents idle attention, pending computation and output
availability separately. The world continues while a decision is pending.
All policies react to incoming reports; they differ in proactive wake timing.
Reports arriving during deliberation can invalidate a result or confirm it
through an explicit revalidation callback. An expired alarm requests a bounded
immediate replan. Actions are versioned proposals that the world admits against
current legality; confluent processing is not claimed to retract prior output.

## Verification and preservation of earlier work

| Check | Result |
|---|---:|
| Existing focused tests before changes | 85 passed, plus 6 subtests |
| Existing and new tests together | 116 passed, plus 114 subtests |
| Recorded ED1 initial states: adapter versus original query service | 12/12 equal |
| L1 initial states: adapter versus original query service | 3/3 equal |
| L1 admission outcome and artifact source hash | Reproduced |
| Archived L1 supplied/built query responses | 66/66 equal, excluding measured wall/CPU time |

The ED1 check covers its recorded initial states, not its full archived live
query sequence. That archive has not been loaded here. No attempt was made to
regenerate earlier LLM choices or pretend that stochastic API outputs repeat.

Evidence: [parity results](parity-001.json), [verification receipt](verification.json).

## Computed decisions integrated into the workshop

A new offline run used the 12 ED1 and 3 L1 historical case inputs with new,
predeclared world and planning seeds. Each case ran with the supplied mechanism
and with the previously built L1 mechanism. These are 30 operating episodes,
not 30 independent model builds or new LLM trials.

- **30/30 episodes completed.**
- **328 nontrivial decisions** used complete paired planning evidence.
- **506 physical steps** matched the independent workshop calendar evaluator.
- Supplied and built mechanisms selected identical action sequences and
  produced identical costs on all **15 paired cases**.

This removes the earlier representation-budget confound for this comparison:
equal completed futures yield equal predictions and computed choices. It does
not show superiority to a strong reasoning LLM or a tuned rule. The workshop
bridge still runs on the legacy event-driven clock, with deliberation paused;
the new scheduler has not yet been coupled to this workshop.

Evidence: [manifest](workshop-001/manifest.json), [summary](workshop-001/summary.json).
Every episode is retained losslessly as `case-*-supplied.json.gz` or
`case-*-built.json.gz`, with original-byte checksums in the
[archive manifest](workshop-001/archive_manifest.json).

## First clock experiment

C2-CLOCK-0 is deliberately small: a known preparatory commitment finishes,
possibly without a notification, after which the agent must start a second
non-preemptive operation. All arms receive the same initial information and
reports, and use the same model-based action selector. Four idle timing policies
are compared: report-driven, tuned periodic, model-derived and simple deadline
timer. Silence means absence of a readiness report, not an unknown readiness time.

The protocol fixed 32 tuning cases, 64 separate development cases, 18 combinations
of attention charge/report coverage/decision delay, and five candidate periods.
The periodic comparator is tuned only on the tuning cases. All arms pay for the
initial decision, and unfinished operations retain both failure indicators and
the predeclared terminal loss.

**All 7,488 native runs matched an independent algebraic calculation** on
action timing, completion, wake count, failure and cost. That comprises 2,880
tuning runs and 4,608 development runs. The simple and model timers tied in all
**1,152 paired development comparisons**, as predicted before the sweep.

One representative setting shows what the clock does: with readiness announced,
decision delay 2 and attention charge 0.1, mean total cost was 5.950 for
report-driven attention, 3.136 for the tuned periodic policy, and 0.200 for both
timers. The timers begin deliberation before readiness. Conversely, with a free
wake, an announced readiness event and zero delay, all policies have zero loss.

The simple-timer tie is central. It shows that an elementary alarm captures this
case's timing benefit. This validates the machinery and retains a negative
control; it does not establish that sophisticated modeling, an LLM, or a dynamic
engine is necessary. The 10%/5% workshop headroom gates remain untested here.

Evidence: [full clock report](clock-001/REPORT.md), [summary](clock-001/summary.csv),
[pre-run manifest](clock-001/manifest.json), [audit](clock-001/audit.json).
Every run is retained in `clock-001/records.json.gz`; representative native and
canonical traces are in `clock-001/traces.json.gz`.

## What remains before closing the architecture gate

The narrow implementation/qualification milestone is complete. Full Gate A
remains open for the full ED1 query replay and integration of the phased agent
with the coupled workshop. The general typed-report adapter also remains to be
connected; its timestamp names differ from the scheduler's callback dictionaries.

Next, couple the B2 world, scheduler and action-admission ports while preserving
technician ownership and all work already in flight. First reproduce the
fully announced, free-attention, zero-delay regime. Then introduce silent
inspection-readiness events and attention costs separately, retaining the
simple timer and independent oracle. This is the next C2 headroom experiment.

Mapping messy reports, detecting unknown changes, structural migration,
parameter/structure repair and incomplete-specification construction remain
later phases. They have not become implemented merely through their interfaces.

## Reproduction and source identity

See the [runnable package guide](../../studies/situated_agent/README.md),
[formal DEVS specification](../../docs/AGENT_DEVS_SPEC.md) and
[execution roadmap](../../docs/SITUATED_RESEARCH_PLAN.md).

Runtime source was frozen locally before the retained sweeps. The published
source commit is `5da1726449d8e52c124fbea8998e392ae584b158`; its Git tree exactly
matches the local runtime freeze recorded in the manifests. Commit metadata
differs because publication used the connected GitHub service. Documentation
clarifications and these results were added afterward; runtime Python was not
changed after the frozen runs. See the verification receipt for exact identities.
