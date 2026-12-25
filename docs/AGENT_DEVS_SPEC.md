# Native DEVS specification for the situated-agent architecture

25 December 2026. Phase A specification v0.1. This document defines the supplied
clock qualification and the stable workshop adapter. It also marks the parts of
the full architecture that remain contracts rather than implemented behavior.

The execution engine is PythonPDEVS 2.4.2, Parallel DEVS mode. Simulator-owned
time and native transitions are required. Running a precomputed schedule through
DEVS can be formally valid, but does not satisfy the stronger implementation
claim that the mechanism's consequences are derived inside native transitions.

## 1. Formal objects and boundaries

An atomic Parallel DEVS model is specified by

`M = (X, S, Y, delta_int, delta_ext, delta_conf, lambda, ta)`.

`X` and `Y` are typed input/output port messages, `S` is state, transitions change
state, `lambda` produces an output bag and `ta` gives time until the next internal
event. External transitions receive the elapsed time since the preceding
transition. Confluent transitions handle simultaneous internal and external
events under an explicit policy.

The architecture separates three kinds of state:

- **Physical world:** authoritative resources, phases, commitments and realized
  outcomes. Hidden world state is never a controller input merely because it
  exists in the harness.
- **Epistemic/model state:** reports, provenance, mapped state, mechanism version,
  assumptions and predictions. It may be wrong or incomplete.
- **Agent operation:** pending computation, predicted own delay, output proposal,
  attention count and next idle wake. This is distinct from the plant's physical
  resources.

The supplied Phase A mapper is a callback over clean typed reports. No claim of
LLM report interpretation follows from this implementation.

## 2. Agent atomic model

Implementation: `studies/situated_agent/scheduler.py`, class `PhasedAgent`.

### Ports

- `reports_in`: bags of report dictionaries. Reports distinguish `event_time`
  from `received_time`, identify a source and may identify a sequence. Delivery
  time must equal `received_time`; an observation's event time cannot be in the
  future relative to delivery.
- `proposals_out`: bags of proposed actions carrying `observation_version`,
  `decided_at`, `available_at`, `decision_number` and predictions. A proposal is
  not yet a committed physical action.

### Callback boundary

```python
PhasedAgent(
    assimilate,       # (report, copied_state) -> new mapped state
    decide,           # (now, copied_state) -> decision dict
    initial_state={},
    wake_policy="reactive",  # reactive, periodic, model_timed, rule_timer
    period=None,
    initial_wake=0,
    delay=0,          # nonnegative simulated duration or callback(now, state)
    timer=None,       # rule_timer: (now, copied_state) -> absolute time or None
    revalidate=None,  # (copied_decision, copied_state) -> bool
)
```

A decision declares `action` (possibly `None`), optional strictly future
`next_time`, a list of `predictions`, and optional `passivate`. A timer result is
an absolute time, not an elapsed duration. Callback inputs are copies; they must
not mutate the world. The fixed norm and experiment design sit outside the
scheduler. The scheduler does not call an optimizer or an LLM.

### State

The concrete state includes absolute `now`, mapped state, observation version,
phase, next idle wake, absolute periodic cadence, computation due time, pending
decision, active plan, decision/wake counts and audit history. A bounded
same-time restart counter prevents repeated invalidation from creating an
unbounded zero-time loop.

The current scheduler's `active_plan` records an emitted proposal, not a
world-confirmed commitment. Authoritative commitment acknowledgments and the
full operational self-model are subsequent interfaces; readers must not treat
this field as evidence that C3 has been implemented.

The phases are:

| Phase | Meaning | Time advance | Output |
|---|---|---|---|
| `idle` | Waiting for a report or the next permitted idle wake | `next_wake - now`, or infinity | Empty |
| `computing` | Decision result unavailable until declared computation completion | `compute_due - now` | Empty |
| `ready` | Result has passed revalidation; output is staged | Zero | Proposal if the decision has an action, otherwise empty |

`timeAdvance` reads stored deadlines and is deterministic for a given state.
`outputFnc` reads state without changing it. Neither function invokes the
decision callback, consumes randomness or increments charges.

### Internal transition

1. Advance the agent's local absolute clock by its current `ta`.
2. From `idle`, invoke the shared decision callback and increment the charged
   decision-start count. Store result, observation version and availability
   time; enter `computing`.
