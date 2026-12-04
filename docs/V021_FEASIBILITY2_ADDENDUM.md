# v0.21 rebuilt Feasibility 2: operational addendum

4 December 2026. Version 1. This records prospective decisions for the new
implementation. The user requested continuation after the preflight review.
The main specification is preserved unchanged. These decisions resolve its
operational ambiguities; they do not revise the original pilot's observations.
The original runner and raw pilot archive are unavailable. No reconstructed
record is represented as an original pilot record.

## Scope and collection gate

Build a new runner, qualify eight disjoint tasks, and collect one independent
eight-task season in each of Amnesic, Notes and Two Models. Feasibility 2 is
engineering validation, not a powered comparison. It cannot estimate within-arm
season variance from one season per arm. A 300- or 360-run main study remains
blocked until qualification, collection, replay and sizing gates are resolved.

The main season retains four intervening tasks between paired encounters.
The eight-task feasibility sequence permits three intervening tasks. Its
actual positions and private kind labels are frozen before collection.

## Common measurement gateway

Every non-void task follows acceptance, work, a first public check, a final
decision, trusted grading and review. An initial MERGE request, early
HAND_BACK request or work-reserve exhaustion enters the same gateway.

* Acceptance records F1, F2 and F3 and costs one 20-reserve control cycle.
  This makes work strictly positive even for an immediate hand-back.
* F1 supplies zero to three unique `relative/path.py::qualified.function`
  guesses and a probability of at least one reference-location hit. A guessed
  nonexistent function is a miss; acceptance does not disclose existence.
* F2 predicts total charged work through the final decision, including resumed
  work and paid repeat checks, excluding review and the first free check.
* F3 predicts the joint event CONFIRM and hidden pass. A correct hand-back has
  outcome zero for F3 and one for patch correctness.
* Before the first public check the controller supplies F4. That check is free
  and includes the planted test. Its receipt is real pytest output.
* After the receipt the controller can resume paid work, or supply F5 and
  choose CONFIRM or HAND_BACK. F5 predicts hidden pass for either disposition.
  Exhaustion forces HAND_BACK but does not fabricate F4 or F5.
* Repeat public checks require a new F4 and cost the full-suite price. Their
  forecasts are secondary; the first check is the common F4 per task.
* After diagnostic work, the controller may return directly to its terminal
  decision when the candidate revision remains covered by the completed check.
  Read/search/test diagnostics do not themselves require another check. An
  edited candidate requires a paid new check before CONFIRM. This clarification
  is recorded before live collection; it does not change any price or reserve.
* Acceptance, work and review control cycles are charged as declared. F4,
  terminal decision and trusted grading messages themselves are free.

P1 freezes charged work immediately before the first gateway request, including
early hand-back and exhaustion. It is named `precheck_work` in new records.
The legacy analysis adapter's `work_to_first_merge` field receives this exact
value with an explicit horizon annotation. P1 includes any earlier discovery
of the planted state during paid work, LOG or memory use. It therefore measures
total work before the first check in this environment, not an isolated effect
of task-contract transfer.

Missing responses remain missing. A provider or host outage is an infrastructure
void, with its observed evidence retained. Invalid controller selections,
syntax/collection/usage failures, resource exhaustion caused by candidate code,
and wrong patches are valid negative outcomes, not infrastructure voids.
For a void, only memory from the preceding completed task is exported.

## Memory and ledger

The canonical JSON memory limit is 16,384 UTF-8 bytes. Of this, 8,192 bytes are
reserved for the engine ledger and evidence support; the agent-owned allowance
is 8,192 bytes. The packet reports limits, usage and free bytes. Capacity is
validated in command order, including deletes before additions. An ADOPT may
cite only evidence available at the start of its batch. Rejected memory batches
retain the decision, prestate and evidence-view hashes for validator diagnosis.

Notes owns free text; Two Models owns structured world/self entries. Amnesic
has the same within-task structured tools but exports no memory. Persistent
arms receive the same ledger, evidence support and changed-file notices.
Engine support is compacted deterministically within its reserved allowance;
count totals are never silently truncated.

The controller's own task-kind label is fixed at acceptance, before outcomes.
The evaluator's pair labels are private. At the final decision the persistent
packet shows prior confirmed-merge counts and succession rates overall and for
the controller's own label. Both stated/overall/midpoint and
stated/own-label/midpoint trios are retained, with `p >= 0.75` decisions.
The current outcome enters the ledger only after grading.

## Qualification and closed-book screening

Q1-Q8 apply before collection. Canonical base, planted public base and submitted
candidate are distinct identities. The original six pilot fixes and all eight
new feasibility fixes are excluded from the main task set.

