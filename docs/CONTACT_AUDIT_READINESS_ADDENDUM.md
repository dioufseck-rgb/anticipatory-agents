# V0.8 independent prelive design audit

## Disposition

**Accepted for source freeze.** No source-blocking findings remain from this
review. The revised design is a defensible, compact demonstration of maintaining
terrain and actuator estimates and recompiling actions after contact evidence.
It is not a human biomechanics model, a statistical comparison of general
intelligence, or a test of consciousness. Benchmark execution must still wait
for the completed source/protocol freeze record.

This audit was performed by source inspection before the prospective pilot. The
auditor did not run a benchmark policy, a benchmark episode, a control episode,
or the test suite. The auditor subsequently inspected the owner's completed
validation JSON and log: **454 tests passed, with zero failures, errors, or
skips, in 25.326 seconds**. Those records are
`validation/v08-prelive-tests.json` and `validation/v08-prelive-tests.log`.
They state that no declared V0.8 case-policy outcomes were seen.

Reviewed components were `contact_cases.py`, `contact_world.py`,
`contact_planner.py`, `contact_agent.py`, `contact_bridge.py`, and
`contact_experiments.py`, and the experiment collector `experiment_contact.py`;
`CONTACT_DESIGN.md` and
`CONTACT_CONTROLLER_PROTOCOL.txt`; and the corresponding contact tests. The
experiments module and its synthetic fixture tests were available for the final
inspection. Prior-version project integrity was outside this audit's scope.

## Readiness gates and final status

1. **Passed:** the completed validation record covers the contact fixtures and
   full inherited regression suite. The auditor inspected both the JSON summary
   and the log's successful completion record.
2. **Pending owner freeze action:** finish and hash the experiment protocol, case definitions, controller
   assignment, relevant source, tests, and this audit before any benchmark
   controller or comparison policy is executed. Preserve the freeze record and
   timestamp. Do not tune source, prompts, cases, or scoring after seeing pilot
   outcomes; disclose any unavoidable postfreeze repair and rerun provenance.
3. **Prospective execution requirement:** use opaque session paths and public agent identifiers. Keep scenario labels,
   case records, intervention magnitudes/onset, evaluator output, and other
   controllers' results out of each fresh controller context. A scenario name in
   a directory path can leak the condition even when the JSON payload is clean.
4. **Prospective execution requirement:** retain four independently initialized LLM contexts, one per declared case,
   including unsuccessful decisions and schema corrections within their original
   episodes. Do not restart unsuccessful episodes or select the best transcript.
5. **Confirmed in the inspected collector:** privileged current-truth controls
   are separate from ordinary comparisons. Frozen recorded-event continuations
   are generated for the live LLM episodes, not the privileged reference. Its
   special diagnostic provenance remains described below.
6. **Resolved:** the design document and public diagnostic contract now state
   that pairing a later measurement with an earlier contact requires stability
   of the relevant measured component across that interval.

The remaining pre-execution gate is the actual freeze record. The owner should
preserve the prospective isolation and reporting requirements during the pilot.

## Mechanistic assessment

The contact equation has a clear operational interpretation. With issued target
`u = d_hat - b_hat` and measured residual `r = contact_time - 300`, the ordinary
measurement identifies

    u - 0.2 * r = d_true - b_true.

It does not identify the two components independently on one edge. A local scan
of both endpoint heights supplies the relative height, after which the recorded
residual determines the actuator bias for that recorded stride. A calibration
of the applicable actuator bias supplies the complementary information. The
residual-adaptive control correctly uses a single height scan and this equation;
requiring two diagnostics for a combined error would artificially weaken it.

The public scan after a completed cardinal stride contains both endpoints. It
returns observations without editing models. The common planner receives owned
model values, reliable occupancy, current XY, and goal, rather than physical
truth. Commands are compiled and preserved. A model edit has no execution effect
until an explicit replan. Contact commitments are recorded and hashed before
the physical step is evaluated. These are useful, inspectable causal boundaries.

The LLM's role is parameter/model maintenance and supervisory action selection.
The contact equation, command compiler, numerical planner, and immediate
recovery rule are supplied by the experiment. A successful pilot would not show
that the LLM learned that dynamics equation or controlled a physical body at
millisecond latency. The fixed immediate controller completes the synthetic
recovery before another LLM decision is requested.

## Issues identified and resolved before freeze

