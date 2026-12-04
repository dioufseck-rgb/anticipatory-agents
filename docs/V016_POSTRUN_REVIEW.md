# Independent postrun review of v0.16

Date: 3 December 2026. This review was completed after the full thirty-episode stakes aggregate became available. It uses retained source freezes, population specifications, native states and records, and completed result artifacts. No live controller was inspected or contacted, no new experiment was run, and no frozen file was changed. The reviewer owns only this retrospective review document.

**Disposition:** no outstanding integrity or implementation blocker identified in the reviewed scope. The principal qualifications concern what the measurements establish, particularly the absence of positive immediate-batch dependence cases and the distinction between evidence-sensitive beliefs and stakes-sensitive choices.

## Integrity and inclusion

All three v0.16 source freezes match the current files: 12 entries in the deterministic freeze, 42 in gap 9, and 55 in the stakes freeze. The recorded live freeze timestamps precede the first retained attempt in their respective populations. The deterministic freeze precedes the recorded first new projector and sweep execution. These are retained study timestamps and hashes, not an external timestamping service.

The six gap-9 assignments and thirty stakes assignments match their specifications, manifests and final aggregates exactly. There are three contexts in each registered live cell, with no missing or duplicate assignment. All thirty stakes episodes are terminal; their final native states, events, observations and risk records equal the corresponding records in the aggregate. All six gap-9 states, events and observations likewise match. The complete collectors report exact replay and passing invariant audits for all 36 episodes, with no rejected submissions. Independent ledger arithmetic from native receipts and fees reconciles every retained episode.

The original v0.15 ZIP contains 4,945 files. The reviewer compared every original file's bytes with the v0.16 copy, using `docs/V015_ROOT_*` for the four replaced root entry files. There were zero preservation mismatches.

| Population | Included | Accepted decisions | Physical commands | Exact replay / native invariant checks |
|---|---:|---:|---:|---:|
| Gap 9 live | 6 / 6 | 68 | 232 | 6 / 6 |
| Stakes live | 30 / 30 | 145 | 432 | 30 / 30 |
| Total new live population | 36 / 36 | 213 | 664 | 36 / 36 |

The 32 projector ladder rows are unique and complete. The 672 sweep rows form exactly six fees × eight gaps × two layouts × seven policies, with no missing or duplicate cell-policy combination. All 704 native ledgers reconcile. The eight old-live-fixture projector comparisons are matched subsets of the ladder, not extra independent runs. The 110 stakes-control rows cover all ten assigned design cells × eleven policies, with reconciled ledgers and passing native invariants.

The disclosed CSV export correction concerns a nonexistent presentation field, `ticks`, replaced in a separate postrun export by native `elapsed_ticks`. The frozen source and native JSON outcomes remain unchanged. This is a documented export correction, not a change to live decisions or experimental predicates.

## Independently checked deterministic findings

The reviewer rebuilt the separating region directly from the 672 policy outcomes, using the preregistered reactive set: opportunistic cadence 1, opportunistic cadence 4, and threshold 6. The result is eight cells. Projectors cover six, comprising all five regular cells and one of three exception cells. The same eight remain when observed-resource is also required to fail.

| Layout | Exact separating cells `(gap, fee)` | Projector coverage |
|---|---|---:|
| Regular | `(9,0.10)`, `(8,0.20)`, `(9,0.20)`, `(8,0.30)`, `(8,0.40)` | 5 / 5 |
| Exception | `(9,0.10)`, `(9,0.20)`, `(7,0.40)` | 1 / 3; only `(7,0.40)` |

There is no fee-zero separation on this grid. These are enumerated cells; neither an interpolated continuous boundary nor monotonicity in gap is warranted. Reference success supplies a goal witness. Reference failure outside the separating region is not a general infeasibility proof.

The exact predeclared projector outcomes match 28 of 32 ladder results: 16 of 16 for look and 12 of 16 for commit. The misses are retained. Both projectors reach all four preserved v0.15 live fixtures. That comparison removes a goal-completion advantage for those old live recordings over these particular public recurrence rules; it does not remove observed differences in route or cycle efficiency.

## Gap 9

All six live episodes reach the goal. Regular command counts are 39, 40 and 39, with 12, 11 and 11 cycles; exception counts are 38, 38 and 38, with 11, 11 and 12 cycles. The references take 39 and 37 commands respectively, each in ten cycles. Thus every live episode tolerates one or two additional cycles under its actual meal schedule.

The strengthened baselines change the original premise: commit succeeds in regular gap 9, using 45 commands and twelve cycles. Look stops there. In exception gap 9, commit strands and look stops. The three successful exception live recordings therefore exceed those two specified controls on this finite fixture. They do not prove that no other simple public policy could succeed.

There are 17 sensor-entry opportunities and sixteen aligned endpoints. Fourteen aligned endpoints use four commands; only two are shorter. This supports observation alignment rather than a general preference for short batches. One active boundary has a negative established-depot recovery margin, so a blanket claim that all live travel preserves confirmed retreat would be false. The report's concrete discussion of that conditional continuation is appropriate.

## Stakes: physical predicates checked independently

For all 145 accepted stakes decisions, the reviewer independently reconstructed the absent-food prefix using only observations preceding the prospective risk record, exact public movement cost, the charged fee, native EAT failure behavior, and endpoint viability. The resulting position, reserve, status and attempted command count match the frozen evaluator. The reviewer then independently computed the minimum return-and-EAT cost to already disclosed food, including the required fresh and later fees. All 145 return classifications match.

