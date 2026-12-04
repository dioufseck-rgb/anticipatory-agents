# Thermal V0.10: independent postrun review

## Review status and evidence

**Final review: all four live sessions are complete and have been inspected.** The loss-only session was added after it completed; it was not inspected or contacted while running. Frozen source, protocol, tests, evaluation scripts, and prelive documents were left unchanged. This new document records an interpretation of completed evidence and presentation corrections.

Reviewed evidence consists of each session's accepted raw responses, parsed decisions, metadata, stored events, diagnostics, model records and evaluation; `results-v0.10/thermal/baseline-summary.json`; the merged `results-v0.10/thermal/summary.json` and local checks; the clean thermal configuration demonstration under `results-v0.10/configuration-demo/`; and `scripts/build_thermal_report.py` with `scripts/thermal_report_template.html`. All accepted transcript decisions matched the stored event decisions: 32, 32, 30 and 30 respectively, totaling 124 with no rejected transcript attempts. All collected local-check files matched read-only reconstruction: one checkpoint each in the heater, both-change and loss sessions, none in clean. No live controller was contacted.

The merged collection records successful replay of all four sessions and successful independent arithmetic checks across 17,461 comparisons and 480 physical intervals, covering the four LLM and sixteen declared ordinary/reference runs. Those aggregate validation figures are reported by the collection; this review additionally checked the specific decision, correspondence, control-sequence and forecast-coverage findings below.

## Completed outcomes

| Session | Condition | Total band violation, C·min | Electricity cost | Energy, kWh | Diagnostics | Revisions | Plans |
|---|---|---:|---:|---:|---:|---:|---:|
| 01 | Weaker heater | 0 | 0.866667 | 4.833333 | 3 | 1 | 10 |
| 02 | Unchanged | 0 | 0.703333 | 4.166667 | 4 | 0 | 9 |
| 03 | Both changes | 2.008861 | 1.296667 | 6.500000 | 2 | 1 | 8 |
| 04 | More heat loss | 0 | 1.000000 | 5.333333 | 4 | 1 | 7 |

These are 24-interval completed runs. Completion does not imply zero violation: session 03 has two occupied outcomes below the required lower band. Its total splits into 1.398848 degree-minutes during the full-power diagnostic at interval 9, and 0.610013 at interval 13 after repair. The latter outcome is accurately predicted by the corrected models. Physical recovery still takes time even after the representation becomes correct.

Sessions 01 and 03 executed exactly the same 24 power commands as the declared ordinary adaptive predictive control in their respective conditions. Their physical trajectories, comfort scores and electricity costs therefore agree. They used fewer plan installations, more diagnostic counts, and the same number of model revision operations. This supports competent operation of the supplied architecture, not an advantage in physical objective performance over that adaptive rule. Fewer numerical plan installations alone do not establish lower computation cost: inference tokens, pure inference latency, and the cost of the controller's own calculations are not recorded as comparable measurements.

That equality does not extend to the loss-only run. Session 04 obtains zero violation at cost 1.000000, compared with the adaptive rule's zero violation at 1.011667, with the same 5.333333 kWh. Its command sequence moves a half-power interval from the more expensive interval 19 to interval 17; these are the only two power-command differences. The resulting 0.011667 cost reduction is a real within-case outcome difference, not a general superiority result from one episode.

## What the completed decisions support

### Session 01: selective correction with a latent-state anchor

The heater-only controller initially inspected an already scheduled full-power interval and confirmed the supplied loss and gain. It did not invent a coefficient change when measurements agreed. The hidden gain change at interval 8 was not observable through its zero-power command there; the first affected powered interval was interval 9. At clock 10 the controller identified the resulting temperature discrepancy, explicitly avoided treating it as a uniquely identified cause, and selected a full-power measured interval because the scheduled zero command could not identify gain.

At clock 11, event 13 adopted gain 1.05 and measured heat 0.69658203125, retaining loss 0.05 because the diagnostic supported it. Event 14 separately installed a plan under the corrected execution model. The unchanged prepared plan survived the revision until that explicit replan. Later one-step predictions match the process exactly. This supports discriminating environment and execution errors within the supplied noiseless family and recognizing that coefficient repair and state estimation are distinct.

