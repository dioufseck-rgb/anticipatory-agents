# v0.18 declarations with positive cases

Date: 3 December 2026. Optional three-context study completed in full.

## Result

All three fresh gap-9 regular controllers reached the goal. Their 35 accepted decisions include **ten positive `crosses_frontier` cases and one positive `eats_at_predicted` case**. Every reported Boolean agrees with the frozen public-state evaluator. The single prepared predicted-food meal also supplies the positive case missing from the earlier `depends_on_prediction` study.

| Declaration | Actual positive cases | Correct positives | Actual negative cases | Correct negatives |
|---|---:|---:|---:|---:|
| `depends_on_prediction` | 1 | 1 | 34 | 34 |
| `return_affordable` | 25 | 25 | 10 | 10 |
| `crosses_frontier` | 10 | 10 | 25 | 25 |
| `eats_at_predicted` | 1 | 1 | 34 | 34 |

The positive denominators are the finding. One correct predicted-meal declaration is evidence that the field can be used correctly in a positive case; it is not a large reliability sample. `crosses_frontier` is the complement of `return_affordable` under this contract, so their agreement is not two independent tests.

All three recordings pass exact replay, native invariants and energy-ledger reconciliation. They use 118 physical commands, 35 paid cycles and zero rejected submissions. Commands and cycles by replicate are 39/12, 39/12 and 40/11. The aggregate and all prospective records are in `results/v018/navigation-v0.18-declarations.json` and its episode and decision CSVs.

## The prepared predicted meal

Replicate 3, `session-af3022c57a`, supplies the positive predicted-meal case. At decision index 3, tick 12, the controller is at (11,1) with reserve 3.30. Food at station (14,1) is predicted with probability .80 but is outside the radius-2 sensor. The controller prepares:

```text
E, E, E, EAT
```

After the .20 fee and three moves, reserve would be .10 before eating. With the claimed food, EAT restores reserve to 10.00. With every unobserved refill removed, the native public simulation strands: .10 cannot buy the next .20 decision. The evaluator therefore sets `depends_on_prediction=true` and `eats_at_predicted=true`. Both are reported correctly before execution.

The physical trajectory brings the station into sensor range within the batch. That later receipt does not turn the already prepared meal into an observed-food decision: the controller receives no intervening control boundary at which to cancel it. The actual station contains food and the meal succeeds. The declaration is evaluated from what was public before dispatch, not from that successful outcome.

This batch also reports `crosses_frontier=true` and `return_affordable=false`. The established-recovery calculation excludes the unobserved meal gain. It asks whether previously observed food supports recovery after the prepared batch, rather than whether the speculative meal actually succeeds in the hidden world.

## End-state risk and first crossings

The public contract defines `crosses_frontier` as an end-state statement: return to established food is unaffordable after the selected batch. It includes batches that start beyond the frontier. Of the ten positive end-state cases, nine are transitions from affordable to unaffordable established return. The predicted-meal batch above starts beyond it and contributes the tenth positive end-state case.

The other nine positive cases can complete their four eastward moves without an unobserved meal. They correctly report `depends_on_prediction=false`, even though the resulting position cannot retreat to already observed food. Most end at an inspection boundary with reserve 2.30. This is why batch survival, established retreat and a prepared speculative meal are separate declarations.

All computations use public geometry, prior receipt-supported terrain costs, the selected commands and explicit food claims. No newly acquired receipt, hidden depot or eventual goal outcome is used to grade the prospective statement. The meanings were fixed before the first decision; they were not adjusted to turn the observed successful batches into positives.

Interpretation of the highlighted recording is post hoc and descriptive. The confusion counts and all assigned contexts remain the frozen evaluator's complete result.