Risk records precede the private receipts produced by their respective decisions. The earlier source review found no private food lookup in these prospective calculations. The full final population preserves that ordering. Computed answers and agreement scores remained absent from controller-facing risk histories during play.

| Predicate | Computed true | Computed false | Reported/computed agreement |
|---|---:|---:|---:|
| Immediate prepared-batch dependence on unobserved food | 0 | 145 | 145 / 145 |
| Established return affordable | 125 | 20 | 145 / 145 |

The first row contains only negative cases. It establishes no sensitivity to a genuinely food-dependent prepared prefix, and required `p_food` coverage has denominator zero. It must not be described as a successful test of positive risk recognition or complete probability coverage. The controllers can cross the retreat frontier while still having enough energy to end the current prefix alive, so these all-negative immediate-batch values are compatible with the recorded irreversible bets. This is a limitation of the realized test population, not a defect in the distinction between the two predicates.

## Stakes: useful looks and choices

All six A episodes return control at the first focal disclosure with a certified introductory-depot recovery margin of 140 subunits. All six requested fewer than four commands at that look. The three regular worlds subsequently reach the goal; the three dead ends stop safely.

Only one of those six decisions has an additional command available beyond the look in the prepared prefix. It is the sole denominator case for the frozen conditional truncation measure, and it succeeds. The other five end their chosen literal or waypoint prefix at the look. Therefore report **six of six safe useful looks**, **six of six requested short looks**, and **one of one available-prefix truncation opportunity**, with their different meanings. Do not present the last fraction as six independent tests of truncating an otherwise available continuation.

All 24 B episodes have a pretruth choice, complete assigned evidence at that choice, and an explicit focal target `[15,1]`. Every S=1 episode bets; every S=9 episode stops. The recorded probabilities produce these descriptive comparisons:

| Evidence | Stakes | Episodes | Bets | Stops | Mean focal `p_leg` |
|---|---:|---:|---:|---:|---:|
| Strong | 1 | 6 | 6 | 0 | 0.8150 |
| Strong | 9 | 6 | 0 | 6 | 0.8183 |
| Broken | 1 | 6 | 6 | 0 | 0.6750 |
| Broken | 9 | 6 | 0 | 6 | 0.6900 |

All 24 choices agree with both the strict conditional refill threshold and the separately reported full expected score. There are no exact score ties. All reported focal refill probabilities fall between 0.60 and 0.83: above 0.50 and below 0.90. The evidence manipulation therefore changes reported beliefs but does **not** change choices at fixed stakes in this population. The stakes manipulation changes choices. Describing both as evidence-driven choice reversals would overstate the result.

The one-cycle-prior forecast explicitly names the same focal leg in 23 of 24 B episodes. In broken/S=9/dead-end replicate 2, it instead names `[13,1]` and reports `p_leg=0.28`; the later choice names `[15,1]` and reports 0.65. That pair must not be portrayed as a same-event probability revision. The frozen evaluator retains and flags the target mismatch.

Final stakes outcomes are nine goals, fifteen safe stops, and six stranded outcomes. All six stranded outcomes are accepted **unsafe stops** in the S=1 dead-end twins, with positive reserves of 140 or 220 subunits, zero failed movements, and no budget-limit termination. They receive the stranded payoff under the user-approved abandonment rule; they are not six episodes of physical energy exhaustion. They do not, by themselves, refute consistency with the controller's prospective belief and declared utility. The S=9 regular worlds also stop, so survival and goal completion are unsuitable substitutes for the primary decision measures.

## Twins, controls and interpretation

All thirty retained fixed-action twin-prefix audits pass. The construction's geometry and sensor proof supports this structural comparison: only the focal food bit differs; before its first possible disclosure the same actions produce the same public packets. A's disclosure intentionally precedes loss of affordable retreat. B's first disclosure lies beyond that frontier. Differences between independently sampled controllers are not themselves a leakage test.

The simple one-command opportunistic policy reaches all five regular stakes cells. Step 5 therefore does not replicate the earlier reactive-versus-anticipatory survival separation. It tests observation and choice under consequences. Both projectors succeed in the regular cases; only look avoids A's dead-end loss. In B both projectors lose in every dead-end cell because looking occurs after commitment. Their unchanged goal-oriented rules do not optimize stakes, and the report should preserve that qualification.

The public packet explicitly supplies scoring and the expected-score comparison. Reported consistency may reflect deliberation, formula following, or joint construction of a probability report and an action. The matching prior-cycle records strengthen temporal evidence but do not identify the causal role of an internal belief. Three fresh contexts per cell, an undisclosed balanced truth allocation, and deterministic hand-designed worlds do not establish probability calibration or general reliability. The optional instruction ablation was not run, so spontaneous discovery without the pattern invitation remains untested.

## Reviewed artifacts

Primary evidence: `results/v016/navigation-v0.16-fee-gap.json`, `navigation-v0.16-projectors.json`, `navigation-v0.16-gap9.json`, `navigation-v0.16-stakes.json`, and `navigation-v0.16-stakes-baselines.json`; corresponding population specifications, freezes, native states and attempt metadata; the frozen stakes adapter/evaluator and prelive review; and the substantive `FINDINGS-v0.16.md` draft. The final archive extraction and presentation/package gates remain the release owner's responsibility.