3. From `computing`, revalidate the result against current mapped state. With no
   custom revalidator, a changed observation version invalidates it. A supplied
   revalidator may accept a confirming report. On acceptance, update its bound
   observation version and enter `ready`. On rejection, preserve the attempted
   computation in the ledger and start a new charged decision, subject to the
   same-time restart bound.
4. From `ready`, record the emitted proposal or no-action result, update the
   active plan and install the next idle wake according to the wake policy.

### External transition

Advance local time by PythonPDEVS's supplied elapsed time; do not restart an
absolute deadline from zero. Reconcile the complete report bag in declared
deterministic order: event time, source, sequence and canonical report text.
Each accepted report increments the observation version. Retractions and
conflicts remain mapper responsibilities; sorting is not an epistemic truth rule.

An idle agent starts a charged decision after mapping a nonempty report bag.
An agent already computing retains its original completion deadline; the report
changes the state against which the result will be checked. Time spent so far
is not refunded. The model continues to evolve independently.

### Confluent transition and the output boundary

**Parallel DEVS evaluates output before the associated internal/confluent
transition.** Mapping a report first inside `confTransition` cannot retract an
already-emitted action.

This specification uses two protections:

1. An idle wake and computation completion emit no operational action. Their
   confluent transitions first assimilate that input bag, then prepare or
   revalidate the decision. Output is staged in a subsequent `ready` microstep.
2. An input produced in the exact `ready` microstep can still coincide with a
   proposal already emitted using the earlier observation version. The scheduler
   records that conflict; it does not falsely relabel the old output as based on
   the new report. **The receiving world/actuator must admit proposals against
   current legality and the applicable version/precondition contract.**

Thus ordinary same-timestamp reports at wake/computation completion are included
before output. There is no claim that arbitrary zero-time feedback can be made
safe by choosing an external-first confluent transition alone. Future coupled
worlds must specify their proposal-admission ordering, including all simultaneous
physical changes, before this scheduler is used with irreversible actions.

### Idle wake policies

| Policy | Rule after a completed decision |
|---|---|
| Report-driven (`reactive`) | No proactive idle timer; `ta` is infinite while idle, but computation and output still have internal events |
| Periodic | Next strictly future multiple of `period`, anchored at epoch zero; busy ticks are skipped and reports do not reset the origin |
| Model-timed | Install the decision's strictly future absolute `next_time` |
| Simple timer | Install the supplied `timer(now, state)` result |

If a proposed wake has already expired during deliberation, record it as expired
and request one immediate replan instead of a negative time advance. Repeated
timer expiry at that same physical timestamp is deferred and logged, preventing
an unbounded zero-time loop. An explicit `passivate` suppresses
idle timers until a later report. New reports can wake every policy. None of
these policies confers a different report channel or hidden world information.

## 3. Meaning of computation time

The decision callback runs as ordinary host code. Its measured wall duration is
not automatically simulated operational time. The `delay` setting represents
availability: the world continues while the agent is in `computing` and the
result cannot be emitted before that phase completes.

C2-CLOCK-0 supplies controlled constant delays. A later live LLM adapter must
declare how measured API duration maps onto simulated time, retain requests and
results with their originating model/state versions, and revalidate at delivery.
Inserting a synchronous API call into a DEVS transition while leaving `ta=0`
would preserve the old paused-clock confound.

Separate computation delay from action transport/effect delay. The latter needs
an explicit actuator or physical pending-action commitment and is planned for
C3; the clock qualification does not establish that component.

## 4. Clock-qualification world

The one-job world begins with a known preparatory commitment ending at `r`, then
becomes ready. It optionally reports readiness. An admitted `start` proposal
begins non-preemptive execution lasting `d`; completion changes the world state
at `start_time + d`. It rejects starts before readiness and duplicate starts.
Preparation and execution are computed by transitions, not by a schedule replay.

The controller knows `r`, `d`, due time, weight and report policy initially.
The next useful model-derived decision time is `r - delay`. The simple timer
receives those same quantities and can make the same calculation. Both pay for
the mandatory initial decision at zero and for the later useful decision.
All four arms share the native readiness forecast in their action selector;
only the simple timer's alarm formula bypasses simulation. This comparison
isolates timing policy rather than model access.

World and agent are coupled through declared ports. If a proposal is received
at the physical readiness time, the world's confluent policy settles readiness
before validating the proposal. A proposal does not itself grant readiness.

