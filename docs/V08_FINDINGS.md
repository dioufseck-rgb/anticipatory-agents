# V0.8 findings: terrain, movement and anticipated contact

## Main result

The four fresh LLM controllers reached the goal. The three disturbed runs each
used one local height scan, one model revision action and one explicit replan.
All seven contacts after each repair were exactly on time in the declared
deterministic equation. The ordinary public-evidence adaptive rule matched the
LLM's completion time in all four conditions.

The strongest new result is an inspectable coupling between model estimates and
prepared contact. A terrain error and an execution error can produce the same
late contact; the same two errors can cancel on another edge. Correcting just
one estimate can therefore make a remaining trajectory worse even while that
estimate becomes more accurate. The full remaining-route comparisons expose
this effect.

This is one constructed world with four intervention conditions and one fresh
context per condition. All ordinary controls and all local frozen continuations
also reached the goal. Corrections improved timing and cost, rather than making
otherwise impossible goal attainment possible within this pilot's deadline.

## What changed from the earlier navigation task

The environment now has a height field, rather than occupancy alone. The agent's
body estimate is a vertical actuator offset. Each planned edge contains a
prepared vertical target, a prospective contact location and a nominal contact
time. The fixed immediate support controller can tolerate a bounded mismatch or
complete a synthetic recovery pause. The LLM subsequently chooses whether to
measure, revise a model, change gait, replan, or continue.

The direct route uses eight moves; a gentler route uses twelve. Under the
declared fast-gait action-time cost, the duration planner selects the twelve-move
route at **6,080 ms**. Minimizing move count instead selects the direct route,
whose compiled duration is **6,400 ms**. These are planner predictions using
the supplied models; the clean LLM episode executed the 6,080 ms route. This
demonstrates that height affects planning in this task, not that gentler routes
are generally faster in the physical world.

The agent keeps finite ownership references to its terrain model, body model,
installed plan, contact expectations, memory, controller and self representation.
This is an operational representation of the agent and its machinery. No
self-reference ablation or consciousness measure was added.

## Prospective outcomes

All controllers had four diagnostic actions, six plan installations including
the initial plan, eight model revisions and a 20,000 ms deadline. Diagnostics
cost 250 ms; a support-window miss costs a 600 ms recovery pause. Model revision
and plan installation consume counts but no simulated physical time.

| Condition | LLM time, ms | Adaptive rule, ms | Fixed fast, ms | Fixed cautious, ms | Privileged current truth, ms |
|---|---:|---:|---:|---:|---:|
| Clean | 6,080 | 6,080 | 6,080 | 8,800 | 6,080 |
| Terrain height error | 7,090 | 7,090 | 7,280 | 8,800 | 6,144 |
| Body movement error | 6,258 | 6,258 | 10,880 | 8,800 | 5,312 |
| Both errors | 6,354 | 6,354 | 10,280 | 8,800 | 5,376 |

The privileged reference receives full current terrain and actuator information
without diagnostic cost. It is separately labeled and is neither an equally
informed competitor nor a proven lower bound. The fixed cautious controller
selects a different route, so its comparison with fixed fast combines route
choice with a wider support window.

| Condition | LLM recovery events | Fixed-fast recovery events | LLM exact prepared contacts | LLM mean absolute residual, ms | LLM maximum residual, ms |
|---|---:|---:|---:|---:|---:|
| Clean | 0 | 0 | 12 / 12 | 0 | 0 |
| Terrain height error | 1 | 2 | 11 / 12 | 3.333 | 40 |
| Body movement error | 1 | 8 | 11 / 12 | 3.333 | 40 |
| Both errors | 1 | 7 | 11 / 12 | 6.667 | 80 |

Fixed cautious had zero recovery events in every case, while retaining nonzero
contact prediction error in the disturbed cases: mean absolute residuals of
10, 20 and 30 ms respectively. Its wider support margin absorbed errors without
correcting the estimates that generated them. This distinction prevents
successful caution from being mislabeled as improved prediction accuracy.

## What the LLM actually changed

In every disturbed run, the fifth contact occurred at cell **(4,5)** after moving
from **(3,5)**. The initial model placed these at 48 mm and 32 mm, giving a 16 mm
rise. The initial body estimate was zero and the issued vertical target was
therefore 16 mm.

The true terrain perturbation lowered the free cells in column x=4 by 8 mm. The
body perturbation added an 8 mm vertical actuator offset beginning with the fifth
attempted stride. Those hidden intervention details were not supplied to the
fresh controllers.

| Condition | Contact at move five | Scan at (4,5) | Adopted revision | Seven contacts after replan |
|---|---:|---:|---|---|
| Terrain error | 340 ms, +40 ms late | 40 mm | Height at (4,5): 48 → 40 mm | All at 300 ms |
| Body error | 340 ms, +40 ms late | 48 mm | Vertical bias: 0 → +8 mm | All at 300 ms |
| Both errors | 380 ms, +80 ms late | 40 mm | Both changes above | All at 300 ms |

The local scan included the previous and current contact heights. Combined with
the public equation, this was sufficient to infer the body offset for the
recorded stride. Each controller explicitly stated the assumption that terrain
had not changed between contact and scan. None used the separate body probe.

Only observed local height discrepancies were edited. The other disturbed cell,
(4,3), remained unobserved and uncorrected in the LLM height map. The result is
therefore a locally useful correction, not a demonstration of globally accurate
terrain reconstruction.

All four LLM episodes retained fast gait. The three replans retained the same
remaining XY route; what changed was the prepared vertical command. In the body
case, for example, the later 16 mm rises used an 8 mm command to compensate for
the inferred +8 mm execution offset.

## Why a contact residual does not identify its cause

