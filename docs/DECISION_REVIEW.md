# V0.5 pre-live design and implementation review

## Disposition and scope

No blocking finding remained at completion of this pre-live review. This review inspected the V0.5 evaluator, agent, file bridge, scripted selectors, controller protocol and relevant inherited forecast/physics code. It used synthetic fixtures only. The reviewer did not read or evaluate the reserved real-demand observations at indices `[840, 1008)`, and this document contains no experimental outcomes.

The experiment tests whether exposing matched historical operating-cost evidence changes model selection and subsequent operating outcomes. Both arms retain the same explicit self-index and initially consistent assessment. It does not isolate the benefit of that self-index.

## Findings

| Area | Review finding |
| --- | --- |
| Public evidence boundary | `analyze` and `audit` apply `public_view` before saving results into chronological memory and events. Packets, public episodes, action results and transcripts therefore retain the projected evidence. Actual operating costs remain available in both arms. |
| Hidden diagnostic conditions | The MAE arm rejects operating-cost and ranking-disagreement anticipation conditions. It cannot reveal a concealed cost comparison through a condition-activation flag. |
| Hashes and summaries | Packet and transcript episode hashes derive from public contents. The retained historical policy hash covers policy identity rather than realized historical costs. Evaluator-only assessment flags remain outside public summaries, including the terminal packet. |
| Causal historical scoring | At each historical origin, the formula uses only the preceding observations. Candidate and incumbent are evaluated on the same seven elapsed days. For origin `840`, the validation observations are `[672, 840)`. Source-calendar hours determine tariff alignment. |
| Battery trajectories | Each retrospective policy starts at the common `2 kWh`, then carries its own actual ending charge between days. It does not borrow another policy's battery states. Live operation also carries actual charge. |
| Accounting and identity | Historical evidence records expression identity, margin, physical configuration, initial charge, planner/simulator identity and terminal valuation. The fixed-margin live task uses the same physics. Final inventory receives the declared `0.171` adjustment once relative to initial charge. |
| Criterion semantics | The agent can revise its persistent criterion, but the runtime does not choose a model or repair a claim on its behalf. A criterion marked `supported` is an agent assertion with a known evidence reference; the runtime does not establish that the evidence supports the metric. |
| Anticipation semantics | Conditional anticipations resolve against the next submitted operating choice or record change. Unactivated conditions are not successes; contradicted predictions are not automatically repaired. Fulfillment is not evidence of improved future operating performance. |
| Matched numerical comparison | The scripted MAE and cost selectors evaluate the same six formulas with the same historical evaluator, initial charge, margin and tie-breaking rule. Their larger search workload is disclosed separately. |
| Controller access | The controller protocol limits numerical analysis to the interface and forbids private files, other sessions, simulator inspection and independent backtesting. This is an experimental access protocol, not an adversarial security boundary. |

An initially identified numerical issue was corrected before launch: `rankings_disagree` now requires opposite signs and absolute deltas above `1e-9` in both metrics. The contract declares this tolerance; near-zero floating-point differences do not establish a ranking reversal.

## Verification performed

- All 37 then-current V0.5 tests passed with `python -m unittest discover -s tests -p 'test_decision*.py'`. These include synthetic causal-prefix, matched-evaluation, state-of-charge, projection, rollback and file-bridge replay checks.
- The subsequently added numerical-tie regression passed separately.
- An additional in-memory synthetic episode used origin `840`. Replacing private historical operational subtrees and comparison cost deltas with sentinel values left MAE-arm packets, audit responses, memory/events, summaries and public episodes unchanged. The corresponding decision-arm audit changed, confirming that the treatment exposes the intended evidence.
- That synthetic check also verified the `[672, 840)` initial window, preservation of actual operating-cost feedback, the completed episode's public-summary boundary and the historical planner-call counter.

## Interpretation and reporting limits

Historical features are causal, but the LLM authors formulas after seeing elapsed history. These are retrospective model-selection scores, not unbiased historical out-of-sample estimates. Subsequent operation supplies prospective evidence; elapsed evaluation days may legitimately enter later histories in this sequential task.

The three episodes per arm share one exogenous seven-day trace. They characterize controller variation on that week, not six independent environments. Without controlled shared LLM randomness, matched pairs align environment and initialization but do not match generation noise. Report individual trajectories and descriptive arm summaries without treating daily records as independent replications.

