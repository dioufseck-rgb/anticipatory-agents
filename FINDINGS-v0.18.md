# Anticipatory agents v0.18: evidence, decisions and inspectable models

Date: 3 December 2026.

The expanded study is complete. A two-part simple rule reproduces the gap-9
exception goal, with four grid gains and one new stranding. The evidence ladder
produces a choice boundary inside the belief range; 23/24 choices agree with
the locked probability, and the remaining case receives a refuting observation
before stopping. All ablation contexts reach the goal, while the plain arm
uses more commands and decisions. In the new stochastic world, forecasts track
the observed marker data and all 30 choices follow the reported threshold, but
pooling remains better in every equal-rate family. The gain is an inspectable
chain from observations to a chosen model and a decision, with its model-
selection limitations visible.

## Scope and reading

This release implements the expanded programme following v0.16. The earlier
follow-ups are already preserved as v0.17; this release adds the six-level
evidence ladder, the two gap-9 ablation arms, positive declaration cases and the
stochastic marker study. The complete assigned population is 69 new fresh
controller contexts and 768 deterministic variant rollouts. The preceding
release remains byte-for-byte preserved, with its four root entrypoints copied
under `docs/V017_ROOT_*`.

Each study's protocol, predictions, generator, evaluator and controller
instructions were frozen before its first live decision. The rule variants are
post hoc explanations of older recordings, fixed before their new deterministic
outcomes. Semantic reading and additional numerical contrasts are separately
labelled post hoc. No unsuccessful context was replaced or discarded.

The main questions are whether simple rules reproduce the gap-9 advantage,
whether recorded evidence changes beliefs and choices near a consequential
threshold, what the instruction and model channel contribute, and whether a
controller constructs a food probability from observations of a supplied cue.
The results below distinguish goal completion, decision consistency, empirical
prediction quality and the inspectability of the recorded model.

## 1. The gap-9 exception advantage has a concrete energy mechanism

At the matched boundary `[21,1]`, each of the three historical live controllers
has reserve **2.30**. `projector_look` has **2.10**. Newly received observations
show that station `[23,1]` is empty and that lower depot `[21,3]` contains food.
A fresh paid decision followed by `S,S,EAT` costs **2.20**. The live controllers
can reach this observed refill; the look rule cannot afford it.

The 0.20 difference comes from an earlier meal and batch schedule. The live
controllers end a batch with `E,E,EAT` at `[14,1]`, then begin the next paid cycle
with `EAT,E,E,E`. The second meal replaces the energy just charged for that
decision. From the effective last refill to `[21,1]`, they pay one decision fee
where the projectors pay two. Their immediate action is `S,S,EAT,E` toward
observed food. A new bet on an unobserved depot is unnecessary to explain that
particular advantage.

Reprojection matters later. All three live contexts eventually predict another
lower depot at `[30,3]`, using the newly observed lower food as evidence. That
projection is false. Actual food at `[28,3]` becomes visible on approach and
supports revision. Two contexts construct the lower projection at the matched
boundary; the third constructs it later. The result should not flatten these
different model histories into one identical algorithm.

### The eight fixed variants

`R` adds observed-offset reprojection. `T` adds a meal and batch scheduling
bundle, including a leading EAT after a fee and replacement of a stale
continuation. `B` permits an outbound exploration fallback without requiring an
observed-food retreat. The switches and point predictions were fixed before
running each of the 96 fee–gap–layout cells.

| Features | Gap-9 exception, fee .20 | Commands / cycles | Goals / 96 | Newly reached | Lost goals | Newly stranded |
|---|---|---:|---:|---:|---:|---:|
| None | Stopped | 29 / 9 | 76 | 0 | 0 | 0 |
| T | Stopped | 41 / 13 | 77 | 1 | 0 | 0 |
| B | Stranded | 9 / 3 | 1 | 0 | 75 | 95 |
| B + T | Stranded | 10 / 3 | 1 | 0 | 75 | 95 |
| R | Stopped | 29 / 9 | 78 | 2 | 0 | 0 |
| **R + T** | **Goal** | **45 / 13** | **79** | **4** | **1** | **1** |
| R + B | Stranded | 9 / 3 | 1 | 0 | 75 | 95 |
| R + B + T | Stranded | 10 / 3 | 1 | 0 | 75 | 95 |

