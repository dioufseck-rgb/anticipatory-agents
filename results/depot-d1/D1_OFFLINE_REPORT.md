# D1 depot entry: offline development report

25 December 2026. **No paid calls. No agent-performance result.**

The attached redirection has been turned into a draft constitution-ablation
protocol, five manager questions, supplied development worlds, an evidence-only
example packet and an offline qualification runner. The constitution text is
versioned unchanged from the brief. The broader claim remains a research goal.

**Post-result policy amendment, 25 December 2026:** the principal has removed the
5% effect-size threshold as a progression requirement. The next-overhaul-action
contrast improves mean cost by 0.55% over the previously tuned rule. That result
misses the original criterion, which remains recorded below, but does not block
continuing the current case. Practical importance depends on scale, repeated
use and the cost of obtaining the improvement. The integrated-depot and
live-execution requirements remain open. No paid call has been authorized.

## What was run

Run `offline-002` contains 12 designated cases per question: 60 development cases,
plus two declared mechanism-off controls. Seed partitions, source bytes,
constitution text and thresholds were hashed before execution. All designated
cases remain in the results. These are supplied computations, not 60 independent
agents or model builds.

Q2/Q3/Q5 required at least a 5% reduction in mean loss against their named simple
comparator. Q1/Q4 required equal decision loss on every case. Resource overhead is
reported separately; no artificial monetary simulation charge was imposed.
Each row uses its own loss units and must not be added to the others.

| Question | Simple mean loss | Supplied reference | Reduction | Better/tied/worse | Original criterion |
|---|---:|---:|---:|---:|---|
| 1. Filter order | 246.0000 | 246.0000 | 0.00% | 0/12/0 | Pass |
| 2. Next overhaul action | 30.2944 | 30.1284 | 0.55% | 2/10/0 | FAIL |
| 3. Defer maintenance | 394.3649 | 290.3643 | 26.37% | 12/0/0 | Pass |
| 4. Routine night shift | 0.0000 | 0.0000 | — | 0/12/0 | Pass |
| 5. Corrective peak cover | 109.1667 | 32.3333 | 70.38% | 12/0/0 | Pass |

## What the comparisons mean

**1. Filter orders.** Net requirements rounded to supplier pack size produce the
same loss as enumerating candidate order quantities through an inventory rollout.
The 12 answers tie. This is a useful restraint case, not evidence that an LLM
would avoid unnecessary modeling.

**2. Next overhaul action.** A supplied native PythonPDEVS model considers each
legal next action and all still-unobserved first-inspection outcomes. Every
branch then follows the same previously tuned priority rule. An independent
calendar implementation scores those choices. The rule receives known structure
and the true failure probability, so it is a privileged engineering comparator.

This is one next-action comparison at the third nontrivial decision in each
operation, **not a comparison of full receding-horizon policies**. Ten cases tie;
two improve. In case 5, starting B has expected cost 4.94515; starting D has
2.988; starting E has 6.5835; waiting has 7.86825. The reference picks D, while the
rule picks B. That real local gain is too sparse to clear the aggregate gate.
The supplied rule is part of the reference's continuation; no agent learned it.

The original threshold miss does not establish that the improvement is
unimportant. The measured absolute difference is 0.1660 weighted-tardiness units
per designated decision, with two improvements and ten ties. Its economic value
and generalization are unmeasured. A full sequential comparison would require a
new, explicitly frozen protocol, but increasing the percentage is not a
prerequisite for proceeding. Do not swap seeds or remove ties to enlarge it.

**3. Deferring maintenance.** The simple comparator carries monthly backlog
forward but omits extra work caused by follow-up visits to deferred jobs. The
full stock-flow recurrence includes it. Both compare retaining the plan with
buying no planned capacity in months 1–3, under identical supplied costs.

For the first case, omitting that mechanism predicts 13 work packages at year
end after deferral; the full dynamics predicts 53.6822. The simple calculation
recommends deferral, costing 306.4985 in the true fixture; retaining capacity costs
288.115. Across 12 cases the full mechanism lowers mean decision cost by 26.37%.
An independently coded direct recurrence yields the same values. **This is
value from a consequential mechanism, not proof that a particular simulation
formalism is required.** The hidden coefficient is absent from the public packet;
historical work ledgers expose observations from which it could be estimated.

**4. Routine night shift.** The workload fits the existing roster and deadlines.
The average-capacity check and native queue model both decline the added shift;
all 12 losses are zero. This says the additional computation brings no operating
gain on these fixtures.

**5. Corrective peak cover.** Average capacity covers total work but misses the
concentration of arrivals. In the first case utilization is 58.33%; the current
roster costs 82.5 in lateness, while paid relief costs 29 including remaining
lateness. Across the cases the reference improves cost by 70.38%. An independent
reservation/calendar calculation matches the DEVS completions exactly. The
average-only comparator is deliberately limited and is not the strongest
possible non-simulation method.

## Controls, resource accounting and verification

Removing revisit feedback in the designated Q3 control makes both methods choose
deferral at cost 234.95. Spreading the same Q5 work evenly makes both decline
extra cover at cost zero. These two predeclared controls are diagnostic examples,
not a separate replicated study.

Local elapsed calculation times, summed across 12 cases:

| Question | Simple calculation | Supplied calculation |
|---|---:|---:|
| Q1 | 0.0216 ms | 0.2190 ms |
| Q3 | 0.1681 ms | 0.1899 ms |
| Q4 | 0.0229 ms | 8.7944 ms |
| Q5 | 0.0217 ms | 8.4770 ms |

