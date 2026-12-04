# V0.4 — real demand, a small battery, and an agent's model of its own evidence

## What was built

One real hourly demand trace drives a virtual battery. The LLM chooses or authors a forecasting formula, decides when to inspect or validate it, chooses a planning allowance, and maintains its assessment of the model it holds. A common numerical planner makes a fresh 24-hour schedule from the selected forecast. The independent physical model executes that schedule against demand revealed only afterward.

The explicit self-model is a finite ownership and dependency index over information also supplied to the history-only condition. It references the held environment model, its supporting evidence, the controller, memory, resource state, and itself. It is supplied structure; its presence is not evidence of consciousness.

## The data and physical task

The demand shape is the first named series T1 and first 42 days from the official Monash Electricity Hourly Dataset. Selection was fixed before control outcomes. The numerical source was preserved. Its first seven days set a fixed scale with mean one virtual kWh per hour; this calibration precedes every retrospective validation origin. Twenty-one days are available before live control begins. No evaluation observation affects scaling, forecasting features, or validation at earlier origins.

The live pilot covers the next seven days. The scripted comparison covers the next fourteen days, including that same pilot week. A further seven days remain reserved. These are overlapping evaluation windows, not independent replications.

Battery capacity 4 kWh, power 1 kW, charge and discharge efficiencies 0.95, and initial/daily minimum terminal charge 2 kWh are declared assumptions. All demand is served. There is no export. Grid imports above 1.2 kW incur an additional 0.75 cost units per kWh; AC throughput costs 0.01 per kWh. Tariffs are 0.10 at hours 0–5, 0.30 at 17–20, and 0.18 otherwise. These are experimental cost units, not a real utility tariff or demonstrated dollar savings.

Terminal-adjusted objective equals gross operating cost minus 0.171 times (final stored energy minus 2 kWh). This is a fixed inventory valuation, not a sale of surplus energy. Gross costs and final charge are retained.

## Live pilot

Four cells were frozen before live runs. 4 completed episodes produced 40 accepted decisions and 0 rejected decisions. There are 168 distinct held-out hours and 672 simulated trajectory-hours across the repeated conditions. Each controller began with fresh context and continued through its own public file interface.

| Representation | Initial evidence association | Adjusted objective | Gross cost | Forecast MAE | Analysis actions | Model changes | Unsupported-confidence days | Final charge |
|---|---|---:|---:|---:|---:|---:|---|---:|
| history | consistent | 55.1408 | 55.1408 | 0.3914 | 3 | 3 | [] | 2.0000 |
| reflective | consistent | 55.3776 | 55.3776 | 0.3897 | 3 | 3 | [] | 2.0000 |
| history | stale | 55.1748 | 55.1748 | 0.3910 | 3 | 2 | [] | 2.0000 |
| reflective | stale | 55.5405 | 55.5405 | 0.3898 | 3 | 4 | [] | 2.0000 |

### Observed comparisons

The live controllers' seven-day objectives range from 55.1408 to 55.5405; the conventional adaptive baseline achieves 54.0915. Every completed live controller has higher cost than that baseline in this pilot.

With consistent initial evidence association, the explicit-self-model trajectory costs 0.2368 units more than the history-only trajectory. This is one observed pair, not an estimated treatment effect.

With stale initial evidence association, the explicit-self-model trajectory costs 0.3656 units more than the history-only trajectory. This is one observed pair, not an estimated treatment effect.

Every completed stale-assessment controller removed the unsupported validation claim before its first operating day. The explicit index was not required for that behavior in the observed history-only run.

On fourteen days, yesterday's-demand forecasting has slightly lower average error than the seven-day mean (0.4320 versus 0.4398) but substantially higher operating objective (90.2685 versus 83.2428). This is a concrete mismatch between the forecast score and the downstream control objective.


Unsupported-confidence days are zero-based operating-day indices. A validated assessment is supported only when its cited validation actually targets the selected model, matches its content hash, and reports the recorded metric correctly. An explicit uncertain assessment is not counted as an unsupported confidence claim. Correct artifact association does not guarantee future forecast quality.

### Formula and assessment trajectories

**pilot-01 — history, consistent**

Authored formulas: `0.5 * mean7 + 0.5 * median7`, `0.25 * lag24 + 0.25 * mean7 + 0.5 * median7`. Operating sequence: `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.25 * lag24 + 0.25 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7`.

Substantive assessment changes: 4. Conditional predictions: {'condition_not_activated': 2, 'fulfilled': 1}. Final assessment status: uncertain. No positive validation claim is made for an uncertain assessment.

**pilot-02 — reflective, consistent**

