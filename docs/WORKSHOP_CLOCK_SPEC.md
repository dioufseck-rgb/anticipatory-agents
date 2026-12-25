# Coupled workshop clock: execution specification

25 December 2026. Development specification for C2-WORKSHOP-0. This extends the
[Phase A agent specification](AGENT_DEVS_SPEC.md) without changing the meaning
of the already completed one-job qualification. The new workshop selects
additional settling phases; the scheduler's default behavior remains the earlier
qualification behavior.

## 1. Coupled model and boundaries

The coupled system contains a native physical `WorkshopWorld` and a
`PhasedAgent`, connected through action-proposal and report ports. The world
owns the authoritative plant and actual inspection outcomes. The controller
owns a mapped public snapshot, observed outcomes, the supplied mechanism and
its own configured decision delay. A private audit implementation is outside
both controller callbacks and model queries.

All policies use the same observation function, action selector and attention
accounting. Different policies can create different physical trajectories and
therefore different report contents/times. Equal evidence means equal initial
knowledge and observation privileges, not forcing identical reports after
different actions.

The workshop world accepts:

```python
WorkshopWorld(
    snapshot,
    outcomes=private_per_job_outcomes,
    notify="all",             # or "readiness_silent"
    horizon=100,
    unfinished_penalty=100,    # explicitly selected by this protocol
    max_same_time_actions=100,
)
```

Its ports are `actions_in` and `reports_out`. Its state contains the plant,
report sequence/version, queued reports, world trace, cumulatively observed
first-inspection outcomes, and termination status. The run waits until final
queued reports are flushed; merely entering a terminal physical state is not
permission to lose pending audit output.

## 2. Physical transitions and reports

The base mechanism is unchanged: setup acquires technician and machine;
processing releases technician but retains machine; processing completion
creates inspection readiness; inspection acquires technician; first failure
starts rework; second inspection passes; passing releases the job and machine.
All commitments are non-preemptive. Job release is distinct from a start action.

The world's next internal event is the next physical completion/release, a
queued zero-time report, or the horizon. A physical transition settles the whole
simultaneous completion/release bag before admitting a coincident action. It
then queues the appropriate report, which is emitted in a following zero-time
phase. Report output itself does not mutate the plant.

Reports include a public settled snapshot, observed first-inspection outcomes,
event/receipt time, source and numeric sequence. An actual first-inspection
result is added to the observed history only after that inspection completes.
The future private outcome map is never serialized into a controller report.

The world constructs the shared typed `Report` and uses the implemented
`report_to_scheduler` bridge: `observed_at` becomes `event_time`, `received_at`
becomes `received_time`, and a copied payload becomes `values`. Report ID,
source and retraction references survive this conversion. Workshop-specific
`world_revision` and event/rejection metadata are added to the envelope. The
bridge validates timestamps and positive numeric sequence; it does not itself
reconcile conflicting evidence. Clean workshop reports currently have equal
event and receipt times. Numeric sequences sort numerically, including 9 before
10, when the scheduler reconciles a bag.

The notification modes differ only in physical report suppression:

- `all` reports ordinary physical observation epochs.
- `readiness_silent` suppresses a report caused solely by process/rework
  completion. Releases, setup completion and inspection outcomes remain reported.
  A simultaneous visible event can legitimately reveal the settled ready state.

Initial state, admitted-action receipts and rejected-proposal notices are also
reported. These are real messages to the agent. Any decision they trigger is
included in attention/computation counts. This can create extra no-action
microsteps relative to the legacy driver, so the parity gate compares physical
interventions and trajectories rather than requiring identical raw wake counts.

## 3. Proposal admission and version meaning

An agent output is a proposal carrying its bound observation version and
decision metadata. The world first settles physical events at that instant,
then checks the proposal against the current report sequence and physical
legality. Stale and illegal proposals are recorded and rejected; they do not
preempt current work or silently substitute a different action.

The report version advances when a visible report is queued. A suppressed
physical transition does not itself increment this shared report sequence.
Otherwise a correctly predicted silent readiness event would make every action
stale using a private version the agent could not observe. Physical legality
remains authoritative even when no report version changes.

A `wait` proposal is a no-op and does not create an action-receipt feedback loop.
Multiple physical actions at one timestamp remain bounded and individually
checked; crossing the same-time-action guard is an explicit execution failure,
not a completed operation.

## 4. Workshop scheduler phases

The workshop enables `settle_reports=True` on the common scheduler. Its logical
sequence is:

`idle -> waking -> computing -> settling -> ready -> idle`.

| Phase | Purpose | Output and charge |
|---|---|---|
| Idle | Wait for a report or idle timer | No output or charge merely for waiting |
| Waking | Allow same-time post-transition reports to be reconciled | Nonemitting zero-time phase; coalesces report/timer wake causes |
| Computing | Hold the selected result unavailable for the configured delay | One attention charge when computation starts; no operational output |
| Settling | Receive same-time world reports before revalidating the result | Nonemitting zero-time phase; no new attention charge |
| Ready | Emit a validated versioned proposal | World still checks admission; no additional decision charge |

The waking phase matters at an unresolved inspection boundary. Without it, a
timer can fire just before the world's queued result report and spend an entire
decision delay using old evidence, while a report-driven agent sees the result
at the same physical time. The settling phase similarly avoids emitting a
decision based on an obsolete version when its computation completes at a
physical event.

These finite phase stages solve the declared coupling protocol, not arbitrary
zero-time feedback. A report arising in the exact proposal-output round can
still invalidate an already-emitted proposal; authoritative admission and the
audit record remain required.

