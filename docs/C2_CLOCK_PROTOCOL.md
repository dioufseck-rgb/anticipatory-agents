# C2-CLOCK-0: native scheduler qualification and offline timing sweep

25 December 2026. Development protocol v0.1, written before the sweep. This is
an offline engineering and headroom experiment, not the confirmatory workshop
E3 study and not a test of an LLM's ability to build, map, diagnose or repair.
No LLM calls, API credentials or paid services are used.

## Question

Can the native phased agent execute report-driven, periodic and model-derived
wake policies correctly, while physical time continues during deliberation?
Under identical information and action selection, how do attention cost and a
silent readiness time affect those policies? Does a simple timer already capture
the value on this deliberately minimal case?

Prediction fixed before the sweep: the model timer and the supplied simple
deadline timer can choose the same wake time and should tie. Any advantage over
report-driven or periodic attention therefore does **not** establish that an
explicit model is uniquely necessary. It qualifies timing semantics and exposes
the available mechanism before a coupled-workshop test.

## World and information

One job is initially in a non-preemptive preparatory commitment. Preparation
finishes at known time `r`; the job then becomes ready. The controller may start
its non-preemptive execution only when ready. Execution takes `d` time units.
Completion time is `finish`; the due time is `r + d + slack`.

The world is a native PythonPDEVS model. Preparation, readiness, action admission
and completion occur inside transitions. A separate analytical/calendar
implementation checks the traces and costs; its internal state and reference
values are never supplied to a controller.

All controllers initially receive the same values of `r`, `d`, `slack`, weight,
deliberation delay, horizon and report policy. Thus an unannounced readiness
event is **silent but inferable**, not unknowable. The announcement dial controls
whether a readiness report is sent at `r`; all arms receive the same report
channel. Every arm reacts to a received report when idle. Reports may arrive
while computation is pending; an explicit revalidation check may preserve a
decision when a report merely confirms its assumptions.

There is no hidden stochastic future in this qualification case. Case generation
varies the known situation. There are no action grades, reserves, queues, unknown
parameters or structural changes.

## Common decision and timing machinery

Every arm performs and pays for an initial decision at `t=0`. The action selector
is shared: if the projected time at which its result becomes available is at or
after readiness, propose `start`; otherwise propose no operational action.
The world still rejects an action that is physically illegal when received.

Deliberation takes the supplied constant delay. The operation evolves during
that interval. The selector does not receive an oracle answer or a controller-
specific action-quality advantage. A wake is charged when a decision starts;
invalidated computations and unnecessary decisions remain charged.

| Arm | Subsequent idle wake policy |
|---|---|
| Report-driven | No self-scheduled wake; incoming reports can wake it |
| Periodic | Absolute cadence from zero, with a separately tuned period; ticks while busy are skipped, not queued or used to reset the cadence |
| Model timer | Derive the next useful decision time `r - delay` from the supplied readiness model |
| Simple timer | A supplied deadline alarm using the same known readiness and delay; deliberately capable of matching the model timer |

All arms have the same internal computation-completion and output phases, even
when their idle wake policy is report-driven. Those internal events are not
additional charged decisions. Output proposals carry a state/version context;
the world validates current legality before commitment. The same-time protocol
is specified in [AGENT_DEVS_SPEC.md](AGENT_DEVS_SPEC.md).

The common action selector uses the supplied native readiness forecast in every
arm. The simple timer's alarm calculation itself is a formula. It is therefore
a simple **timing** baseline with model-based action selection held fixed, not
a wholly model-free controller. After proposing the one required start, all
arms passivate their proactive timer; later reports can still wake them.

## Fixed case and dial manifest

Cases use a local seeded pseudorandom generator. The exact generator and ordered
manifest are saved with the run, along with source hashes. No case is dropped
because a comparator ties or wins.

