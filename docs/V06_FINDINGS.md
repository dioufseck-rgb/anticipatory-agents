# V0.6 — Facility models, persistent plans and correction

Completed six fresh LLM controller episodes on one new 24-hour source day. 6/6 supplied all background energy and met every job deadline within the declared numerical tolerance. All six recorded decision streams replay exactly.

## What was built

The self-representation owns a world predictor, an execution-delay model, an installed plan, memory, the controller, and its command adapter. An explicit self-reference points to that same agent. Models and plan dependencies are inspectable. Changing a model does not replace the installed plan or cancel an accepted pulse.

Three jobs require 18 kWh on a shared 1 kW resource, with releases at 0/4/10 and deadlines at 8/14/22. A 4 kWh battery and a hard 1.8 kW feeder couple service scheduling to background energy demand. A paid diagnostic advances an hour while the current plan continues. Late service cannot erase a deadline miss.

## Measured outcomes

The score order is background shortfall, deadline shortfall, late-backlog area, final backlog, then energy cost adjusted for final battery inventory. Costs are arbitrary simulation units. Values within 1e-6 of zero are displayed as zero; raw values are preserved in JSON.

### Unchanged facility

| Controller | Background shortfall kWh | Deadline shortfall kWh | Late backlog kWh·h | End backlog kWh | Adjusted cost | Plans | Revisions | Diagnostics |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LLM 1 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.1451 | 4 | 2 | 3 |
| LLM 2 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.1511 | 4 | 2 | 3 |
| Fixed model, replan every 4 h | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.2120 | 6 | 0 | 0 |
| Fixed model, replan every hour | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.2120 | 24 | 0 | 0 |
| Receipt + residual rule | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.1415 | 25 | 23 | 3 |
| Current execution state reference* | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.1415 | 25 | 23 | 0 |
| Hindsight physical relaxation** | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 3.7774 | 1 | 0 | 0 |

### Higher background demand

| Controller | Background shortfall kWh | Deadline shortfall kWh | Late backlog kWh·h | End backlog kWh | Adjusted cost | Plans | Revisions | Diagnostics |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LLM 1 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 10.5360 | 7 | 4 | 3 |
| LLM 2 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 10.0086 | 7 | 4 | 2 |
| Fixed model, replan every 4 h | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 10.4928 | 6 | 0 | 0 |
| Fixed model, replan every hour | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 10.7170 | 24 | 0 | 0 |
| Receipt + residual rule | 0.0000 | 0.0187 | 0.0093 | 0.0000 | 10.3151 | 25 | 23 | 3 |
| Current execution state reference* | 0.0000 | 0.0187 | 0.0093 | 0.0000 | 10.3151 | 25 | 23 | 0 |
| Hindsight physical relaxation** | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 9.8242 | 1 | 0 | 0 |

### Delayed command delivery

| Controller | Background shortfall kWh | Deadline shortfall kWh | Late backlog kWh·h | End backlog kWh | Adjusted cost | Plans | Revisions | Diagnostics |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LLM 1 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.1390 | 4 | 2 | 3 |
| LLM 2 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.1294 | 5 | 2 | 3 |
| Fixed model, replan every 4 h | 0.0000 | 0.2392 | 0.1196 | 0.0000 | 4.4130 | 6 | 0 | 0 |
| Fixed model, replan every hour | 0.0000 | 1.1376 | 0.5688 | 0.0000 | 4.5698 | 24 | 0 | 0 |
| Receipt + residual rule | 0.0000 | 0.2473 | 0.1237 | 0.0000 | 4.3879 | 25 | 23 | 3 |
| Current execution state reference* | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 4.4170 | 25 | 23 | 0 |
| Hindsight physical relaxation** | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 3.7774 | 1 | 0 | 0 |

*The current-execution reference receives the current true delay and queue without diagnostic cost. **The hindsight physical relaxation knows future demand and all job releases and removes delivery delay. It is neither causal nor an exact optimum for the delayed system.

The conventional controls permit 32 plan installations and 64 revisions, versus 8/8 for each LLM. The hourly rules also compute extra causal residual forecasts. These are comparisons of complete operating procedures, not equal-computation tests.

## Model and plan changes

The six LLMs submitted 143 accepted decisions and 0 rejected decisions. There were 10 changes of active world-model identity and 2 changes of execution-model identity. These counts describe submitted changes, not verified improvements.

