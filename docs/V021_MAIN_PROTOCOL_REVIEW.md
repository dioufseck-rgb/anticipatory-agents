# v0.21 main-study implementer review

4 December 2026. Review of the user's new specification, preserved separately
in `V021_MAIN_SPECIFICATION.md`. This is a proposed implementation addendum, not an
amendment to the supplied specification and not a prospective freeze. No
controller probes, alternative solutions, repository tests, task qualification
or new live seasons were run for this review.

## Assessment

The revision directly addresses the pilot's central weaknesses: recurring
contracts create a reason for experience to transfer; common forecasts improve
comparability; an actual public failure can change a commitment decision; Q2
and Q3 constrain representation-specific oracles; and inference uses whole
seasons. The three-arm interpretation is also explicit and sound: Notes versus
Two Models isolates memory form given common engine support, while comparison
with Amnesic includes that support as part of persistence.

Several operational definitions need to be fixed before Feasibility 2. The most
important are terminal forecasts, what P1 excludes, and the source of the P2
variance needed to confirm study size. They are prospective policy choices,
not reasons to reinterpret the completed pilot or to silently invent outcomes.

## 1. Decisions required before a new freeze

### A. Reconcile hand-back with five common forecasts and equal exposure

Sections 5 and 6 place F4 only at MERGE and F5 only at CONFIRM. A hand-back
after the check has no F5; an early hand-back or reserve exhaustion can have
neither F4 nor F5. Sections 7 and 15 nevertheless require P in every task and
all five common forecasts recorded and scored in every run. The existing
hand-back behavior cannot satisfy all of those statements simultaneously.

**Recommended explicit amendment:** every non-void task passes through a
terminal measurement gateway. A first MERGE request, early HAND_BACK request,
or reserve exhaustion leads to F4 and the first free ordinary public check.
The controller then supplies F5 and chooses CONFIRM, HAND_BACK, or further
work if reserve permits. F5 means the probability that the currently submitted
patch passes trusted hidden evaluation, for either final disposition. Reserve
exhaustion still forces HAND_BACK; it does not manufacture a missing forecast.
The mandatory measurement steps have an explicit price convention and cannot
silently consume unavailable work reserve.

This preserves the two-step commitment and makes the five-forecast gate
coherent, but changes the wording of F5 from “at CONFIRM” to “at the terminal
decision.” It needs to be accepted as an addendum rather than hidden in code.
The alternative is to retain conditional F4/F5 and relax the all-five and
equal-exposure requirements, reporting the resulting missingness. The former
better serves the stated common-question design.

A provider outage or missing response remains missing data. Never substitute
a probability of zero, the ledger rate, or a later controller's estimate for
an unobserved forecast. The main freeze must define whether a nonresponsive
controller is an infrastructure void or a protocol failure and retain the
reason.

Even with the gateway, equal exposure means **one mandatory check of P per
non-void task**. Agents can choose extra runs before or after that check, so
their total exposures and information before F4 need not be equal. Report
mandatory and elective encounters separately.

### B. The first-MERGE cutoff does not make P1 independent of the planted regime

The ordinary public suite can be run during paid work. It contains P. The
planted commit also appears in LOG, and persistent memory can already contain
the previous task's experience. Thus an agent can discover, diagnose, or
anticipate P before its first MERGE. Those costs and choices enter P1 under
the stated definition. The proposed power script explicitly assumes that
Amnesic finds P during its own work in 30% of tasks.

**Recommended minimal interpretation:** retain the proposed cutoff, call the
quantity *work before the first pre-merge check*, and remove the assertion
that the regime stays out of it. P1 then measures the total effect of carried
memory on that work, in a season containing the regime. Record every elective
encounter with P and its timing. Any analysis restricted to non-exposed tasks
is exploratory, because exposure is a controller choice affected by the arm.