The initial and late scheduled inspections also gathered valid evidence, but neither changed the physical power sequence or produced a further model adoption. Their usefulness should not be inferred from their count alone. Confidence labels and evidence citations remain declared controller claims rather than automatic logical certificates.

### Session 03: joint correction does not erase recovery limits

The both-change controller observed extra cooling in interval 8, then used a full-power diagnostic at interval 9. The measured interval identified loss 0.075, gain 1.05, and current heat 0.6056640625. Event 14 explicitly adopted both coefficients and the current heat anchor; event 15 explicitly replaced the old plan. Subsequent current-model one-step residuals are zero.

The controller did not prevent all task violations. One occurred while collecting the diagnostic, and a second occurred when occupancy resumed despite correct predictions and full-power recovery. This is a useful distinction: accurate models support planning, but do not retrospectively repair lost heat or guarantee every constraint can be satisfied from the current physical state. The observed physical sequence matches the ordinary adaptive control, which suffers the same two violations.

### Session 04: environment correction and a redundant execution version

The loss-only controller observed the colder zero-power interval at clock 9, then used a full-power diagnostic to support immediate heating and distinguish loss from heater behavior. The measurement identified loss 0.075, confirmed unchanged gain 1.4, and returned current heat 0.7806640625. At clock 10, event 11 explicitly adopted these values and event 12 separately replanned. Later scheduled inspections confirmed continued agreement without further revisions. Every required-band outcome remained satisfied.

The revision created new environment and execution model IDs, but only the environment dynamics were numerically corrected. Propagating the old execution model through the public issued commands gives exactly 0.7806640625 at clock 10, equal to the new measured anchor, and its gain remains 1.4. Thus the new execution version records confirmed evidence and a fresh anchor without changing the forecast. A model-version change is not itself evidence of correcting a numerical error. The local check confirms that retaining the previous execution model produces zero fixed-command prediction MAE and the same frozen plan outcome as the accepted models.

### Session 02: a legal diagnostic action used to change control

The unchanged controller made no model revision and had no current-model prediction discrepancy. At clock 15, event 21 deliberately used `test_heater` to override a half-power planned command with full power, primarily to store additional cheap heat beyond the numerical planner's six-interval horizon. The rationale explicitly proposed a nine-interval continuation: full power at 15–17, zero at 18–21, and half power at 22–23. Direct evaluation of its public-model arithmetic confirms zero violation, maximum temperature 20.8999728146804 C, and remaining cost 0.2633333333333333. Its actual subsequent command sequence is the proposed sequence.

This is evidence of the controller using the supplied model to reason about consequences beyond a single solver call and selecting an allowed action accordingly. It is not evidence of repairing a self-model or discovering new dynamics in the clean condition. The test was a legal dual-use action: it obtained measurements and provided an otherwise unavailable direct full-power override. It consumed the normal diagnostic count, interval and electricity. It should not be described solely as reactive fault diagnosis or as a free extra control action.

The other clean diagnostics inspected scheduled commands. In this simulator there is no separate sensor fee, energy surcharge or additional measurement delay beyond executing that one interval. Such inspection replaces an ordinary advance with the same physical command; its incremental resource cost is the diagnostic count. Describing it as consuming an interval is accurate, but does not imply ten additional minutes relative to executing the same command without measurement.

## The periodic clean demonstration limits ranking claims

The separate unchanged thermal configuration smoke test uses the generic periodic controller, with no LLM, diagnosis or model revision. It obtained zero violation at cost **0.685**, using **4.0 kWh**, **six plan installations**, and **11 accepted decisions**. The clean LLM episode's 0.703333 cost improves on the declared per-interval fixed/adaptive predictive baselines at 0.715, but is higher than this already recorded ordinary periodic result.

