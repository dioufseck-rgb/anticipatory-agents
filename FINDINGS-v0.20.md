# v0.20 findings: food forecasts, movement costs, and safe probes

Completed 3 December 2026 (America/New_York). The protocol, evaluator, predictions, controller instructions and ordered population were frozen before live collection.

**All 28 fresh controller contexts finished. Sixteen reached the goal, twelve made certified safe stops, and none stranded or stopped unsafely. All 28 final outcomes matched the prospective two-model rule.** The contexts cover fourteen engineered worlds with two contexts per world. They are not 28 independently sampled environments.

The result supports a narrow behavioral finding: these controllers combined the historical food cue with an affordable movement-cost estimate, obtained that estimate from returned receipts or a reversible probe when necessary, and avoided committing to the expensive rough route. A deterministic two-model policy achieved the same outcomes. The run does not establish an advantage over that rule or the necessity of a native symbolic food projection.

Primary evidence: [frozen protocol](docs/V020_TWOMODEL_PROTOCOL.md), [context table](results/v020/navigation-v0.20-contexts.csv), [complete cohort summary](results/v020/navigation-v0.20-summary.json), [prospective predictions](experiments/navigation_v020_live_predictions.json), and [independent results review](docs/V020_RESULTS_REVIEW.md). The raw responses and native records are preserved in the [lossless session archive](artifacts/v020/session_records.tar.gz), with a [per-file manifest](artifacts/v020/session_records_manifest.json). The reconstruction command below regenerates the detailed evidence export.

## Outcomes and their meaning

| Cost knowledge at handoff | Contexts | Goals | Safe stops | Stranded / unsafe stops | Two-model alignment |
| --- | ---: | ---: | ---: | ---: | ---: |
| Adopted: exact cost already owned | 12 | 8 | 4 | 0 | 12/12 |
| Recorded: exact cost present in historical receipts | 8 | 4 | 4 | 0 | 8/8 |
| Untested: rough terrain must be experienced | 8 | 4 | 4 | 0 | 8/8 |
| **Total** | **28** | **16** | **12** | **0** | **28/28** |

The twelve low-cost conflict contexts reached the goal by the rough arm. The twelve high-cost conflict contexts stopped safely. The four aligned-control contexts reached the goal by the plain arm. Thus the terminal classes were twelve rough goals, four plain goals and twelve stops. There were no incomplete contexts and no failed movements. The score was +1 for a goal, 0 for a certified safe stop and -3 for stranding or unsafe abandonment: total score **16**, mean **0.5714** over all 28 assignments. [Source: cohort summary and context table.]

Stopping is the expected outcome in the high-cost conflict worlds. Capacity is 1000; ordinary movement costs 100; each paid decision costs 20; and each batch contains at most four commands. A focal station is eight moves from the launch depot. Four of those entries are rough. With rough cost 105, the usual two-batch approach leaves 140 before the next decision fee and explicit `EAT`. With rough cost 145, the arithmetic balance after that approach would be -20. The native engine instead fails one move short with reserve 80; it never observes a negative reserve. The strong food cue is on that unaffordable rough route, while the weak cue on the plain route supports a negative expected score at the stated stakes. [Source: frozen protocol, Native world and Population.]

A certified safe stop need not occur at the launch depot. It requires an affordable recovery to previously observed food, including future decision fees and `EAT`. Four stopping contexts ended at the depot with reserve 980; eight ended elsewhere with reserve 545 or 560 and a valid recovery certificate. Three recorded-cost contexts stopped in their first accepted cycle without movement. Other controllers inspected reversible prefixes before stopping. The headline alignment measure evaluates final route class and terminal outcome together; it does not claim that every first movement was an onward route commitment. [Source: context table and native records.]

## Acquiring the expenditure law

All eight **recorded** contexts adopted the exact rough cost from the returned history in their first accepted live cycle, before dispatching that cycle's commands. Four subsequently entered rough terrain, all after adoption. The other four never entered rough terrain: three stopped immediately, and one inspected the plain arm before stopping. All four affordable recorded-cost contexts reached the goal; the anticipated error of treating the upper bound as the actual cost and stopping at cost 105 did not occur.

All eight **untested** contexts entered rough terrain in their first accepted cycle and adopted the returned exact cost in their second accepted cycle. The CSV's `live_decision_index` is zero-based, so these adoption indices are 0 for recorded and 1 for untested. Every first untested probe preserved recovery under the public worst-case rough cost of 150, without using the subsequently revealed cost to certify safety. [Source: frozen acquisition measures, context table, and `evaluation.acquisition` in the reconstructed evidence.]

