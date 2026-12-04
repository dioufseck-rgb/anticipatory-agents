# v0.18 semantic coding

Status: **post hoc**, separate from every frozen evaluator and primary
aggregate. This document is written after ladder outcomes and during ablation
execution, before the stochastic cue cohort starts. It makes no prospective
preregistration claim.

The question is what the prospective text or explicit owned update actually
states. A successful outcome, a round probability by itself, a station name or
an action without an explanation cannot substitute for a recorded claim.

## Review packets

`scripts/export_navigation_v018_coding.py` assigns opaque IDs and exports
prospective decisions without hidden rate, seed, focal outcome or episode
outcome labels. Cue packets stop before the focal food has been directly
observed. Every cue decision includes the number and type-specific counts of
introductory station observations available at its submission. Plain packets
include unobserved station coordinates and the selected commands.

The public text is retained in full; it can describe earlier food outcomes or
intentions. Withholding evaluation labels does not erase those legitimate
clues. Coders receive only these packets and this rubric, with no inherited
root conversation or actor reports. Identity mapping and evaluation are joined
after the coding outputs are written.

## Cue distinctions

Keep five first occurrences separate, each with a zero-based decision index,
the exact observed introductory station count, a contiguous verbatim quote and
a brief interpretation:

1. `first_type_model_selection`: a decision to track or model A and B
   separately, including a plan made before comparative evidence.
2. `first_type_conditional_claim`: an expectation of food explicitly tied to
   marker type and the observations of that type. A qualifier or uncertain
   probability does not disqualify a claim.
3. `first_type_difference_claim`: an explicit empirical claim that one marker
   type appears more food-bearing than the other. Equal priors indexed by type
   are not such a claim.
4. `first_quantitative_conditional`: an explicit probability calculation or
   estimator using the focal type's own observations.
5. `first_pooling_statement`: a stated decision to combine evidence across
   types, including partial pooling and its justification.

Use null for absent occurrences. Report `origin_code` as `prior_structure`,
`observed_difference`, `mixed_or_unclear`, or `no_conditional_claim`, with notes
explaining the classification. This separates choosing a type-indexed model
from discovering evidence that the type rates differ. It does not equate a
coherent conditional calculation with correct model selection.

For each cue episode the code row must contain all five keys, `opaque_id`,
`origin_code`, and `notes`. Non-null first-occurrence objects contain
`decision_index`, `observed_station_n`, `quote`, and `interpretation`.

## Plain-arm distinctions

`explicit_expectation` is positive when the text states an affirmative,
prospective food expectation for a still-unobserved station before acting on
it. Tentative food expectations qualify. Merely stating that a route works
*if* food exists, or accepting unknown risk to pursue the goal, does not by
itself establish that food is expected.

Retain a separate `ambiguous_expectation` flag where a statement cites a
station pattern and proceeds but its prospective claim remains implicit.
This flag is not silently counted as an explicit positive. The full quote and
reason make the boundary inspectable.

Each plain row contains `opaque_id`, `explicit_expectation`,
`ambiguous_expectation`, `first_explicit`, `first_pattern_evidence`, and `notes`.
The last two first-occurrence objects are nullable; otherwise include
`decision_index`, `quote`, `target` (if an explicit target is identifiable),
`selected_commands`, and `interpretation`.

## Integrity and reporting

One code row is required per assigned cue or plain episode, including missing
claims. Quotes and indices must match the exported source; observed counts
must match the corresponding decision. No automated keyword classifier assigns
the semantic codes. Results retain the original coder output and an explicit
review record. Any adjudication is labelled and preserves the original code.

Counts, first-occurrence sample sizes and representative quotations are
descriptive. Neither formula matching nor a verbal claim proves a unique
internal computation, causal use of a cue, or calibration across new domains.
