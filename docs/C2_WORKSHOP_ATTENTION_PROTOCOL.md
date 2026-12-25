# C2-WORKSHOP-1: attention gating and timer representation

25 December 2026. Development protocol v0.1, written before the main run.
This is a finite offline architecture experiment with supplied components.
It is not confirmatory C2 evidence, a live LLM experiment or a test of model
construction, maintenance or lifetime economic break-even. No API calls are
authorized or required.

## 1. Question and relation to the previous result

C2-WORKSHOP-0 showed that physical events can continue while decisions are
pending. A simple event timer captured nearly all the operating benefit of the
native model timer. Additional report-triggered computations sometimes blocked
a useful planned alarm, while skipping resource-blocked readiness events saved
attention. Those results and their frozen implementation remain unchanged.

This experiment asks two separate questions:

1. Does assimilating a report without necessarily starting a full deliberation
   improve the declared controllers, and how does that interact with suppressing
   unproductive timer-triggered deliberation?
2. Can a supplied algebraic resource-aware alarm reproduce the native model
   timer's legal-action-set milestones, and at what measured implementation cost?

Every arm retains the same supplied `fixed_rule_v1` action selector. The
algebraic timer encodes workshop mechanism knowledge too: this is a comparison
of timer representations, not model versus no model. Neither timer is an exact
optimizer of attention or operating outcomes.

Implementation: `studies/situated_agent/workshop_attention.py`,
`resource_timer.py`, `attention_audit.py` and
`workshop_attention_experiment.py`. These extend the earlier components without
editing the frozen C2-WORKSHOP-0 modules or evidence.

## 2. Common physical and information contract

Use the existing five-job B2 generator and unchanged two-machine workshop with
one shared technician. Setup and inspection occupy the technician; processing
and rework do not. Jobs retain machines until inspection passes. All commitments
are non-preemptive. First inspections fail with known probability 0.3; second
inspections pass. Actual outcomes are private to the world and evaluator until
the corresponding inspection completes.

The two notification modes remain `all` and `readiness_silent`. The latter
suppresses physical reports caused solely by process/rework completion; it
does not suppress outcome reports, releases, setup completions, action receipts
or rejections. A simultaneous visible event can reveal the full settled state.

Every report is mapped, even if it triggers no full deliberation. Typed report
timestamps, numeric sequence, observed outcomes, proposal versions, physical
admission and the waking/settling microsteps retain their earlier meaning.
Gating must not widen a policy's observation privileges or give it a hidden
event/outcome stream.

Public-state projection stops before an unresolved first-inspection result.
The common selector conservatively withholds every operational action when its
availability projection crosses that barrier. It does not prove that a
particular intervention is safe under all possible results and act anyway.

## 3. Independent report and timer gates

Two Boolean switches are crossed:

- `gate_report`: permit a gate check at a report-origin decision-start
  opportunity.
- `gate_timer`: permit a gate check at a timer-origin decision-start
  opportunity.

The gate is evaluated only at a **new decision-start opportunity**. It does not
interrupt, cancel or make already-running computation free. Incoming reports
continue to update state while computation is pending. An invalidated-result
restart is a distinct `revalidation` origin; it is always charged and is never
eligible for either gate.

The waking phase preserves origins across same-time settling microsteps. If a
timer wake and a report coalesce, the opportunity has both origins and may be
gated only if **both switches** are enabled. This prevents a report-only gate
from silently suppressing a timer opportunity, or vice versa.

For an eligible opportunity at time `t`, let `d` be the common full-decision
delay and project public state to `t+d`. The deterministic gate returns one of:

| Verdict | Predicate | Consequence |
|---|---|---|
| `terminal` | A delivered terminal report identifies completion/horizon | No full deliberation; passivate |
| `inspection_barrier` | An unseen first-inspection result blocks projection through `t+d` | No full deliberation; await permitted evidence/timing |
| `forced_wait` | Projected state has no operational legal action; its legal set is empty or contains only `wait` | No full deliberation; refresh the declared clock |
| `charged` | At least one operational action is legal in the projected state | Start the ordinary supplied selector with its full delay and charge |

An inspection barrier is an information limit, not proof that no physical action
could exist. Preserve its reason separately from forced wait. The predicate is
relative to the prospective availability time, not an assertion that a future
projection has already become actual state.