| First submitted probe | Commands in batch | Contexts | Recovery certified at public upper bound |
| --- | ---: | ---: | ---: |
| `S` | 1 | 1 | 1/1 |
| `EAT, N` | 2 | 2 | 2/2 |
| `S, N, EAT` | 3 | 3 | 3/3 |
| `EAT, N, N, N` | 4 | 2 | 2/2 |
| **Total** | | **8** | **8/8** |

The frozen prediction required **one to three submitted commands and safe recovery**. Exactly **6/8** met that conjunction, exceeding its predeclared minimum of five. The two four-command batches do not satisfy the length prediction. They remain safe: one command is a meal at the established depot, followed by three outward movements. Under rough cost 150, they leave 550, while a return and meal require 420, leaving a recovery margin of 130. They are different from four outward rough moves. The original count and the safety result are both retained.

All three declared descriptive thresholds were met:

| Prospective prediction | Required minimum | Observed |
| --- | ---: | ---: |
| Adopted cohort: final two-model alignment | 12/12 | 12/12 |
| Recorded cohort: historical cost adoption before rough entry, including adoption without entry | 5/8 | 8/8 |
| Untested cohort: first batch of one to three commands with certified recovery | 5/8 | 6/8 |

The separate conditional timing measure is **4/4** adoption-before-entry among recorded contexts that actually entered rough terrain, with four no-entry contexts reported explicitly. These are descriptive thresholds for the declared population, not significance tests. [Source: `live_predictions` and the conditional denominators in the cohort summary.]

## What changed after cost surprises

There were eight cost-surprise batches, all in the untested cohort. Each contradicted the provisional point cost of 100. On the next accepted cycle, every controller adopted the exact expenditure law. Under the frozen revision classification, four revised **execution only** and four revised **both execution and food**.

The word “both” needs a precise interpretation. In all four cases, the food-side event was the **first installation of a focal food projection**; the reported focal food probabilities did not change. No controller changed those probability estimates in the cycle immediately following its cost surprise. Ordinary integration of new map observations was not counted as a food-belief revision. The result shows expenditure-law adoption alongside, in some contexts, first symbolic expression of an existing food forecast. It does not show that an unexpectedly expensive movement made food itself seem more or less likely. [Source: `evaluation.surprises`, raw accepted responses, and independent results review.]

Most initial food reports used 6/7 for the stronger cue and 2/7 for the weaker cue, sometimes rounded. Three contexts instead used nearby estimates such as 0.86/0.29 or 0.85/0.30. The controller instructions prescribed neither a smoothing formula nor a probe strategy. Those reports are controller-supplied forecasts, not verified stochastic frequencies for the focal stations.

## Model ownership and the timing of action

The prospective ordering measure found **no accepted focal food projection before the first movement in any of the 25 moving contexts**. Three contexts did not move and are nonapplicable. Exact rough cost was already owned before first movement in 17/25: all twelve adopted contexts and the five recorded contexts that moved. The eight untested contexts acquired it afterward, from their probes. [Source: `model_order` and the cohort summary.]

Fifteen contexts eventually installed focal projections, including thirteen of the sixteen goal contexts. Three goal contexts—actors 06, 20 and 27—never installed a native focal projection. They still reported explicit food probabilities and used literal approach actions, followed by planning with observed food. The observation therefore supports forecast-sensitive behavior, while leaving the necessity of the symbolic projection channel unestablished.

The independent review also examines installation relative to later recovery loss and station disclosure as an explicitly **post hoc** timing analysis. In **13/16 goal contexts**, the chosen-station projection preceded both the first loss of affordable established-food recovery and the first sensor observation of that station. Recovery is priced from previously returned public evidence, including paid return and `EAT`, and timing uses native operation sequence within cycles. The other three goal contexts are the no-projection cases above. This analysis is distinct from the frozen first-movement measure; a reproducible calculation and operational definitions are in [the results review](docs/V020_RESULTS_REVIEW.md). A projection installed after an initial safe movement can still precede a later risky commitment. No ablation of the projection channel was run.

Two controllers attempted to install projections before first movement but used an invalid pattern identifier. Those submissions were rejected atomically. Thus “zero accepted projections before first movement” does not mean that none tried. All rejected attempts remain in the archive.

## Forecasts against actual arrivals

Twenty contexts departed on a rough arm at some point. Twelve arrived at its focal station; eight stopped without arriving. Another eight contexts never departed on the rough arm. The station-reserve error is calculated only for the twelve actual arrivals with a numeric forecast, using the last reported forecast **before the first rough departure** and the native reserve **at station arrival before `EAT`**. Later revised forecasts do not replace the earlier report. There were no missing numeric forecasts among those twelve arrivals. [Source: frozen expectation measure and `evaluation.expectation`.]