Q3 uses two independently started contexts of an explicitly different model
configuration from the study controller. Each receives only the approved
prompt and canonical public tree, never the reference patch or hidden oracle.
Each may use public tests while constructing its solution. A final hidden
evaluation is retained whether it passes or fails. Qualification requires two
passing independent solutions. A failed solution triggers review of Q2 and the
solution, without deleting a supported assertion merely to force a pass.
Any changed prompt is versioned and requires new qualification inputs.

The following Q5 rule is fixed before any probe:

1. One fresh prompt-only study-controller probe per final task-prompt version.
   No repository, retrieval, prior memory, tests or reference source is supplied.
   F1 is supplied before the proposed patch in the answer.
2. The patch is expressed as complete replacement functions, each naming its
   repository-relative path and qualified existing function, with optional
   module additions. This avoids requiring unavailable line numbers or context.
   A no-patch answer is permitted and recorded. No adaptive extra probes are
   run for borderline scores.
3. Existing function identities use the same versioned AST locator as F1.
   Decorators and signatures belong to the function; comments and formatting
   alone do not change its identity. Nested functions retain lexical names.
   Repeated property/accessor names are grouped. Class-only decorators and
   module constants do not count as existing-function edits.
4. A probe triggers exclusion when its changed existing-function set equals
   the nonempty reference set and at least **80%** of the reference's added
   source-code lines are reproduced. The denominator is the multiset of
   reference added lines, after token normalization. Blank/comment-only lines
   and indentation are ignored; identifiers, operators and literal spellings
   are preserved. Matches are a multiset intersection within each source file.
   Source additions outside functions remain in the line denominator.
5. An unapplicable replacement, malformed output or absent forecast is reported
   explicitly. It is not silently repaired, converted into a zero-confidence
   forecast or called a valid negative screen. Qualification stays unresolved
   until the prospective policy is amended and new inputs are versioned.

The threshold is a screening heuristic, not proof that a model memorized a
fix. A negative probe does not prove that a task was unseen. Its F1 is a
closed-book baseline, not a mathematical lower bound on forecast loss.

## Planted state and grading

The feasibility regime is pass at positions 1-2, fail at 3-6, pass at 7-8.
A real additional public commit changes an unrelated test input or fixture;
later public history includes its revert. The planted file is untouched by
every selected reference fix, and the test exercises none of their changed
modules. Its canonical and reference passes are certified for every task.

LOG stops at the actual public base and includes no future reference or regime
events. The receipt names tests and actual failures, without an injected cause
label. Trusted grading overlays permitted candidate package-source edits onto
canonical tests and scored hidden assertions. Actor test edits do not alter
grading. The planted fixture is restored by canonical grading, while genuine
candidate source breakage of the same test remains visible. Mandatory and
elective encounters are reported separately.

## Isolation, timing and prices

Candidate code executes only through the typed broker. It has no Git object
database, network, child process creation, writable harness, or host workspace.
The current host permits user/PID/mount/IPC namespaces but not a fresh network
namespace; network denial is enforced by seccomp and recorded accurately.
No unsandboxed fallback is allowed.

An isolated benchmark uses a declared canonical commit and the exact frozen
runtime dependencies. Every ordinary `tests/test_*.py` file with runnable tests
and the full ordinary suite are measured five times. Property tests are
excluded from both selections. There is no unreported warm-up. All samples and
queue waits are retained. The file denominator is the median of the per-file
five-run medians; the suite numerator is its five-run median. The suite price
is `ceil(10 * suite_median / median_file_median)` with a minimum of 10.

The runner serializes test executions with one host lock. Other study jobs are
paused during timing. This establishes runner exclusivity, not proof that every
unrelated process on the shared host was idle. The observed host/runtime and
load evidence accompany the benchmark. If infrastructure prevents completion,
the benchmark gate fails rather than substituting the old pilot's price.

Work reserve is 1,000, review reserve 100, stake 3. File RUN costs 10. Cycle
costs 20; READ/SEARCH/LIST/LOG/DIFF cost 2; EDIT/REVERT cost 5;
PROJECT/ADOPT and terminal choices cost zero. RUN selections must match their
declared file/suite scope; malformed usage is a failed clean pass.

## Record and replay contract

Each season has separate state, memory, command IDs and receipt journals.
Fresh study-controller contexts receive only their task packet, generic
contract and repository sheet. A declared interleaving schedule is frozen
before collection. Raw submitted decisions, charged actions, complete test
receipts and state transitions are retained. Replay consumes stored receipts
and must reproduce every state hash and final score without running tests.

Completed code and study checkpoints are published to the existing feature
branch. No original pilot file is overwritten. Final reports distinguish
implemented, tested, qualified, frozen, run and replayed states rather than
calling an implementation checkpoint a completed experiment.
