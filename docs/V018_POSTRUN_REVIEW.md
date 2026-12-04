# v0.18 final independent reporting review

Date: 3 December 2026. Reviewer: `/root/v018_ablation`.

## Decision and review boundary

**The completed quantitative findings, semantic reporting and standalone replay fragment pass this review. No unresolved material reporting issue remains.** The root agent corrected the descriptive issues identified below before this document was finalized. The reviewed material is ready for the standalone-report build and the subsequent release gates.

This is a post-run reporting review, not a new experiment. It covers all 69 assigned new live contexts, the six historical gap-9 comparison contexts, the completed cue results, the combined semantic codes, the 54-row forecast ledger, the retained 54 public-prefix audits, all four scientific figure PNGs, and the exact 75-episode replay fragment. It supplements `docs/V018_REPORTING_REVIEW.md`, which remains unchanged as the earlier limited review.

**The standalone report had not yet been built, and relocated release validation and final packaging had not yet run, when this review was completed.** This document does not certify those future operations. Their actual outcomes must be recorded by the release validator and external archive receipt. No fresh controller was launched, no new policy was run, no broad test suite was rerun, and no frozen source or retained evidence was changed during this review. The reviewer wrote only this new document.

## Population and accounting

The complete aggregates match the assigned session sets. The launch ledger has 69 distinct session identifiers and 69 distinct actor identifiers, all recorded as completed fresh contexts. Counts recomputed from the episode metrics are:

| New study | Contexts | Commands | Paid cycles | Goal | Safe stop | Stranded |
|---|---:|---:|---:|---:|---:|---:|
| Evidence ladder | 24 | 418 | 145 | 5 | 13 | 6 |
| Invitation/plain ablation | 12 | 515 | 147 | 12 | 0 | 0 |
| Positive declarations | 3 | 118 | 35 | 3 | 0 | 0 |
| Stochastic cue | 30 | 1,390 | 383 | 11 | 18 | 1 |
| **All new contexts** | **69** | **2,441** | **710** | **31** | **31** | **7** |

There are zero rejected submissions and 779 new-context interaction frames. Adding the six historical gap-9 recordings gives 75 episodes and 853 frames. No stopped or stranded context is removed from its assigned population or the prediction scoring. The earlier review's ladder, ablation and declaration counts remain valid.

## Cue probabilities and scores

For each of the 30 cue episodes, I reconstructed the food observations available before the locked forecast from the retained raw receipt history. Each context has all ten introductory outcomes, with five observations of each marker type; the focal station remains unseen and the stake remains withheld at that report. The immediately following paired decision has S disclosed. These are checks on individual records, not only on aggregate completeness flags.

The pooled and conditional references independently recompute as `(k+1)/12` and `(k_type+1)/7`. The public lower and launch depots are excluded. I then independently recomputed Brier loss, absolute and squared generating-rate error, and expected Brier for the controller and both references. All individual score objects, family tables and post-hoc combined-family summaries reconcile. The 30 seeds are distinct, the rate-set assignments match their declared rates, and all 330 retained draw records satisfy their recorded uniform-threshold rule. This last check inspects retained draws; it does not add new samples.

The main combined results, shown to six decimal places, are:

| Population | n | Controller Brier / absolute error | Pooled Brier / absolute error | Conditional Brier / absolute error |
|---|---:|---:|---:|---:|
| All cue contexts | 30 | .181541 / .103803 | .183333 / .111111 | .190476 / .108571 |
| Equal rates, R1–R3 | 18 | .169360 / .101354 | .154707 / .075000 | .182540 / .111111 |
| Different rates, R4–R5 | 12 | .199814 / .107476 | .226273 / .165278 | .202381 / .104762 |

The mean paired Brier differences are −.001791906 against pooling and −.008934763 against conditioning. Pooling has lower Brier and absolute error than the controller separately in R1, R2 and R3. In R4/R5, the controller's mean distance from the conditional forecast is .003261905, against .164944444 from pooling. In R1–R3 the corresponding distances are .029555284 and .047756342. These values support the report's finite-sample description of incomplete pooling behavior; they do not establish general estimator superiority.

The expected-Brier qualification is also correct. In R4/R5, expected Brier is .186680799 for the controller and .185714286 for conditioning, even though realized Brier slightly favors the controller. The expected score is an analytic evaluation at the retained true rates, holding forecasts fixed, not another live sample. All 22 positive focal draws remain in the accounting, including the six positive R1 draws. The report appropriately declines to infer reliable calibration bins from thirty forecasts.

The 54-row CSV ledger matches all ladder and cue sessions. All 1,782 scalar cells were compared with the frozen evaluation fields, including probabilities, reference counts, choice flags, outcomes and scores. The earlier export correction is effective: deterministic ladder rate-error fields remain blank, while cue rate errors are retained. No row is omitted because a controller stops.

