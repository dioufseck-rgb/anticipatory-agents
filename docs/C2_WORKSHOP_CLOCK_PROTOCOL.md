# C2-WORKSHOP-0: running-clock workshop integration and offline probe

25 December 2026. Development protocol v0.1. Written before the offline probe;
the run manifest fixes the executable source, inputs and seed assignments before
tuning. This advances the roadmap from the one-job clock qualification to the
coupled B2 workshop. It is not a confirmatory E3 experiment, a paid LLM study or
evidence for all C1–C8 claims.

## 1. Question and scope

Can the existing two-machine workshop and supplied action selector operate under
the shared native DEVS scheduler, with physical events continuing during
deliberation? Under the same information, selector and delay, how do reports,
periodic attention, simple event alarms and model-derived alarms compare?

The primary selector is the existing supplied `fixed_rule_v1`. This makes the
offline probe inexpensive and isolates the scheduling layer. It does not test
LLM decision quality, model construction, experiment-design competence or
repair. Four separate computed-selector diagnostic episodes use eight complete
paired futures; they are not pooled with the primary fixed-rule results.

Prior expectation: the model timer may tie the simple event timer. A gain over
a report-driven agent that misses silent readiness is insufficient by itself
to show that model-derived timing improves on a strong simple timer. All tied,
losing, incomplete and rejected-action cases remain in the results.

## 2. Physical world and observations

Use the stable B2 mechanism: five jobs, two machines, one shared technician,
non-preemptive setup/processing/inspection/rework, known first-inspection failure
probability 0.3 and guaranteed second-inspection success. Setup and inspection
occupy the technician. Processing and rework occupy their machine only. A job
retains its machine until it passes inspection. The original weighted-tardiness
norm is unchanged.

The new coupled world evolves through native PythonPDEVS transitions. Every
physical event and proposal admission is retained in a world trace. A separate
calendar implementation validates physical evolution and action legality.

Reports are supplied clean typed state, not LLM interpretations. Two notification
modes are tested:

| Mode | Reported physical events |
|---|---|
| `all` | All ordinary release and phase-completion observation epochs |
| `readiness_silent` | Suppress notifications caused solely by processing/rework completion; other reportable events remain visible |

Processing and rework still complete physically under silence. If a simultaneous
reported event occurs, the common settled snapshot can reveal a readiness change
that would otherwise have been silent. This is legitimate shared information,
not a controller-specific notification advantage.

All controllers receive identical initial job descriptions, mechanism rules,
known failure probability, report policy and own computation delay. A controller
may infer a silent deterministic transition using its model. It cannot inspect
the private world outcome stream or authoritative state between reports.

First-inspection outcomes are revealed only by the actual completion report.
Every report mode preserves those outcome reports. The planning adapter may
advance deterministic mechanisms only up to the next unresolved first-inspection
outcome. It must not use a default pass or an actual future draw to project past
that barrier. The present shared selector conservatively proposes no operational
action when its availability projection crosses the barrier, then waits for the
report and revalidation. It does not yet reason about whether a particular
action might be safe under every possible inspection result.

## 3. Shared decision and delay semantics

The same action selector is used by every clock policy. It projects known model
dynamics to the proposed action-availability time, subject to the inspection
uncertainty barrier, and applies `fixed_rule_v1` to that projected situation.
The action is a proposal, not an irrevocable commitment until the world admits
it against current physical legality and the applicable observation version.

The supplied delay is charged as simulated time to **every decision start**,
including a forced or no-action decision. Attention is likewise charged to every
decision start. Report-triggered decisions, timer-triggered decisions and
restarted invalid computations are all included. Internal completion/output
microsteps are not new charged decisions.

This deliberate constant service-time model avoids defining delay from an
action set that itself depends on future delay. It is not a measured LLM latency
model, nor a claim that forced actions should require expensive reasoning. A
fast path for forced actions is a later, separate ablation.

All arms can react to reports while idle. Reports arriving during computation
change the evidence used for revalidation; they do not freeze the world or
refund work. The scheduler stages output after computation. Same-round stale
proposals must be rejected or revalidated under the world's explicit admission
contract. Committed plant work is non-preemptive regardless of controller mode.

