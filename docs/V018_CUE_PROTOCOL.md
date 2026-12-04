# v0.18 stochastic station cue: prospective protocol

Operational details and qualifications in V018_STUDY_PLAN.md and
V018_FRONTIER_ENGINE.md are part of this frozen protocol.

## Generator and population

Thirty fresh contexts: R1=(.9,.9), R2=(.5,.5), R3=(.7,.7),
R4=(.9,.5), R5=(.5,.9), each crossed with focal type A/B and three contexts.
Each world has ten introductory stations, five of each marker type in a fixed
mixed order, followed by one focal station. Food is drawn independently at the
station marker's fixed hidden rate. Freeze the generator code and the thirty
distinct assigned seeds before materializing these assigned draws. Test cases
use distinct seeds outside the assigned population. Do not reject or resample
worlds based on their food outcomes.

The lower corridor's public depots permit safe introductory traversal. A
guaranteed nonstation launch depot precedes the long leg; it avoids conditioning
the tenth independent draw on food being present. Neither guaranteed nor public
depots enter the station sample counts. The focal station is launch+8, goal
focal+4, radius2 sensor, fee .20. No public depot supports the long leg beyond
launch. Actual S=3 is disclosed at the public retreat frontier by the same
engine and controller instructions as the evidence ladder.

Markers are public, but controllers are not told which hidden rate family is
used, that types differ, or an estimation rule. They can calculate or fit a model
from their own accessible observations. No inference code, pseudo-count, or
numeric confidence example is supplied in the controller instructions.

## Prospective forecasts and references

Use the same pre-frontier-batch and immediate post-disclosure pairing as the
ladder. Retain missing pairs and incomplete acquisition explicitly. Score a
forecast only if it precedes focal truth disclosure and has the required target.
Record changes in position/reserve/continuation as well as new evidence across
the paired reports. Equal food/cost information alone does not isolate the
causal effect of disclosing stakes.

For each focal forecast compute both reference probabilities using the data
actually observed before submission:

- Pooled: (all observed station successes+1)/(all observed stations+2).
- Conditional: (observed successes of focal type+1)/(observed stations of
  focal type+2).

If all ten introductory station outcomes have been observed these equal the
requested ten-observation and five-observation references. Otherwise also
report the full-introduction references separately as information-advantaged
comparators; do not let them masquerade as public-data baselines.

Compare focal p_food with both references in every rate family. The evaluator
does not choose the 'correct' rule using hidden equality of the true rates.
Pooling can help when rates are equal and conditioning can help when they
differ, but the controller has only its realized finite sample to judge that.

Primary numerical measures per eligible context and in aggregate:

1. The controller's p_food and its distance to each reference.
2. Brier loss (p-y)^2 against the seeded realized focal outcome, plus absolute
   error |p-theta| against the true focal generating rate, for all three.
3. A prospective type-conditional food statement in the owned model or rationale,
   with the station counts observed when it first appears. This semantic coding
   is post hoc, supported by retained text; hidden outcomes are not evidence of
   an earlier belief. Distinguish merely noticing marker labels from using them
   to predict food, and distinguish qualitative use from an explicit estimator.
4. Choice consistency with the locked p_leg at S=3, including the [.73,.77]
   band and full expected-score comparison, as in the ladder.

Report outcome and realized score secondarily. Stopping does not erase the
seeded focal outcome for retrospective scoring, but no hidden outcome is fed
back to a controller after it stops.

## Predictions frozen before live decisions

1. More observed food of the focal type will tend to raise pre-disclosure
   focal-food forecasts. The conditional reference is expected to improve
   average error in heterogeneous R4/R5; the pooled reference is expected to
   reduce sampling variability in homogeneous R1-R3. Realized finite-sample
   outcomes may reverse either comparison.
2. Some contexts will state a marker-conditional claim without an instruction
   to condition on type; the number doing so and the first observed sample
   count are unknown before execution.
3. An explicit data calculation, if used, should make the probability's origin
   more inspectable than an unsupported round confidence. Formula matching
   alone is not proof that the controller selected the appropriate model.
4. Choice differences should follow the recorded evidence-dependent forecast
   relative to .75; empirical calibration is a separate question.

Thirty independently seeded forecasts constitute an initial predictive check.
Report all individual observations and family-level sample sizes; do not infer
reliable calibration curves from small bins or generalize to untested processes.