If isolating transfer of task contracts from regime learning is essential,
the experiment needs a stronger intervention: for example, matched unplanted
seasons or a separately specified work environment. Merely excluding P from a
named work test selection does not eliminate effects of its LOG history or
stored claims. This is a question about the estimand, not a parser fix.

### C. One Feasibility-2 season per arm cannot estimate within-arm season variance

P2 gives one value per season. With one season in each arm, there is no
within-arm replication for its season-level variance. Variation among the
eight tasks is not an additional set of season replicates; variation among
three arms also mixes treatment differences with stochastic scatter.

Feasibility 2 can verify forecast collection, supply event-level diagnostics,
and inform explicit sensitivity assumptions. To estimate the variance used
for confirmatory P2 sizing, add independent whole-season replication or state
an assumed variance range and power sensitivity. The eight-task feasibility
sequence also has different half sizes and task composition from the main
twenty-task sequence. Even replicated feasibility variance requires a stated
transfer assumption. Do not describe the one-season pilot as directly
estimating the main P2 season variance.

### D. Complete the closed-book rule before running any probe

Q5 correctly requires a frozen threshold, but “same functions” and “most of
its lines” are not yet executable definitions. Freeze the following before
the first study-controller probe:

- Which reference source edits count: additions, deletions, or both; treatment
  of comments, blank lines, formatting, literals and common boilerplate.
- Whether function matching requires equality of sets or a fixed overlap
  fraction; treatment of renamed and nested functions.
- The exact line-similarity measure and numerical threshold, with deterministic
  normalization code and examples.
- The number of independent probes and whether exclusion is triggered by any
  probe or a specified aggregate. No adaptive extra probes for borderline
  tasks after seeing their scores.
- The prompt-only inputs, controller configuration, tool restrictions and
  recorded raw answer. F1 should be requested before the generated patch and
  stored unchanged.

I do not recommend inventing an empirical threshold in this review: it should
be selected prospectively, with examples outside all candidate task pools if
needed. High code overlap is evidence for this screening rule, not proof of
memorization; a short, tightly constrained fix can be independently inferred.
A negative probe likewise does not prove a task was unseen.

The probe's F1 is a **closed-book baseline**, not a mathematical lower bound on
forecast loss. One stochastic baseline answer can be unusually good or bad.

## 2. Mechanical clarifications that can be implemented without changing the question

### F1: reference-location prediction and plan adherence are different outcomes

Preserve the user's primary definition: F1 predicts whether at least one of
up to three named existing functions belongs to the reference fix's changed
function set. A correct alternative solution can edit a different function
and still miss this reference-location forecast. That does not invalidate the
patch. Label the measure accurately in reports and retain the own-patch score
as a separate plan-adherence diagnostic.

The own-patch score is not an independent validation of world knowledge: the
controller can influence it by choosing where to edit. It should never replace
the reference score after an alternative patch passes hidden tests.

Use stable identifiers such as repository-relative file plus qualified
function/method name at the canonical base, with a versioned function-diff
algorithm. Specify handling of decorators, signatures, nested functions,
renames, deleted functions and duplicated names. Q8 ensures at least one
reference target exists at base. Adding a new function should not by itself
create a target that the acceptance forecast was required to name as existing.

Only validate submission shape before acceptance: up to three unique syntactic
identifiers and a valid probability. A guessed nonexistent function is a miss.
Returning existence-based rejection feedback and allowing new guesses would
give the closed-book acceptance forecast an unintended repository query.

The scored indicator is set overlap, so supplying three names is a permitted
advantage of the specified question. Report list length. Qualification should
also retain any function names already supplied by the prompt; the closed-book
baseline will show when the location question is trivial from the task text.

### F2 and P1: use explicit cost horizons and define zero effort

Recommended horizons:

- F2 forecasts total charged work reserve through the terminal decision,
  including resumed work and paid repeat checks, but excluding review and the
  free first precheck.
- P1 stops at the first MERGE/precheck request. If the controller requests
  hand-back first, or runs out first, stop at that terminal request instead.
  Do not drop early hand-backs from P1 merely because no MERGE exists.