## 4. Clock comparators

| Policy | Subsequent idle wake rule |
|---|---|
| Report-driven | No proactive idle timer; wait for reports |
| Periodic | Absolute cadence from epoch zero, with separately tuned period; skip busy ticks |
| Simple event timer | Alarm before the earliest known plant transition/release, accounting for the supplied delay |
| Model timer | Use native model advancement to find a future action-changing milestone, accounting for the supplied delay |

Both timer procedures use only public/model state. At an unresolved inspection
boundary they cannot condition an action on an unseen outcome. The executable
timer definitions, expired-timer recovery and same-time handling are fixed in
the source manifest before the sweep and specified in
[WORKSHOP_CLOCK_SPEC.md](WORKSHOP_CLOCK_SPEC.md).

Both timer variants start from the **same projected post-action state**: project
to the current decision's availability time and, if an action is proposed, apply
that proposed action to the planning copy. This is provisional planning, not a
claim that the physical world has accepted the action. The simple timer uses the
earliest known pending transition or release from that state. The model timer
advances through deterministic events that leave the legal-action set unchanged,
stopping at the first change or unresolved inspection barrier.

For a deterministic milestone at `e`, the raw target is `e - delay`; for an
unresolved inspection result, it is `e`. The simple-timer callback returns the
target cached by the decision rather than recomputing from the older mapped
snapshot before the action receipt. Thus both alarms include the same proposed
commitment and information. A target overtaken while the current computation
finishes triggers bounded immediate replanning; negative time advances are not
scheduled. A defensive target at or before the decision-start time is replaced
by the next strictly future physical event, or no timer if none exists.

The workshop enables an extra nonemitting wake-settling microstep before a
charged decision starts and a report-settling microstep before result validation.
This allows the world's post-transition reports to arrive before a coincident
timer uses state. It avoids giving a report-driven controller information that
a timer-driven controller misses solely because of microstep ordering.

The simple timer is allowed to use known commitment end times, job releases and
the delay. It is not weakened by withholding an obvious alarm. The model timer
is not given exact optimal action values, an optimum policy or hidden event
times. Model-based action selection and alarm derivation are distinct uses of
the model; the primary comparison varies only the latter.

## 5. Stage 1: legacy-equivalence gate

Use the 12 development case inputs below, all ordinary reports, zero attention
cost and zero computation delay. Replay the same per-job actual inspection
outcomes in the legacy and new worlds. The supplied fixed rule is identical.

Require the new report-driven controller to reproduce the legacy sequence of
committed start/inspect actions and their times, job completion states and
realized operating cost. Compare physical traces at corresponding event epochs.
Retain explanatory differences in report/acknowledgment or no-action microsteps
rather than silently treating those as physical discrepancies.

A periodic controller may introduce additional between-event decisions. Its
trajectory need not equal a legacy event-driven controller merely because
attention and delay are free. Thus its physical legality is independently
checked, but legacy action-sequence equality is not imposed on it as an invalid
requirement. Timer parity may also be checked where timers collapse onto the
same reported epochs.

Stop before interpreting Stage 2 if the mandatory report-driven equivalence or
independent physical audit fails without a resolved, recorded explanation.

## 6. Stage 2: predeclared exploratory grid

Use the existing five-job B2 generator through the ED1 host adapter; its time
parameters retain the existing half-unit conversion. Store complete input
snapshots and all source hashes in the run manifest before tuning.

| Item | Value |
|---|---|
| Tuning cases | 8; generator seeds `733000 + i`, `i=0..7` |
| Development cases | 12; generator seeds `734000 + i`, `i=0..11` |
| Notification modes | `all`, `readiness_silent` |
| Attention charge | 0, 0.1, 1 |
| Delay per decision start | 0, 0.5, 2 |
| Period candidates | 0.5, 1, 2, 4 |
| Tuning world-outcome seeds | `1733000 + i`, `i=0..7` |
| Development world-outcome seeds | `1734000 + i`, `i=0..11` |
| First-inspection failure probability | 0.3 |
| Episode horizon | 100 |
| Primary action selector | Supplied `fixed_rule_v1` |