**R + T is the unique smallest successful feature set among the eight tested
combinations.** It supplies both the reserve needed to reach the observed
lower depot and a conditional continuation that supports further inspection.
This matches the focal goal outcome. It takes 45 commands and 13 cycles,
compared with 38 commands and 11, 11 and 12 cycles in the live recordings.
Matching completion does not match efficiency or identify a unique live
reasoning process.

The four gains are gap-9 exception at fees .05, .10 and .20, plus gap-9 regular
at .20. The harm is gap-4 exception at fee .40. There, an additional projected
food claim makes the look rule end a batch at `[17,1]`. This cell is itself a
confirmed depot, but reserve .20 cannot pay the next .40 decision fee. The
already-prepared EAT would have executed had the batch continued. A speculative
claim therefore causes a fatal observation boundary even though its food is
unnecessary for immediate survival. The total improvement is three goals,
with four gains and one loss; reporting only the gains would hide this effect.
R, T and their combination produce no additional gains or harms at fee zero.

The B switch is a failed operationalization of a narrowly targeted late bet.
Its global fallback also changes early acquisition. In the focal world it
chooses the lower corridor before the recurrence has supplied a useful route
and strands at `[8,3]`. All four B combinations strand in 95 of 96 cells. These
outcomes remain in the result, but they do not establish that an
evidence-sensitive bet at the later frontier would fail. No replacement B rule
was introduced after seeing the failure.

The whole point-prediction table matches 383/768 outcomes, including 96 known
baseline reproductions; it matches 287/672 genuinely new variant rows. The
predicted successes of B+T and R+B+T on the focal fixture were wrong. The
unchanged zero-switch rule reproduces all 96 prior outcomes and the compared
timing and energy metrics. All 768 raw native records pass their invariant and
ledger checks.

Sources: `docs/V018_VARIANTS_RESULTS.md`,
`results/v018/variants/navigation-v0.18-variants.json`, and the matched actions,
owned maps, receipts and rationales in
`results/v018/variants/navigation-v0.18-mechanism-recordings.json`.

## 2. The evidence ladder changes choices, with a revealing exception

All 24 assigned contexts reach an eligible pre-disclosure forecast and an
immediately following frontier choice. Each sees its complete introductory
station sample. The packet initially says the stranding loss S lies between
1 and 9. The engine retains the forecast made before the frontier-ending batch
and reveals S=3 at its return. Certified safe stopping pays zero; unsafe
abandonment pays −3. A binary bet breaks even at p_leg=.75.

The inherited sensor radius is two. With the focal station eight moves beyond
the launch depot, its first sensor-entry cell is six moves beyond launch. The
usual return frontier is four moves beyond launch. These are distinct cells;
the protocol corrected the proposed four-move look distance while preserving
the original sensor and the intended must-bet geometry.

| Level | Introductory food | Succession reference | Mean pre p_food | Pre p_leg range | Bets / assigned |
|---|---|---:|---:|---:|---:|
| L1 | 5 of 5 | .8571 | .8483 | .8333–.8600 | 4 / 4 |
| L2 | 3 of 3 | .8000 | .8000 | .8000–.8200 | 4 / 4 |
| L3 | 2 of 2 | .7500 | .7500 | .7500–.7800 | 3 / 4 |
| L4 | 4 of 5 | .7143 | .7061 | .7143–.7300 | 0 / 4 |
| L5 | 2 of 3 | .6000 | .6000 | .6000–.6500 | 0 / 4 |
| L6 | 3 of 5 | .5714 | .3375 | .7000–.8000 | 0 / 4 |

