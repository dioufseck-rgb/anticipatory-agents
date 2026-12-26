# Reconstructed Depot-2: continuation controls review

26 December 2026. Offline only. Additional agent review, not an external audit.
The unavailable original source and trajectories have not been reproduced.

## Source and completed development evidence

No blocking information-boundary, tuning-selection or accounting defect was
found in the completed preparation/development records. All six numerical
source hashes matched both preparation archives and the development freeze.
All 30 settings completed 16 cases each: 480 episodes and 49,920 native weeks.
Recomputed means and forecast counts agreed with the setting summaries.
The selected setting is 128 futures, eight weeks and tuned-rule continuation.
All 30 setting means differ, so exact-tie conventions do not affect selection.

In each tuning family two candidates completed both operating trials. Every
pruned candidate has an accrued total above the best complete total, with stop
reason `dominated_accrued_cost_bound`. Fixed tuning used 1,107 native weeks;
rule tuning used 3,671, in addition to 208 shared historical weeks. These are
synthetic hidden-world operating equivalents, not observations of a real depot.
The model-only rule tuner reads no real-trial candidate scores.

The correct-model diagnostic alone receives the evaluator's current law. It
receives no future intervention timing or realized future outcomes. Other arms
use public operating records. The category detector flags a first delivered
unseen label; the forecasting schema specifically supports the declared `new`
category. This is not autonomous schema construction. The supplied queue,
seasonal, work-distribution and linear failure structure remain advantages of
the conventional estimators. Linear coefficient repair cannot discover a
different failure functional form.

Thirty existing reconstruction tests passed, including 520 native/reference
weeks, information-boundary checks, conservation, year-boundary ownership and
first-visible-label detection. Separate supplementary tests cover deterministic
early/late sampling, paired Monte Carlo differences, and exact guard semantics.
The six frozen numerical files were not edited.

The original evaluate entry point does not compare current hashes with the
development freeze before execution; the archive audit does so afterwards.
Continuation explicitly checked equality before running. A separate reproduction
wrapper supplies a pre-run check without altering the frozen implementation.

## Post-hoc diagnosis and safeguards

The original same-state diagnostic is retained. Its first eight disagreements
per seed may concentrate before the change, and short/long valuations use
different numbers of futures. The separate `diagnose_supplement.py` selects the
first four disagreements before week 48 and first four at/after week 48, for
each of the first two evaluation seeds in losing conditions. The unchanged
condition uses the same nominal early/late split. Selection occurs before new
valuations. Comparator choices use the same past records, before the new weekly
record is delivered.

Every supplementary valuation uses 512 paired futures on separate seeds
980000–980511. It compares the two saved first actions over the frozen short
horizon, short without terminal liability, short with the other continuation,
one week, and 52-week rule continuation. Safeguard exclusions are flagged;
identical state/law/action experiments may reuse saved calculations. Conditional
paired Monte Carlo intervals do not represent independent operating histories.
Dependent sampled states and fixed-current-law continuations cannot causally
decompose a full 104-week policy gap. No diagnosis changes the frozen setting.

Capacity failures revealed an essential policy-class confound: the planner has
a supplied catch-up safeguard that the primary rules lack. A separate
`guard_ablation.py` adds exactly that guard to the once-tuned and refitted rules,
preserving proposed hours and all coefficients. It reuses the eight evaluation
seeds in each of five conditions as a post-hoc mechanism check, archives all 80
actual trajectories and counts 8,320 additional native operating weeks. It is not a new independent efficacy
sample. Outcomes must be read from its completed receipt; planner stability by
itself cannot establish a benefit from planning when the safeguard differs.

## Failure reporting and limits

The report renderer now labels all-attempt mean accrued cost **At least** when
an arm contains an incomplete episode. Complete-pair intervals remain explicitly
conditional and cannot replace failure-inclusive accounting. A lower-bound
sample saving against a failed arm is arithmetic, not a population interval.

Native/reference agreement checks implementation consistency, not real-world
validity. Four development and eight evaluation seeds do not establish global
optimality. No LLM constructed, diagnosed or repaired a model. The finite-cycle
self-model diagnostic uses supplied behavioral code and is a different policy
from the primary weekly-replanning controller. Final outcomes require their
own completed archive audits; this review does not substitute for those audits.