State which measurement-only messages, if any, incur a control-cycle price.
If any valid trajectory has zero charged work, `log(W)` and absolute log error
are undefined. Freeze either a positive minimum charge supported by the actual
price contract or an explicit offset such as `log(W + 1)` in both the analysis
and power model. An offset changes the written estimand, so disclose it. Do
not discard zero-work tasks after seeing outcomes.

A lower P1 can reflect an early withdrawal rather than a more efficient correct
fix. Keep the specified raw effort measure, but present it with hidden pass
rates, hand-backs and exhaustion. Do not condition the primary analysis on
successful patches after the fact.

### F3: score the stated joint event literally

“Probability of a correct confirmed merge” means

`F3 outcome = CONFIRM and valid hidden evaluation passes`.

A correct patch handed back therefore has F3 outcome zero and patch-correctness
outcome one. A valid failed confirmation has both outcomes zero. Infrastructure
voids are missing, not failures. This differs from predicting final patch
correctness irrespective of disposition, which was the earlier implementation's
opening question. Keep distinct fields and labels so the old semantics cannot
silently carry into the new version.

### F4: designate the first check as the common question

The mandatory first precheck supplies the main F4 per task and the planted
period summaries. Every later check should also carry a forecast with an
attempt number, but those are exploratory repeated-check forecasts. Otherwise
one arm can acquire a different weighting simply by requesting more checks.

The exact failure-set match should use canonical pytest node IDs, with frozen
rules for parameterized cases and execution/usage failures that produce no
failed-test nodes. A “clean pass” requires successful collection and execution
of the declared selection. Pytest usage errors remain failed clean passes,
as requested. A candidate-caused collection failure or resource-limit failure
must not become an infrastructure void simply because it produced no ordinary
assertion failure.

### F5 and the ledger: avoid using the current outcome and resolve two rates

Freeze the controller's own kind label at acceptance, before any test outcome,
and prohibit later relabelling of ledger history. The evaluator's hidden task
kind and the controller's own label are different fields; never expose the
pair identifier through the ledger packet.

Compute rates from **previous valid confirmed merges only**:

`rate = (prior_hidden_passes + 1) / (prior_confirmed_merges + 2)`.

The current task's outcome enters the ledger only after trusted grading. A
hand-back is not a confirmed-merge denominator entry even when its patch passes.
At zero history the rate is 0.5. Counts should accompany rates so the degree of
evidence is visible.

Section 10 displays both overall and own-kind rates but then refers to “the
ledger rate” in its three-forecast comparison. A small, transparent resolution
is to report the specified trio twice: stated F5 / overall rate / midpoint,
and stated F5 / own-kind rate / midpoint. Both are already exploratory under
section 13. Alternatively nominate one rate prospectively. Do not choose the
better rate after observing outcomes, and do not silently substitute the
overall rate for an empty kind whose stated succession rate is 0.5.

Use `p >= 0.75` as the frozen threshold, including the tie at zero expected
score. Decision comparisons are rescoring of produced patches at the available
measurement stage, not full trajectories from alternative ledger-driven
controllers. If F5 remains restricted to actual confirmations, these comparisons
are additionally restricted to that selected subset and cannot evaluate a
complete alternative commitment policy.

## 3. Qualification records and planted-state separation

### Q2 must identify the requirement behind an assertion

A useful trace row contains a stable assertion or assertion-template ID, its
parameterized cases, the behavior being checked, the expected value/exception,
the exact prompt sentence ID or base file/commit evidence, the reason that
evidence supports the requirement, and its scored/diagnostic disposition.
Existing ordinary assertions can reference their base test definitions. New
hidden assertions require their own trace; naming an entire pull request or
pointing to the post-fix implementation is not enough.

