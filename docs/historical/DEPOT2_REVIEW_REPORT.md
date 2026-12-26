# Depot-2: continuing operation, detection and repair value

25 December 2026. **Offline steps 1–5 complete; stopped for review. No paid calls.**

## Result and scope

The depot now runs for 104 weeks with individual jobs, stochastic arrivals, a shared technician and unfinished work carried through every boundary. Native PythonPDEVS execution agrees with a separately coded event simulator. In 16 fresh paired streams per condition, all three changes harmed decisions made with an outdated model, were detected from operating records, and left positive mean value for a supplied repair.

This establishes a useful setting for studying maintenance. It does **not** establish that an LLM builds, diagnoses or repairs a model. Model parameters and repairs are supplied in this offline comparison. The selector is bounded rollout, not an exact optimizer. The unchanged condition also exposes a weakness: 4 of 16 streams raised false alerts.

Depot-0, Depot-1 and v2 were published unchanged **before** the new work. The remote commit is [`61698c7a`](https://github.com/dioufseck-rgb/anticipatory-agents/commit/61698c7a6e6f2bab7c1539fd46a519a0e457503b), on `architecture/situated-agent`. Its Git tree is identical to local `096f4b8`; the connected publisher assigned different commit metadata. Provider journals and credentials were excluded. The receipt is `results/depot2/PRIOR_STUDIES_PUBLICATION.json`.

## What was built

| Component | Implementation and role |
|---|---|
| Native world | `studies/depot2/world.py`: PythonPDEVS 2.4.2 atomic world, coupled action source, explicit transition and tie semantics |
| Independent check | `independent.py`: separate appointment heap, service, completion, dispatch and failure-acceptance logic |
| Decision reference | `controller.py`: the same bounded paired rollout for outdated, repaired and correct-current models |
| Monitoring | `detector.py`: sequential workload, productivity and failure-exposure checks using completed records |
| Experiment | `offline.py`: hidden changes, component-specific supplied repairs, same-state continuation comparisons and accounting |
| Reproducibility | `parallel.py`, `aggregate.py`: frozen source hashes, disjoint evaluation seeds, complete-worker validation and pooled seed-level intervals |
| Verification | `world_qualification.py`, `audit_independent.py`, and 29 passing Depot-2 tests |

The DEVS specification is `docs/DEPOT2_DEVS_SPEC.md`; the independent review is `docs/DEPOT2_INDEPENDENT_REVIEW.md`. The experiment's scope and information boundary are in `docs/DEPOT2_OFFLINE_SPEC.md`.

### The operating decision

At each weekly boundary, choose 32, 40 or 48 technician hours and authorize 0, 2 or 4 new preventive-maintenance starts. Shifts are eight hours per day. One technician serves one job at a time. A started job retains ownership across shift closure and later weeks; a new decision cannot preempt it. Preventive work receives priority up to the authorized quota; repair jobs otherwise use arrival order.

Each job has an identifier, release, due time, work requirement, remaining work and start time. Two six-unit preventive jobs arrive each week. Ordinary repairs arrive randomly and require two, four or six work units. Arrival intensity varies over a repeating four-week cycle; technician productivity varies by week. Overdue preventive work can generate individual corrective jobs, which compete for the same technician. Completing the preventive job prevents later failures attributed to that job.

The synthetic business norm charges booked labor, overtime, ordinary and corrective lateness, preventive lateness and incident damage. The baseline rates are $60 per booked hour, $90 for hours above 40, $8 per ordinary overdue hour, $12 per corrective overdue hour, $0.10 per preventive overdue hour, and $200 per corrective incident. These are declared benchmark values, not estimates from a real depot.

### Native dynamics and continuity

The native simulator derives work progress, completions and accepted failures inside transitions. It does not replay a precomputed completion schedule. `timeAdvance` and `outputFnc` are read-only. At equal times, completion precedes shift closure, arrivals/failure opportunities, shift opening and dispatch. The clock resolution is one millionth of an hour, matching the installed library's time handling.

There is no year-end clearing operation. Jobs retain identity, due date, remaining work, original start time and ownership; costs and absolute time continue. Tests include JSON serialization and restoration, plus a single native 104-week simulation compared with two serialized 52-week segments. An independently planted active job retained 43 work units at year end and 11 after the following week, with the same owner and start time.

The independent reviewer checked 832 native/reference weeks across eight two-year paths. It also checked the uninterrupted two-year path, serialization and pure time/output functions. The implementations share exogenous random tapes, action validation and record formatting, but not their transition/service logic. This is a functional cross-check, not independent validation of the synthetic business mechanisms.

## Deferral is a real choice

A deterministic two-week fixture exhaustively evaluates all 81 authorized plans. It begins with one urgent eight-unit repair and one six-unit preventive job. Every optimal plan holds preventive work in week one, completes the repair first and completes preventive work in week two. All jobs are finished at the end; the optimum includes the preventive lateness charge.

| Restricted fixture result | Cost |
|---|---:|
| Best plan, including deferral | $3,840.60 |
| Best plan starting preventive work in week one | $4,940.00 |
| Value of initial deferral | **$1,099.40** |

All 81 native/reference costs agree. The fixture disables random arrivals and failures and raises urgent-repair lateness cost; it is an exact witness of the trade-off, not a claim about the full stochastic optimum.

In the 16 unchanged two-year streams, allowing deferral saved a mean **$3,309.55** against forcing preventive release every week, with a paired 95% interval of **−$900.59 to $7,473.50**. The long-stream average benefit is therefore uncertain. This ablation reselects staffing under each restriction, so it measures the policy's access to deferral, not an isolated causal effect holding every later action fixed.

## Frozen offline comparison

There are 16 independent exogenous seeds, each evaluated in all four conditions and all three model references. Each stream lasts 104 weeks. Development used seeds 15000–15003. The final comparison uses 20000–20015; detector calibration uses 32 separate unchanged streams, seeds 10000–10031. Forecast futures use a further separate seed range. Source hashes were checked before and after every worker.

| Hidden condition | Intervention, evaluator only | First changed record, numbering 1–104 |
|---|---|---:|
| No change | Initial law throughout | — |
| Workload | Baseline arrival intensity 4.5 → 6.5, with seasonality retained | 41 |
| Capacity | Mean productive work per busy hour 1.0 → 0.7 | 49 |
| Failure mechanism | Age-proportional failure risk gains an additional threshold effect once preventive work is sufficiently overdue | 57 |

The failure intervention adds 0.35 to daily candidate-failure probability after a quarter-week overdue, with the same cap and one accepted incident per source job per week. These details are evaluator ground truth. Public records omit law parameters, change labels, change times, random marks and simulator instrumentation. The detector does not receive the table above. `results/depot2/example_public_week.json` shows one actual record without stream or seed labels; the experiment archives marked `PRIVATE` must remain outside a future agent's workspace.

All references use a two-week horizon, two paired forecast futures and a stated continuation rule, with a separately declared end-of-rollout liability proxy. Realized operations use the native DEVS world; forecast rollouts use the independently implemented, cross-checked engine. This is a limited planning budget, not proof of optimality or a live agent querying a newly built DEVS model.

- **Outdated:** keeps the initial mechanism throughout.
- **Prompt supplied repair:** after a completed-record alert, installs the true current value of only the component flagged by that alert, effective next week. A wrong-channel alert cannot repair another component.
- **Perfect model:** receives the correct current law immediately, but neither future changes nor future random outcomes. It uses the same bounded planner, so its decisions are not necessarily optimal.

These are computed diagnostic references, not the requested live agent arms. The repaired reference pays no LLM diagnosis, inference, code-generation or migration cost; it represents successful, prompt repair after detection.

### An important development failure

The initial bounded planner repeatedly deferred maintenance while assuming that its future continuation would catch up. Replanning broke that assumption. In one retained development log, the correct-current model incurred roughly $27 million, much worse than the outdated model. Complete trajectories for that interrupted case were not saved; the surviving values are explicitly not fully audited.

The final references therefore share a supplied catch-up safeguard: if maintenance is open at a weekly boundary, that week's selector considers quota four. New preventive work can still be deferred when no maintenance is open. This constrains the policy class; it is not a physical rule or an agent-discovered skill. It directly illustrates why predicting the controller's own later behavior matters. A future live comparison must decide how to expose this safeguard equally or test it separately.

All development attempts, including interrupted runs and the earlier late failure detector, remain recorded in `results/depot2/DEVELOPMENT_ATTEMPTS.md`. No tuning was performed on the final 16 seeds.

## Costs and detection

The table reports mean accrued business cost over **104 weeks**, not annual cost. Work left at the end remains in saved snapshots.

| Condition | Outdated model | Prompt supplied repair | Perfect current model | Median records to matching alert | Detected |
|---|---:|---:|---:|---:|---:|
| No change | $395,280.87 | $395,280.87 | $395,280.87 | Not applicable | Not applicable |
| Workload | $554,843.41 | $521,345.67 | $512,962.64 | 8 | 16/16 |
| Capacity | $722,727.70 | $685,624.26 | $679,719.49 | 6 | 16/16 |
| Failure mechanism | $440,318.48 | $407,662.70 | $405,587.76 | 7 | 16/16 |

Detection counts completed records starting with the first changed week. If the alert occurs in that week's record, the count is one and repair can start the next week. Workload lags range from 1–19 records, capacity from 2–7 and failure from 1–12. No change was missed within the final observation horizon. A matching alert locates an affected indicator; it does not identify the new law or its parameters.

Monitoring uses ordinary-arrival residuals, observed work per busy hour and corrective arrivals relative to preventive-work exposure. Failure exposure is reconstructed from recorded arrivals, due times, completions and linked incidents. It is a record-conditioned compensator approximation; it is not a forecast secretly conditioned on hidden event marks.

The thresholds were calibrated on separate historical policies, then evaluated under the planner's policy. This does not guarantee a particular false-alert rate after the policy changes. **Four of 16 unchanged streams raised at least one false alert.** There was also one pre-change false-alert stream in the failure condition. No post-change alert had the wrong component in this final sample. Oracle repair leaves a correct component unchanged, which is why false alerts do not increase no-change operating costs here. Actual investigation cost and harmful false repairs remain unmeasured.

## Business value remaining after detection

At the outdated controller's first matching-channel alert, the evaluator copies its exact state. It then runs two continuations under paired future disturbances: keep the old model, or install the correct current model. Their cost difference is the remaining recoverable business value. This avoids comparing states already changed by earlier intervention. Non-detection would contribute zero, rather than being dropped.

| Change | Value available with immediately current model | Value left after detection, mean [95% interval] | Weeks still available after detection |
|---|---:|---:|---:|
| Workload | $41,880.77 | **$33,497.75 [$23,622.15, $44,734.30]** | 45–63 |
| Capacity | $43,008.20 | **$37,103.44 [$20,063.74, $57,026.65]** | 49–54 |
| Failure mechanism | $34,730.72 | **$32,655.78 [$24,406.68, $41,746.87]** | 36–47 |

All three changes therefore leave economically nonzero, detectable opportunities under the declared norm. Their paired mean remaining gains are roughly 80%, 86% and 94% of the immediately-current-model comparison, respectively. These are ratios between bounded policy references, not guaranteed fractions of an optimal value; on individual seeds a correct model can lose. One same-state capacity repair lost $13,150.36 despite the positive mean. The 95% intervals resample 16 paired stream seeds, 2,000 times. They cover operating-stream variation, not uncertainty about the chosen world, cost rates, detector design or policy restriction.

The gains are mostly avoided repair delay. For example, after the workload change, the repaired reference spends $8,430 more on labor over the full stream but incurs about $41,881 less repair delay than the outdated reference. The net business gain is meaningful in this synthetic norm without imposing a universal percentage threshold. It is **gross** of the future agent's construction, checking and repair costs.

### Unfinished work and the finite horizon

| Condition | Mean ending work units: outdated / repaired / perfect | Separate liability proxy: outdated / repaired / perfect |
|---|---|---|
| No change | 8.42 / 8.42 / 8.42 | $798.94 / $798.94 / $798.94 |
| Workload | 16.52 / 16.36 / 16.36 | $1,650.35 / $1,799.97 / $1,799.97 |
| Capacity | 30.63 / 27.63 / 27.63 | $4,031.14 / $3,671.04 / $3,671.04 |
| Failure mechanism | 11.34 / 6.20 / 6.20 | $1,280.03 / $710.09 / $710.09 |

The liability proxy is a stated planning approximation, not an exact liquidation price. It is excluded from the main accrued-cost table and shown separately. Snapshot continuation is supported and tested; the finite 104-week report does not establish an infinite-horizon value.

## Execution, tests and reproducibility

The final batch completed all 64 condition-by-seed cases and all 192 main reference episodes, plus the same-state branches and deferral comparison. There were zero paid calls, zero LLM calls and zero failed final simulation runs. Counts include cache reuse explicitly:

| Counter | Final batch |
|---|---:|
| Selector requests / actual selector computations | 26,322 / 6,543 |
| Candidate action evaluations | 41,211 |
| Forecast week simulations | 164,844 |
| Native realized-world week executions | 10,593 |
| Calibration reference-week executions | 13,312 |
| Distinct calibration streams / executions across four workers | 32 / 128 |
| Elapsed wall time on this machine | 57.3 seconds |
| Paid API calls / API spend | 0 / $0 |

Repeated calibration execution is counted as computation, not as 128 independent calibration streams. The code-run count is supplied selector execution, not agent-generated code. Test and audit work are separate from these batch counters. Interrupted development tails have explicit unknown counts rather than fabricated totals.

All **29 Depot-2 tests pass**. The detailed test log is `results/depot2/all-tests.log`. The final independent archive audit checked all 192 main arm paths and 4,992 retained public records, and replayed 1,664 detector weeks from public records alone. The independent world review and 81-plan fixture provide additional checks. The main records, source snapshots, worker attempts, manifests, counters and seed-level results are under `results/depot2/offline-001/`; pooled results are in `combined/`.

Reproduction from the repository root, using an environment with the vendored PythonPDEVS wheel and NumPy installed:

```bash
python -m unittest discover -s tests -p 'test_depot2*.py' -v
python -m studies.depot2.audit_independent
python -m studies.depot2.world_qualification
python -m studies.depot2.parallel --execute --out results/depot2/reproduction-001 --workers 4 --cases 4 --start-seed 20000 --calibration-n 32
```

The output directory must be new. The numerical run stores source hashes before execution and checks them afterwards; aggregation rejects changed sources, duplicate seeds, incomplete arms or failed workers.

## Review boundary

Steps 1–5 are complete. The world has meaningful change costs, observable evidence and time to recover value. The strongest unresolved issues are false alerts, the supplied catch-up safeguard and the narrow rollout approximation. A positive offline repair opportunity is not evidence for LLM repair competence.

As requested, work stops here before drafting or running step 6. The requested notes, frozen-model, maintained-model, weekly-rebuild and rule comparisons remain unrun. Review should settle whether the common catch-up safeguard belongs in that comparison, how false investigations and failed repairs will be charged, and what observation/diagnosis budget agents receive. No paid run is authorized by this report.
