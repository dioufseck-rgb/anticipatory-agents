# Situated-agent research: offline continuation

26 December 2026 • Depot-2 reconstruction • No paid calls or live stages

## 1. A stronger planner, with a bounded claim

All 30 development settings were tested. The frozen choice is **128 paired futures, 8 weeks, tuned-rule continuation**. On eight fresh paired seeds per condition, the correct-current-model planner costs less than fixed in 5/5 conditions; 5/5 paired intervals exclude zero in its favor.

| Condition | Fixed mean | Correct planner | Saving [95% CI] |
|---|---|---|---|
| Unchanged | $407.5k | $391.4k | $16.1k [$11.8k, $20.6k] |
| Workload | $481.9k | $460.9k | $21.0k [$16.3k, $26.6k] |
| Capacity | $573.6k | $546.7k | $26.9k [$13.1k, $39.6k] |
| Failure law | $407.5k | $395.6k | $11.8k [$6.0k, $16.8k] |
| New job type | $538.5k | $515.8k | $22.8k [$19.2k, $26.5k] |

Synthetic dollars per 104 weeks; k means thousand. Positive saving favors the planner. Intervals bootstrap eight paired seeds 2,000 times; conditions reuse those seeds.

![Correct-current planner versus fixed](../results/depot2-rebuild/figures/planner_vs_fixed.png)

**Privileged diagnostic:** the correct arm receives the true current law, but no future change timing or realized draws. This tests control quality given that law, not evidence-equal learning or repair. Fitted/repaired arms use public records and supplied conventional structure.

This is a new implementation with declared assumptions. The original Depot-2 source and trajectories were not recovered; retained historical reports remain separate and were not numerically reproduced.

<!-- pagebreak -->

## 2. Rules, safeguards and retained failures

All 320 primary attempts remain: 10 job-cap flags, including 9 truncated paths. Each cell averages eight attempts. ≥ marks conservative lower bounds; parentheses give cap flags/8. One flag occurs after all 104 weeks, so its horizon cost is fully observed.

| Primary method | Unchanged | Workload | Capacity | Failure law | New job type |
|---|---|---|---|---|---|
| Fixed | $407.5k | $481.9k | $573.6k | $407.5k | $538.5k |
| Real-trial rule | $398.3k | $6,663.9k | ≥$23,522.1k (1/8) | $403.0k | ≥$37,027.7k (1/8) |
| Refitted rule | $398.2k | $6,656.6k | ≥$22,996.2k (1/8) | $402.6k | ≥$36,688.5k (1/8) |
| Planner: correct | $391.4k | $460.9k | $546.7k | $395.6k | $515.8k |
| Planner: fitted | $391.6k | $480.7k | $578.5k | $396.3k | $536.6k |
| Planner: repaired | $392.8k | $468.0k | $550.8k | $397.2k | $538.9k |
| Model rule: frozen | $396.7k | $2,062.0k | ≥$20,307.1k (1/8) | $400.0k | ≥$31,020.0k (1/8) |
| Model rule: retuned | $396.5k | $3,812.9k | ≥$22,986.3k (1/8) | $399.6k | ≥$40,372.9k (3/8) |

### Guard-only diagnostic on reused seeds

The planner's quota-four catch-up guard was added to both real-trial rules, retaining coefficients and proposed hours. All 80 episodes complete. Cells give guarded mean cost; then correct-planner saving [95% CI].

| Condition | Guarded rule: cost; planner saving | Guarded refit: cost; planner saving |
|---|---|---|
| Unchanged | $397.8k; $6.4k [$0.4k, $12.9k] | $397.0k; $5.6k [$1.0k, $10.2k] |
| Workload | $491.2k; $30.4k [$20.5k, $41.2k] | $477.9k; $17.1k [$12.5k, $20.7k] |
| Capacity | $591.9k; $45.2k [$25.9k, $57.9k] | $571.7k; $25.1k [$8.6k, $39.1k] |
| Failure law | $401.1k; $5.5k [$0.2k, $12.3k] | $400.0k; $4.4k [$1.5k, $7.6k] |
| New job type | $549.6k; $33.8k [$21.4k, $48.5k] | $542.0k; $26.2k [$13.6k, $42.6k] |

Capacity seed 56000 shows the feedback: all four primary rule variants hold 48 hours/quota zero from week 49 to the stop. Unstarted preventive jobs generate corrective work, sustaining deferral. All end with 96 preventive jobs; fixed completes without incidents. Calendar-service and incident checks found no discrepancy.