### Equivalent physical commands previously had different costs

The earlier stride cost depended on `d_hat`, while contact depended on
`u = d_hat - b_hat`. Changing both estimates by the same amount could preserve
the physical command and contact but change charged time. This could reward an
inaccurate decomposition without any change in the issued action.

The inspected source now charges

    base_duration + round(0.5 * u**2).

Both compilation and command validation use the issued target. The fixture
`test_equivalent_physical_commands_have_parameterization_invariant_cost`
checks equal physical fields, contact, outcome, and duration for different model
decompositions producing the same target. This resolves the identified
parameterization defect. The completed full-suite validation record passes.

### A failed stride could previously cause earlier batch activity to disappear

The earlier batched advance could encounter a stationary failed stride and then
attempt the next cached target, now nonadjacent to the actual position. An
exception could cause the transaction wrapper to discard the copied state,
including the already attempted action and its elapsed time.

The inspected source stops an advance batch after any stationary outcome. A
later attempt to use a misaligned cached route produces a paid idle observation
until replanning. The failed stride, its contact commitment, its receipt, and its
elapsed time are preserved. The corresponding synthetic fixture checks this
history across a failed stride and a later misaligned-route decision.

### Cancellation needed more than a one-contact check

Lowering an interior terrain cell creates opposite height errors when entering
and leaving it. With the chosen positive actuator bias, the combined case can
add errors on entry and cancel them on departure when both old estimates remain.
This behavior occurs in the main geometry, not only in an auxiliary fixture.

The inspected experiments now retain the full continuation and explicitly record
the first two errors. Their independent fixture distinguishes full correction,
old terrain only, old body only, and both old models. It therefore does not infer
correctness of both models from one accidentally correct contact.

### Gait and reference claims were narrowed appropriately

Both gaits use the same vertical speed. Their wider or narrower timing windows
therefore have an unambiguous relation to tolerated geometric residual. The
design explicitly separates a wider support margin from a changed mean height.
It also acknowledges that a fixed-cautious policy can choose a different route
from fixed-fast, and that the current-truth reference is privileged and is not a
proven performance bound.

## Controls and information fairness

The residual-adaptive rule receives a public packet and uses the public motion
equation, a paid local scan, and explicit revisions/replanning. Source inspection
found no access to hidden case fields in that ordinary decision function. Its
fixture patches the experiments module's truth accessors to reject such access.
Actual physical execution necessarily accesses the physical state separately.

The ordinary controls share the declared deadline and diagnostic, plan, and
revision budgets. An equal maximum budget does not require equal spending: a
controller that avoids an unnecessary diagnostic should retain that benefit.
The rule is a strong arithmetic comparator for this noiseless constructed task,
not a claim of optimal active sensing over all possible worlds.

Fixed-fast and fixed-cautious are full policy comparisons. They jointly expose
the cost of caution, route choice, and persistent uncorrected models. They do not
isolate the support window. The same-command synthetic gait fixture supplies
that narrower comparison.

The current-truth reference samples full current geometry and actuator state
without ordinary sensing charges. Its updates are explicitly labeled privileged
and retain revision/replan count budgets. It should appear as a reference, not
as an equally informed competitor or an oracle optimum. Small intentional timing
offsets can still lower the declared action cost while remaining within a
support window, so task time and model/prediction fidelity must be reported
separately.

## Matched replay interpretation

The implemented checkpoint rule includes every factual replan whose installed
model dependencies differ from the active owned models. It does not choose a
checkpoint by whether the subsequent result looks favorable. The five branches
are factual replan, prior terrain, prior body, prior terrain and body, and retained
installed commands. Recompiled branches use the factual gait; retained commands
can retain an older gait and are labeled accordingly. No branch receives future
diagnoses or LLM revisions.

These continuations answer a local counterfactual: what would the remaining
compiled behavior do from this common checkpoint under these model/dependency
choices? They are not fresh LLM trials and do not estimate the performance of
alternative complete adaptive policies.

Recompiling under a different model may change the XY route. Consequently these
branches measure the total effect through both command compilation and route
selection. They are not necessarily comparisons of identical next physical
edges. If a report makes the narrower claim that only a vertical command changed,
verify the XY edges actually match or use a separate fixed-XY, fixed-gait witness.
If a replan preserves the route but changes its cached targets, describe that as
recompiling contact commands rather than rerouting.

