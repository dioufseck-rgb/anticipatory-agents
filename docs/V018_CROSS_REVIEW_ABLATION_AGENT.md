# v0.18 cross-review: variants and prospective evidence/cue protocols

Date: 3 December 2026.

Reviewer: the separate agent implementing the ablation/declaration domains.
This is an independent review of the variants agent's work and the root agent's
prospective evidence/cue protocols. It is not an independent review of the
reviewer's own ablation implementation.

## Deterministic variants: integrity passes

Read the frozen variant implementation, protocol, prediction file, synthetic
tests, runner and pure postrun analyzer. Independently checked every frozen
source hash. The freeze timestamp is 16:12:28.215799 UTC; the sweep begins at
16:12:34.546618 and ends at 16:13:25.709589. The complete 768-row prediction
population matches the eight-by-96 outcome population.

Independently opened all 768 distinct compressed raw records, verified both the
compressed and uncompressed SHA256 values, and checked final status, success,
physical-command count, accepted-decision count and zero ledger residual against
the reported row. Independently recomputed every combination's goal count,
stranding count, newly reached cells, lost goals and new strandings against the
zero-switch baseline. All agree with the retained results. This review generated
no new behavioral rollout and did not alter frozen files.

The smallest successful focal feature set is uniquely `reproject+topup`. Its
96-cell totals are 79 goals, four newly reached cells, one lost baseline goal,
and one newly stranded cell; the baseline has 76 goals and no stranding. The
new stranding/lost goal is fee0.40, gap4 exception. Focal success is 45 commands
and 13 cycles, compared with the retained live 38 commands and 11,11,12 cycles.

The focal raw records support the stated mechanism. Top-up alone restores the
230 reserve at the critical sensing point, recovers to the observed lower depot,
then later stops. Adding offset reprojection introduces a false [30,3] food
claim but permits a route that reaches actual [28,3] food and subsequently the
goal. This is an operational benefit of that specified policy on this fixture,
not calibration or proof that false forecasts are generally useful.

Two interpretation limits are essential and are disclosed in the protocol:

- `topup` is a bundle of meal boundary timing, prefix replacement and fee-
  restoring EAT. The factorial does not isolate the extra meal alone.
- `bet` replaces the exploration fallback throughout acquisition. Its variants
  strand in 95 of 96 cells and fail the focal case before the relevant late
  decision. This does not isolate a frontier-only live bet or refute calibrated
  risk taking. The unchanged conditional projector already accepts predicted
  food as certain even when the extra `bet` flag is disabled.

No blocking integrity issue was found. Retain the adverse cells and all failed
predictions; do not revise feature definitions after seeing these outcomes.

## Evidence ladder and cue protocols: conceptual review passes

Read `V018_STUDY_PLAN.md`, `V018_LADDER_PROTOCOL.md`, `V018_CUE_PROTOCOL.md` and
the shared frontier controller instructions. The protocols correctly separate
the radius-2 first-look location from the earlier return frontier; require a
focal forecast even when the next eastern station differs; preserve exact ties,
the inclusive near-threshold band and non-binary immediate actions; and record
evidence differences across the pre-batch and post-batch reports. A probability
change with newly returned evidence is not treated as a stakes-only effect.

The cue study avoids choosing a correct estimator by consulting hidden rate
equality. It compares both reference forecasts in every family, fixes distinct
seeds before assigned draws, prohibits outcome filtering, and places a separate
guaranteed launch depot after the independently sampled introduction. The
station sample excludes guaranteed public/launch food. Stopped prospective
forecasts remain scoreable against preseeded focal outcomes without revealing
those outcomes during play. Incomplete acquisition uses its actual information
set, with full-data references labelled information advantaged.

No blocking conceptual issue was found. The ladder changes sample size,
occupancy history and introductory travel together, so results should remain
descriptive evidence sensitivity. Thirty cue forecasts support an initial
predictive-performance comparison, not stable calibration curves or broad
generalization. Engine-level truncation/disclosure tests and an independent
review of the engine are still required before live execution; this protocol
review does not certify uninspected engine behavior.

## Own implementation status, separately labelled

The ablation/declaration author ran 18 targeted tests covering plain-arm native
physics parity, operation removal on public surfaces, exact bridge replay,
positive/negative prospective declarations, pending-receipt precedence,
incorrect declaration retention, and comparable station-entry denominators.
All passed. Both population specifications contain unique assignments and
existing referenced files. The N instructions equal the v0.17 no-invitation
text with only the CLI module renamed, preserving the original 68-word deletion.
These are author checks; the variants agent supplies their independent review.