The guard is supplied code. Correct-planner comparisons still confer privileged law information. These post-hoc intervals reuse eight seeds and lack multiplicity adjustment; they are not independent efficacy evidence. Primary failures remain unchanged.

With public-record model repair, the planner saves $4.1k, $9.9k and $20.9k versus guarded refitting in the unchanged, workload and capacity conditions; their paired intervals exclude zero. Savings are not established for failure-law or new-type changes. This supports a narrower practical claim than the oracle comparison.

<!-- pagebreak -->

## 3. Experience, self-models and visible novelty

Operating experience means synthetic hidden-world trials, not actual depot records. Shared history is counted once; the amendment copies records without adding operating experience.

| Use | Native weeks | Model-simulated weeks |
|---|---|---|
| Shared history | 208 | 0 |
| Fixed-action tuning | 1,107 | 0 |
| Real-trial rule tuning | 3,671 | 0 |
| Initial model-rule tuning | 0 | 3,744 + 1,872 retained precursor |
| Planner setting selection | 49,920 | 88,940,424 |

Model-only tuning uses 208 history weeks, with no native candidate scores, to tune the supplied 18-setting family. It retunes after detected model changes but still fails in capacity/new-type tests. Planner selection consumes 49,920 native weeks: controller/model selection is not free experience.

Additional study expenditure: 33,232 primary-evaluation native weeks, 8,320 guard weeks, and 3,328 self-model weeks plus one setup week. Online synthetic retuning, forecasts and verification computation remain in separate receipts.

### Self-model: exact behavior prediction, no established cost gain

All 32/32 episodes complete at the frozen budget. The finite cycle deploys one planning choice followed by H−1 tuned-rule actions; it differs from the primary weekly-replanning controller.

| Correct versus wrong continuation | Mean saving | 95% paired interval |
|---|---|---|
| No safeguard | -$493 | [-$1,483, $441] |
| Safeguard | -$350 | [-$1,033, $207] |

Both intervals include zero. Supplied correct conditional behavior predictions do not establish an economic gain in this experiment.

**Visible novelty:** 16/16 repaired paths flag the unfamiliar category on its first delivered weekly record. Early detection does not prevent the model-retuned rule's 3/8 new-type cap flags. This is label recognition within an existing schema; repair acts afterward. Clearance is excluded. No result establishes live LLM construction, diagnosis, repair or learned self-knowledge.

<!-- pagebreak -->

## 4. Development and reproduction

The full matrix crosses five future counts (2, 8, 32, 64, 128), three horizons (2, 4, 8 weeks) and two continuations. Four development seeds cross four conditions. Lowest accrued operating cost selects the setting, with deterministic tie-breaking; final outcomes never alter it.

![Full development matrix](../results/depot2-rebuild/figures/development_matrix.png)

### Reproduce in new directories

```bash
python -m studies.depot2_rebuild.archive unpack --root results/depot2-rebuild
python -m unittest discover -s tests -p 'test_depot2_rebuild*.py'
python -m studies.depot2_rebuild.reproduce all --out results/depot2-rebuild/reproduction-001
```

Unpack first after cloning: trace and summary JSON archives are lossless. The wrapper checks all six numerical-source hashes before each stage. It reproduces preparation and its 104-week synthetic amendment, development, evaluation, main audits, loss-triggered same-state diagnosis, and self-model tests. All 18 amended grid rows were separately rerun and matched exactly. Guard ablations have separate scripts and receipts.

### Limits that remain material

Queue/calendar semantics, seasonal/work-distribution shapes, and linear age-hazard structure are supplied. Conventional repair changes estimates; it cannot insert the true threshold failure law. The planner uses approximate terminal liability, fixed continuation and a supplied guard. Computation does not advance operating time; wall timings depend on the host.

Main audits cover 320 attempts/33,232 weeks, including stopped paths. Self-model replay checks 3,328 weeks against the separate engine; all 80 guard paths pass their action/trajectory audit. Functional agreement checks the synthetic implementation, not real-world validity. Eight seeds limit precision; retain failure-inclusive costs and conditional comparison denominators.

Historical original reports remain distinct from this reconstruction. The remaining research question is value after matching safeguards and model evidence. These numerical diagnostics establish no LLM competence. No live stage is authorized or started.
