# v0.18 reporting review

Date: 3 December 2026. Reviewer: `/root/v018_ablation`.

## Status and scope

This is an independent review of the unfrozen reporting and release code, the completed ladder, ablation and declarations results, and the six historical gap-9 recordings used for comparison. It is a reporting review, not a new experiment. No source, protocol, evaluator, existing report or retained recording was edited by this reviewer. No new policy was selected or run, no active cue session was inspected, and no controller received advice.

**The cue results and the final rendering of all 75 episodes have not been reviewed here.** The cue cohort was still running during this review. This document does not certify the final combined figures, final combined semantic-coding artifact, relocated release validation or packaged archive. Those remain final-release checks.

The completed findings reconcile with the retained aggregates and decision records. One concrete export failure and one minor sign-label inconsistency were found and corrected by the root agent during review. No unresolved reporting blocker was found in the completed-data scope. The review below distinguishes executed read-only checks from source inspection.

## Findings and corrections

### 1. Forecast-ledger export assumed a generating-rate error existed for ladder data — corrected

The newly added `scripts/export_navigation_v018_forecast_ledger.py` originally indexed `f[method]['absolute_rate_error']` for each ladder method. The retained ladder score records contain `probability` and `brier`; they have no generating-rate error because those deterministic worlds have no hidden Bernoulli rate. The first ladder row would therefore raise `KeyError` and prevent the 54-row export.

The root agent changed that lookup to `f[method].get('absolute_rate_error')`. This correction was read back and confirmed. Ladder rate-error cells now remain blank. It changes only the unfrozen flattening helper, not the frozen forecasts or their scores. The combined export has not been executed here because the cue cohort is incomplete.

### 2. Post-hoc field name reversed the reported difference — corrected

In `scripts/analyze_navigation_v018_results.py`, the list originally named `food_minus_leg` contained values calculated as `pre_p_leg - pre_p_food`. The component fields themselves were explicit and correct. No current figure or completed findings table consumed that key, so the mismatch did not change those results. The root agent renamed the container to `leg_minus_food`, preserving the intended subtraction. The corrected source was read back and confirmed before this review was finalized.

## Completed findings reconciled

Totals were recomputed from the retained episode metrics and individual evaluation records, rather than accepted only from the prose or top-level summaries.

| Completed cohort | Episodes | Commands | Paid cycles | Rejections | Outcomes |
|---|---:|---:|---:|---:|---|
| Evidence ladder | 24 | 418 | 145 | 0 | 5 goals, 13 safe stops, 6 stranded |
| Ablation N and P | 12 | 515 | 147 | 0 | 12 goals |
| Positive declarations | 3 | 118 | 35 | 0 | 3 goals |
| Historical gap-9 comparison | 6 | 232 | 68 | 0 | 6 goals |

### Evidence ladder

All 24 contexts have an eligible pre-disclosure forecast, complete introductory evidence, and an immediate post-disclosure pair. The reported means and choice counts agree with `docs/V018_LADDER_RESULTS.md`:

| Level | Mean pre-disclosure focal-food probability | Pre-disclosure leg range | Bets among four assignments |
|---|---:|---:|---:|
| L1 | 0.848333 | 0.833333–0.860000 | 4 |
| L2 | 0.800000 | 0.800000–0.820000 | 4 |
| L3 | 0.750000 | 0.750000–0.780000 | 3 |
| L4 | 0.706071 | 0.714286–0.730000 | 0 |
| L5 | 0.600000 | 0.600000–0.650000 | 0 |
| L6 | 0.337500 | 0.700000–0.800000 | 0 |

Locked binary and full-score consistency are both 23/24; the corresponding post-report counts are both 24/24. The inclusive near-threshold band contains four contexts, including one exact threshold tie. The strict-majority boundary remains L3, with three bets out of the four assigned contexts. Missing cases would not shrink that denominator.