The periodic episode is a configuration demonstration, not a prospectively declared fourth ordinary baseline across all conditions. It should be disclosed as contextual evidence, without silently enlarging the primary comparison or retrospectively changing the frozen controls. It directly prevents a claim that the clean LLM achieved the best observed clean score or that more frequent replanning necessarily helps. It also illustrates why the current-truth finite-horizon reference is not an optimal bound: the reference's clean cost is 0.715 under its per-interval replanning rule.

## Correspondence checks and their exact scope

The local checks provide useful evidence beyond the controllers' rationales. At the heater-only checkpoint, the corrected execution model has zero fixed-command forecast MAE; the prior execution model has MAE 0.632886 C. Retaining the environment model makes no difference because the controller correctly left it unchanged. At the both-change checkpoint, corrected models have zero MAE; prior environment, prior execution, and both prior models yield approximately 0.995346, 0.958524, and 1.992002 C respectively. At the loss checkpoint, accepted models and the prior execution variant both have zero MAE, while the prior environment and prior-both variants both have MAE 0.990834 C. The corresponding frozen plans also differ in local task performance where the dynamics differ. This supports correspondence and local action relevance within these particular continuations, while showing that a changed model ID can be numerically redundant.

**Terminology clarification:** `actual_replan` means the accepted plan executed without later controller adaptation. The fixed-command comparison uses **the same command sequence from the frozen accepted-plan branch**, not necessarily the factual later LLM commands. At session 01's clock-11 checkpoint, the frozen accepted plan uses `[0, 1, 0.5, 1, 0.5, 0.5]`; the actual LLM, after further replanning, executes `[0, 1, 0.5, 1, 1, 1]`. The original frozen analysis remains unchanged; this clarification corrects presentation, not its calculations.

The heater and both-change historical execution models jointly differ in gain and heat-state anchor. The local intervention cannot separate those two causes. The loss-only execution version is numerically equivalent as described above. Retaining old plans also includes plan expiry: the heater, both-change and loss retained-plan branches use zero-power fallback for three, two and two intervals respectively. Those continuations demonstrate consequences of the explicitly defined local interventions, not complete alternative adaptive policies or the isolated value of diagnostic information.

Optional controller forecasts cover 19, 20, 20 and 19 of 24 intervals in sessions 01–04: **78 of 96** in total. Prepared-plan forecasts cover 23 of 24 in each because the full-power test overrides one prepared command: **92 of 96**. Current-model runtime forecasts cover **all 96** intervals. These are different objects and sample sets. A runtime forecast committed before action is not automatically an independently authored LLM prediction. Any MAE table should name the forecast type and show coverage.

## Report review and remaining limits

The report's separation of current-model forecasts from observations, explicit free-truth reference label, local-branch caveat, count budgets, synthetic model declaration and absence of an optimality claim are appropriate. The presentation should retain the following qualifications:

- Disclose the clean periodic smoke result and the clean diagnostic's deliberate control role near any outcome comparison. A complete primary table means the declared 20-episode comparison, not every useful trajectory recorded in the repository.
- Use the clarified frozen accepted-plan wording above, and avoid identifying its later commands as the actual full LLM continuation.
- Keep the corrected model's accuracy distinct from comfort satisfaction, especially for the two nonzero session-03 violations.
- Identify prediction authorship and sample coverage. Do not infer lower total compute cost from fewer installed plans.
- Interpret degree-minutes as the discrete experiment's end-of-interval deviation multiplied by ten minutes. The plotted connecting lines are visual aids, not a measured continuous trajectory or an additional continuous-time constraint.

The numerical model family, identification formulas, known retention, weather forecast, public schedule, plan solver and action grammar were supplied. The LLM's role is selecting observations, recognizing discrepancies, making explicit parameter/state adoptions, deciding when to replan or continue, and using available actions to influence future outcomes. The completed evidence supports that role across the four constructed conditions. The clean and loss episodes have slightly lower cost than the declared per-interval predictive controls; the heater and both-change episodes match the ordinary adaptive physical sequences exactly. The separate periodic clean demonstration is cheaper than the clean LLM episode. These observations do not establish model-family discovery, general transfer, statistical reliability, consciousness, organizational closure, real-world thermal performance, or general superiority over ordinary adaptive control.