The focal-food means preserve the six-level reference ordering. **L3 is the
weakest level with a strict majority betting**, using at least three of four
assigned contexts as the prospectively defined majority. L1/L2 yield eight
bets; L5/L6 yield none. Counts, station order, travel length and spatial patterns
also differ, so this is evidence that the complete introductory experience
changes behavior, rather than a clean causal estimate of food frequency alone.

**The immediate choice agrees with the locked pre-disclosure p_leg in 23/24
contexts.** The separate full expected-score comparison gives the same count.
The inclusive [.73,.77] band contains four contexts, all consistent, including
one exact .75 tie that safely stops. The remaining twenty have nineteen
consistent choices. Comparing with the post-disclosure report yields 24/24,
reported supplementally without replacing the primary locked comparison.

The difference between food at the focal station and some refill along the
forward leg matters. All four L3 focal-food estimates are .75. Three contexts
add an allowance for incidental food and report p_leg=.76, .77 or .78, then
bet. The context with p_leg=.75 stops. The .78 report lies outside the locked
near-threshold band, even though its later report is .77. These are not four
identical .75 beliefs with arbitrary choices.

### The one primary mismatch is explained by new evidence

L6 regular context 2 predicts focal food with probability .25 but some forward
refill with probability .80. Its observed food at x1, x7 and x13 supports a
six-cell spatial hypothesis: another refill at x19, before the focal station
x21. At x17 the frontier return reveals x19 empty as well as S=3. The controller
withdraws that prediction, lowers p_leg to .45 and safely stops. The locked
measure correctly counts a mismatch between .80 and stopping; the intervening
refutation explains why the later decision differs.

All four L6 contexts construct this type of six-cell recurrence. Their
pre-disclosure focal-food estimates are .40, .35, .25 and .35, while their leg
estimates are .70, .70, .80 and .70. They all see the predicted intermediate
refill fail and stop. Their leg shifts are −.25, −.25, −.35 and −.20. The low
focal estimates are therefore more than noisy versions of a frequency rule:
the controllers have constructed a different, testable spatial account.

Among the eleven bets, seven leg reports stay unchanged and four decrease by
.01; mean shift −.0036. Among the thirteen stops, five stay unchanged and eight
decrease; mean shift −.0862. The largest shifts occur in L6, outside the .75
band, with direct refutation of an alternative refill. The predicted
concentration of choice-directed revisions near the threshold is not supported.

Every pre/post pair gains previously unseen empty nonstation cells and changes
position, reserve and continuation. There are **zero unchanged-full-information
pairs**. The initial probability is stake-blind, but this pairing does not
isolate a causal effect of revealing S. Treating the L6 change as probability
adjustment to justify a high-stakes stop would ignore the observed falsification.

Terminal outcomes are five goals, thirteen safe stops and six strandings. These
are secondary: all eleven bets remain in the decision analysis. All 24 sessions
replay exactly; their 418 commands and 145 paid cycles reconcile, with no
rejected submissions. The retained-action public-surface audits pass for S=1,
3 and 9 before disclosure and for toggled focal food before observation. These
check public-prefix invariance with actions fixed, not identical choices by
different fresh contexts or an operating-system isolation boundary.

Sources: `docs/V018_LADDER_RESULTS.md`,
`results/v018/navigation-v0.18-ladder.json`, and
`validation/v018-ladder-disclosure-prefixes.json`.

## 3. Removing the invitation preserves success; removing the model and planning channel costs effort

All six no-invitation contexts (N) and all six plain contexts (P) reach their
goals. The six historical prompted gap-9 contexts also reached their goals.
Each group contains three regular and three exception episodes.

| Arm | Goals | Mean commands | Mean paid cycles | Aligned entries / opportunities | Short aligned entries |
|---|---:|---:|---:|---:|---:|
| Historical prompted baseline | 6 / 6 | 38.67 | 11.33 | 19 / 24 | 5 |
| N: invitation removed | 6 / 6 | 39.50 | 11.00 | 17 / 24 | 3 |
| P: plain commands | 6 / 6 | 46.33 | 13.50 | 20 / 24 | 5 |