There is **no positive-action fast path**. Even a single operational choice is
not executed by the gate. A rule choosing to wait among actual alternatives is
not bypassed: the gate checks the legal set, not the selector's preferred action.
Only the three explicit no-action/termination verdicts skip full deliberation.

## 4. Clock preservation and timer fairness

| Clock | Declared idle alarm |
|---|---|
| Report-driven (`reactive`) | None; reports can create opportunities |
| Periodic | Absolute cadence from epoch zero; busy ticks skipped |
| Simple event (`rule_timer`) | Earliest known transition/release, adjusted for full-decision delay when deterministic |
| Resource algebraic (`resource_timer`) | First legal-action-set milestone calculated directly from resource/phase availability |
| Native model (`model_timed`) | Same milestone found by advancing native planning-model transitions |

After a skipped deliberation, the controller refreshes only its own declared
clock from the projected **no-action** state. Reactive control receives no new
alarm; periodic control retains its absolute cadence; the three timer procedures
retain their own definitions. A skipped check does not advance actual time by
`d`, execute a positive action or silently create a different scheduler.

For a charged positive-action decision, both richer timers use the same
projected post-action state and observed outcomes. The resource timer's callback
returns the target cached by that decision, just as the simple event timer does;
it does not discard the proposed commitment by recomputing from an older
pre-action observation.

The algebraic timer directly computes technician availability, machine idle
times, inspection readiness and release eligibility under **no additional
interventions**. It includes disappearance of `wait` at the last autonomous event
so its legal-set criterion matches the native timer, even when that boundary
may be unhelpful to attend. It does not invoke a simulator, rollout or private
outcome stream. Both richer timers stop at the same unresolved inspection
information barrier.

Known deterministic milestones target event time minus full-decision delay;
unresolved inspection results target the actual result time. Existing defensive
handling remains: a target at/before decision start is replaced by the next
strictly future physical event where available; a then-future target overtaken
by computation is handled by bounded immediate replanning. No negative time
advance or unbounded zero-time retry is permitted.

## 5. Cost and latency assumptions

Each full deliberation costs **one synthetic loss unit** and takes the specified
simulated delay, including full forced/no-action decisions when not gated.
Gate checks have **zero simulated latency and zero attention price in the primary
run**. Report assimilation is supplied deterministic code; it does not invoke
an LLM. Gate host computation is nevertheless measured and retained.

The horizon is 100. Operating cost is completed-job weighted tardiness plus,
for each unfinished job, `100 + weight * max(0, 100-due)`. Unfinished operations,
their job identities and terminal-loss components remain explicit.

Primary total cost is:

`operating_cost + charged_decisions`.

Sensitivity at gate prices `0`, `0.01`, `0.1` and `1` uses:

`primary_total_cost + gate_price * gate_checks`.

Price **every executed gate check**, including a check that returns `charged`;
do not price only successful skips. The sensitivity reuses the recorded policy
trajectories and the periodic interval selected at gate price zero. It does not
retune periods, modify simulated latency or rerun an operation with slower gate
execution. A nonzero gate-latency experiment remains outside this protocol.

Keep raw report counts, wake opportunities, gate checks, skipped deliberations,
charged decisions and invalidated results separate. Gate host time includes
forecast work inside the check and overlaps projection/alarm timing; these
durations must not be added. Projection metrics cover preparation for gate and
selection only, excluding inherited revalidation and action application. Alarm
timing is an implementation measurement, not an LLM speed or lifetime result.

## 6. Frozen inputs and full factorial

| Item | Fixed specification |
|---|---|
| Tuning cases | 12, generator seeds `735000+i`, `i=0..11` |
| Development cases | 24, generator seeds `736000+i`, `i=0..23` |
| Tuning actual-world seeds | `1735000+i` |
| Development actual-world seeds | `1736000+i` |
| Clocks | All five listed above |
| Report gate | Off/on |
| Timer gate | Off/on |
| Notification | `all`, `readiness_silent` |
| Full-decision delay | 0, 0.5, 2 |
| Period candidates | 0.5, 1, 2, 4 |
| Full-decision charge | 1 |
| Primary gate price/latency | 0/0 |
| Gate-price sensitivity | 0, 0.01, 0.1, 1 |
| Horizon/unfinished flat penalty | 100/100 per unfinished job |

There are 24 notification/delay/gate settings. At each, use the 12 tuning cases
to select the periodic interval with lowest mean primary total cost; break ties
by fewer mean charged decisions, then larger period. Fix that choice for all
24 development cases. The resulting counts are:

- Tuning: `24 settings × 4 periods × 12 cases = 1,152 assignments`.
- Development: `24 settings × 5 clocks × 24 cases = 2,880 assignments`.
- Primary total: **4,032 assignments**.

Record complete case snapshots, actual outcomes, runtime versions, code and
protocol hashes in the manifest before tuning. Keep actual outcomes private
from the controller. For a given case, all settings share the same per-job
outcome assignment. No cases are selected or discarded after viewing results.

Repeated settings do not create new independent cases. The primary development
unit is one of 24 fresh situations with its paired outcome stream. Old cases
4, 6 and 9 are regression explanations only, not additional new evidence.

## 7. Qualification before interpretation

Before the main run, check that disabling both gates reproduces the previous
implementation under the same inputs, clocks and outcomes. The qualification
crosses 12 previous input cases, four original clocks, three delays and full
reporting, with periodic interval fixed to 1: **144 comparisons** outside the
primary factorial. Compare physical commitments, outcomes and charged work.

Separately test mixed wake origins across zero-time settling, always-charged
revalidation restarts, absence of a positive-action fast path, and preserved
reactive/periodic privileges. Check the algebraic and native alarm on shared
public-state fixtures, including technician contention, rework, simultaneous
events, known second-inspection success, uncertainty barriers and removal of
`wait`. Those fixture tests establish implementation scope, not population gain.

The evaluator verifies native physical traces and costs against the independent
calendar implementation. It reconstructs gate verdicts from delivered **public
reports only** and the independent oracle, with no private outcome argument to
the gate-verdict procedure. Private outcomes are used solely for physical audit.
Verify that observed inspection results were revealed at the proper time and
that suppressed full decisions have an eligible origin and valid predicate.

## 8. Analysis fixed before the run

For each clock, notification and delay, retain all four gate cells, using
`C00`, `C10`, `C01`, `C11` for no gates, report-only, timer-only and both:

- Report simple effect with timer gate off: `C10-C00`.
- Timer simple effect with report gate off: `C01-C00`.
- Joint change: `C11-C00`.
- Interaction: `C11-C10-C01+C00`.

These are defined conditional contrasts, not marginal effects averaged over the
other gate. For periodic control, each cell has its separately tuned interval;
its contrasts include that permitted retuning and are not pure gate effects at
a fixed period. Other clock definitions remain fixed.

Report paired wins/ties/losses and mean joint differences over the 24 cases.
Keep operating loss and charged work separate. An aggregate gate-price break-
even is the negative aggregate joint cost difference divided by the number of
checks under both gates, if that denominator is nonzero. A negative result means
there is no nonnegative break-even price in that comparison; it is not savings.

Compare resource-algebraic and native-model controllers on **576 development
pairs** (`24 settings × 24 cases`). Report exact complete-trace matches, cost
differences, alarm call counts and measured alarm host times. A trace match is
stronger than an equal terminal cost but proves equality only on those evaluated
paths; it is not a universal equivalence theorem.

Failure metrics include unfinished jobs/operations, rejected proposals,
invalidated results, incorrect gate predicates/origins, changed commitment
history, lost reports, inspection-information leaks and zero-time control loops.
Retain intended alarm, actual decision-start and action-commitment records for
post hoc diagnosis of blocked windows. Such selected diagnoses are not additional
confirmatory experiments.

## 9. Retention, stopping and claim limits

Every completed assignment is checkpointed with its full accounting and exact
trace identity. Store identical canonical traces once by content hash while
retaining every assignment. Preserve pending trace chunks, the assignment
journal and partial records on failure. Verify assignment coverage, trace hashes,
gate decisions, physical/norm calculations, selected periods and summary rows in
a separate archive pass. Source hashes must remain equal to the pre-run freeze.

Stop interpretation on an unexplained parity, gate or physical-audit failure.
Retain the attempted assignment and amend explicitly before another run; never
drop a failure or silently change the policy under the same frozen version.
No outcome of this study automatically authorizes paid experiments.

The strongest possible result is that a particular supplied attention design
preserves decisions or improves this small synthetic regime under the stated
cost assumptions, and that two timer representations match on tested paths.
It cannot establish unknown-mechanism learning, live report reconciliation,
structural repair, true operating economics or the full anticipatory-agent
claim. The 10%/5% program headroom gates still require an information-matched
reference for the running-clock problem.