The retained-route comparison can also preserve an old gait. It should not be
presented as a pure model-update effect when that gait differs. The full sequence
of contact errors is needed because cancellation can hide an error on the first
remaining edge.

The privileged reference inserts truth diagnostics directly into state outside
ordinary action events. `frozen_route_checks` does not reconstruct those special
insertions. Apply that ordinary-event replay to LLM/ordinary episodes only unless
privileged evidence insertion is explicitly supported. Exact bridge transcript
replay and frozen counterfactual continuation should also remain separately
labeled; neither performs fresh LLM inference.

## Remaining limits and documentation qualification

**Calibration and time (qualification incorporated).** A current proprioceptive probe and a previous contact
need not concern the same actuator state. For example, a probe at the fifth
stride boundary can observe the new bias while the fourth stride's receipt
describes the old bias. The incorporated qualification has this meaning: "An independent calibration
identifies the two components for a recorded contact when it measures the same
actuator state; a scan of static endpoint heights identifies the bias that was
present during that recorded contact." Inferring persistence into the next
stride remains an assumption until observed. The source records attempt indices,
which permits this distinction. The scan-based ordinary comparator correctly
identifies the recorded stride's bias without needing to combine a newly changed
calibration with an older receipt.

**Identifiability is conditional.** A single edge provides a difference of two
unknowns. Additional traversals, loops, known heights, or independent sensing can
provide additional constraints. The two named diagnostics are not the only
conceivable route to identification. A zero contact residual does not prove
either latent model is correct.

**One world and four prospective contexts.** Four named perturbations of one
constructed geometry are illustrative intervention cases, not independent
samples from a broad terrain distribution. One fresh LLM context per case is
insufficient for stable stochastic performance estimates. Preserve this scope
even if every case succeeds or every baseline is surpassed.

**Prediction versus description.** The compiled expectation is the fixed nominal
contact time that the inverse command is meant to achieve. Optional LLM-written
next-residual predictions are a different recorded quantity. Report their
coverage and error separately; missing optional predictions are not successful
forecasts. A plausible retrospective explanation is not evidence that its stated
model caused the preceding command. The source commitments, issued commands,
version dependencies, and replay branches provide the stronger evidence.

**Ownership versus consciousness.** The self-reference structure names components
of the implemented agent. It does not establish awareness, subjective experience,
introspective access to an LLM's internal computation, or a performance benefit
from self-reference. No self-reference ablation is included here.

**Declared simplifications.** Geometry and diagnostics are exact; occupancy and
XY localization are reliable; recovery is a fixed synthetic time penalty; the
landing segment is linear; and there is no noise distribution, toe clearance,
support polygon, momentum, joint dynamics, or injury model. The numerical
millimeter and millisecond choices must not be presented as human thresholds.

**Interface boundary.** Public JSON uses an allowlist and detached model values.
The live controller protocol also prohibits reading source, private state, other
sessions, or evaluator material. The shared filesystem is not an adversarial
security sandbox. Report that boundary as experimental isolation by interface
and protocol rather than enforced process-level inaccessibility.

## Minimum reporting checklist

- Identify the frozen source/protocol record and all four fresh LLM sessions.
- Report completion, total simulated time, contact-error magnitude and direction,
  recoveries, diagnostics, model revisions, and plan installations per case.
- Report actual revised fields and the evidence available when they were revised;
  distinguish observed local heights from unobserved cells.
- Compare the ordinary adaptive rule under the same declared budgets and keep
  the privileged reference in its own category.
- Show every qualifying replay checkpoint, including null or adverse effects and
  cancellation. Use "not applicable" when no model-dependent replan occurred.
- Distinguish exact transcript replay, local frozen continuations, fixture tests,
  and fresh prospective LLM episodes.
- Report optional verbal-prediction coverage separately from command-level
  preparation. Do not infer a mechanism from rationale text alone.
- Preserve the stated limits on human relevance, sample size, transfer, compute
  measurement, and consciousness claims.

The validation and documentation qualifications have been completed. Once the
source/protocol freeze record is written, the minimal design is suitable for the
proposed prospective pilot under the stated limits.

**Independent audit disposition: accepted for freeze, before declared-case
policy execution.** This disposition records an independent source review and
inspection of validation evidence; it does not assert that the auditor executed
the tests or observed prospective pilot results.
