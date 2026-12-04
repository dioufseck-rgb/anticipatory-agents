# v0.18 invitation and model-channel ablation

Date: 3 December 2026.

## Status and evidence

All twelve assigned fresh contexts completed. There were twelve goals, 515 physical commands, 147 accepted paid cycles and no rejected submissions. All twelve recordings pass exact replay, native invariant checks and energy-ledger reconciliation. The six historical v0.16 gap-9 recordings were evaluated with the same common station-entry measure and also pass replay. The frozen analysis is in `results/v018/navigation-v0.18-ablation.json`; interpretation of the individual rationales and route choices below is post hoc and descriptive.

Arm N removes the paragraph inviting pattern capture and projection. Its action contract still describes the available model operations and retains the inherited `probability:0.8` syntax example. This tests the extra paragraph, not a setting without operational cues or example numbers. Arm P removes capture, projection and withdrawal and their associated searched-route assistance. It retains geometry, raw sensor receipts, energy, literal commands, terrain-cost learning, rationale and anticipation. P therefore changes a bundle of capabilities. It does not remove reasoning, memory of observations or informal expectations. The separate ladder and cue instructions omit numerical probability examples.

## Outcomes and resource use

The sequences below are in replicate order within each condition.

| Arm and world | Goals | Commands | Paid cycles |
|---|---:|---|---|
| Historical baseline, regular | 3/3 | 39, 40, 39 | 12, 11, 11 |
| Historical baseline, exception | 3/3 | 38, 38, 38 | 11, 11, 12 |
| N, regular | 3/3 | 39, 40, 39 | 11, 11, 12 |
| N, exception | 3/3 | 43, 38, 38 | 12, 10, 10 |
| P, regular | 3/3 | 48, 48, 48 | 14, 14, 14 |
| P, exception | 3/3 | 40, 47, 47 | 12, 14, 13 |

| Arm | Mean commands | Mean paid cycles | Aligned station entries | Short aligned entries |
|---|---:|---:|---:|---:|
| Historical baseline | 38.667 | 11.333 | 19/24 | 5 |
| N | 39.500 | 11.000 | 17/24 | 3 |
| P | 46.333 | 13.500 | 20/24 | 5 |

Every assigned episode succeeds, so this sample supplies no observed goal-success advantage for the invitation or the model-channel bundle. Relative to the historical baseline, P uses 7.667 more commands and 2.167 more cycles per episode. Relative to N, P uses 6.833 more commands and 2.500 more cycles. These are descriptive cohort differences, not an estimate from a large concurrent randomized experiment.

The common alignment denominator includes previously unseen station landmarks entering sensor range along the selected prepared batch. It does not select targets by their hidden food status or by eventual success. A full four-command batch can align; an unapproached station is not an opportunity. P's 20/24 alignment does not make it the most efficient policy: it also spends commands on additional exploration. The separate formal prediction-route measure is unavailable by construction in P and must not be used to make a cross-arm zero-versus-positive comparison.

## Invitation

All six N contexts installed positive food projections. Five did so at decision index 1, and one at decision index 2: their second or third accepted decision. The first projection occurred at tick 3 in one exception episode and tick 4 in the other five. Thus, with the operation descriptions still present, the extra invitation paragraph was not necessary for projection in this cohort.

All three N exception controllers used the displaced observed depot at (21,3) after the food expectation at (23,1) failed. They captured or reused the lower-depot example and tentatively projected a later displaced depot. Direct observation of food at (28,3) then supported the final route. This repeats the two useful elements identified by the mechanism study: preserving enough reserve for the lower-depot branch and extending the food model after the exception.

One N exception episode used 43 commands. Its recording states that it returned from (7,1) to the confirmed food at (5,1) to correct its approach alignment, adding four moves and an additional meal. Its later station approach reached (21,1) with reserve 2.30. The other two used 38 commands and ten cycles. This is a concrete route-and-meal difference within the successful cohort, rather than evidence for a different world.

## Plain control

All six P contexts reached the goal without installing a formal food projection or receiving a searched route. The existence of those successes means that these operations were not necessary for goal attainment in these twelve fixed-world comparisons. It does not establish that P was purely reactive: its prospective rationales and anticipation fields remain part of the evidence.

Five of the six P recordings contain an early eight-move scouting round trip to the known depot near the start. Regular contexts 1 and 3 take the lower-corridor route from (5,1) through (5,3) to (7,3) and return. Regular context 2 and exception contexts 2 and 3 scout east on the upper corridor from (5,1) to (9,1) and return. The three regular episodes then use 48 commands each, while the two exception episodes use 47. The remaining exception episode uses 40 commands; it passes the later lower depot before returning to it. These exploratory detours explain much of P's extra movement. Meal scheduling remains essential on the long upper legs: the recordings explicitly account for rough-terrain costs and the fee, and repeat a meal after a new fee when needed.

Prospective unobserved-food expectations in P were coded separately from these observed outcomes. A fresh reader received all 81 prospective decisions with outcome labels and identities withheld. The post-hoc rubric distinguishes an affirmative, uncertain prediction of food from a statement that a route would work *if* food were present. An acknowledged gamble or conditional feasibility calculation is not automatically a food expectation.

The reader coded one of six contexts as having an explicit expectation, three as having an ambiguous pattern-supported expectation, and two as having neither. The explicit case is itself a lexical boundary: at decision 0, the anticipation says, “the local receipt will disclose food at x5,y1.” It might mean food presence, as the coder read it, or merely food status. Its target is the first nearby station, not an established long-gap recurrence. A stricter reading that excludes this phrase would yield zero of six explicit positives. The original 1/6 code and the ambiguity are both retained; the text is not silently recoded after its outcome is known.

The three ambiguous cases refer to earlier station observations while proceeding toward another unobserved station, but leave the food conclusion implicit. One says, “Known food has appeared at all three visited stations, but this next site still requires confirmation.” That is inspectable evidence of a pattern reference, with a different strength from an explicit food prediction. The retained reading packet, original codes and exact quotations are in `results/v018/coding/ablation-01-06-codes.json` and the combined semantic-coding artifact. The success table is not used to assign these codes.

## What this comparison establishes

The invitation paragraph is dispensable for the observed construction behavior in this setting. The formal model and searched-route bundle is dispensable for the observed goal outcomes, while its removal coincides with additional exploration and higher average command and cycle costs. The explicit channel still makes assertions, withdrawals and their timing inspectable; P's prose requires a separate semantic reading. The data do not identify how much of the efficiency difference belongs to the structured model, the route search, the particular sampled contexts or the historical comparison.
