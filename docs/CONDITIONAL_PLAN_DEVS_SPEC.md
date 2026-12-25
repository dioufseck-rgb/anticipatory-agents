# Conditional preparation: implemented DEVS specification

25 December 2026. Version 0.2. This specifies the C2-WORKSHOP-2 controller
implemented in [workshop_contingent.py](../studies/situated_agent/workshop_contingent.py),
including the certificate correction made before the main run. It replaces the
earlier prospective long-lived-cache design; that design is not this experiment.
The [experiment protocol](C2_WORKSHOP_CONTINGENT_PROTOCOL.md) fixes comparisons,
prices, cases and interpretation. Implementation does not establish a result.

## 1. Coupled system and information boundary

The coupled model contains the unchanged native
[WorkshopWorld](../studies/situated_agent/workshop_world.py) and `ContingentAgent`.
World reports feed `reports_in`; agent proposals feed world `actions_in`.
The world alone owns actual first-inspection outcomes until it reports them.
Physical transitions enforce machine ownership and the shared technician.
Active setup, processing, inspection and rework are non-preemptive.

The public planning model is the native PythonPDEVS atomic
[workshop reference](../studies/workshop_b2/reference.py). Its `advance` wrapper
initializes a snapshot and runs transitions; it does not replay precomputed
completion times. A branch receives known outcomes plus an explicitly
hypothetical result for one pending inspection. No true future outcome map
enters `ContingentDecisions`.

The agent inherits the staged Parallel DEVS scheduler in
[scheduler.py](../studies/situated_agent/scheduler.py) and report/gate behavior in
[workshop_attention.py](../studies/situated_agent/workshop_attention.py).
The simulator uses `setClassicDEVS(False)`. The supplied rule, mechanism,
reporting and declared computation delays are fixed within an episode.

## 2. Atomic definition and state

Write the controller as `M = (X, S, Y, delta_int, delta_ext, delta_conf, lambda, ta)`.
`X` is a bag of timestamped public reports. `Y` is a bag of versioned action
proposals; a proposal is not a committed physical action.

| State group | Implemented fields or contents |
| --- | --- |
| Public state | `now`, `mapped_state`, `observation_version`, report history |
| Phase | `idle`, `waking`, `computing`, `settling`, `ready` |
| Time | `next_wake`, `periodic_next`, `compute_due` |
| Pending work | Decision, start time, availability, decision number, source version |
| Prepared decision | Target job/result time and an outcome-to-branch dictionary |
| Branch | Action/no action, next alarm, effective time, exact public-state certificate |
| Ordinary plan | `active_plan`, suspension and bounded same-time restart counters |
| Accounting | Wake/gate/report counts, prepared plans, branches, selections, misses |

Prepared artifacts are in `state['pending']['decision']['branches']`; they are
not hidden in a closure. Callbacks also retain trace/host metrics and scratch
values: `last_duration` is consumed immediately after selection, and
`next_rule_wake` mirrors the selected decision's alarm for rule-timer scheduling.
This specification does not establish arbitrary serialization, rollback or
hot migration of callback objects.

## 3. Preparation window and clocks

Let `t` be a decision opportunity, `R` the publicly known end of the active first
inspection, and `d` ordinary deliberation delay. There is at most one active
inspection because it holds the technician. Its result must remain unobserved.

`likely` prepares the more probable outcome; at the frozen failure probability
0.3 this is pass. It takes `D=d`. `conditional` prepares pass and fail and takes
`D=d(1+b)`. Both hypotheses are constructed at decision start, but neither is
available before the declared completion `C=t+D`.

Preparation is eligible exactly when `R <= C < R+d`. A tie with waiting uses
ordinary behavior. At `d=0` the window is empty. Importantly, `C>=R`: this
implementation has no completed package waiting in a long-lived armed cache.
The result may arrive while computation is in flight; the agent waits until C.

`coalesced` preparation uses existing report/timer opportunities. `lead` lets
an event-timer arm replace an inspection-result alarm R with R-D, subject to
the inherited strictly-future/fallback rules. Reactive control gains no timer;
periodic control retains its epoch-zero cadence and skips busy ticks.
Simple and native timers differ in their existing event-filtering rule.
Neither receives an actual result through its alarm calculation.

With gates enabled, a preparation-window check projects each declared outcome
only to test whether any operational action could be legal. It does not choose
an action. If every branch permits only waiting, it records a fast skip.
Otherwise a charged computation starts. Reports are assimilated regardless of
gating. Gate/projection checks have zero simulated latency in this experiment;
host time is separate from that modeling assumption.

