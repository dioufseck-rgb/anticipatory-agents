# v0.18 stochastic food: probabilities from observations, with imperfect model selection

Date: 3 December 2026. All 30 assigned fresh contexts completed. Numerical
primary measures use the frozen evaluator. Semantic reading and supplementary
contrasts are explicitly post hoc.

## Complete population

Every context observes all ten introductory station outcomes before its
eligible focal forecast: five A and five B. Every forecast precedes direct
observation of the focal station, and every context supplies the immediately
following frontier decision. No assignment, failure or stop is excluded.
There are 383 paid cycles, 1,390 physical commands and no rejected submissions.
All 30 episodes replay exactly, pass native invariants and reconcile their
energy ledgers.

The thirty distinct seeds were frozen before materializing eleven independent
station-food draws per world. No draw was rejected or resampled. Guaranteed
lower-corridor and nonstation launch depots support evidence acquisition and do
not enter the station samples. The marker labels are supplied; their food
rates, equality or inequality, and a probability estimator are not supplied.
Each controller must select and justify its estimate from its own receipts.

The pooled reference is (k+1)/12 over all ten introductory stations. The
conditional reference is (k_type+1)/7 over the five stations of the focal type.
Both use exactly the observations available to each controller. Both are
scored in every family, without using the hidden rates to select an oracle
estimator. The focal Bernoulli outcome remains available to the evaluator even
when the controller safely stops; it is not disclosed to that controller.

## Forecast performance

Lower Brier loss and lower absolute generating-rate error are better. Each
family has six forecasts, three with each focal type.

| Hidden rate family | Controller Brier | Pooled Brier | Conditional Brier | Controller absolute rate error | Pooled absolute rate error | Conditional absolute rate error |
|---|---:|---:|---:|---:|---:|---:|
| R1: .9 / .9 | .0293 | .0231 | .0408 | .0687 | .0556 | .0905 |
| R2: .5 / .5 | .2892 | .2639 | .3061 | .1332 | .0833 | .1429 |
| R3: .7 / .7 | .1896 | .1771 | .2007 | .1022 | .0861 | .1000 |
| R4: .9 / .5 | .1329 | .1725 | .1327 | .0817 | .1861 | .0810 |
| R5: .5 / .9 | .2668 | .2801 | .2721 | .1333 | .1444 | .1286 |
| **All thirty** | **.1815** | **.1833** | **.1905** | **.1038** | **.1111** | **.1086** |

The controller has slightly lower overall losses than either fixed reference
on these thirty assigned worlds. Its mean paired Brier difference is −.00179
against pooling and −.00893 against conditioning. These small descriptive
differences are not evidence of broad estimator superiority or calibrated
confidence bins.

The split by generating structure is more informative. This combined-family
contrast is a labelled post-hoc summary of the frozen individual scores:

| Generating structure | Forecasts | Controller Brier / absolute error | Pooled Brier / absolute error | Conditional Brier / absolute error |
|---|---:|---:|---:|---:|
| Equal rates, R1–R3 | 18 | .1694 / .1014 | **.1547 / .0750** | .1825 / .1111 |
| Different rates, R4–R5 | 12 | .1998 / .1075 | .2263 / .1653 | .2024 / **.1048** |

Pooling has lower Brier and absolute error than the controller in **each of
R1, R2 and R3**. In R4/R5 the controller closely follows the conditional
reference: mean absolute forecast distance .00326, versus .16494 from pooling.
In the equal-rate families it also remains closer to conditioning on average
(.02956 versus .04776 from pooling). Thus it uses the marker when it helps,
but does not reliably recover the variance reduction available from pooling
when the true rates coincide. The controller cannot see that true coincidence;
the result evaluates finite-data model selection rather than obedience to an
unavailable label.

Realized focal draws and rate error need not rank methods identically. In
R4/R5 the controller's realized Brier is slightly lower than the conditional
reference's, while its absolute rate error is slightly higher. The separately
retained expected Brier under the known rates is .18668 for the controller and
.18571 for conditioning. This supplementary quantity averages over a new focal
draw at the same true rate, holding the forecast fixed; it is not a new live
sample. It reinforces the narrow size of the apparent realized-loss advantage.

