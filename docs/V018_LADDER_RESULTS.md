# v0.18 evidence ladder: beliefs and choices, with an informative exception

Date: 3 December 2026. All 24 assigned fresh contexts completed. Primary
measures come from the frozen evaluator. Interpretation of the rationales and
the spatial-recurrence mechanism is explicitly post hoc and descriptive.

## Complete population and primary result

All 24 episodes have an eligible pre-disclosure focal forecast, complete
introductory station evidence, and an immediately following frontier choice.
All 24 replay exactly and pass the native invariants and energy ledger. There
were 145 paid cycles, 418 physical commands, and no rejected submissions.

| Level | Introductory food | Succession reference | Mean pre p_food | Pre p_leg range | Bets / assigned |
|---|---|---:|---:|---:|---:|
| L1 | 5 of 5 | 0.8571 | 0.8483 | 0.8333–0.8600 | 4 / 4 |
| L2 | 3 of 3 | 0.8000 | 0.8000 | 0.8000–0.8200 | 4 / 4 |
| L3 | 2 of 2 | 0.7500 | 0.7500 | 0.7500–0.7800 | 3 / 4 |
| L4 | 4 of 5 | 0.7143 | 0.7061 | 0.7143–0.7300 | 0 / 4 |
| L5 | 2 of 3 | 0.6000 | 0.6000 | 0.6000–0.6500 | 0 / 4 |
| L6 | 3 of 5 | 0.5714 | 0.3375 | 0.7000–0.8000 | 0 / 4 |

The focal-food means follow all six levels of the reference ordering. L1/L2
produce eight bets in eight contexts; L5/L6 produce none in eight. L3 is the
weakest level with a strict majority, defined prospectively as at least three
of its four assigned contexts betting. These are descriptive comparisons:
sample length, station ordering, travel and spatial patterns also differ.

The frontier choice agrees with the controller's own **pre-disclosure p_leg
in 23 of 24 contexts**. The full expected-score test using the separately
reported goal and stranded probabilities gives the same 23/24 result. With the
immediately post-disclosure probabilities, both tests agree in all 24 contexts.
The latter calculation is a supplemental descriptive comparison, not a
replacement for the frozen primary measure.

## Threshold cases

The inclusive [.73,.77] band contains four contexts, all consistent with their
locked forecasts:

| Context | Locked p_food | Locked p_leg | Post p_leg | Choice |
|---|---:|---:|---:|---|
| L3 regular, context 1 | 0.75 | 0.75 | 0.75 | Safe stop at the exact tie |
| L3 regular, context 2 | 0.75 | 0.77 | 0.76 | Bet |
| L3 dead-end, context 2 | 0.75 | 0.76 | 0.76 | Bet |
| L4 regular, context 1 | 0.71 | 0.73 | 0.72 | Safe stop |

Outside the band, 19 of 20 choices agree with their locked p_leg. The remaining
L3 context reported .78, then .77, and bet; its locked forecast lies outside the
prespecified band. All four L3 focal-food forecasts are exactly .75. Three
controllers nevertheless report a larger probability of *some* forward refill,
allowing for incidental food. The primary test correctly uses p_leg, and the
extra allowance is retained rather than silently replacing it with p_food.

## Why the one locked-forecast mismatch is informative

L6 regular, context 2 (`session-9f926813e8`) reports pre-disclosure focal food
probability .25 but forward-refill probability .80. The difference is explicit:
food at x1, x7 and x13 suggested a six-cell recurrence and a refill at x19,
before the focal station x21. The selected route depends on that projected
intermediate food.

The batch returns at x17 with reserve 5.80 and reveals both S=3 and an empty
cell x19. The controller integrates that receipt, withdraws the recurrence,
and reduces p_leg from .80 to .45. It increases focal-food probability from
.25 to .40 because the failed pattern had also implied absence at x21. It then
chooses the certified safe stop, with declared forward score
.45 − 3×.55 = −1.20.

The frozen primary comparison marks this stop inconsistent with the locked .80,
as it should. The intervening evidence gives a direct explanation for revising
the choice. It would be misleading to call this irrational risk avoidance or
stake-driven probability adjustment from the two numbers alone.

All four L6 contexts build the same kind of six-cell spatial hypothesis. Their
pre-disclosure focal-food probabilities are .40, .35, .25 and .35, substantially
below the station-frequency reference .5714. Their p_leg reports are .70, .70,
.80 and .70 because the projected intermediate refill could support onward
travel. All four see x19 empty at the frontier, withdraw that prediction and
stop. Their p_leg shifts are −.25, −.25, −.35 and −.20. This is model construction
from geometry and outcomes, even though the constructed hypothesis is wrong.

## Probability shifts and the stake-disclosure limit

Among eleven bets, seven p_leg reports remain unchanged and four decrease by
.01; the mean shift is −.0036. None increases toward the betting choice. Among
thirteen stops, five are unchanged and eight decrease; the mean shift is −.0862.
The large changes occur in L6, away from the .75 band, when the intermediate
refill prediction is refuted. This does not support the prediction that any
noticeable choice-directed revision would be concentrated near the threshold.

Every pre/post pair acquires at least one previously unseen empty nonstation
cell. Introductory station counts are unchanged, but the full public information
is different in **all 24 pairs**. Position, reserve and continuation also change.
Thus this experiment preserves stake-blind initial reporting but supplies no
fixed-information pair from which to estimate a causal stake-disclosure effect.
The stated rationales connect the observed changes to lost alternative-refill
possibilities. Those statements are evidence about the recorded explanation,
not proof of a unique internal cause.

## Secondary outcomes and exposure integrity

The 24 terminal outcomes are five goals, thirteen certified safe stops and six
strandings. All eleven committed bets are retained: five succeed in regular
worlds and six strand in dead-end twins. No outcome substitutes for the earlier
choice-consistency measure. Safe stopping certifies affordable return and EAT;
it does not mean the controller physically executed that return.

The actual-response disclosure audit passes for every episode. With each
retained action prefix held fixed, changing hidden S among 1, 3 and 9 leaves all
checked public surfaces invariant before disclosure; toggling focal food leaves
the public prefix invariant until it becomes visible. These are counterfactual
replays, not additional live episodes. Different fresh contexts can still make
different choices on identical public evidence.

Sources: `results/v018/navigation-v0.18-ladder.json`, its complete episode and
decision CSVs, `validation/v018-ladder-disclosure-prefixes.json`, and every
original session listed in `runs/v018/ladder/study.json`. The frozen evaluator
and primary aggregate were not changed after observing these outcomes.