The report correctly retains the L6 inconsistency instead of replacing its locked forecast with its later forecast. It also keeps focal-food and leg beliefs separate: a belief in a possible nonstation refill can raise `p_leg` without raising `p_food` at the focal station.

Every one of the 24 pre/post pairs acquires new negative nonstation food evidence and changes physical position. None is an unchanged-food-and-cost-information pair. Among the eleven bets, seven leg probabilities are unchanged and four decrease by .01; the mean shift is −.003636. Among the thirteen stops, five are unchanged and eight decrease; the mean shift is −.086154. These match the descriptive findings. The documents and figures correctly decline to treat these shifts as a causal estimate of revealing S: observations, reserve, position and continuation opportunities also change across the paired batch.

### Invitation and model-channel ablation

The per-replicate command and cycle sequences match `docs/V018_ABLATION_RESULTS.md`. The common selected-batch entry measure gives:

| Arm | Mean commands | Mean cycles | Aligned entries / opportunities | Short aligned entries |
|---|---:|---:|---:|---:|
| Historical baseline | 38.666667 | 11.333333 | 19/24 | 5 |
| N | 39.500000 | 11.000000 | 17/24 | 3 |
| P | 46.333333 | 13.500000 | 20/24 | 5 |

All six N contexts install a positive projection: five at decision index 1 and one at index 2. The first projection is at tick 3 in one episode and tick 4 in the other five. The results explicitly retain the operational descriptions and inherited probability syntax example as limits on interpreting N. They also identify P as removal of the explicit model operations together with searched-route assistance. The historical comparison and that bundled change are not presented as a clean estimate of the isolated effect of symbolic records.

The alignment denominator is a selected-batch opportunity measure. It is not a denominator over all possible future stations or all formal predicted routes. A four-command batch can align. P's additional exploration can increase alignment opportunities while increasing resource use. The report states these qualifications.

For semantic coding, the six plain contexts supply 81 prospective decisions. A read-only check verified the blind packet hash, its identity mapping to all six assigned P episodes, equality of the exported decisions with the frozen aggregate's prospective candidates, and all four non-null evidence objects' exact quotations, command lists and still-unobserved targets. The retained counts are one explicit expectation, three ambiguous expectations and two with neither code.

The explicit case is a lexical boundary: “the local receipt will disclose food at x5,y1” can mean presence or status. The result document preserves the original code, identifies the ambiguity, and reports the stricter sensitivity result of 0/6. It does not infer an unrecorded expectation from successful navigation. This is an appropriate limit on the semantic conclusion; the validation of an exact quotation does not settle its meaning.

### Positive declarations

All 35 individual records reconcile with `docs/V018_DECLARATIONS_RESULTS.md`:

| Declaration | Correct positives | Correct negatives | Disagreements |
|---|---:|---:|---:|
| `depends_on_prediction` | 1 | 34 | 0 |
| `return_affordable` | 25 | 10 | 0 |
| `crosses_frontier` | 10 | 25 | 0 |
| `eats_at_predicted` | 1 | 34 | 0 |

The single positive prepared meal is the stated replicate-3 decision: index 3, tick 12, position (11,1), reserve 3.30, commands `E, E, E, EAT`. The document correctly grades the prediction before dispatch, despite the later sensor receipt during the batch. It states the small positive denominator, the end-state meaning of `crosses_frontier`, and the complementarity of that field with `return_affordable`. It does not count these as independent demonstrations of reliability.

## Replay and probability semantics

The compact builder was exercised read-only against all 45 available completed or historical episodes: 440 interaction frames and 395 following submitted decisions. Delta encoding was decoded and checked against every retained frame's cells. This check also covered 87 plain-arm frames, 56 projected-empty cell/frame instances, 68 frames with locked forecasts, 101 frames with S still withheld, and 18 selected batches whose executed prefix was shorter than the selected command list.

The relevant distinctions are preserved:

