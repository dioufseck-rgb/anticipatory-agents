# V0.5 — Judging models by the decisions they produce

The decision-evidence agents' mean operating objective was **0.31% lower** than the forecast-error-only agents on the reserved week. This is a descriptive result from three fresh contexts per condition, not an established general treatment effect.

## Prospective live results

| Episode | Evidence available | Adjusted objective | Forecast MAE | Final SoC | Final declared metric |
|---|---|---:|---:|---:|---|
| pilot-01 | mae | 14.435915 | 0.281354 | 2.321 | forecast_mae |
| pilot-02 | decision | 14.378431 | 0.281843 | 2.321 | operating_objective |
| pilot-03 | decision | 14.431561 | 0.315322 | 2.321 | operating_objective |
| pilot-04 | mae | 14.372706 | 0.303355 | 2.297 | operating_objective |
| pilot-05 | mae | 14.372706 | 0.267576 | 2.297 | forecast_mae |
| pilot-06 | decision | 14.237880 | 0.278965 | 2.321 | operating_objective |

Mean adjusted objective: forecast-only **14.393776**, decision evidence **14.349290**. Median objectives are **14.372706** and **14.378431**. Mean forecast MAE: **0.284095** and **0.292043**, respectively. The mean comparison should be assessed alongside all six individual runs, not treated as a reliable effect estimate.

## Conventional comparisons

| Method | Adjusted objective | Forecast MAE | Final SoC | Historical planner calls |
|---|---:|---:|---:|---:|
| No battery | 14.860129 | — | 2.000 | 0 |
| Fixed tariff rule | 15.083886 | — | 3.538 | 0 |
| Constant forecast + common planner | 14.209982 | 0.632357 | 3.551 | 0 |
| Previous-day forecast + common planner | 14.399832 | 0.258466 | 2.438 | 0 |
| Previous-week forecast + common planner | 15.086836 | 0.409861 | 2.099 | 0 |
| Seven-day same-hour mean + common planner | 14.215176 | 0.261454 | 2.599 | 0 |
| Six-candidate selection by historical forecast MAE | 14.428514 | 0.283657 | 2.321 | 294 |
| Six-candidate selection by historical operating objective | 14.332081 | 0.304710 | 2.599 | 294 |
| Perfect-forecast retrospective reference | 11.608168 | 0.000000 | 2.000 | 0 |

Best live adjusted objective: **14.237880**. Best causal conventional baseline: **14.209982** (`constant_forecast`). Every live objective exceeds the fixed mean7 objective: **True**. These rankings use the declared final-inventory credit; gross-cost rankings can differ because the policies leave different amounts of energy in the battery.

The fixed six-candidate cost selector's objective was **0.67% lower** than the otherwise matched MAE selector. Both compute 294 historical daily plans over the week. This baseline comparison changes only the ranking metric; the LLM comparison changes which evidence is visible while leaving model choice to the agent.

## What changed in the agent

All controllers received the same finite self-index, consistent initial model assessment, initial lag24 model, three diagnostic units, forecast grammar and physical system. Their editable evaluation_criterion records which metric they say they use to judge models. The runtime does not select a model or rewrite a belief for them.

Each analyze evaluates a proposed formula and the current incumbent on the same seven elapsed days. Both arms compute the complete policy replay. The forecast-only view omits counterfactual operating costs; the decision view exposes them. Both retain actual operating feedback. Each historical trajectory starts at2 kWh and carries its own realized charge. Planning margin is fixed at 0.

Across all episodes there were **60 accepted decisions**, **0 invalid decisions**, **13 model activations that changed the selected model**, **17 authored model records** and **4 changes of the declared primary metric**. There were **0 operating days with an unsupported positive forecast-validation citation**.

Conditional self-update predictions: `{"condition_not_activated": 7, "contradicted": 1, "fulfilled": 8}`. Fulfillment measures agreement with a later submitted choice; it does not measure prediction of improved cost.

## Historical ranking disagreements