See [C2_CLOCK_PROTOCOL.md](C2_CLOCK_PROTOCOL.md) for the frozen development grid,
terminal loss, independent check and limits of inference.

## 5. Stable B2 workshop mechanism

The existing reference in `studies/workshop_b2/reference.py` is an autonomous
atomic model with no external ports. The wrapper restores a public plant
snapshot plus a pending intervention, an observation barrier and privately
provided scenario outcomes, then runs native transitions. This is a legitimate
atomic encoding of shared resources; it is not yet the new port-coupled live
world/agent architecture.

Each of two machines holds at most one job in one phase:

| Phase | Commitment and outgoing transition |
|---|---|
| Idle | No job; a legal start allocates the job and begins setup |
| Setup | Owns the technician and machine; at setup completion, releases technician and begins processing |
| Process | Owns the machine; at completion, waits for inspection |
| Await inspection | Retains the machine/job; a legal inspect action acquires the technician |
| Inspect | Owns machine and technician; first inspection may fail into rework; pass completes/releases the job; second inspection passes |
| Rework | Owns machine but not technician in the base mechanism; at completion, waits for the second inspection |

There is at most one setup/inspection using the technician. Active work is not
preempted. A machine is retained until the job passes inspection. Actions cannot
start an unreleased, active or already completed job. All simultaneous physical
completions in the current atomic model are settled before returning the
observation barrier. An action is applied in a native zero-time transition;
future phase times are derived inside transitions. A finished observation
barrier passivates the model.

The public snapshot fields are `now`, `jobs`, `done`, and `machines`. ED1 currently
validates a fixed phase/schema contract and one to five jobs. A schema field in
a new interface does not remove those implementation limits. Six-job operation
and new prerequisites require explicit extension and renewed qualification.

The true world and a planning clone may use the same supplied implementation at
this stage, but planning outcomes are separate from actual-world outcomes.
Independent calendar/oracle checks remain evaluation-only. Model mismatch must
be introduced explicitly before claiming robustness to a wrong mechanism.

### Trace identity in the clock qualification

Clock exports use the common `TraceRow` shape, but their `snapshot_id` identifies
the case's initial parameters, not a hash of each evolving state. Model identity
is `clock-preparation-v1`; exact source hashes are in the run manifest. Each row
retains a component-local sequence. Neither sorting by physical time nor the
shared trace shape establishes a total causal order across zero-time microsteps.
Proposal decision numbers link emitted proposals to world admission records.

The typed `Report` contract uses `observed_at`/`received_at`; the scheduler's
callback dictionaries use `event_time`/`received_time`. A general typed-report
adapter and a full epistemic mapper remain integration work. Clock report-count
versioning is qualified only for its lossless, single-source report channel.

## 6. Predictions, revisions and future interfaces

These are requirements for subsequent phases, not completed scheduler behavior:

- A prediction binds model version, snapshot, conditions, outcome, expected
  event-time interval and expiry. The evaluator compares reports by event time
  and receives separate expiry events so that non-arrival is observable.
- An epistemic ledger preserves source, confidence/status, estimates and
  retractions. The assumption ledger records structural scope and expiry.
- Structural patches declare added states/prerequisites, transition changes,
  source evidence and a migration. Admission preserves resource ownership,
  in-flight end times, non-preemption and completed history.
- A patch cannot retrospectively rewrite a committed action or an observed
  event. Model-version changes invalidate affected forecasts and pending
  decisions; rollback restores a valid representation without undoing the world.
- The norm is principal-supplied. Neither builder nor maintainer may improve
  reported performance by changing the objective or hiding rejected actions.

## 7. Verification obligations

Pure output/time-advance functions; correct elapsed-time handling; identical
report access; same-time readiness/action admission; future-only idle timers;
world evolution during delay; non-preemption; bounded zero-time phases; typed
proposal/version checks; and preserved legacy mechanism/query semantics must
have executable checks before a gate passes.

Source references:

- [PythonPDEVS atomic API](https://msdl.uantwerpen.be/documentation/PythonPDEVS/ADEVS.html)
- [PythonPDEVS solver implementation](https://msdl.uantwerpen.be/documentation/PythonPDEVS/_modules/pypdevs/solver.html)
- [PythonPDEVS elapsed-time documentation](https://msdl.uantwerpen.be/documentation/PythonPDEVS/elapsed_time.html)

These specifications and source checks establish the declared implementation
scope. They are not a machine-checked proof of correctness over every possible
generated model or input.