| Item | Fixed specification |
|---|---|
| Tuning cases | 32 cases, seeds `731000 + i`, `i=0..31` |
| Development cases | 64 fresh cases, seeds `732000 + i`, `i=0..63` |
| Readiness | Half-unit grid from 6 through 14, inclusive |
| Execution duration | Integers 1 through 4 |
| Slack | One of 0, 1, 3 |
| Lateness weight | One of 1, 4, 10 |
| Readiness announcement | Off, on |
| Attention cost per decision start | 0, 0.1, 1 |
| Deliberation delay | 0, 0.5, 2 |
| Period candidates | 0.25, 0.5, 1, 2, 4 |
| Observation horizon | `H = 32` |

Readiness exceeds twice the largest deliberation delay, so the initial decision
finishes before the useful later wake. This isolates the basic clock comparison;
it does not test overlapping multi-stage computation plans.

For each of the 18 dial settings, choose the periodic setting with the lowest
mean total cost on its 32 tuning cases. Fix a deterministic tie rule in the run
manifest and apply the selected period unchanged to the 64 development cases.
No per-development-case optimization of the periodic comparator is allowed.

## Norm, references and outcomes

Completed operation loss:

`operating_loss = weight * max(0, finish - due)`.

If the job is not completed by `H`, retain a failed-operation indicator and use
the predeclared terminal loss:

`operating_loss = weight * max(0, H - due) + 20`.

The attention-inclusive objective is:

`total_cost = operating_loss + attention_cost * charged_decision_starts`.

Attention cost is expressed in the same synthetic utility units as tardiness
for this experiment only. It is not an API dollar estimate or a conversion of
human time into money. Record elapsed runtime separately.

Under this fixed decision skeleton and case range, an information-matched timer
reference makes the mandatory initial no-action decision and then starts a
second decision at `r - delay`, completes the job at `r + d`, and incurs zero
tardiness plus **two attention charges**. This is an attainable supplied-timer
reference under the mandatory initialization constraint, not an unrestricted
policy optimum. It does not establish the workshop's proposed 10%/5% headroom
gates.

Report per arm and dial setting:

- Mean operating loss, attention cost and total cost, separately.
- Decision starts, completed/failed operations, invalidated decisions and
  rejected proposals.
- Completion and first effective-action times; lateness relative to readiness.
- Paired differences against the timer reference and the simple timer.
- Exact equality or discrepancy against the independent calendar checker.

Retain raw case records and at least one complete trace for each relevant
semantic boundary. Percentages are undefined when the reference cost is zero;
use absolute differences there. The entire finite development grid is reported,
including ties and settings with no attention advantage.

## Admission and stop rules

Before interpreting costs, native execution must agree with the independent
checker on physical completion, action timing, charges and failure status to
the declared numerical tolerance. Native tests must cover:

1. A report at an idle wake.
2. A report during deliberation.
3. A report at computation completion.
4. Physical state changing while computation is pending.
5. Absolute periodic cadence after reports and busy intervals.
6. Illegal early action rejection and non-preemption.
7. Bounded zero-time phase progression without a Zeno loop.
8. Exact same-round proposal/report admission boundaries.

Stop the sweep's scientific interpretation on any unexplained native/reference
disagreement. Keep diagnostic outputs, correct the implementation and record
the amendment before rerunning. Do not tune the case grid, timer or periodic
candidate set after viewing performance without labeling a new development
version. No paid follow-on is triggered automatically by a favorable result.

## What a result can justify

Passing checks establishes that the scheduler and synthetic accounting behave
as specified. A timer beating report-driven attention in a silent known window
shows the consequence of missing that window. A timer beating periodic attention
shows a scheduling/attention tradeoff in this case family. A simple timer tying
the model timer limits the claim: the next experiment needs coupled consequences
that cannot be captured as well by that particular supplied alarm rule.

The workshop E3 protocol remains separate and will require its own world dials,
strong simple comparator, independent reference and frozen evaluation cases.