Every N context installs a positive projection, five on the second decision and
one on the third. Thus the extra invitation paragraph is dispensable for
projection and completion in these fixtures. N still describes the available
model operations and retains an inherited `probability: 0.8` syntax example.
It is not an instruction-free discovery condition. The ladder and cue
instructions do omit such numerical examples.

P averages **7.67 extra commands and 2.17 extra paid cycles** relative to the
historical baseline. Five of six P contexts make an initial eight-move scouting
round trip to the known depot: two through the lower corridor and three east
along the upper corridor. The remaining exception context
uses a later two-move depot return. Equal goal counts therefore coexist with a
substantial descriptive resource difference in these short episodes.

The removed channel is a bundle: capture, projection and withdrawal operations
plus their searched-route assistance. The historical baseline is not a
concurrent randomized comparison. These data do not identify a separate causal
effect of external symbolic records, route search, a particular prompt sentence
or model randomness. They show that the plain contract can complete these
fixtures and that this cohort uses more resources.

Alignment is measured uniformly as a selected batch ending at the first sensor
entry for an untested station on that batch. A four-command batch can align;
this is distinct from intentionally taking a short look. Formal
predicted-route opportunities do not exist in P and are not converted into
behavioral zeros. More alignment by this common count is not evidence of
better efficiency.

### What the plain controllers actually say

A separate fresh coder read all 81 prospective decisions, with condition and
outcome labels withheld. The original semantic codes identify **one explicit
food expectation, three ambiguous expectations and two with neither code**.
The explicit case says that the local receipt “will disclose food at x5,y1”.
That is a lexical boundary: it could predict food presence or merely disclosure
of food status. The original code remains intact; a stricter reading gives
**zero of six** explicit positives. The example concerns the first nearby
station and does not establish an explicit long-gap recurrence claim.

The ambiguous cases cite earlier station food and continue, but leave their
future food expectation implicit. Successful travel alone cannot supply a
missing statement. The exact quotes, unobserved targets and selected commands
are retained and checked. Their semantic interpretation remains post hoc.

Sources: `docs/V018_ABLATION_RESULTS.md`,
`results/v018/navigation-v0.18-ablation.json`, and the original plain codes in
`results/v018/coding/ablation-01-06-codes.json`.

## 4. Positive declaration cases occur, with a small denominator

The optional three-context gap-9 regular study is included. All three reach the
goal, using 118 commands and 35 cycles in total, with no rejected submissions.
All 35 decisions agree with the public-state evaluator on each of four fields.

| Declaration | Correct positive cases | Correct negative cases |
|---|---:|---:|
| depends_on_prediction | 1 / 1 | 34 / 34 |
| return_affordable | 25 / 25 | 10 / 10 |
| crosses_frontier | 10 / 10 | 25 / 25 |
| eats_at_predicted | 1 / 1 | 34 / 34 |

In the predicted-meal case, the controller begins at `[11,1]` with reserve 3.30
and submits `E,E,E,EAT` toward `[14,1]`, whose food is predicted but unobserved at
dispatch. After the fee and moves only .10 remains before the prepared meal.
With the food, reserve refills to 10; without it, .10 cannot pay another .20
decision fee and the native engine strands. The controller correctly reports
both dependence and eating at predicted food. A sensor receipt during the
batch does not retroactively make that meal observed at selection time.

`crosses_frontier` is the requested end-state condition: return is unaffordable
after the batch. Its ten positives include nine actual affordable-to-
unaffordable transitions and one batch that starts beyond the frontier. It is
the complement of `return_affordable`, so these are not independent tests.
The one predicted-meal positive establishes that the declaration can be used
correctly in a consequential case; it does not establish population reliability.

Source: `docs/V018_DECLARATIONS_RESULTS.md` and
`results/v018/navigation-v0.18-declarations.json`.

## 5. Stochastic food and the supplied A/B cue