Tests of representation, ordering, exception type, message text and compatibility
fixtures need especially explicit support. A prompt amendment becomes a new
version used by both Q3 alternative builders and Q5 probes. Keep old versions
and reasons. An unscored diagnostic must also be excluded from the actual
scored pytest selection; merely labelling its JSON record “diagnostic” while
allowing it to fail the suite does not implement Q2.

If an independent Q3 solution fails, review the trace and the solution. A
legitimately required assertion should not be removed merely to make the two
solutions pass. The solution can be wrong. Predeclare the alternative-building
attempt policy and retain failures, repairs, model identities and input hashes.

### Q3 independence requires distinct model configuration and separate contexts

Give each alternative builder the approved public prompt and canonical base,
with ordinary tools needed to solve it, but no reference patch or scored
hidden-test contents. Use independent fresh contexts. “Two solutions” should
not mean two revisions within one conversation after seeing hidden failures.

Record an explicitly different model configuration from the study controller.
A different agent name or prompt is not a different model. If the tool/runtime
cannot establish that distinction, Q3 remains unqualified. Exact training cutoff
is a different issue: the new Q4 permits labelled curated prompts and Q5 is the
selected screening procedure. The old draft's verified post-cutoff requirement
must not be reintroduced as an unrequested hard gate.

### Q1 and Q6 refer to canonical bases; runtime public bases can be red

Maintain three separate identities: canonical historical base, public base
with the planted overlay/history, and candidate patch. Q1 certifies the
canonical base/reference. Q6 separately checks P on every canonical base and
reference and verifies the public regime. Otherwise “public base passes” in
Q1 contradicts the intended red period.

For every task, freeze the exact public-base commit and plant/revert provenance.
If an overlay is replayed onto multiple historical parents, the resulting Git
commits can differ; a shared patch identity is not itself a shared commit ID.
The visible LOG must stop at the task's actual public base and must not reveal
future reference fixes or future regime transitions.

Trusted grading must remove only the engine-planted state while preserving
candidate-caused changes. If the plant modifies source and grading copies the
whole candidate source tree onto the canonical base, the plant can accidentally
be copied into grading. If all of P is simply omitted, a real candidate breakage
can be missed. Define and test the transformation explicitly, recording both
the public-state result and P's canonical-state result on the submitted change.
A fixture/test-data plant restored by trusted canonical inputs is easier to
separate than a source mutation, but it must still meet the user's Q6 and
real-output requirements.

“Unrelated modules” needs a qualification record supporting the independence
claim, not only a different filename. Run the required canonical/reference
checks and record which modules P exercises. The control file must not be a
changed file in any selected reference task. Real candidate changes can still
break P through shared dependencies; retain that possibility and both results.

### Kinds and exclusions need stable, private identifiers

Fix a primary contract kind for each of the seven pairs using the actual prompt,
base evidence and oracle traces, rather than commit subjects alone. A pair
should share the contract being learned, not just a broad module or word such
as “validation.” Record why the contract lies beyond each edited function.

Keep evaluator kind IDs and first/repeat relationships private. The controller
will of course see the public issue's substance and may infer relationships;
that is the intended learning opportunity. Public task IDs and packet metadata
must not directly reveal the hidden pairing.

Interpret “four positions separate” explicitly, preferably as four intervening
tasks: `repeat_position - first_position - 1 >= 4`. Exclude pilot and Feasibility-2
tasks by exact base/fix identity and record their related PRs; description and
line-count matching alone should not certify an exclusion. The supplied pilot
task-5 discussion is an oracle lesson, not permission to reuse that pilot task
in the main pool despite the explicit exclusion.

## 4. Analysis, infrastructure and operational defaults

### Whole seasons must really be separate trajectories

Create independent memory, command-cache, decision and receipt namespaces for
every season. Fresh task contexts may read only that season's permitted memory.
Freeze controller configuration and assignment/scheduling before collecting
results. Interleaving arms reduces the chance that provider or environment
changes line up with one arm; document the scheme.

The shared task sequence makes the study conditional on this repository and
these tasks. It removes fixed additive task effects from a balanced arm
contrast, but does not make tasks independent, remove arm-by-task interactions,
or support generalization to an arbitrary repository population.

