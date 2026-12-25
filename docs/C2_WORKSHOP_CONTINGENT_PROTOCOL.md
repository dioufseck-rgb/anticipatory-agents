# C2-WORKSHOP-2: preparing for a result before it is known

25 December 2026. Development protocol v0.2, reviewed before the main run.
Offline experiment with supplied components. No LLM or API calls.

Version 0.2 keeps the uploaded v0.1 seeds, design, costs, comparisons and success
criteria. It adds exact prepared-state certificates and stricter independent
archive qualification. The retrospective results below were already visible
when these amendments were made; none is promoted to untouched main-run data.

## 1. Question

A first inspection occupies the technician. No operational action is legal until
it ends, and its result is unknown until then. The C2-WORKSHOP-0 and -1 agents
withhold every action at this point. They wait for the result, then deliberate,
while the technician stands idle.

This experiment asks four questions:

1. Does preparing during the inspection reduce total cost?
2. Does preparing for **both** results beat preparing for the **likely** result only?
3. Does a model-derived clock add anything over a simple next-event alarm once
   both agents prepare?
4. Does the preparation need its own alarm, or do existing wake-ups suffice?

The proposed wording of C2 under test is:

> An anticipatory agent prepares conditional responses to possible futures before
> they occur, and schedules that preparation from its model.

The original wake-timing question remains C2a. This conditional-preparation
question is C2b; a favorable result does not change the earlier clock ties into
evidence for model-derived timing.

## 2. What was known before this protocol

This is not a blind test. The following results shaped the design.

- **Prototype.** 100 cases, input seeds `52000000+i`, world seeds `53000000+i`,
  no gates, extra branch free of time. Mean operating loss against the model timer:
  31.745 to 26.290 at delay 0.5, 37.180 to 26.440 at delay 1, 82.450 to 48.810 at
  delay 2. A simple alarm with branches gave almost the same values.
- **Shakedown of this code.** The first 20 of those cases were run in all arms
  to test the audit. Mean total cost for the model clock, all reports, both gates:

| Delay | Waiting | Likely only | Both, b=0 | Both, b=0.5 | Both, b=1 |
|---:|---:|---:|---:|---:|---:|
| 0.5 | 51.9 | 49.4 | 49.8 | 49.8 | 49.8 |
| 1 | 58.4 | 52.5 | 50.7 | 53.2 | 52.9 |
| 2 | 89.8 | 78.8 | 66.5 | 82.2 | 89.8 |

- **C2-WORKSHOP-1.** An independent execution of the frozen design gave exact
  ties among the simple, algebraic and native timers whenever both gates were on.
  That run is not yet published on this branch. The algebraic and native timers
  matched on 576/576 traces, so only the native timer is retained here.

Expected outcome: preparation helps; the advantage of a second branch depends
on its price in time. The main run uses untouched seeds and can contradict this.

## 3. Common contract

The physical world, reports, information limits, action rule (`fixed_rule_v1`),
versioned proposals and admission checks are those of C2-WORKSHOP-1. Horizon 100.
Unfinished jobs keep their declared terminal loss. First inspections fail with known
probability 0.3; second inspections pass. Actual results stay inside the world and
evaluator until the inspection ends.

## 4. Preparation arms

| Arm | Behavior |
|---|---|
| `none` | Waits for the result. Reproduces C2-WORKSHOP-1 trace for trace. |
| `likely/lead` | Prepares for a pass only. A failure forces a new, charged deliberation. |
| `conditional/coalesced` | Prepares both results if another wake happens to fall in the window. |
| `conditional/lead` | Prepares both results and schedules a wake for this purpose. |

`likely` is the strong simple comparator. It separates the value of thinking early
from the value of considering more than one future.

### Preparation window

Let `d` be the deliberation delay, `b` the extra time for the second branch as a
fraction of `d`, and `R` the known end time of the inspection. Preparing takes
`D = d(1+b)` for two branches and `D = d` for one. An agent that starts at `t` prepares when