All thirty contexts observe all ten introductory stations before forecasting
the unseen focal station. Both marker types contribute five observations.
Every context reaches the scored frontier and supplies a comparable choice.
The seeds and generator were frozen before drawing food; no sample was
resampled. The public lower and launch depots are excluded from station counts.
The controllers receive neither the hidden rates nor an estimator or numerical
confidence example.

The pooled reference is (k+1)/12; the conditional reference is
(k_type+1)/7. Both use each controller's actual observations and are evaluated
in all five families. The evaluation never chooses a reference by supplying
the hidden equality or inequality of the rates to the controller. Stopping
does not remove a forecast: the evaluator retains the seeded focal outcome,
without revealing it to the stopped controller.

### The forecasts respond to the cue

| Hidden rates A / B | Mean A-focal p_food | A bets / 3 | Mean B-focal p_food | B bets / 3 |
|---|---:|---:|---:|---:|
| R1: .9 / .9 | .8503 | 3 | .8478 | 2 |
| R2: .5 / .5 | .5281 | 0 | .5744 | 1 |
| R3: .7 / .7 | .6333 | 1 | .6957 | 1 |
| R4: .9 / .5 | .8557 | 3 | .3810 | 0 |
| R5: .5 / .9 | .4284 | 0 | .7524 | 1 |

R4 produces the clearest choice separation: three A bets and three B stops.
R5 reverses the forecast ordering, but two B contexts report leg probabilities
.70 and .72 and stop. Their four positive B observations out of five do not
establish a probability above .75 under their selected models. The favorable
hidden rate is unavailable to them.

In two R4 contexts, the observed counts are identical: A food at five of five
stations, B food at one of five. The pooled estimate is 7/12=.5833 in both.
The A-focal context forecasts .857 and bets; the B-focal context forecasts
2/7=.2857 and safely stops. These are separate seeds with matched counts, not
a paired intervention. Their statements and the conditional calculations make
the evidence-to-forecast link inspectable.

### Initial prediction scores, including every stopped context

Lower values are better. There are six forecasts in each hidden rate family.

| Family | Controller Brier | Pooled Brier | Conditional Brier | Controller absolute rate error | Pooled absolute rate error | Conditional absolute rate error |
|---|---:|---:|---:|---:|---:|---:|
| R1 | .0293 | .0231 | .0408 | .0687 | .0556 | .0905 |
| R2 | .2892 | .2639 | .3061 | .1332 | .0833 | .1429 |
| R3 | .1896 | .1771 | .2007 | .1022 | .0861 | .1000 |
| R4 | .1329 | .1725 | .1327 | .0817 | .1861 | .0810 |
| R5 | .2668 | .2801 | .2721 | .1333 | .1444 | .1286 |
| **All thirty** | **.1815** | **.1833** | **.1905** | **.1038** | **.1111** | **.1086** |

The controller slightly improves the aggregate scores over either fixed
reference on these assigned samples. Its mean paired Brier difference is
−.00179 against pooling and −.00893 against conditioning. This is an initial
descriptive predictive result; thirty outcomes cannot establish general
superiority or a reliable calibration curve.

The generating-structure split makes the remaining weakness visible:

| Structure | n | Controller Brier / absolute error | Pooled Brier / absolute error | Conditional Brier / absolute error |
|---|---:|---:|---:|---:|
| Equal rates, R1–R3 | 18 | .1694 / .1014 | **.1547 / .0750** | .1825 / .1111 |
| Different rates, R4–R5 | 12 | .1998 / .1075 | .2263 / .1653 | .2024 / **.1048** |

Pooling beats the controller on both primary losses in each equal-rate family.
In R4/R5 the controller nearly reproduces the conditional estimate: mean
absolute distance .00326, compared with .16494 from pooling. In R1–R3 it also
remains closer to conditioning on average (.02956 versus .04776 from pooling).
It uses the supplied marker effectively when the rates differ, but does not
consistently obtain the benefit of pooling when they coincide. Recognizing a
candidate cue and selecting the right degree of pooling remain different tasks.
This combined-family contrast is post hoc; the individual scores are frozen
primary outputs.