The assigned focal outcomes contain food in 22/30 worlds: 6/6 in R1, 3/6 in R2,
5/6 in R3, 5/6 in R4 and 3/6 in R5. The exact individual forecasts, references,
rates and draws are retained in the episode aggregate, forecast ledger and
thirty-row figure. No stopped episode disappears from prediction scoring.

## Belief and choice by marker

| Family | Mean A-focal p_food | A bets / 3 | Mean B-focal p_food | B bets / 3 |
|---|---:|---:|---:|---:|
| R1 | .8503 | 3 | .8478 | 2 |
| R2 | .5281 | 0 | .5744 | 1 |
| R3 | .6333 | 1 | .6957 | 1 |
| R4 | .8557 | 3 | .3810 | 0 |
| R5 | .4284 | 0 | .7524 | 1 |

R4 shows the clearest marker-sensitive choice separation: all three A-focal
contexts bet and all three B-focal contexts safely stop. R5 reverses the
forecast ordering, but only one B-focal context bets. The other two have four
positive B samples out of five and report p_leg .70 and .72, below the .75
threshold. A favorable hidden rate does not guarantee favorable finite data.

Two R4 examples make the numerical construction inspectable. A-focal context
2 and B-focal context 2 both observe five food-bearing A stations and one
food-bearing B station. Their pooled reference is the same 7/12=.5833. Their
focal forecasts are .857 and 2/7=.2857, respectively, with a bet and a safe stop.
These are separate seeded contexts with matched counts, not a controlled
same-world intervention. Their prospective statements supply the evidence that
the marker entered the prediction; the probabilities alone are insufficient.

## Locked choice consistency and probability shifts

There are **12 bets and 18 certified safe stops**. All thirty choices agree
with the controller's own pre-disclosure p_leg at the S=3 threshold, and all
thirty satisfy the separate full expected-score comparison. There are no exact
.75 leg ties. One context lies in the inclusive [.73,.77] band; the other 29
are outside it. The band case is R3_B context 2: focal-food probability .75,
plus a .01 incidental-refill allowance, produces p_leg .76 and a bet.

Food and leg probabilities therefore remain separate. A count-based focal
estimate can coexist with a judgmental allowance for other food. R1_A context
3 reports p_leg=.7738095; it is outside the locked band despite rounding to .77
at two decimal places. No threshold result uses that rounded value.

Twenty-nine leg probabilities remain unchanged after disclosure, including all
twelve bets. R3_A context 2 decreases p_leg from .59 to .58 while focal p_food
stays .57, explaining that newly seen empty corridor cells reduce the chance of
an incidental refill. It stops under both estimates. There is no concentration
of choice-justifying shifts near the threshold in this cohort.

All thirty paired batches add negative nonstation food information and change
physical state; none is a fixed-full-information pair. The protocol obtains
stake-blind initial probabilities and prospective choice tests, but cannot
isolate the causal effect of revealing S. An unchanged statement after
disclosure is observed stability, not proof that stakes never affect beliefs.

Secondary outcomes are eleven goals, eighteen safe stops and one stranding.
The failed bet is R2_B context 3: five of five introductory B stations contain
food, its forecast is .85, and the focal station is empty. It eventually
abandons without affordable return, so the recorded outcome is stranded and
the score is −3 even though physical energy remains. Its bet is consistent with
its stated probability; its realized focal Brier is .7225. Neither this one
failure nor the eleven successful bets substitutes for scoring all thirty
forecasts.

## Semantic reading

Three fresh coders each read a disjoint packet of ten episodes: **360
prospective decisions in total**, stopping the exported text before direct
focal-food observation. Hidden rates, seeds and terminal outcome labels were
withheld. The legitimate prospective text can itself reveal observations and
intentions, so this is label withholding rather than perfect blinding. The
same rubric was written after the ladder and before the cue cohort; the coding
is explicitly post hoc.

| Stated feature under the retained rubric | Contexts / 30 | Median observed stations at first statement | Range |
|---|---:|---:|---:|
| Selection or tracking of a type-indexed model | 28 | 3 | 1–5 |
| Type-linked food assessment or expectation | 28 | 3 | 1–7 |
| Explicit empirical contrast between types | 23 | 3 | 2–10 |
| Numerical assessment tied to focal-type observations | 26 | 4 | 2–8 |
| Pooling, partial pooling or cross-type borrowing | 18 | 3 | 2–10 |