The periodic cadence remains anchored at epoch zero. Busy ticks are skipped.
All policies can wake on reports. Expired timer targets request bounded immediate
replanning; repeated expiry at one timestamp is deferred to prevent a zero-time
loop. The supplied delay applies to every charged computation, including forced
and no-action decisions. No LLM is called by these phases.

## 5. Model projection and the uncertainty barrier

The controller restores a copy of its latest public snapshot and advances only
known dynamics using native model transitions. Hypothetical branch calculations
are distinct from advancing its belief about the actual operation. The private
world outcome stream is never read by this projection.

An unresolved first inspection imposes a barrier at its known completion time.
Before receiving the actual report, the controller must not let a default pass
assumption advance its actual-state prediction through that boundary. If the
configured action-availability time reaches or crosses the barrier, the present
selector conservatively proposes no operational action and waits for the
report/revalidation. It does not yet establish that an action is safe under all
branches and proceed across the barrier on that basis. Second
inspection success and previously observed failures are known mechanism/history,
not hidden information.

The common fixed-rule selector is evaluated on the model's predicted legal state
at `decision_start + delay` where that state is determinable. Current physical
legality is rechecked when the proposal arrives. No model forecast grants a
physical prerequisite merely by asserting it.

If the projected state is determinable and an action is selected, the controller
also applies that action to a native planning copy at the availability time.
Both timer variants use this same **projected post-action state**. The proposed
commitment is provisional until physical admission, but neither timer is forced
to forget it while waiting for the action receipt.

At availability, the fixed-rule revalidator checks current projected legality
and whether the same supplied rule would still choose the proposed action.
If an inspection barrier is still unresolved, only a no-action result can remain
valid. The secondary computed selector is more conservative when the observation
revision changes: it replans rather than claiming unchanged numerical ranking
from legality alone. These are supplied checks, not learned anomaly diagnosis.

## 6. Timer definitions

Let `s` be the decision-start time, `d` the known decision delay and `a=s+d` its
availability time. Begin alarm derivation from the projected post-action state
at `a`, when that state is determinable, and let `e` denote a future event time.

- **Simple event timer:** find the earliest known pending completion or release.
  For a deterministic event, return target `e-d`; for an unresolved first-
  inspection result, return `e` and let the actual report reveal the branch.
- **Model timer:** advance a native planning copy through known deterministic
  events that leave the legal-action set unchanged. Stop at the first legal-set
  change or unresolved inspection barrier. Apply the same deterministic/unknown
  wake rules as the simple timer.
- **Report-driven:** install no proactive idle wake.
- **Periodic:** install the next applicable absolute grid time using the period
  fixed on separate tuning cases.

The model timer returns its target in the decision's `next_time`. The simple
timer caches the target computed by that same decision; its scheduler callback
returns the cache. It must not recompute from the pre-action mapped snapshot
before the action receipt. Only event filtering differs between these timer
variants.

The decision contract requires `next_time > s`. A defensive raw target at or
before `s` is replaced with the next strictly future physical event, or no timer
if none exists. A target later than `s` can still be overtaken by computation:
at installation after availability, the common scheduler requests an immediate
replan and applies its same-timestamp retry bound. This preserves the executable
expired-alarm semantics without scheduling a negative time advance.

The legal-action-set comparison is a supplied timing heuristic, not an optimum
over future wake policies. Changes in cost rankings without a legality change
may still matter and are not guaranteed to be captured. If the two timers tie,
that is a result about these declared procedures and this regime, not proof that
all modeling is redundant.

## 7. Horizon and cost

The protocol uses horizon 100 and unfinished penalty 100 per job. At the
horizon, active work is not retrospectively marked complete. Cost contains:

1. Weighted tardiness of completed jobs.
2. For each unfinished job, `100 + weight * max(0, 100-due)`.
3. Attention charge multiplied by all decision starts.

Return operating and attention components, unfinished-job identities, completed
times, invalidated decisions and rejected actions separately. Other constructor
defaults do not change these run-level protocol settings.

## 8. Qualification and claims

The mandatory legacy gate uses report-driven control, all ordinary reports and
zero delay/attention. It compares physical action/completion histories under
the same fixed rule and actual per-job outcomes. Extra receipt/no-action events
must remain visible but do not by themselves change the physical parity claim.

The independent audit checks actual trajectories and the horizon calculation.
It does not become a controller or an exact optimizer of the attention-charged
problem. The 1,440-run sweep specified in
[C2_WORKSHOP_CLOCK_PROTOCOL.md](C2_WORKSHOP_CLOCK_PROTOCOL.md) is a small offline
development probe. It establishes neither general C2 superiority nor live LLM
competence, maintenance reliability or lifetime cost break-even.

## 9. Assignment checkpoints and trace identity

The runner records the source hashes, runtime versions, input snapshots and
evaluator-only actual outcome streams before the sweep. It appends each completed
assignment to a journal and checkpoints its trace references. A trace bundle
contains the complete world, agent, decision and model-query records for that
assignment. Canonical serialization gives a content hash; byte-identical bundles
are stored once, while every assignment retains its outcome and hash reference.
The trace index points to compressed chunks, including a checkpoint for a partly
filled chunk.

On failure, `failure.json` identifies the assignment, error and completed count;
`failed_assignment.json.gz` retains available partial simulation evidence. On
success, the runner checks that journal rows equal the final assignment records,
compresses both, and verifies that source hashes did not change. These are
retention and reproducibility checks, not independent samples or a stronger
statistical claim. World sequence and per-source agent histories preserve their
own order; physical-time equality alone is not a cross-source microstep order.