| Situation | Controller | Final world expression | Final delay belief | World changes | Execution changes |
|---|---|---|---:|---:|---:|
| Unchanged facility | LLM 1 | `min(20, max(0, lag24))` | 0 | 1 | 0 |
| Unchanged facility | LLM 2 | `mean3` | 0 | 1 | 0 |
| Higher background demand | LLM 1 | `min(20, max(0, lag24 + 0.6, 0.9 if hour >= 19 else 0))` | 0 | 3 | 0 |
| Higher background demand | LLM 2 | `min(20, (max(lag24, 0.3) if hour >= 19 else lag24) + 0.6)` | 0 | 3 | 0 |
| Delayed command delivery | LLM 1 | `lag24` | 1 | 1 | 1 |
| Delayed command delivery | LLM 2 | `mean3` | 1 | 1 | 1 |

## Did the replacements help?

There were 12 nonempty local intervals whose replans used changed model identities. Each compares the actual replacement, keeping the installed plan, and replanning with the installed plan's prior models at the same observed state.

| Alternative | Actual replacement better | Tie | Actual replacement worse |
|---|---:|---:|---:|
| replan with prior models | 9 | 2 | 1 |
| retain installed plan | 10 | 2 | 0 |

Comparisons use the declared lexicographic score at the interval endpoint. At a cutoff before episode end, backlog includes work not yet due: a lower endpoint score can mean earlier service without demonstrating a later deadline benefit. Keeping an old plan can also omit newly released jobs; the prior-model replan comparator incorporates the same currently released jobs and evidence. Branches stop at the next factual replan or episode end and do not regenerate LLM choices. Their numbers are local plan effects, not whole-policy gains or independent experiments. Simultaneous world/execution changes are not separately isolated.

A public inspection can reveal a pending pulse. FIFO then forces a one-hour pipeline even if the delay declaration remains zero. The prior-model branch retains that evidence; equality between branches must not be described as proof that the revised delay number caused an improvement.

## Two informative recorded corrections

**Demand case, LLM 1, hour 19.** With the battery empty and the final deadline approaching, the controller authored `min(20, max(0, lag24 + 0.6, 0.9 if hour >= 19 else 0))` and explicitly replanned. The evening floor is a conservative control allowance, not a newly validated mean forecast. Compared with rebuilding at the same state from its prior model, the new formula prevented 0.020916335 kWh of final deadline shortfall, at 0.030711155 additional adjusted cost. This branch ends at hour 24, so its benefit is a final deadline result, not only earlier service at an intermediate cutoff.

**Delay case, LLM 1, hours 9–10.** The controller used receipts to change its delay belief to one hour and explicitly replan. At hour 9 the actual and prior-model rebuilt schedules were identical: True. Public pending-command evidence plus FIFO already imposed that pipeline. At hour 10, a world-model change to lag24 lowered adjusted cost by 0.122285085 over the remaining episode compared with a prior-model replan; both met the deadlines. Keeping the previous plan would omit newly released job C, so that comparison cannot attribute the resulting seven-kWh service difference to the world-model change.

These are descriptive examples from the recorded first replicates. They demonstrate a useful conservative correction and an instance where the changed delay declaration is locally redundant; they do not establish population-level treatment effects.

## Prospective predictions

Evaluator checks: `{"contradicted": 2, "fulfilled": 219}`. Each prediction was submitted before its command/job outcome. Checks include repeated or related events, so they are not independent observations or a calibrated accuracy estimate. An undelivered final pulse remains unresolved.

## Evidence and limits

The new period is source rows [1008,1032), with [0,1008) available history at the start. The demand baseline is real historical data; the facility, jobs, tariffs, feeder limits and interventions are simulated. Higher-demand episodes add 0.6 kWh each hour from hour 6; delay episodes change command readiness from zero to one hour at that boundary. These labels and change times were hidden from controllers.

Two fresh contexts per situation share one underlying demand day. Generation randomness is uncontrolled, the underlying model version is not independently verified, and token use and pure inference latency are unmeasured. The shared-filesystem access boundary is instructional rather than a hardened security sandbox. Public data may have appeared in model training.

The runtime, design, scoring, controller assignments, controls and local-branch rules were frozen before prospective operation. The independent audit found and helped resolve a formula-recovery blocker and a misleading repair-attribution risk before freeze. All 331 pre-live tests passed. The source archive includes the exact prior V0.5 release, public/raw/private evidence, data provenance, and a release validator.

This experiment gives the LLM bounded choices of formulas, execution beliefs, investigations and plan installation. The common numerical scheduler solves the physical schedule. It does not test unconstrained program synthesis, isolate the value of the self-reference pointer, establish conscious experience, or demonstrate general superiority over conventional control.

Dataset publisher: https://zenodo.org/records/4656140. Source and normalization identity: `data/facility/provenance.json`. Full mechanics: `docs/V06_METHOD.md`. Pre-live audit: `docs/V06_PRELIVE_AUDIT.md`.