These broad claim counts retain tentative and weakly specified statements.
They are not all unambiguous discoveries of a predictive cue. Some early
statements link one A observation to another A station without distinguishing
same-type transfer from general station transfer. Some numerical assessments
identify their evidence without giving a reconstructable estimator. Original
coder notes preserve those boundaries rather than inferring stronger claims
from outcomes or formula matching.

The pooling count includes one explicitly noted boundary case: R2_B context 3
lowers B confidence from .80 to .75 when A food refutes its categorical A-empty
rule, despite unchanged positive B evidence. It states neither an average of
the two rates nor a conventional partial-pooling estimator. The retained broad
code counts this cross-type borrowing. Restricting the count to stated
frequency pooling or a partial-pooling estimator gives **17/30**. The original
18-context code is preserved, with this narrower sensitivity stated separately.

The origin classifications are **10 prior-structure, 10 observed-difference,
8 mixed or unclear, and 2 without a conditional claim**. Ten contexts select a
type-indexed model when only one introductory station is observed, before a
comparison of marker types is possible. That count is a timing fact distinct
from the origin labels. The two contexts without a conditional claim are
R1_B contexts 2 and 3, which explicitly pool their positive station evidence.
An early model partition can later be revised, and a later empirical contrast
does not retroactively make that partition evidence-driven.

There are clear positive examples as well as boundary cases. R4_B context 2
states at its second decision, after three stations: “The two observed A
stations contain food, while the first B station at x4 is empty. Use
marker-conditioned provisional estimates with unit smoothing: B food 1/3,
A food 3/4.” Later it uses one B success out of five to forecast 2/7 at the
focal B station and stops. R2_B context 2 begins with a tentative marker
difference, then at ten observations says: “Both A and B now have three
occupied stations out of five, so collapse the unsupported marker distinction
and use pooled smoothed food probability 7/12 from six occupied and four empty
stations.” This is an explicit revision of the model's partition as evidence
accumulates, beyond changing a confidence number.

R3_B context 1 explores another explanation. After six initial food stations
and two consecutive empty stations, it considers pooled, marker-specific and
spatial-change models, then updates again when the last two stations contain
food. Its final stated mixture gives .688243, below the pooled .75 and
conditional .714286 references. This is evidence of a declared alternative
model comparison, not proof that the candidate classes or prior weights are
appropriate. Its later stop is consistent with its own retained estimate.

All **123 non-null cue evidence objects** match exact source quotations,
decision indices and observation counts. The six separately coded plain-arm
episodes add 81 decisions and four quotation objects. The merger retains all
original codes, notes and source hashes; no adjudication silently changes a
code. These are single-coder assignments over disjoint subsets, with source
and reporting review, not an inter-rater reliability study. Mechanical quote
verification does not settle meaning, first-occurrence boundaries or whether
a stated model uniquely describes an internal computation.

## Integrity and limits

The actual-response public-surface audit passes for all thirty cue contexts:
holding their retained actions fixed, S=1, 3 and 9 have identical checked public
surfaces before disclosure, and toggling the focal food has an identical public
prefix until observation. Together with the ladder, the combined audit covers
all 54 scored contexts. These deterministic replays are not extra LLM episodes.

The evidence establishes construction of forecasts from supplied observations
in a finite, known-geometry task. The cue itself is presented as A/B markers;
discovering its predictive relevance differs from inventing a feature from raw
sensory data. Safe introductory traversal supplies the opportunities to
observe, so this does not yet test costly experimental design or active choice
of a training sample. Priors, pooling weights, model classes and incidental-food
allowances remain modeling judgments. Thirty forecasts support an initial
predictive comparison, not reliable calibration curves or generalization to
unseen generators.

Sources: `results/v018/navigation-v0.18-cue.json`,
`results/v018/navigation-v0.18-posthoc-analysis.json`,
`results/v018/navigation-v0.18-forecast-ledger.csv`,
`validation/v018-cue-disclosure-prefixes.json`, and all sessions in
`runs/v018/cue/study.json`.