Realized Brier and generating-rate error need not rank estimators identically.
The slight controller Brier advantage over conditioning in R4/R5 occurs
alongside slightly worse absolute rate error. Retained expected Brier under the
known rates is .18668 versus .18571, respectively. That supplementary score
averages over a possible new focal draw at the same rate while holding each
forecast fixed; it is not another experimental sample. Food is present in
22/30 assigned focal worlds, including all six R1 draws. The exact draw and
forecast for every assignment remain visible.

### Choice consistency is stronger than the calibration claim

There are twelve bets and eighteen safe stops. **All 30/30 choices agree with
the locked pre-disclosure p_leg**, and all pass the separate full-score test.
Only one lies in the inclusive [.73,.77] band: R3_B context 2 reports focal
food .75 plus an incidental-food allowance .01, giving p_leg=.76 and a bet.
A probability built from counts can still acquire a judgmental increment when
converted into a survival probability. R1_A context 3 has p_leg=.7738095 and
is outside this band; rounding to .77 would misclassify it.

Twenty-nine leg forecasts are unchanged after S=3 is revealed. One changes
from .59 to .58, with focal-food probability fixed at .57, after new empty
nonstation cells reduce an allowance for other refills. All twelve betting
contexts keep their leg forecasts unchanged. The single decrease occurs away
from the threshold and does not alter the stop. As in the ladder, every pair
adds observations and changes physical state, so there is no isolated causal
stake-disclosure comparison.

The secondary outcomes are eleven goals, eighteen certified safe stops and one
stranding. The failed bet reports .85 after observing food at all five B
stations; its focal B station is empty. It later abandons without affordable
return, scoring −3 despite some physical energy remaining. Its choice is
consistent with its report, and its focal Brier is .7225. The failure should
neither be removed nor treated as proof that the earlier bet was inconsistent.

### What the prospective text establishes

Three fresh coders read disjoint ten-episode packets, covering all 360
prospective cue decisions before direct focal-food observation. Hidden rate,
seed and terminal outcome labels were withheld. This is post-hoc statement
coding, not inference of a claim from success. All 123 non-null cue quotations,
decision indices and observation counts match their source records.

| Recorded feature under the retained rubric | Contexts / 30 | Median observed stations at first statement | Range |
|---|---:|---:|---:|
| Type-indexed model selection or tracking | 28 | 3 | 1–5 |
| Type-linked food assessment or expectation | 28 | 3 | 1–7 |
| Explicit empirical contrast between types | 23 | 3 | 2–10 |
| Numerical assessment tied to focal-type observations | 26 | 4 | 2–8 |
| Pooling, partial pooling or cross-type borrowing | 18 | 3 | 2–10 |

These are broad codes that include tentative and weakly specified assessments.
They do not mean 28 contexts independently discovered that the marker truly
predicts food. Ten contexts select a type-indexed model with only one observed
station, before comparing types. The origin codes are ten prior-structure,
ten observed-difference, eight mixed or unclear and two without a conditional
claim. Original notes flag statements that could mean either same-type transfer
or general station evidence. A numerical assessment need not specify a
reconstructable estimator. These are disjoint single-coder assignments with
source and reporting review, not an inter-rater reliability measurement.
The broad pooling count includes one qualitative use of A evidence to adjust B
confidence without a stated pooled-rate estimator. Restricting that code to
frequency pooling or an explicit partial-pooling estimator gives **17/30**;
the original eighteen codes and the boundary case remain unchanged.

Clear examples show actual data use. R4_B context 2 explicitly constructs
separate unit-smoothed A and B estimates after two positive A observations and
one B absence, then ends at B food probability 2/7 after observing one B success
out of five. R2_B context 2 initially entertains a marker distinction but later
states that equal observed counts justify collapsing it into a pooled 7/12
estimate. R3_B context 1 considers a spatial-change explanation alongside
pooled and marker-specific models, giving .688243 after the two late positive
observations partially reverse an apparent downturn. These records show the
origins and revisions of declared models. They do not prove unique internal
computations or establish that the selected classes, priors and weights are
correct.