The supplied equation is

    u = believed_height_delta - believed_bias
    residual_ms = (u + true_bias - true_height_delta) / 0.2

An 8 mm lower destination and an 8 mm upward execution offset both delay contact
by 40 ms at the declared 0.2 mm/ms descending speed. A timestamp alone identifies
a combination of the two quantities. A suitable independent measurement provides
the additional constraint. Exact sensing does not remove the need for time
alignment: a current calibration is not automatically the actuator state of an
earlier stride across a change boundary.

These millimetre/millisecond choices are simulation constants. They do not imply
a universal human tripping threshold. This world models neither toe obstruction
nor physical balance, angular momentum, joints, injury or an actual fall.

## Matched remaining-route checks

There were three qualifying model-dependent replans, producing fifteen frozen
continuations. Every continuation starts from the same physical checkpoint as
its factual replan, then performs no further diagnosis or correction. Newly
compiled alternatives preserve the factual gait. All fifteen reached the goal.

| Checkpoint | Current models + replan, remaining ms | Retain old commands, remaining ms | Avoided remaining recoveries |
|---|---:|---:|---:|
| Terrain error | 3,856 | 4,296 | 1 |
| Body error | 3,024 | 7,896 | 7 |
| Both errors | 3,120 | 7,296 | 6 |

The terrain-only continuation saves 440 ms from the common checkpoint. The
whole-episode improvement over fixed fast is smaller, 190 ms, because the
adaptive episode also pays a 250 ms scan. The comparisons above exclude costs
already paid before the common checkpoint.

The full combined-case comparison is particularly informative:

| Models used after the combined-error checkpoint | First two subsequent residuals, ms | Remaining recoveries | Remaining time, ms |
|---|---|---:|---:|
| Both corrected | 0, 0 | 0 | 3,120 |
| Terrain corrected, body old | +40, +40 | 7 | 8,056 |
| Body corrected, terrain old | −40, 0 | 1 | 3,624 |
| Both old | 0, +40 | 6 | 7,296 |
| Old installed commands retained | 0, +40 | 6 | 7,296 |

On exiting the depressed cell, the actual rise is 24 mm. The old height model
expects 16 mm, and the old body model misses an 8 mm offset. Together these two
errors cancel on the first exit contact. They do not cancel on the later rises.

Correcting terrain alone removes that accidental cancellation while leaving
the execution error. This makes the particular continuation worse than keeping
both old estimates. Correcting both gives zero residual throughout the remaining
route. A single correct contact, or monotonically improving one model in
isolation, is therefore an inadequate criterion for the joint controller.

At the terrain-only checkpoint, swapping the unchanged body model has no effect;
at the body-only checkpoint, swapping the unchanged terrain model has no effect.
These null comparisons are retained. The results show local consequences of
prepared commands and their dependencies. They are not alternative complete
adaptive LLM-policy trials and do not establish an LLM-specific advantage.

## Prediction evidence and provenance

The four fresh contexts produced **55 accepted decisions and zero rejected
submissions**. They executed **48 contacts**, each with its command-level
expectation committed and hashed before the physical action. Forty-five were
exact, with the three unexpected contacts described above.

The LLMs also submitted **46 optional verbal residual predictions**. Forty-three
were exact and three were contradicted. Two contacts occurred inside two-step
batches without a separately regenerated verbal forecast. The command-level
expectation was still present for both. Missing verbal forecasts are not counted
as successful predictions.

The source, cases, protocol and assignment freeze is
`experiment_plan_v08.json`, SHA256
`ce6f343af3710341f4db8f30292b728b48383c0a292e8dbf8537000ec84496dd`.
All four transcripts reproduce exactly under the frozen runtime.

A parallel readiness edit to the audit note occurred shortly after the freeze.
The original note was reconstructed by reversing that exact edit and verified
against its already recorded SHA256 before restoration. The updated note is
retained separately as `docs/CONTACT_AUDIT_READINESS_ADDENDUM.md`. The freeze
record, runtime, protocol, cases, expected hashes and episodes were unchanged.
`validation/v08-audit-note-provenance.json` records the race and recovery. The
collector halted at the mismatch before running ordinary comparisons, then
proceeded after all 25 frozen file hashes matched again.

## Validation and practical limits

- **454 tests passed before freeze:** 398 inherited tests and 56 new contact
  tests using independent fixtures, including error ambiguity, cancellation,
  inverse compensation, persistent plans, prospective commitments, boundaries,
  paid failed strides, diagnostic timing and command-cost invariance.
- An independent checker without simulator imports recomputed **224 full-run
  physical contacts** and **105 frozen-branch contacts**, along with clocks,
  recovery outcomes, diagnostics, summaries, model/plan hashes and commitments.
- **90 prior Python runtime/test files** were preserved, with the package version
  declaration treated separately. The exact V0.7 archive was checked by SHA256.
- The standalone report's embedded JavaScript passed a Node DOM harness over
  **20 records, 274 frames, 274 truth overlays, three checkpoints, fifteen branch
  rows, five contact examples, and 1,746 equation/window cases**. This was not an
  actual browser/CSS rendering check. Both saved figures were inspected as images.

The exact geometry, supplied contact equation, noiseless diagnostics, simple
actuator offset and fixed recovery cost make the experiment easy to inspect.
They also constrain the conclusion. The LLM showed model maintenance and
supervisory planning in this construction. The ordinary rule matched it. No
general performance advantage, biological mechanism, transfer learning,
consciousness, or advantage from self-reference was demonstrated.

The useful design direction is to make the expected body–world interaction
explicit, preserve the prediction before acting, and evaluate correction through
its effect on subsequent prepared actions. A richer next investigation would
need continuous movement state, incomplete/noisy sensing, and disturbances at
different movement phases before making claims about physical locomotion.