The manifest fixes the actual per-job outcome assignments before execution,
using the separate world seeds above and the existing ED1 world law. For a given
case, all policies and dial settings use the same per-job inspection outcomes.
The outcome generator, seed assignment and realized draws are retained for
reproduction and are not controller inputs.

The secondary computed-selector diagnostic uses development case indices 0 and
1 with report-driven and model-timed control, `all` notifications, zero delay
and zero attention charge. Each query requests eight complete paired futures.
Its planning seeds are `2734000 + case_index`, separate from actual-world draws.
The two report-driven computed episodes are also compared with the equivalent
legacy computed selector. These four diagnostic episodes remain separately
labeled and do not tune the primary clock procedures.

At each of 18 dial settings, tune the periodic policy using only its eight
tuning cases. Select lowest mean total cost, breaking ties by fewest mean
decision starts, then largest period. Apply that period unchanged to all 12
development cases. Do not choose a period separately for each development case.

The primary grid comprises 576 tuning runs (`18 × 4 × 8`) and 864 development
runs (`18 × 4 × 12`), totaling **1,440 runs**, in addition to 12 parity episodes
and four computed-selector diagnostics. These small case counts
support development and failure diagnosis, not a population-level superiority
claim. Repeated dial applications are not independent cases.

## 7. Norm and accounting

For each completed job `j`, retain ordinary weighted tardiness:

`weight[j] * max(0, completion[j] - due[j])`.

At the fixed horizon, charge each unfinished job:

`100 + weight[j] * max(0, 100 - due[j])`.

Operating loss is the sum of completed-job tardiness and these unfinished-job
terminal losses. Retain an unfinished-operation indicator and the count/list of
unfinished jobs separately. An incomplete operation is never assigned zero cost
or dropped from averages.

Total objective for the synthetic attention sweep:

`total_cost = operating_loss + attention_charge * decision_starts`.

Attention units are synthetic operating-loss units, not API dollars. Report
operating loss, attention cost, decision starts, host runtime, model work and
failures separately. No API cost is incurred. Do not label a successful policy
as optimal: the exact B2 solver for the old event-driven problem is not an exact
reference for this running-clock, attention-charged policy class.

## 8. Required outputs and checks

Retain the manifest, selected periods and tuning results, every case outcome,
the agent/world traces required for the independent audit, and a summary of all
dial settings. Every completed assignment is checkpointed into the assignment
journal with a trace identity. Identical canonical trace bundles may be stored
once by content hash; the assignment count and every assignment's outcome remain
intact. An index resolves each identity to a compressed chunk or the pending
checkpoint. This is lossless deduplication, not sampling or dropping traces.

If simulation, parity or independent audit fails, retain the failure identity
and partial native record where available and stop interpretation. At successful
completion, verify that the assignment journal and final record collection are
identical before compressing the journal. The final source hashes must equal the
pre-run manifest. Report:

- Paired operating and total-cost differences across policies.
- Completed operations, unfinished jobs and terminal-loss contributions.
- Decision starts, stale/invalidated decisions, rejected proposals and elapsed
  host time.
- Native/calendar agreement and legacy-equivalence status.
- Cases where model and simple timers tie, and where either loses.

The independent check must verify resource conservation, non-preemption,
inspection-outcome revelation, legal starts/inspections, action times, completion
times and horizon accounting. It may use the recorded actual outcomes for audit
but must not supply them to an agent. Use absolute differences when an appropriate
reference cost is zero. This probe does not certify the program's 10%/5%
headroom thresholds because no matching exact optimum has yet been established.

On an unexplained mismatch, preserve the failed run and stop interpretation.
Amend code/protocol explicitly before rerunning. Do not drop cases, change timer
rules or tune on development outcomes while retaining the same study version.

## 9. What follows

Passing the integration gate establishes that the architecture can run a coupled
world on its own clock while decisions are pending. The probe measures how the
declared clocks behave with supplied mechanisms, delays and clean reports.

If the model timer ties the simple timer, retain that result and examine whether
more selective wake decisions, costly noisy notifications or coupled action
windows offer additional headroom. Do not manufacture a positive result by
removing the successful simple comparator. Live LLM selection, messy mapping,
unknown delays, model mismatch and structural maintenance remain separate
experiments.