Both modes execute the same full evaluator for the same analysis action. Realized computation can differ when controllers choose different numbers of analyses or audits. `validation_planner_calls` counts historical validation only; it excludes packet previews and operating plans. Different public-result lengths also preclude claims of identical token cost. Report measured counts and distinguish them from the common maximum budget.

The physical configuration and planning margin are fixed for this experiment. The source trace is real; battery, tariff, import penalty and terminal valuation remain declared virtual-world assumptions. The perfect-forecast reference uses the same finite daily planner and is not a global optimum.

Criterion revisions, accurate self-predictions and reduced prospective cost are distinct observations. None alone establishes consciousness, generalized self-improvement or a causal advantage of explicit self-reference.

## Post-run audit

The completed six-episode experiment has no remaining audit blocker. `docs/DECISION_POSTRUN_AUDIT.json` contains the structured evidence, episode summaries, criterion-switch records, all material comparison conflicts, accounting checks and hashes of the collected result data. No frozen runtime or controller protocol was changed during this review, and the reviewer did not contact the live controllers.

The post-run review passed 2,699 verification assertions. All twelve frozen source/protocol hashes, six assignment hashes, six launcher-prompt hashes and the demand-trace hash matched. Assignments and launch prompts differ only by session path. Regenerating each initial state from the frozen trace and configuration exactly reproduced its saved state; the six initial states differ only by agent identifier and evidence mode.

All sixty raw responses parsed without duplicate JSON keys, matched their saved parsed decisions and response hashes, and bound to the recorded request packets. Their response-file inventories match the transcripts, with no duplicate or unsubmitted response files. There were sixty accepted decisions and zero rejections. All six episodes replay exactly. Recorded initial/intermediate requests and action results, final public files, historical evidence projections, causal fold forecasts and private evaluation summaries passed their checks. Raw intermediate public observation/episode files are overwritten by the bridge; the audit therefore checks retained requests/results and final event histories, with replay verifying the deterministic transitions. It cannot establish the absence of unrecorded tool access.

| Descriptive quantity | MAE evidence | Decision evidence |
| --- | ---: | ---: |
| Fresh controller contexts | 3 | 3 |
| Mean adjusted objective | 14.393776 | 14.349290 |
| Median adjusted objective | 14.372706 | 14.378431 |
| Mean forecast MAE | 0.284095 | 0.292043 |
| Final declared operating-objective criterion | 1 | 3 |

The decision-evidence mean objective is 0.3091% lower; its median is slightly higher. Two matched blocks favor decision evidence and one favors MAE evidence. The small mean difference, overlapping episode results and common exogenous week do not establish a reliable treatment advantage. All live adjusted objectives exceed the fixed `mean7` objective of 14.215176; the best causal conventional comparison is `constant_forecast` at 14.209982. The best live objective is 14.237880. These are terminal-adjusted rankings: that live episode has lower gross cost than fixed `mean7`, but retains less stored energy.

All controllers used three analyses, giving 56 historical planner calls per episode, including initial evidence. The two scripted adaptive selectors each used 294 historical planner calls. Their candidates and full historical scores match day by day; changing the selection metric lowers the cost selector's prospective adjusted objective by 0.6684% on this week.

There are twelve material ranking disagreements among submitted comparisons. Next selections follow the cheaper compared policy in all five decision-visible disagreements; they follow the cheaper policy in two of seven MAE-arm disagreements and the more accurate policy in the other five. These are descriptive, adaptively selected comparisons with repeated history, not independent trials. Criterion revision also occurs without the cost panel: MAE-only `pilot-04` switches to `operating_objective` using actual feedback and explicitly retains uncertainty about comparative cost. The three decision-evidence agents switch after their first visible ranking conflict.

Counts reconcile to thirteen model changes, seventeen authored model records, twenty-one substantive criterion-record changes, four primary-metric changes and twenty-four assessment changes. No operating day contains an unsupported positive forecast-validation citation. Conditional self-update predictions comprise eight fulfilled, one contradicted and seven unactivated branches; these measure later submitted choices, not forecast operating improvements.

The equal objectives of `pilot-04` and `pilot-05` are valid despite different forecasts and schedules. During the last three days, they redistribute the same total charging across hours 00–05 at the common 0.10 tariff, without soft-limit exceedances. Their charge by 06:00 and all later hourly receipts coincide, so daily costs and terminal inventory coincide. Their intermediate battery paths and requested actions are not identical. This is an observed example of different forecasts producing equivalent-cost schedules under the fixed operating objective.