`R <= t + D` and `t + D < R + d`.

The first condition means the plan is ready no earlier than the result. The second
means it is ready before an agent that waits. Ties wait. At `d = 0` the window is
empty, so preparation must have no effect.

An inspection lasts 1 or 2 time units. After it starts, a window exists only if
`b*d` is shorter than the inspection. **At `d = 2, b = 1`, conditional preparation
is therefore predicted to equal waiting.**

### Lead alarm

The C2-WORKSHOP-1 timers target the result time `R`. A lead alarm targets `R - D`.
Only timer clocks may use one. Report-driven and periodic agents keep their
original wake privileges.

### Attention gates

Gates follow C2-WORKSHOP-1, with one addition. Inside a preparation window, the gate
skips deliberation only if no prepared result would leave an operational action legal.

## 5. DEVS semantics

| Element | Meaning |
|---|---|
| State | `pending` holds the prepared branches: result to action and next wake |
| Time advance while computing | `D` for a prepared plan, `d` otherwise |
| External transition | Reports update the mapped state; the computation continues |
| Internal transition at completion | The branch is selected after all reports at that instant have settled |
| Output | The selected action, through the unchanged versioned proposal port |

Branch results are hypotheses given to the public planning model. Selection reads
only `observed_first_inspections` from a delivered report. If the reported result was
not prepared, the plan is invalidated and a new charged deliberation starts. A
selected action is checked against the current state before it is proposed.
The complete implemented atomic/coupled specification is
[CONDITIONAL_PLAN_DEVS_SPEC.md](CONDITIONAL_PLAN_DEVS_SPEC.md).

In v0.2 every prepared branch stores its exact effective time, expected public
state, observed outcome history and model/rule/configuration contract. At use,
known-dynamics projection must match this certificate. A still-legal action is
not sufficient after state or configuration changes. Validation does not rerun
the rule, change the action or retime the certificate for free. A mismatch
enters the existing charged replan path. The `none` comparator preserves the
frozen C2-WORKSHOP-1 behavior. Because the preparation window requires readiness
at or after the result, this implementation does not add a long-lived armed
cache or a new cache-expiry wake privilege.

## 6. Costs

`total = operating loss + deliberations + p * extra branches`

A two-branch plan has one extra branch. The primary price is `p = 1`: two branches
cost as much as two deliberations. Prices 0 and 0.5 are reported on the same
trajectories. All units are synthetic loss units, not dollars.

Time and price are separate. `b = 0` represents branches computed in parallel.
`b = 1` represents branches computed one after the other.

## 7. Design

| Item | Specification |
|---|---|
| Tuning cases | 12; inputs `745000+i`, worlds `1745000+i` |
| Development cases | 32; inputs `746000+i`, worlds `1746000+i` |
| Regimes | all reports with both gates (primary); all reports, no gates; silent readiness, both gates |
| Delays | 0 (negative control), 0.5, 1, 2 |
| Extra branch time `b` | 0, 0.5, 1 |
| Clocks | report-driven, periodic, simple next-event, native model |
| Period candidates | 0.5, 1, 2, 4; tuned separately for each arm on tuning cases |

At positive delays, report-driven and periodic clocks run `none` and
`conditional/coalesced` (`b` = 0, 1). Timer clocks also run `likely/lead` and
`conditional/lead` (`b` = 0, 0.5, 1). At delay 0, all clocks run `none`, and timers run
`conditional/lead` as an inertness check.

This gives 198 development cells x 32 cases = **6,336** episodes, and
30 tuned periodic cells x 4 periods x 12 cases = **1,440**. Total: **7,776**.

The unit of analysis is the case. Settings do not multiply the number of cases.

## 8. Analysis fixed before the run

**Primary cells:** model clock, all reports, both gates, `conditional/lead`, at the
nine combinations of delay and `b`. Two questions are asked in each cell:

- **Q1:** both results against waiting.
- **Q2:** both results against the likely result only.