A disagreement requires opposite signs and absolute deltas greater than 1e-9. Deltas are candidate minus incumbent. Cost values for forecast-only episodes below are evaluator-only retrospective analysis; those agents never received that panel.

| Episode | Comparison | Candidate | Incumbent | MAE delta | Cost delta | Next choice | Cost panel visible |
|---|---|---|---|---:|---:|---|---|
| pilot-01 | comparison-001 | `lag24` | `0.5 * lag24 + 0.5 * mean3` | -0.005271 | 0.473979 | `lag24` | False |
| pilot-01 | comparison-002 | `mean3` | `lag24` | -0.001411 | 0.247790 | `mean3` | False |
| pilot-02 | comparison-000 | `mean3` | `lag24` | 0.031001 | -0.363623 | `mean3` | True |
| pilot-02 | comparison-002 | `lag24` | `mean3` | -0.032122 | 0.309326 | `mean3` | True |
| pilot-03 | comparison-000 | `mean3` | `lag24` | 0.031001 | -0.363623 | `mean3` | True |
| pilot-03 | comparison-001 | `max(mean3, lag24) if hour < 17 else mean3` | `mean3` | 0.016725 | -0.008379 | `max(mean3, lag24) if hour < 17 else mean3` | True |
| pilot-04 | comparison-000 | `mean3` | `lag24` | 0.031001 | -0.363623 | `lag24` | False |
| pilot-04 | comparison-001 | `(lag24 + mean3) / 2` | `lag24` | 0.007553 | -0.079271 | `lag24` | False |
| pilot-04 | comparison-002 | `max(0.8, (lag24 + mean3) / 2) if hour < 6 else (lag24 + mean3) / 2` | `lag24` | 0.068279 | -0.501877 | `max(0.8, (lag24 + mean3) / 2) if hour < 6 else (lag24 + mean3) / 2` | False |
| pilot-05 | comparison-000 | `mean3` | `lag24` | 0.031001 | -0.363623 | `lag24` | False |
| pilot-05 | comparison-001 | `mean3 * trend` | `lag24` | -0.001800 | 0.216457 | `lag24` | False |
| pilot-06 | comparison-000 | `mean3` | `lag24` | 0.031001 | -0.363623 | `mean3` | True |

## Evidence and limits

The real demand values come from the first named series of the Monash Electricity Hourly Dataset. The chosen42-day excerpt and first 7-day normalization were fixed before this version. The new prospective window is rows[840,1008), previously reserved from V0.4; its 168 hours are the only distinct prospective environment hours in this pilot. Six trajectories do not create six independent weeks.

Battery size, tariffs, import penalties and normalized site scale are simulation assumptions; cost units are arbitrary. The physical model and daily state-grid planner are unchanged. The primary score is gross operating cost minus0.171*(finalSoC-2). The perfect-forecast reference uses privileged future demand and the same daily planner; it is not a global optimum.

Formulas use causal features, but their structure can be authored after the controller observes the historical validation period. Historical scores are model-selection evidence, not unbiased out-of-sample estimates. Subsequent operating days provide prospective evidence. A supported criterion is an agent claim tied to existing citations, not proof that its metric is the best procedure.

Fresh controllers use separate contexts, but their generation randomness is not controlled. The shared filesystem boundary is instructional, not a hardened security sandbox. Public data may have appeared in model pretraining. LLM token cost and pure inference latency are unmeasured. Counted historical planner calls exclude packet previews and operating plans. The decision panel contains more information and potentially more tokens.

All recorded decisions replay exactly. Replay reproduces stored responses and state transitions, not fresh inference. Source, protocol, assignments and data are hash-bound to the recorded pre-run design freeze. This version tests access to decision-relevant evaluation evidence; it does not isolate the value of the self-index and makes no claim about consciousness or open-ended self-improvement.

Dataset: https://zenodo.org/records/4656140 (CC BY 4.0). Full provenance, formulas, raw responses, per-hour physical receipts, private evaluator artifacts, tests and prior releases are included with the source.