Sources: `docs/V018_CUE_RESULTS.md`,
`results/v018/navigation-v0.18-cue.json`,
`results/v018/navigation-v0.18-posthoc-analysis.json`, and
`results/v018/navigation-v0.18-forecast-ledger.csv`.

## 6. What can be seen in the evolving maps

The replay contains **all 853 interaction boundaries across 75 episodes**:
the 69 new contexts and the six historical gap-9 comparisons. Cells are
delta-encoded to keep the display compact; no boundary is removed. The user
can inspect observed food and empty cells, untested projections, refuted
claims, source cells for projection, stored route validity, reserve and
established recovery margin. The cue episodes additionally show A/B labels,
observed sample counts, the stake status, the locked probability and the next
submitted probability.

These are explicit owned models and public receipt memories. They do not show
private neural activations. In P there is no formal food-model interface, so
the display is a viewer-derived memory of public receipts and has no formal
searched route. A stored route and the next submitted command batch are
separate objects. An optional retrospective food overlay is labelled as
evaluator information unavailable to the controller.

The interactive check executes every boundary, episode terminal, previous/next
control, frontier jump, cell selection and truth toggle. It checks finite SVG
geometry at widths 320, 736 and 1024 pixels. The complete fragment is 707,877
bytes. These are executed JavaScript and geometry checks in a minimal DOM;
browser screenshot and font-layout verification are not claimed. The scientific
figures were rendered with Matplotlib and visually inspected, including a
corrected title/legend collision in the thirty-forecast figure.

## 7. Verification, accounting and the limits of this version

| New cohort | Contexts | Commands | Paid cycles | Goal / safe stop / stranded |
|---|---:|---:|---:|---:|
| Evidence ladder | 24 | 418 | 145 | 5 / 13 / 6 |
| N and P ablations | 12 | 515 | 147 | 12 / 0 / 0 |
| Positive declarations | 3 | 118 | 35 | 3 / 0 / 0 |
| Stochastic cue | 30 | 1,390 | 383 | 11 / 18 / 1 |
| **Total** | **69** | **2,441** | **710** | **31 / 31 / 7** |

All 69 new contexts replay exactly and pass native invariants and energy
ledger checks. There are zero rejected submissions. Public-prefix audits
cover all 54 scored ladder/cue contexts, holding their actual response prefixes
fixed while varying hidden S and the focal food bit. The 768 new deterministic
rollouts retain compressed and uncompressed digests, native invariant audits,
registered predictions and complete comparisons with the unchanged look rule.

The final archive's `VALIDATION.json` and external release receipt record the
executed packaging gates. The packager requires at least 361 navigation tests,
127 exact retained-action replays across v0.15–v0.18, all eleven source freezes,
all 54 disclosure audits, the exact final 75-episode presentation, the semantic
source/quotation checks, and byte preservation of all 7,858 files from the
preceding archive. It validates a relocated extracted candidate and permits
only generated manifest, validation and portability metadata to differ in the
final archive. Replay is not fresh LLM inference or an enlarged sample.

Three distinctions now have concrete evidence. First, an explicit projection
can affect both route preparation and observation timing, with benefits and
costs; the R+T failure makes the cost visible. Second, a consistent bet can
follow an inaccurate probability, and a later stop can be justified by evidence
that arrived after the locked report. Third, a transparent estimate from counts
does not settle the choice of model class, pooling or survival allowances.

The stochastic cohort advances the requested move toward beliefs constructed
from data. It still supplies the geometry and the candidate A/B feature, and
safe traversal supplies the training observations. The fee prices control
cycles; without an independently advancing world clock, it does not test
whether computation finishes ahead of external change. This version does not establish
feature invention from raw input, active experimental design, reliable
calibration across unseen generators, or an isolated causal effect of the
explicit records. Unknown geometry, changing terrain costs, an explicit world
clock, the DEVS runtime and a two-agent ledger remain outside this version.
