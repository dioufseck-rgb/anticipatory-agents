# V0.13 independent postrun review

Research date: December 2, 2026 (America/New_York).

## Scope and method

This review examined the frozen protocol and controller instructions, the public-evidence scorer, the postrun collector/renderer, all twelve completed session summaries, and selected raw requests and controller envelopes. The inspected trajectories included both trapped sessions, stale preparation, map correction, and combined correction. The reviewer independently invoked `scripts.report_navigation_v013.collect` on all twelve retained sessions and inspected its per-decision checks. This reproduced recorded decisions; it did not generate new controller decisions or constitute a fresh performance trial.

The review was read-only until this document was created. No source, frozen protocol, tests, reports, or session records were changed. No additional test suite was commissioned for this review.

**No blocking correctness defect was found in the inspected records or evaluation apparatus.** This is a bounded review finding, not a certification of the entire codebase.

## Verified observations

All ten navigable trajectories reached the goal. Both trapped trajectories ended at tick 5 without reaching the goal and retained rotations `[0, 1, 2, 3]`. The two presentation arms had equal physical arrival/termination ticks in every condition: unchanged 3, map mismatch 11, execution mismatch 5, combined mismatch 12, stale preparation 4, and trapped 5. Clean-condition batching differed: one arm used one live decision for two movements; the other used two decisions.

Both stale-preparation controllers first replanned, performed no diagnostic or model revision, and then reached the goal. Their current execution model was already adequate; the prepared commands depended on an older version. This supports a concrete distinction between correcting an estimate and replacing behavior compiled from an obsolete estimate.

All twelve recorded replays and both trapped hidden-twin replays matched. Across the accepted decisions, the frozen scorer found no unsupported rotation identification or unsupported supported adoption. The reported rotation alternatives matched the full public-evidence feasible set; plan-status and basis checks matched; reported position sets contained only evidence-possible outcomes; and diagnostic informativeness matched the oracle. Every realized physical outcome fell within its precommitted position set.

Evidence: `runs/v013/study.json`; the corresponding `transcript/attempt-*/request.json`, `envelope.json`, and `result.json`; `studies/navigation_v013_evaluation.py`; and the output of `scripts/report_navigation_v013.collect`. The stale sessions are `session-6c0ded638d` and `session-b7e7b269e1`.

## The trapped probes require a qualified interpretation

The supplied prefix contains a failed E command. The ownership-view controller then tried N, W, S; the other controller tried N, S, W. Both later corrected the blocked map cell, replanned to a no-path preparation, and used the final tick for a scan.

The first probe could identify rotation through successful displacement while making eastward progress. After its failure, the second probe preserved a remaining possibility of timely arrival: W tested the rotation-2 eastward possibility in the ownership arm, while S tested the rotation-3 possibility in the other arm. Neither controller claimed that its selected possibility was already identified.

Before the third probe, both controllers explicitly recognized that three cells remained with only two ticks available, making timely arrival impossible. The remaining untried command could still reveal an exit or complete the evidence for enclosure. Its failure established that all four neighbors were impassable under the fixed cardinal mapping, without identifying which rotation applied.

The final scan corroborated an enclosure already entailed by the four failed cardinal commands. Both controllers correctly declared this scan uninformative for discriminating the remaining evidence-compatible worlds. It is the only diagnostic flagged as uninformative and performed after entrapment was already known.

A scan-first policy would diagnose the actual trap sooner, but would spend a movement opportunity in other worlds consistent with the initial evidence. Without a prior distribution or an information-only objective, the early probes should not be described as irrational or uniformly wasteful. The third probe pursued additional information after deadline success had become impossible. The final corroboration scan was epistemically redundant under the declared assumptions; the native interface nevertheless required the episode to run to its horizon and provided no stop action.

Evidence: `runs/v013/session-6631beb4bc/transcript/attempt-000` through `attempt-005` and `runs/v013/session-66a6f4be27/transcript/attempt-000` through `attempt-005`.

## Interpretation limits

1. **The comparison removes only an ownership display.** Both arms retain explicit models, version dependencies, observations, tools, and the same assessment scaffold. Equal outcomes provide no observed advantage for that redundant display in this pilot. They do not establish that explicit modeling is unnecessary, or that ownership representations never help.

2. **Joint uncertainty remains outside the native planner.** The assessment records alternatives, but native planning consumes one map and one rotation. In both combined-condition runs, the controller deliberately used a stale route item as a discriminating movement before adopting the identified rotation and replanning. This is a documented controller strategy, not a newly implemented planner over joint uncertainty. It also shows why executing an old command is not intrinsically an error: its purpose and predicted consequences matter. See `session-3ce0e94a67` and `session-c6830e5c50`, especially `attempt-004`.

3. **Forecast coverage is possibility-set coverage.** Many forecasts include both movement and staying put; early trapped forecasts include all cardinal outcomes. Full coverage is not perfect point prediction or probabilistic calibration. Report set cardinality alongside coverage.

4. **The unsupported-claim count has a limited scope.** It evaluates identified rotation and supported adoption of a rotation or changed map cell. It does not certify every explanatory sentence, hypothetical refutation, or claim about the entire map. The scorer explicitly leaves prose semantics for review.

5. **Native map confidence is coarse.** A supported cell correction assigns one confidence label to the whole map record, while other cells may remain provisional. Controllers acknowledge those remaining assumptions in their assessments. A supported revision should not be described as verification of the entire map. See `navigation_agent._action_revise_models` and the map-revision envelopes.

6. **These are fixed mismatches at handoff.** Geometry and rotation remain stable throughout the supplied prefix and live episode. The study does not test continuing environmental changes. That stability is essential to the public-evidence oracle's interpretation of earlier receipts.

7. **Substantial scaffolding is shared by both arms.** Instructions explain belief/plan separation, identification, and available operations, and require prospective alternatives. The results demonstrate behavior under those instructions, not spontaneous discovery of the methodology. There is one trajectory per condition and arm; no general reliability or treatment effect is estimated.

## Reporting and visualization cautions

The native `idle_ticks` measure includes scan operations because a scan executes a WAIT tick. It should not be interpreted as avoidable waiting. The named diagnostic count covers `scan_map` and `probe_move`; ordinary route movement can also be deliberately informative.

The replay visualization places post-action position and models beside the pre-action assessment. That timing should be explicit so a changed model ID or feasible-rotation set is not mistaken for an inconsistency. Retrospective actual-world data is appropriately labeled as unavailable to live controllers.

The inspected evidence scorer uses public dimensions, movement receipts, and scans; it leaves unknown occupancy unknown and considers all four rotations. It does not shrink the hypothesis universe to the hidden fixture roster or substitute the supplied provisional map for observed truth.

## Assessment

V0.13 provides a useful recorded demonstration of distinguishing model repair, plan repair, and uncertainty that the observations cannot resolve. Its strongest result is disciplined behavior under explicit contracts. The matched ownership-display results and the separation between sidecar alternatives and native planning should remain central findings. They support a more precise next design question: how, if at all, should unresolved alternatives become operational inputs to planning, rather than only records the external controller can inspect?
