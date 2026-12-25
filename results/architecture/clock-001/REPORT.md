# C2-CLOCK-0: native decision-clock qualification

25 December 2026. Offline development experiment. **No LLM calls and no API expenditure.**

The model timer and a simple deadline timer receive the same information and share the same action selector. The experiment isolates when to decide. It does not test model construction, repair, or a model-free action selector.

All **7,488 native runs** agreed with an independent algebraic reference on action timing, completion, failure status, decision count and costs. Tuning used 32 cases, then development used 64 different cases at each of 18 predeclared dial settings. Periods were selected on tuning cases only. The model timer and simple timer tied on every development case.

## Mean attention-inclusive cost

The attention charge is in synthetic operating-loss units, not dollars. All arms pay for their initial decision. A successful model/simple timer uses two decisions. The parenthesized period is the fixed tuning-selected period, not a per-test-case choice.

| Ready report | Charge | Decision delay | Report-driven | Periodic (period) | Model timer | Simple timer |
|---|---:|---:|---:|---:|---:|---:|
| No | 0 | 0 | 114.695 | 0.000 (0.5) | 0.000 | 0.000 |
| No | 0 | 0.5 | 114.695 | 0.434 (0.25) | 0.000 | 0.000 |
| No | 0 | 2 | 114.695 | 3.078 (1) | 0.000 | 0.000 |
| No | 0.1 | 0 | 114.795 | 1.472 (1) | 0.200 | 0.200 |
| No | 0.1 | 0.5 | 114.795 | 1.750 (1) | 0.200 | 0.200 |
| No | 0.1 | 2 | 114.795 | 3.488 (1) | 0.200 | 0.200 |
| No | 1 | 0 | 115.695 | 8.234 (2) | 2.000 | 2.000 |
| No | 1 | 0.5 | 115.695 | 8.164 (2) | 2.000 | 2.000 |
| No | 1 | 2 | 115.695 | 7.172 (1) | 2.000 | 2.000 |
| Yes | 0 | 0 | 0.000 | 0.000 (4) | 0.000 | 0.000 |
| Yes | 0 | 0.5 | 1.031 | 0.434 (0.25) | 0.000 | 0.000 |
| Yes | 0 | 2 | 5.750 | 2.727 (1) | 0.000 | 0.000 |
| Yes | 0.1 | 0 | 0.200 | 0.392 (4) | 0.200 | 0.200 |
| Yes | 0.1 | 0.5 | 1.231 | 1.258 (4) | 0.200 | 0.200 |
| Yes | 0.1 | 2 | 5.950 | 3.136 (1) | 0.200 | 0.200 |
| Yes | 1 | 0 | 2.000 | 3.922 (4) | 2.000 | 2.000 |
| Yes | 1 | 0.5 | 3.031 | 4.633 (4) | 2.000 | 2.000 |
| Yes | 1 | 2 | 7.750 | 6.820 (1) | 2.000 | 2.000 |

## What the result means

- Report-driven attention cannot act on silent readiness in this case: the job stays unfinished. Its declared terminal loss and failure indicator are both retained. This is an engineered boundary, not an estimate of general reactive-agent performance.
- Deliberation consumes simulated time. A model-derived alarm can start computation before the physical readiness time and have the action available when it is needed.
- A simple supplied alarm captures the same benefit. This case therefore provides no evidence that complex modeling or an LLM is necessary for the timing gain.
- With announced readiness, free attention and zero deliberation delay, all four policies have zero operating loss. That negative-control region remains in the table.
- These are exact checks for the fixed small world and policy skeleton. They do not establish C1–C8, the workshop headroom gate, or statistical generalization to other domains.

## Accounting and reproducibility

- Native run count: 7,488; elapsed sweep time: 21.26 seconds.
- 2,880 tuning runs (18 settings × 5 periods × 32 cases).
- 4,608 development runs (18 settings × 4 policies × 64 cases).
- Source hashes and all generated cases were recorded in `manifest.json` before the sweep.
- `summary.csv` contains separate operating loss, attention cost, wake counts and failures.
- `records.json.gz` retains every tuning and development run. `traces.json.gz` retains one full native trace per arm and dial setting.
- The independent reference is constrained to readiness later than twice the deliberation delay. It is not an unrestricted optimal-policy solver.
- At zero reference cost, percentage regret is undefined; the report uses absolute costs.

## Next gate

Port the common clock and running-time semantics into the coupled B2 workshop. Preserve the strong simple timer, equal information, independent checks and negative-control settings. Only that experiment can establish whether the coupled workshop has additional C2 headroom.
