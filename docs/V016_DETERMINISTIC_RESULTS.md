# v0.16 deterministic results

## Scope and integrity

The prediction and implementation freeze preceded the first new projector ladder and fee-grid outcome. The frozen SHA256 is `e35247577f91c1649482eb91d8c19fa8f3296ee496e15bfe7cfe39ce5341a78c`. All 32 projector ladder runs and 672 fee-grid runs completed with exact energy ledgers and zero rejected submissions. All 80 fee 0.20 rows for preexisting policies reproduce their v0.15 outcome, command, cycle, energy and cost metrics. The 32 projector fee 0.20 rows reproduce the separate ladder outcomes. Fourteen native verification traces reproduce their complete original summaries and are retained separately.

## Simple anticipation against the live fixtures

Both projectors reach all four v0.15 live fixtures. This establishes that the four live successes do not demonstrate an advantage in goal completion over a public recurrence rule. The projectors include the preexisting observed_resource bootstrap/fallback and fixed-cost learning. Their comparison with reactive policies measures the performance of that complete public anticipatory controller, not projection in isolation.

| Fixture | Commit commands / cycles | Look commands / cycles | v0.15 live commands / cycles |
|---|---:|---:|---:|
| gap 6 regular | 31 / 8 | 31 / 9 | 27 / 8 |
| gap 6 exception | 31 / 8 | 31 / 9 | 27 / 8 |
| gap 8 regular | 38 / 10 | 38 / 12 | 34 / 11 |
| gap 8 exception | 38 / 10 | 38 / 11 | 34 / 10 |

The commitment rule succeeds at gap 9 regular in 45 commands and12 cycles. The full-information reference uses 39 commands and10 cycles. Thus two extra cycles can be affordable when meal placement and route choice differ; aggregate cycle excess alone is not a sufficient energy-risk measure. At gap 9 exception, commit strands and look stops; the reference succeeds in 37 commands and10 cycles. The original v0.15 public policies all fail gap 9 in both layouts.

## The separating region

The primary region has 8 of the 96 tested gap-fee-layout cells. Either projector covers 6/8 (75%): all 5 regular cells and 1/3 exception cells. The stricter definition requiring failure of observed_resource as well yields the same region. The reference has 80 native goal witnesses across the grid. These are finite deterministic counts, not sampled performance estimates.

| Decision fee | Regular separating gaps | Exception separating gaps | Projector coverage |
|---:|---|---|---|
| 0.00 | none | none | 0 / 0 |
| 0.05 | none | none | 0 / 0 |
| 0.10 | 9 | 9 | 1 / 2 |
| 0.20 | 8, 9 | 9 | 2 / 3 |
| 0.30 | 8 | none | 1 / 1 |
| 0.40 | 8 | 7 | 2 / 2 |

With free decisions, at least one reactive policy reaches every one of the 14 reference-witness worlds. The 0.05 fee also produces no separation. Off-route exception depots therefore do not create a fee-free separating region in this ladder family. The exception boundary is not monotone in gap: at fee 0.40, gap 7 separates and gap 8 does not. Batch/meal alignment and the threshold rule explain why a single spacing-to-range ratio is incomplete. Report exact tested cells rather than a smooth frontier.

The projectors miss both exception gap 9 cells at fees 0.10 and 0.20. Failure of the full-information reference at gap 10 and at gap 9 with higher fees is only absence of a witness from that particular planner; it is not a proof of physical impossibility.

## Prospective predictions versus observations

28 of 32 exact projector outcome predictions match. The four retained errors are:

- gap3_exception projector_commit: expected reached_goal, observed stopped.
- gap4_exception projector_commit: expected reached_goal, observed stopped.
- gap5_exception projector_commit: expected reached_goal, observed stopped.
- gap 8_exception projector_commit: expected stranded, observed reached_goal.

All five directional sweep predictions are supported within their declared scope: the reference witness boundary matched the hand prediction; both gap 8 layouts are covered; positive fees create separation while tight-gap looks can lose feasibility; fee 0 has no separation; look weakly exceeds commit on exception goal outcomes at fee 0.20 but does not dominate across the full grid. The evidence for fee effects is the discrete table, not a claim of globally monotone growth in region size.

Commit’s exception outcomes are especially phase-sensitive: stopped at gaps 3, 4, 5; goal at 6; stopped at 7; goal at 8; stranded at 9; stopped at 10. A generic claim that blind commitment fails on gap 8 would have been wrong. The explanatory inspection of these trajectories is post hoc.

## Export-only correction

The frozen exporter initially requested a nonexistent `ticks` summary field, leaving that CSV column blank. Native JSON already contained the correct `elapsed_ticks`. The separate postrun script preserves initial CSVs under `results/v016/initial_exports/` and regenerates them with `elapsed_ticks`. Frozen source, predictions, policies and all outcomes remain unchanged. `validation/v016-deterministic.json` records the correction and verifies the original freeze still matches.
