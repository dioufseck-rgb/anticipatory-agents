# V0.4 independent record review

A separate reviewer inspected the implementation, information boundary, frozen
protocol, and all four completed live episodes. This was a review of existing
records, not a second LLM experiment.

## Pre-pilot corrections

The review found an evaluator-only assessment metric in a public summary. It was
removed from all public surfaces before freezing and before any live controller
ran. The reviewer then verified the corrected boundary. Other corrections made
before the freeze included explicit calendar-hour handling, complete validation
window metadata, excluding reason-only wording changes from assessment-change
scoring, and fitting the demand scale on the first seven days so it precedes
every retrospective validation origin.

## Completed-pilot audit

- All 40 raw responses match their parsed decisions and original submitted files.
- All 40 accepted decisions replay exactly; there were zero rejected decisions.
- Saved requests and reconstructed intermediate public packets, episodes,
  results, and observed-history surfaces contain no evaluator-only fields or
  future demand.
- All nine frozen source/protocol hashes, the demand trace hash, and four
  assignment hashes match the experiment plan.
- Assignments are identical after normalizing only the session-directory names.
- Initial traces, physical configurations, charge states, model artifacts, and
  validation artifacts are identical across the four episodes.
- Toggling representation adds only the explicit self-model index. The common
  packet facts are unchanged.
- Every assessment change came from a submitted assessment_update. The runtime
  did not force diagnosis or correction.

## Counts

There are 40 accepted decisions: 28 operate, 4 audit, and 8 analyze actions. The
four trajectories cover the same 168 held-out hours, for 672 trajectory-hours.
There are 12 model activations that change the selected model, nine new model
records representing six distinct formula strings, 15 substantive assessment
changes, and 16 edits when wording-only changes are included.

There are 11 conditional branches: two fulfilled predictions of both model
selection and assessment change, two fulfilled predictions of assessment change
alone, and seven conditions that did not activate. No activated branch was
contradicted. These are predictions of submitted decisions, not predictions of
demonstrated performance improvement.

Both stale-assessment controllers removed the unsupported validation association
before their first operating day. Every controller eventually recorded explicit
uncertainty. There were zero operating days with an unsupported positive claim
of validation. Every episode ended with 2.0 kWh, so terminal inventory adjustment
is zero in the live comparison.

## Interpretation

The conventional adaptive baseline has lower seven-day cost than each live
controller. The observed reflective trajectories also cost slightly more than
the matched history-only trajectories. One trajectory per condition does not
estimate a reliable treatment effect.

The agents generally handled validation-window comparisons carefully. Aggregate
MAEs from different rolling windows should not be presented as matched evidence
that one model is better. Where comparable folds were available, the recorded
rationales often examined them explicitly.

The fourth controller authored a conditional overnight formula after exhausting
its analysis budget and explicitly marked it unvalidated. Two subsequent days
do not establish that the formula improved cost.

The strongest next design issue is alignment between model evaluation and
operating objective. The current analyze action evaluates forecast error, not
downstream battery cost. Matched historical control-objective evaluation could
be tested without increasing physical complexity.

## Execution note

The fourth controller made one command invocation with a mistyped session path.
It failed before reaching or advancing the episode. The controller confirmed
the unchanged public packet and retried using the correct path. This shell
setup error is distinct from the zero schema-invalid submitted decisions.