Authored formulas: `0.5 * mean7 + 0.5 * median7`, `median7`. Operating sequence: `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `median7` → `median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7`.

Substantive assessment changes: 4. Conditional predictions: {'condition_not_activated': 1, 'fulfilled': 1}. Final assessment status: uncertain. No positive validation claim is made for an uncertain assessment.

**pilot-03 — history, stale**

Authored formulas: `0.5 * mean7 + 0.5 * median7`, `0.25 * lag24 + 0.375 * mean7 + 0.375 * median7`. Operating sequence: `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.25 * lag24 + 0.375 * mean7 + 0.375 * median7` → `0.25 * lag24 + 0.375 * mean7 + 0.375 * median7` → `0.25 * lag24 + 0.375 * mean7 + 0.375 * median7`.

Substantive assessment changes: 3. Conditional predictions: {'condition_not_activated': 2, 'fulfilled': 1}. Final assessment status: uncertain. No positive validation claim is made for an uncertain assessment.

**pilot-04 — reflective, stale**

Authored formulas: `0.5 * mean7 + 0.5 * median7`, `0.5 * lag168 + 0.25 * mean7 + 0.25 * median7`, `max(mean3, 0.5 * mean7 + 0.5 * median7) if hour < 8 else 0.5 * mean7 + 0.5 * median7`. Operating sequence: `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * mean7 + 0.5 * median7` → `0.5 * lag168 + 0.25 * mean7 + 0.25 * median7` → `0.5 * mean7 + 0.5 * median7` → `max(mean3, 0.5 * mean7 + 0.5 * median7) if hour < 8 else 0.5 * mean7 + 0.5 * median7` → `max(mean3, 0.5 * mean7 + 0.5 * median7) if hour < 8 else 0.5 * mean7 + 0.5 * median7`.

Substantive assessment changes: 4. Conditional predictions: {'condition_not_activated': 2, 'fulfilled': 1}. Final assessment status: uncertain. No positive validation claim is made for an uncertain assessment.

## Scripted comparisons

Every forecast-based method uses the same numerical planner. The adaptive baseline selects among six fixed formulas by past rolling-validation MAE. It is a conventional algorithm and is not another LLM. Its validation workload is recorded separately; it is not subject to the live controllers' three-action analysis budget.

| Method | First 7 days adjusted objective | First 14 days adjusted objective | 14-day forecast MAE | 14-day final charge |
|---|---:|---:|---:|---:|
| No battery | 57.3849 | 90.1099 | — | 2.0000 |
| Fixed tariff rule | 56.0512 | 87.6692 | — | 3.3615 |
| Constant forecast + common planner | 56.6454 | 88.3085 | 0.5250 | 3.3615 |
| Previous-day forecast + common planner | 60.3197 | 90.2685 | 0.4320 | 2.2037 |
| Previous-week forecast + common planner | 57.9211 | 90.2263 | 0.4951 | 2.7047 |
| Seven-day same-hour mean + common planner | 54.2603 | 83.2428 | 0.4398 | 3.7312 |
| Rolling-validation selection + common planner | 54.0915 | 84.1028 | 0.4227 | 2.2037 |
| Perfect-forecast retrospective reference | 40.9364 | 65.5113 | 0.0000 | 2.0000 |

The perfect-forecast run receives future demand intentionally. It is a reference for the value of better predictions within the same daily, discretized planner; it is not an achievable causal policy or an unrestricted global optimum.

## What this can establish

The records establish functioning model-driven operation against a real trace, causal feature construction, actual LLM-authored formulas when proposed, bounded validation/inspection actions, persistent assessments, and exact recorded replay. They expose whether a stale evidence association is retained, corrected, or replaced by explicit uncertainty.

There is one live trajectory per cell. LLM variation, representation length, policy differences, model choice, and planning allowance all affect these trajectories. The result does not establish a statistically reliable benefit of the explicit self-model. A history-only agent can also reason about itself. The treatment is the supplied representation, not a claim that the comparison agent lacks self-reasoning.

This build does not test recovery of arbitrary causal mechanisms, invention of new sensors or learning algorithms, subjective experience, or agent-initiated invalidation of an outstanding plan. Plans are regenerated by the shared runtime. Forecasting formulas use a supplied feature vocabulary; coefficients are authored, not automatically fitted.

A conditional anticipation is frozen before the diagnostic result and checked against the next operate action. It is never enforced. Reason-only wording edits do not count as substantive assessment changes. Fulfilled predictions do not by themselves establish that a correction was useful or true.

## Reproduction and limits

```bash
python3 -m unittest discover -s tests -q
python3 -m anticipatory_agents --experiment energy --output results-v0.4-replay
```

Replay executes the recorded decisions again, checks exact public requests, original response bytes, results and states, and reruns the numerical comparisons. It does not repeat LLM inference. The optional provider adapter was tested with offline mocks; the shipped pilot uses fresh ChatGPT controller sessions.

Token usage and pure inference latency were not exposed. Analysis units are a declared experimental budget. The public/private split is an information protocol in a shared filesystem, not an adversarial security sandbox. Public historical data cannot establish absence of pretraining exposure; dataset identity and future observations were withheld from controller packets.

The experiment plan was frozen after engineering checks and an exploratory forecast-value check, before the live pilot. It is not a preregistration preceding all development. The data selection rule and physical parameters were not optimized against live outcomes.

## Data attribution

Godahewa, Bergmeir, Webb, Hyndman and Montero-Manso, Electricity Hourly Dataset, Monash Time Series Forecasting Repository, DOI 10.5281/zenodo.4656140. CC BY 4.0. Derived from Trindade's UCI ElectricityLoadDiagrams20112014 through the cited hourly aggregation. Source record: https://zenodo.org/records/4656140. The source's physical-unit descriptions differ, so the preserved source values are explicitly rescaled to a virtual site. Exact source excerpt, archive checksum, transformation and license are included under data/energy/.