## Choice, threshold and disclosure semantics

All 30 cue choices agree with the locked pre-disclosure `p_leg`, and all satisfy the separate full expected-score comparison: twelve bets and eighteen certified safe stops. I checked the probabilities and score comparisons directly rather than relying only on stored consistency flags.

There is one cue context in the inclusive [.73,.77] band and no exact .75 tie. R3_B context 2 has focal `p_food=.75`, `p_leg=.76`, and bets. R1_A context 3 has `p_leg=.7738095…` and correctly remains outside the band. The reports do not classify it from a rounded .77 display. Focal food and some-refill leg probabilities remain distinct throughout the accounting.

Twenty-nine cue leg probabilities are unchanged after disclosure. R3_A context 2 lowers `p_leg` from .59 to .58, leaves focal `p_food=.57`, and stops under either estimate. All twelve bettors leave `p_leg` unchanged. Every paired cue batch nevertheless adds negative nonstation food information and changes position. The same is true of the 24 ladder pairs. There are zero unchanged-food-and-cost-information pairs. The report correctly describes stake-blind forecasting and descriptive shifts without claiming an isolated causal effect of revealing S.

The unsafe abandonment is retained correctly. R2_B context 3 reports .85 after five positive B observations, bets, and finds its focal station empty. Its final stop leaves energy 1.40 but no affordable established return; the native outcome is `stranded`, `unsafe_stop=true`, and score −3. Its focal Brier is .7225. It is not counted among the eighteen safe stops or treated as a primary decision inconsistency.

The combined public-prefix audit contains exactly the same 54 ladder/cue session identities as the scored populations. Its two source audit hashes match their retained files. All public packet, summary, episode and organization checks pass. The audit holds the recorded responses fixed under S=1, 3 and 9 and a toggled focal-food bit. For the 31 contexts that never observe focal food, the focal audit covers their entire retained record; for the other 23 it covers the prefix up to first disclosure. This verifies the declared public-surface invariance, not an operating-system isolation boundary or identical choices from fresh contexts in different worlds.

## Semantic evidence and first-statement reporting

The combined 36-context artifact exactly equals a read-only reconstruction by the semantic merger. Each cue packet's prospective candidate list matches its frozen episode aggregate, with text after direct focal-food disclosure excluded. All 30 cue identities and all six plain identities match the assigned populations. The retained material contains 360 cue prospective decisions and 123 non-null cue quotation objects; the plain subset adds 81 decisions and four quotation objects. Source hashes, exact quote substrings, decision indices, observed station counts and applicable command/target fields reconcile.

The reported cue counts and first-observation summaries match the original codes:

| Retained broad code | Contexts | Median observed stations at first statement | Range |
|---|---:|---:|---:|
| Type-indexed model selection or tracking | 28 | 3 | 1–5 |
| Type-linked food assessment or expectation | 28 | 3 | 1–7 |
| Explicit empirical contrast | 23 | 3 | 2–10 |
| Numerical assessment tied to focal-type observations | 26 | 4 | 2–8 |
| Pooling, partial pooling or cross-type borrowing | 18 | 3 | 2–10 |

The original origin classifications are 10 prior-structure, 10 observed-difference, 8 mixed or unclear, and 2 without a conditional claim. Ten first-model statements occur with one station observed, before a marker comparison is possible; the report correctly treats this timing count separately from the origin codes. The two no-conditional-claim cases are R1_B contexts 2 and 3.

I reviewed the reported examples and the first-statement boundaries flagged by the coders. The final prose does not turn every non-null type-linked code into an unambiguous discovery of a useful cue. It preserves early statements that may reflect general station transfer, neutral type-specific uncertainty, or tentative same-type transfer. Nor does a numerical assessment necessarily provide a reproducible estimator. These are disjoint single-coder assignments with source and reporting review, not an inter-rater reliability study. Mechanical quotation checks cannot certify a unique interpretation or settle every earliest-occurrence boundary.

The positive examples support the narrower claims made. R4_B context 2 explicitly selects separate unit-smoothed estimates after two positive A observations and one B absence, then reports 2/7 after one positive B among five. R2_B context 2 later explicitly collapses its marker distinction into pooled 7/12 after both types reach three positives among five. R3_B context 1 states a pooled/marker/spatial-change mixture after the two late empty stations and revises it after the two final positive samples, ending at .688242978. The text demonstrates stated data use and model revision without proving that its candidate model classes or weights are uniquely appropriate.

The plain-arm 1/6 explicit expectation remains a lexical boundary, with the stricter 0/6 sensitivity retained. The original codes were not silently adjudicated or changed after outcomes were known.

## Issues corrected during final review

Three descriptive corrections were requested and read back after the root agent made them:

1. **Breadth of semantic claims.** The 28 type-linked assessments are now explicitly broad codes, not 28 demonstrated learned-cue discoveries. The first-statement tables and explanatory limits preserve the original ambiguities.
2. **Pooling scope and adjustment direction.** The 18 pooling codes include qualitative cross-type borrowing in R2_B context 3. It lowers B confidence from .80 to .75 after A food refutes a categorical A-empty hypothesis, despite unchanged positive B observations. It neither raises B confidence nor states a conventional pooled-rate calculation. The report names the broader category and preserves the narrower 17/30 sensitivity separately.
3. **Plain-arm scout geometry.** Five P contexts make an eight-move early round trip, but only regular contexts 1 and 3 use the lower corridor, from (5,1) through (5,3) to (7,3) and back. Regular context 2 and exception contexts 2 and 3 scout along the upper corridor to (9,1) and return to (5,1). Raw movement receipts confirm this distinction. The remaining exception context has the stated later two-move return near its lower depot. The corrected route description leaves command, cycle and success counts unchanged.

The earlier forecast-ledger missing-rate-field and post-hoc difference-name corrections remain effective. No frozen evaluator, original semantic code or raw decision was altered to obtain these corrections.

## Presentation and report-builder review

The current replay builder reproduces `/workspace/food-beliefs-from-data.html` byte for byte from the complete aggregates. It contains all 75 episodes and 853 boundaries, has 707,877 bytes, and matches this SHA-256:

```text
6826756bbea83f090e825a73b8927270ffc28060955dd5be6225f3e23e933559
```

The presentation receipt matches that exact hash, byte count and frame count. Every recorded terminal identifier, label and final frame index matches the reconstructed episode. The retained checker reports 853 frame interactions and 225 geometry checks. Its source iterates all boundaries and exercises terminal navigation, milestone, cell and truth controls. These are minimal-DOM JavaScript and SVG checks. Browser screenshot and font-layout verification remain explicitly unclaimed.

The earlier all-cell compact-map check covers the completed non-cue material; the complete fragment now includes the cue cohort. Current stored routes remain distinct from the next selected batch, plain episodes show public receipt memory, and the retrospective food overlay remains separate from the public map. Resolved absence claims display the complemented food probability rather than absence confidence. Locked and following-report probabilities remain separately labelled.

I visually inspected all four rendered PNGs: variant outcomes, the evidence ladder, cue scores, and all thirty cue forecasts. Axes, legends, rows and qualifications are readable. The thirty-forecast figure's title and legend no longer collide. The figures retain the small sample sizes, hidden-rate evaluation scope and descriptive interpretation rather than presenting inferential significance.

The standalone builder's added semantic tables were inspected in source. The cue table has all thirty rows and eight columns, including the first **observed station count**, not the decision index. Null first statements remain missing values. The plain table retains all six rows and keeps explicit and ambiguous expectations separate. The complete original quoted JSON follows the tables. The builder passed a syntax parse, but it was not executed by this reviewer.

The final findings also correctly limit the meaning of the decision fee: it prices paid control cycles. Without an independently advancing world clock, this version does not test whether computation finishes before external change. Supplied geometry, supplied A/B markers, safe introductory sampling, model-selection uncertainty, and the lack of an isolated symbolic-record effect remain visible limitations.

## Artifact fingerprints and remaining release gates

The quantitative and semantic artifacts checked in this review have these SHA-256 values:

| Artifact | SHA-256 |
|---|---|
| `results/v018/navigation-v0.18-cue.json` | `56d01834aa1fef5cf260d02887299cf86afcf7a64570f8d6ddd5ee3fcf4d765c` |
| `results/v018/navigation-v0.18-semantic-coding.json` | `04b0c526520eba5184719c27938bea550d0ca6854e37e7e230c2560669e8f549` |
| `results/v018/navigation-v0.18-forecast-ledger.csv` | `6d0a6de86560303a39befcd2d8690d369758e561da2f04f1164115c315008bfc` |
| `validation/v018-disclosure-prefixes.json` | `de79612942cb41d1ce398aaae478f867e8b2e3213a896a92fd52799b4091cfa7` |
| `validation/v018-inline-presentation.json` | `332b2a85e6d9cf4ba9fbf87807848a83fe1f8eaa325bcb9402110c0f671f3091` |

The reviewed final `FINDINGS-v0.18.md` hash is `cfc316185043e2792b2efb957957c010dc73b5447dca6ca8cf33e0c52941e2b1`; its root copy matches. The root and versioned README copies also match. These fingerprints identify reviewed inputs, not a completed archive.

The remaining actual gates are the standalone HTML build and its exact-fragment inclusion check, relocated candidate validation, the prescribed tests and retained-action replays, source-freeze and prior-release preservation checks, final archive membership and hash verification, and the external release receipt. Their success must be established by those operations after this review. This document authorizes no inference that an unexecuted gate has already passed.