## 4. Transition semantics

`delta_ext((s,e), reports)` advances agent time by elapsed time e and assimilates
the complete delivered bag in the inherited deterministic order. While idle,
a report requests a `waking` transition. During computation, reports update
public evidence without changing the absolute completion deadline or replacing
the prepared hypotheses. Physical and computational commitments are not preempted.

Internal transitions follow the phase table:

| Phase | Internal transition |
| --- | --- |
| `idle` | Request timer-origin wake; enter `waking` |
| `waking` | Run gate; either skip and reschedule or create pending work and enter `computing` |
| `computing` | At the absolute deadline enter `settling`, emitting nothing |
| `settling` | Select a reported branch if applicable; validate; enter `ready` or paid replan |
| `ready` | Record emitted/no-action result and return to the inherited idle schedule |

At prepared completion, only `mapped_state['observed_first_inspections']` can
select a branch. Actual agent time must equal its recorded effective time.
Both conditional branches have the same package availability; there is no
early use or cancellation of one branch after a result arrives. A likely-only
miss retains its work and enters the inherited charged revalidation restart.

A selected branch installs its own next alarm. Unselected branch alarms never
become actual wake requests. A no-action response is a legitimate prepared
result and retains its charge. World termination can leave work unused; the
attempt and branch counts remain in the retained trace and cost.

## 5. Certificate validation

Each branch stores its valid time, complete pre-action public state, observed
outcome history, and a configuration contract. The contract identifies the
state format, reference model, rule, failure probability, ordinary/preparation
delays, preparation mode, clock and lead flag. The run manifest freezes source
hashes; the contract labels do not alone certify arbitrary changed source.

Validation requires the same contract and observed outcome history. It projects
the latest public state through known autonomous dynamics to the fixed valid
time and requires exact logical-state equality with the stored branch state.
An unresolved inspection barrier, changed state/configuration, or report later
than the valid time rejects the branch. Merely remaining legal is insufficient.
There is no free retiming or fresh action-rule evaluation during prepared
validation. Ordinary preparation-off validation remains its frozen behavior.

The inherited restart is charged and bounded against same-time loops. The
certificate is specific to this supplied stationary mechanism; it is not a
general anomaly detector or report-conflict reconciliation mechanism.

## 6. Time advance, output and confluence

`ta(s)` is zero in `waking`, `settling` and `ready`. In `computing` it is
`max(0, compute_due-now)`; in `idle`, `max(0, next_wake-now)`, possibly infinity.
External reports never reset these absolute deadlines. The ordinary delay is
d; prepared delay is D. Actual Python execution time does not automatically
advance simulated time.

`lambda(s)` is pure. Only `ready` emits a non-null action already in pending
state, with observation version, start/availability times and decision number.
No projection, selection, accounting mutation or randomness occurs in output.
No output occurs when hypotheses are merely constructed or computation ends.

The confluent transition records elapsed time and assimilates the report bag
before handling idle wake, waking, computation completion or settling. The
extra `settling` microstep lets the world's same-time physical transition and
following report output resolve before branch selection. Thus result time and
computation completion may coincide without selecting an unreported outcome.

In `ready`, Parallel DEVS output has already occurred before confluence. A
same-microstep report cannot retract that proposal. The agent records the late
version conflict; the world admits only current-version legal proposals and
retains any rejection. This is staged proposal/admission, not an assertion
that external input can change an already emitted Parallel DEVS output.

## 7. Costs and qualification

One ordinary or prepared package start counts as one deliberation. A two-branch
package adds one extra branch; `likely` adds none. The primary total is physical
operating loss plus deliberations plus extra branches. No discarded branch is
refunded. Parameter b controls declared latency independently of branch price;
b=0 assumes parallel availability, while b=1 charges serial two-branch time.

Qualification is executable in
[test_workshop_contingent.py](../tests/situated_agent/test_workshop_contingent.py):
preparation-off trace parity, zero-delay inertness, window boundaries, hidden
outcome twins, same-time selection, charged likely misses, independent arm
audits, unchanged prototype losses, and certificate tests for no selector
reentry, still-legal stale state, changed configuration and forbidden retiming.
Archive qualification separately checks full assignment coverage, failure
retention, source freeze, summaries, contrasts and branch accounting.

These are engineering checks, not evidence for C6 maintenance, C7 construction,
LLM experiment design, optimal scheduling, or lifetime value. The model and
selector are supplied. The main experiment tests the value and price of
conditional preparation under that explicit restriction.