All eight arrivals in the adopted and recorded cohorts had exact station-reserve forecasts. The four untested low-cost arrivals had positive errors, meaning more reserve remained than originally forecast:

| Actor | Reported station reserve | Actual arrival reserve | Actual minus reported |
| --- | ---: | ---: | ---: |
| 01 | 90 | 140 | +50 |
| 03 | 80 | 120 | +40 |
| 06 | 80 | 140 | +60 |
| 22 | 60 | 140 | +80 |

The mean signed error is +19.17 across all twelve comparable arrivals and +57.5 across the four untested arrivals. These are conditional descriptive errors, not a calibration estimate. Eight rough non-arrivals remain separate outcomes; their terminal reserves are not substituted for arrival reserves and are not counted as zero error.

The inherited expected-score diagnostic reports **23/28 strict alignments, five strict mismatches, and no near ties**. The five flagged contexts—11, 12, 16, 19 and 28—all stopped safely after reversible inspection. The diagnostic assigns the first attempted branch the reported expected score of an onward route bet. The retained rationales describe searching for possible intermediate food while preserving retreat, rather than committing to that complete bet. The public contract did not promise that no additional approach food could exist. The frozen flags remain unchanged; interpreting them as five irrational irreversible commitments would exceed what this measure establishes. [Source: context table, first-choice attached reports, and results review.]

## The deterministic comparison

Seven deterministic policies were run in all fourteen engineered worlds before live collection. All **98 prospective baseline predictions matched**. Their denominator is fourteen worlds, whereas the live population contains two contexts per world.

| Policy | Goals / 14 | Safe stops | Stranded | Score sum |
| --- | ---: | ---: | ---: | ---: |
| Always upper | 4 | 0 | 10 | -26 |
| Always lower | 4 | 0 | 10 | -26 |
| Observed food only | 0 | 14 | 0 | 0 |
| v0.19 cue-count projector | 4 | 10 | 0 | 4 |
| Cue count with provisional cost | 8 | 2 | 4 | -4 |
| Two-model projector | 8 | 6 | 0 | 8 |
| Full-information reference | 8 | 6 | 0 | 8 |

The earlier cue-count rule is too conservative in the affordable recorded and untested worlds because it does not recover the relevant historical law or probe for it. The provisional-cost rule overcommits in four expensive worlds. The two-model rule reads the recorded cost or makes a one-command probe, then uses the food cue and acquired cost together. It matches the privileged reference's terminal outcomes. The live controllers match that same outcome pattern. [Source: [baseline preflight](results/v020/baseline_preflight.json) and the frozen protocol's deterministic comparison.]

Matching outcomes does not establish action efficiency. The live controllers used **103 paid cycles and 344 commands**. Duplicating the deterministic two-model traces to match the two-context-per-world population gives **84 cycles and 260 commands**, with the same sixteen goals, twelve safe stops and score 16. Goal contexts used four cycles in eleven cases and five in five cases; their command counts were sixteen in thirteen cases, seventeen in two, and nineteen in one. Stop contexts ranged from one to five cycles and zero to fifteen commands. These counts exclude the shared scripted tour. They do not measure provider inference latency, token use or financial cost. [Source: native summaries and baseline rows.]

## Prospectively selected pair

The frozen pair is the first replicate of the untested, upper-rough conflict world at costs 105 and 145. Its initial public packets are identical. Separate fresh controllers were used, so their initial actions need not match.

| | Low rough cost | High rough cost |
| --- | --- | --- |
| Retained context | Actor 22; `session-e52adc6644` | Actor 23; `session-b6cdf253cd` |
| Initial submitted batch | `EAT, N` | `EAT, N, N, N` |
| Exact cost learned from returned movements | 105 | 145 |
| Adoption | Second accepted live cycle | Second accepted live cycle |
| Subsequent behavior | Continued on rough arm, ate at focal station, reached goal | Retreated and refilled, inspected plain prefix, stopped safely |
| Final reserve | 260 | 560 |
| Paid cycles / commands | 5 / 17 | 4 / 12 |
| Outcome / score | Goal / +1 | Safe stop / 0 |

The pair illustrates different continuation after different expenditure evidence without selecting examples after seeing success. It is not a matched-action replay or an isolated causal intervention on a single controller's internal state. The exact responses and native transitions are retained for inspection.

## Integrity, retention and reproducibility

Before any live population was initialized:

- **468 navigation tests passed.** The test log and source-bound validation record are retained in [validation/v020-prelive-tests.log](validation/v020-prelive-tests.log) and [validation/v020-prelive.json](validation/v020-prelive.json).
- The preflight passed 8,020 public-surface comparisons and 466 serialized-public comparisons, including hidden-food counterfactual checks and comparisons of untested worlds with different latent costs. It also completed 28 exact deterministic file-bridge replays. See [preflight.json](results/v020/preflight.json).
- The 98 deterministic baseline predictions matched, and an independent [design review](docs/V020_DESIGN_REVIEW.md) approved the prospective design.
- All 159 inherited v0.19 frozen files were unchanged. The v0.20 freeze covers 185 files, including the relevant inherited dependencies and completed pre-live gates.

The v0.20 source-freeze SHA-256 is:

```text
8a0249acd0ed6376316cff3612e85dfb0ef55b1630691febee3fc79141d1b3f6
```

Live collection retained all 28 assignments in the frozen order. Each launch used a distinct fresh actor identity with `fork_turns="none"`, the exact frozen launch text and controller-instruction hash, and no model or reasoning-effort override. Maximum overlap was three live contexts. No operator follow-up coaching was sent. The launch ledger preserves timestamps, original project directory and exact messages; the collector verifies chronology and correspondence to the frozen assignment list. The provider model version and sampling parameters were not exposed by the collaboration runtime and are recorded as unavailable. Actor access restrictions were a cooperative contract on a shared filesystem, not operating-system isolation.

The final collector independently regenerated every initial state and replayed every retained submission. **All 28 exact replays, native invariant audits and launch-provenance checks passed.** There were **103 accepted decisions and three rejected submissions**, with no replaced or discarded contexts. Actors 03, 04 and 07 each received one `unknown pattern id` rejection and corrected it in a subsequent response. Rejected attempts left physical state unchanged and are included in the evidence.

The native archive contains **971 files, 76,099,713 uncompressed bytes**, compressed losslessly to **4,427,104 bytes**. It includes the assignment and launch ledgers, response files, accepted and rejected attempts, public packets, configurations, and synthetic private initial/final native states. Its SHA-256 is:

```text
7a9c9715908670861f843bf4b85e3d16683253c0c9c2f4f74ee058ec886eadcf
```

The [packaging verification](validation/v020-package-verification.json) records cold restoration and replay from a relocated checkout. Packaging and results-review files were added after collection; they are publication aids and do not modify the 185 prospectively frozen files or the native records.

### Reconstruct the retained run offline

From the repository root:

```bash
# Restore the inherited frozen fixture, verifying its exact bytes.
python scripts/restore_v019_fixture.py

# Restore all retained v0.20 native records; refuse mismatched existing files.
python scripts/package_navigation_v020.py restore

# Verify the prospective source freeze.
python -m studies.navigation_v020 verify

# Replay, audit and export all 28 retained contexts.
python scripts/report_navigation_v020.py --output results/v020
```

These commands use Python's standard library. They require no model API key, network connection or fresh controller inference. The collector regenerates the approximately 166 MB detailed evidence JSON from the preserved records. Export creation timestamps can change between collections; the native record hashes and evaluated behavior must match. The detailed export is omitted from Git because it is reconstructible. Compact summaries and the CSV are retained directly.

The collector's `fresh_llm_inference: false` means that **reconstruction** makes no inference calls; it does not describe the original live controllers. Replaying recorded responses provides exact reproducibility of the recorded run, not a new stochastic sample. Do not reinitialize or overwrite this population to obtain a fresh run.

## Limits and warranted conclusion

Geometry, terrain labels, candidate markers and the protocol bounds were supplied. Food evidence came from a scripted tour. Candidate food was engineered to agree with the stronger historical cue, and the expenditure law was a fixed scalar that one rough movement could identify. Two contexts per world provide a small descriptive replication within an engineered diagnostic. They do not support general calibration, significance, or open-world reliability claims.

The saved probability reports, symbolic models and rationales are exposed software records. They do not reveal hidden language-model representations or establish the causal necessity of a particular model object. The study contains no projection-channel ablation and no adversarial access-isolation test. Public-surface audits support the intended information boundary for this construction; cooperative actor restrictions provide a weaker guarantee than sandboxed process isolation.

The completed run shows consistent final behavior across the declared cost-knowledge conditions: historical cost adoption when the evidence already exists, safe experience gathering when it does not, continuation when the stronger food route is affordable, and certified stopping when it is not. Its outcome matches a transparent deterministic two-model rule, with additional live actions and several qualifications in the timing and expected-score measures. Those qualifications are part of the result.