A cell is **supported** when the paired mean difference in total cost has an interval
wholly below zero, and the reduction is at least 5% of the comparator's mean cost.
Intervals are paired percentile bootstrap with 10,000 draws, Bonferroni-adjusted for nine
cells within each question.

There is no pooled verdict. The result is a map of cells. The wording follows it:

| Result | Statement about C2 |
|---|---|
| Q1 and Q2 supported at `b = 1` in at least two delays | Conditional preparation is supported even when branches are computed serially |
| Q1 and Q2 supported only at `b = 0` or 0.5 | Conditional preparation is supported where branches can be computed quickly or in parallel; name the cells |
| Q1 supported, Q2 not | The value is in preparing early; a single forecast suffices in this workshop |
| Q1 not supported | No support here for the proposed wording |

**Secondary, unadjusted:** `likely/lead` against waiting; model clock against
simple alarm within each preparation arm; lead alarm against coalesced; the other two
regimes. If the clock contrast is within 1%, attribute the gain to preparation and
not to the model-derived clock.

**Descriptive:** the share of delay loss recovered, relative to the same rule at zero
delay. This is a same-rule reference, not an optimum or a bound.

## 9. Qualification

- `none` reproduces the C2-WORKSHOP-1 implementation trace for trace.
- Zero-delay preparation equals zero-delay waiting.
- The code reproduces the prototype's case-level losses.
- Changing the hidden results leaves every agent record before the first
  revealed difference unchanged.
- Prepared validation does not invoke the selector again. Still-legal stale
  states, changed configuration and attempted retiming reject the certificate.
- An evaluator recomputes every window, duration, gate verdict, prepared action and
  selection from public reports. It uses the calendar oracle and the separate `b2_use`
  implementation of the rule, and imports no agent code.
- The independent archive verifier reconstructs the planned assignment set,
  including every tuning period and development arm; rejects missing or duplicate
  assignments; checks stored branch certificates and source hashes; and recomputes
  tuning choices, costs, summaries and paired contrasts. Agreement among a
  self-consistent subset of records is insufficient.

Any audit or parity failure stops the run and retains the failed assignment. The
trace archive is checkpointed after each design cell; the journal after each episode.

## 10. Limits

- The mechanism, failure probability and delay are supplied and correct.
- Two branches suffice because one binary result is pending. Larger outcome sets
  would raise the price of preparation.
- An agent that adds branches only while time remains is not tested. It could
  dominate both prepared arms at `b > 0` and is the natural next policy.
- The rule is not optimal. A better selector could change the size of the gain.
- The result cannot establish LLM competence, model construction, repair or
  lifetime value.

## 11. Commands

```bash
python -m pytest -q tests/situated_agent
python -m studies.situated_agent.workshop_contingent_experiment --smoke --out /tmp/c2w2-smoke
python -m studies.situated_agent.workshop_contingent_experiment --out results/architecture/workshop-contingent-001
python scripts/audit_workshop_contingent_archive.py results/architecture/workshop-contingent-001
```

Run the main command from a clean commit. The manifest records the commit, source
hashes and whether the worktree was clean. The smoke run uses separate seeds and
is labelled as not evidence.

The main runner must refuse a dirty worktree and source changes during execution.
Finish qualification and commit the reviewed implementation before collecting
the 7,776 main assignments. Tests and smoke runs are not those assignments.

## 12. Pre-main review amendments

- v0.2 removes an inherited free selector reevaluation from prepared-branch
  validation. The prepared artifact now supplies the response; current evidence
  checks its state/configuration certificate. This is an implementation correction,
  not a new action rule, cost weight, seed range or favorable-cell selection.
- v0.2 requires exact archive completeness and clean source freezing rather than
  checking only the internal consistency of whatever assignments were retained.
- The 100-case prototype and 20-case shakedown remain retrospective development
  evidence. Qualification replays may verify them but cannot make their cases
  fresh. The main tuning/development seed ranges in section 7 remain unchanged.