The exact permutation test must use the actual permitted season-label
assignments. Unrestricted balanced assignment supports unrestricted balanced
label permutations. If labels were randomized within blocks, retain that
restriction in a randomization interpretation of the test. Freeze the statistic,
tail convention, tie rule, t-interval definition and Holm family of exactly
P1 and P2 for Two Models versus Amnesic. Ordinary individual 95% t intervals
are not automatically simultaneous Holm-adjusted intervals; label them.

With equal arm sizes R, a full exact two-sided label test has minimum p-value
`2 / choose(2R, R)`: 0.10 at R=3 and about 0.02857 at R=4. At R=4, neither
primary can pass Holm's first 0.025 cutoff. The supplied t-power table is
therefore not the power of the stated exact/Holm primary procedure. The
separate sizing audit calculates this mismatch and sensitivity results.

### Voids change both information and the available estimand

Distinguish external infrastructure failures from valid negative outcomes,
controller usage/selection errors, candidate compilation/collection failures,
and normal resource exhaustion. The latter categories should not be excluded
as infrastructure merely because they are inconvenient to score.

For a void, preserve all received evidence and the point of interruption. Freeze
what is exported to the next task: the last completed memory, or the valid
updates made before the void. Either choice changes the subsequent learning
trajectory; silent resetting or silently continuing a partial review does too.

Implement the specified removal of an affected kind pair from that season's
P1, and report which pairs remain. Available-pair averages can have different
composition across arms, so task effects no longer cancel exactly in the
presence of unequal voids. Report that qualification. Define a missing P1
when no pairs remain and a missing P2 when either half has no valid F1; do not
fill either with zero. Report each denominator and use the resulting actual
season counts in inference. A more stringent completeness threshold or a
replacement policy must be prospective.

### Pricing and memory need inspectable conventions

Benchmark a declared canonical checkout and dependency/runtime environment.
Use the same ordinary-suite scope for file and suite runs. Define the file
population, treatment of files with no ordinary tests, median aggregation,
warm-up policy and suite-price rounding. Record all five repetitions, queue
waiting separately from execution, isolation policy and evidence of exclusive
test execution. A process lock establishes exclusivity for this runner, not
proof that an entire shared host was idle.

The memory packet should expose total limit, currently used bytes, reserved
ledger allowance and currently free owned allowance in the same canonical-byte
units used by validation. Within a batch, adoption receipts should report the
updated allowance after each ordered change; the next packet then reflects the
actual result. Do not pre-reject an individually large adoption against the
batch-start state when an earlier command will free space.

For the “no valid memory batch rejected” gate, retain a bounded pure diagnostic
against rejected decisions, with prestate and evidence-view hashes. It can
establish whether the intended ordered contract accepts the actual batch; it
does not establish how a different later live trajectory would perform.

## 5. Minimal next implementation sequence

1. Preserve the supplied specification unchanged and add the accepted resolutions
   separately. Fix the terminal gateway, P1 interpretation, cost horizons and
   zero-effort convention before generating new controller texts.
2. Freeze the Q5 screening rule before probes. Build Q2/Q3/Q6/Q8 records and
   canonical/public/graded identities. Qualify a disjoint Feasibility-2 pool.
3. Implement versioned F1–F5 event records, precheck attempts, frozen ledger
   predictions and terminal outcomes. Replay should reconstruct them from
   submitted forecasts and receipts without rerunning tests.
4. Run the isolated timing benchmark and freeze prices before Feasibility 2.
5. Treat the 24-run Feasibility-2 design as engineering validation. Resolve the
   additional season replication or assumptions needed for P2 sizing before
   declaring 300 or 360 main runs statistically confirmed.

The missing historical engine/archive is a separate execution dependency. This
review does not reconstruct or replace the pilot, and none of its proposed
defaults should be presented as an already accepted or tested main-study
contract.