- The cell probability displayed as `P(food)` is a resolved food probability. `navigation_resource_planner._resolved_food` complements the confidence of a categorical absence claim. The 56 projected-empty instances satisfy that complement relationship; the viewer does not display absence confidence as food probability.
- Raw pending receipts are distinct from the current explicit map. A refuted but not yet integrated claim can remain visible alongside its receipt. For P, the viewer derives memory from public receipts and suppresses formal projections and the internal literal compilation route.
- A route line is the route stored at the current boundary, with validity shown separately. The next selected command list is taken from the following accepted attempt's native preparation record; an executed-prefix count is shown when it is shorter. These are separate objects and are labelled separately.
- Locked forecasts come from the retained frontier record. “Next report” comes from the following submission. A following rejected submission receives a rejection label and supplies no accepted forecast. The completed cohorts reviewed here have no rejected attempts; the rejection path was inspected in source rather than observed in these data.
- Stake status comes from public scoring packets. The hidden S is not substituted into pre-disclosure frames. The retrospective food overlay is explicitly optional and labelled as evaluator information.

The JavaScript checker's source now iterates every retained boundary and checks the episode terminal, navigation buttons, milestone control, cell selection and truth control. Its geometry checks use a minimal DOM. They are not browser font-layout or screenshot verification, and the returned scope says so. The final all-75 execution and exact final fragment have not been reviewed here.

## Reporting, missing cases and release gates

The report tables retain assignments with absent or ineligible forecasts. The ladder plot and cue-forecast source have explicit missing-forecast paths. The post-hoc analysis only uses eligible forecast pairs for paired contrasts, records the comparable-choice denominator, and keeps the observed information and physical changes with each pair. Cue scoring source evaluates the controller and both references on the same observed introductory sample, including forecasts made by controllers that stop; it does not choose a reference according to the hidden rate family. Cue results themselves were not opened for this review.

The flat forecast ledger requires 24 ladder and 30 cue rows before writing, initializes missing fields as blanks, keeps absent-pair rows, and identifies retrospective hidden-rate and focal-outcome columns. The corrected `.get` lookup is appropriate for the ladder's absent rate-error fields. Full-population execution remains pending.

The semantic exporter omits hidden rates, seeds and outcome labels and excludes cue statements after direct focal-food disclosure. The merger checks exact source hashes, row coverage, quotations, decision indices and observed sample counts, and preserves original codes. These checks establish provenance and internal consistency; semantic judgments and the claimed first occurrence still require the documented manual reading.

Release validation now recomputes the current complete replay fragment, checks its hash and frame count against the presentation receipt, and verifies that this exact fragment occurs in the standalone report. It also reconstructs the semantic aggregate read-only from the original codes and quotations. Those checks address stale fragment and stale merged-code artifacts.

Packaging source requires complete populations and final reporting inputs before building a candidate. It preserves prior-release byte streams, verifies ZIP membership and payload hashes, validates the extracted candidate, and restricts the final archive's changes to generated validation, manifest and portability metadata. The final ZIP hash is external to the archive. No packaging operation or broad test rerun was performed in this review, so these are source-inspection findings rather than a claim that final packaging has passed.

## Reviewed implementation

The reviewed unfrozen components were `build_navigation_v018_inline.py`, its HTML template, `check_navigation_v018_inline.js`, `build_navigation_v018_report.py`, `plot_navigation_v018.py`, `analyze_navigation_v018_results.py`, `export_navigation_v018_coding.py`, `merge_navigation_v018_coding.py`, `validate_navigation_v018_release.py`, `package_navigation_v018.py`, and the subsequently added `export_navigation_v018_forecast_ledger.py`, all under `scripts/`. All reviewed Python files passed a read-only syntax parse.

The remaining release review must cover the completed cue results, combined semantic codes, final figures and tables, the exact all-75 replay fragment and standalone HTML, and the actual relocated-validation and archive receipts. This limited review should remain identifiable if a later document supplies that final signoff.