These `perf_counter` timings are local wall-clock measurements, despite the
legacy `*_cpu_seconds` field names. They exclude the independent audit where
separately measured. They are not reliable speedup estimates, LLM latency or
lifetime-cost results. Q2 elapsed qualification time includes repeated native and
independent runs and is not a deployable planner benchmark.

- 47 tests pass: 19 new D1 checks plus 28 existing E8 boundary/admission/evaluator
  checks. The retained test log records the exact execution.
- All 60 designated numerical comparisons agree with the independent reference.
  Q2 includes 20,086 matched returned state snapshots and no trace mismatches.
  The largest stock-flow cost discrepancy is floating-point rounding below
  2e-13.
- The queue world is a native autonomous PythonPDEVS atomic model. Queue,
  commitment and completion changes happen inside its transitions. At tied
  times it completes work, records arrivals, then dispatches. It does not replay
  a precomputed schedule. Its independent checker is restricted to the
  equal-duration job family used here.
- The backlog world is explicitly a monthly discrete-time stock-flow model,
  with opening stock, incoming work and revisit work applied before capacity.
  It is not described as DEVS.
- Public export tests reject added files, changed bytes, hidden score fields,
  repository paths and method-directed replacement questions. Keyword scanning
  is a regression check; it does not prove absence of all semantic cues.

## Example packet and evidence limits

`offline-002/Depot_D1_Example_Packet.zip` contains seven public files only:
manager questions, specifications, authority, tool availability, operating
records, goals and the manifest. It contains no constitution, evaluator source,
mechanism inventory, scores, expected actions, true failure rate or internal
phase snapshot. The constitution is appended only in the treatment arm later.
The evaluator companion and held-out overhaul records stay outside the ZIP.

The public evidence distinguishes overhaul, routine service, corrective work,
annual maintenance and stores. Q3 has an explicit annual reconciliation between
archived records and the current register. Q4/Q5 historical shift records use
fewer jobs, different identifiers and offsets; target completions are not copied.

Nevertheless, this is **a set of synthetic development vignettes under a depot
handover**, not yet a fully integrated operational history. The annual and shift
worlds do not share one evolving state. Q4/Q5 supply deterministic target arrivals
and work durations; they do not test uncertain forecasts or non-stationarity.
Some procedures fully specify the small queue mechanism. A general model-building
claim cannot be inferred from solving those cases. Only the overhaul component
currently has the E8 temporal held-out/admission path. Other tasks need their own
sealed evidence checks and integrated episode adapters.

## Protocol and next decision

The primary contrast is the same LLM, tools, evidence, effort, memory and budget,
with or without the version-1 constitution. Both may build models. Computed
selection remains a component diagnostic, not an agent. The unit is one depot
entry spanning five correlated tasks; artifacts persist within an entry and
never cross into its paired control.

The proposed paid stage is two paired calibration blocks under $50, then eight
fresh paired pilot blocks within $250 total, subject to pricing. These are
**approval proposals, not estimates or authorized spending**. The 48-build E8
proposal remains unexecuted. No key was used or requested.

Before any paid run:

1. Replace the separate vignettes with a coherent depot episode and implement
   task-specific evidence-only admission, isolated execution and live adapters.
2. Set numerical competence tolerances and freeze the common tools, question/
   trial charges, fallback behavior and bounded call accounting.
3. Approve the narrowed initial claim, the two-arm comparison and any spending.

Continue the existing Q2 case under the amended policy. Report absolute and
relative benefits, build/use/maintenance costs and the reuse horizon at which
they might break even. Do not infer repeated-operation savings from this small
single-decision diagnostic. The separate proposed live success criteria have
not been waived by this amendment.

The broad faster/cheaper-than-engineering claim still needs prospective
engineering-effort accounting, repeated operation, maintenance and an unchanged
agent in another domain. Neither transfer nor build-once lifetime savings has
been measured here. The next useful work is offline design/integration with the
current cases; the 5% benchmark is no longer a stop rule.

## Reproducibility and retained attempts

```bash
python -m studies.depot_entry_d1.qualify --out results/depot-d1/new-local-run
python -m unittest tests.test_depot_d1_worlds tests.test_depot_d1_packet \
  tests.test_e8_packets tests.test_e8_admission tests.test_e8_evaluator -v
```

Use the repository's PythonPDEVS environment. The runner accepts no `--live`
option and makes no provider calls. It requires a fresh output directory.

`offline-001` is retained as an invalidated engineering attempt: a timing-only
source correction arrived during execution, and the post-run source-hash check
correctly failed. `offline-002` repeats exactly the same cases and thresholds
under the corrected source freeze. Their decision losses and packet bytes agree;
source hashes remain unchanged throughout the final run. This is a verification
rerun, not an independent replication or a favorable-case selection.

The later threshold-policy amendment changes the current protocol and runner,
not the archived run. Reproduce its exact frozen source from local commit
`a22b77f6c897befb6c615165993faab3a8571bd9`. Frozen summaries, source manifests,
case journals and packet bytes have not been rewritten to mark Q2 as passing.

- Constitution text SHA-256: `0cee878a1a2f8557200551fb899910ee4b4ff2dc0fab01337bd2608a9d29431b`
- Final pre-run freeze SHA-256: `836b8de72fbc5d9a72da84b038f828068d0f66797fa030cf86b666a656feded8`
- Packet freeze SHA-256: `9e030024c62e1e53b0096727453fe21109a09c9bedca1799ee54e4271b40c125`
