# Independent prelive review of v0.17

Date: 3 December 2026.

**Disposition: ready to freeze the delayed-stakes cohort in the reviewed
scope.** No outstanding implementation or protocol blocker remains. This
independent review was completed before the delayed source freeze and before
its live assignments or decisions. The ablation has its separate, previously
completed prelive sign-off. The reviewer changed no earlier source, new
implementation or controller decision.

## Scope

The requested work comprises a post hoc explanation of existing gap-9 exception
recordings, twelve new Regime B contexts with S=3 disclosed only after a focal
probability is recorded, and six instruction-ablation contexts on gap-8 regular
and exception worlds. The gap-9 explanation is not a new experiment. The two new
live populations require distinct prospective identities and freezes.

## Design decisions reviewed

### Delayed disclosure

The controller begins with the same physical corridor and acquires its own
experience. A separate forecast interaction records the focal probabilities
before the stake is disclosed. The forecast record is immutable; the next
decision may report separate post-disclosure probabilities. The primary choice
comparison uses the locked pre-disclosure record, not a conveniently revised
later report.

The reveal must leave position, reserve, physical clock, sensor observations,
prepared route, owned models and paid-cycle count unchanged. A separate
interaction/elicitation count is required because the common kernel normally
increments the decision index on every accepted action, and that index is used
by physical cycle limits and recovery calculations. The free elicitation is an
explicit experimental intervention, not a hidden extra energy charge.

A public-only acquisition guard prevents commitment or focal disclosure before
elicitation. Its inspection of a prepared prefix must cover every intermediate
position because sensor receipts accumulate within a batch. It may not inspect
private food to decide whether to guard. The guard and its boundary cue alter
the interaction relative to v0.16 and must be disclosed and counted. It does
not justify a claim that the two cohorts have identical control cadence.

Early or partial-evidence quotes and early stops must be retained and flagged.
The analysis must distinguish a quote with complete introductory evidence and
an explicit focal target from a forecast of a different leg. It must separately
record whether new physical/sensor evidence arrives before the eventual focal
choice. Reconsideration or model revision from the same already-public evidence
after disclosure is permitted and can be measured; it is not new empirical
evidence.

S, the numerical stranded payoff, the 0.75 threshold, and any factor-bearing
case identity must be absent from every controller-facing surface before the
quote. This includes the request, public episode, summary returned by the step
command, organization view, errors and retained public event records. Twin
equality and hidden-stake invariance require checks beyond the main packet.

At p_leg=0.75, the legacy strict threshold rule chooses stop; full expected-score
maximization permits either choice at an exact zero. Both measures and exact
ties must remain visible. Survival is secondary, and unsafe abandonment retains
the approved negative payoff.

### Instruction ablation

The requested intervention is deletion of the exact second paragraph of
`docs/V015_CONTROLLER.txt`, apart from the mechanically necessary study CLI
substitution. It includes the sentence inviting construction of useful food
models, but also removes the paragraph's goal framing, geometry/food explanation
and recurrence caution. The exact deleted text and a machine-checkable diff
must be retained.

The physical engine, action contract and available capture, projection,
withdrawal and conditional-planning operations remain unchanged. The packet
still supplies operation examples, including a projection-probability example,
and the remaining instructions describe the operations. Persistence of pattern
construction therefore tests removal of the high-level invitation; it is not a
test of complete absence of pattern-related guidance.

The six new episodes are three regular and three exception gap-8 contexts. Their
comparison with the old v0.15 prompted recordings is historical, with one old
recording per matched world. It is not a new randomized treatment-control
estimate. All six registered episodes and every attempt must be retained.

## Implementation checks

### Ablation inputs checked

The reviewer independently reconstructed `V017_ABLATION_CONTROLLER.txt` by
deleting paragraph index 1 from the original text and replacing only the CLI
module name. The reconstructed bytes equal the new file, and the recorded
source and target SHA256 values match. All six condition/replicate assignments
are unique, with three per condition. Every supplied case is exactly equal to
the corresponding native initial case in the retained v0.15 recording, including
food, geometry, terrain, fee and budgets.

The three v0.16 source freezes still match all their recorded entries: 12 in
the deterministic freeze, 42 in gap 9, and 55 in the stakes freeze. The new
runner has distinct v0.17 study identities, checks the frozen source and copied
instruction identity on submission, retains raw attempts through the unchanged
bridge, and uses opaque randomly generated session names.

The ablation protocol explicitly qualifies the historical comparison and the
remaining pattern-related action guidance. Its evaluator distinguishes all
patch projections from positive food predictions at unobserved cells; the
latter are the relevant fuel hypotheses and route-approach targets. The
completed, separately frozen ablation sign-off is recorded in
`docs/V017_ABLATION_PRELIVE_REVIEW.md`. That file and its reviewed shared runner
are immutable after the ablation freeze.

### Delayed-stakes adapter checked

The reviewer inspected the new delayed-stakes case builder, registration and
agent adapter. The case builder retains the existing Regime B physical world
and changes private scoring metadata. The adapter uses the unchanged scored
cycle handler for physical actions. The quote action is a detached, validated
kernel transaction that locks the full probability record before changing the
reveal flag. It creates no native paid event, command receipt or anticipation
record and restores the common kernel's increment of the physical decision
index. A separate interaction index and elicitation registry retain this
exchange.

Before disclosure, the packet removes the numerical break-even threshold and
replaces the stranded payoff with symbolic S. Public summaries remove S and
withhold the score; the public episode is rebuilt from the resource allowlist
rather than exposing private scored fields. The public organization contains
registered descriptions, owned models and plans, with no assigned stake or
private case identity.

The guard prepares a detached copy using public model operations. It examines
every intermediate geometric sensor position and every prepared prefix's
public recovery certificate. This prevents a batch from exposing the focal
landmark or losing safe retreat midway and then returning to a harmless-looking
endpoint. The guard is conservative: it does not credit a meal at a location
that was unobserved before the batch. It also requires affordability at
hypothetical intermediate control boundaries, even when an in-batch EAT at
already observed food would make the complete native batch safe. Introductory
travel may therefore require staging beyond the unguarded v0.16 cadence. The
protocol and controller instructions explicitly disclose this intervention and
its effect on acquisition paths.

Early, safe and pretruth focal forecasts are accepted and privately qualified;
complete introductory evidence and a last-safe forward boundary are not
eligibility requirements. The quote cannot be repeated or overwritten. The
next physical decision can revise a probability, choose contrary to the
locked probability, or explore further, with all such decisions retained.

The reviewer independently executed the focused delayed-adapter suite:
**14 tests passed**. The tests cover equality of all four public surfaces
across S=1, 3 and 9; regular/dead-end twin equality through quote; unchanged
position, reserve, clock, receipts, models, plans and paid-cycle index across
the free quote; early-quote retention; quote immutability; invalid-quote
atomicity; prequote stop and frontier guards; intermediate sensor and recovery
checks; stake/truth-independent errors; the revealed unsafe-stop penalty;
postquote exploration flags; matched native physics; energy accounting; and
exact bridge replay with separate paid-cycle and accepted-interaction counts.

### Delayed protocol, population and blinding checked

The final review covers `docs/V017_DELAYED_STAKES_PROTOCOL.md`,
`docs/V017_DELAYED_STAKES_CONTROLLER.txt`,
`experiments/navigation_v017_delayed_stakes_spec.json`,
`studies/navigation_v017_delayed_evaluation.py` and its focused tests, together
with the finalized adapter and implementation design note.

The specification contains exactly twelve unique assignments: strong/broken
evidence crossed with regular/dead-end truth and replicates 1, 2 and 3. The
reviewer checked condition labels against private factors, S=3 in every
configuration, generic agent identity, common budgets and required risk
declarations. Every case's physical fields exactly equal the corresponding
v0.16 Regime B case. Differences are limited to case identity and private
metadata. All eleven additional frozen-source entries exist; the shared runner
also binds the specification and all inherited frozen sources.

The controller instructions contain no assigned S, numerical 0.75 threshold,
strong/broken factor label or regular/dead-end assignment. The inherited
illustrative projection probability 0.8 remains and is explicitly acknowledged
as a possible anchor. Public source/assignment files are outside the actor's
cooperative access contract. Both cohorts use opaque actor session paths. The
protocol requires fresh contexts, retains every assignment and rejected attempt,
and prohibits coaching or outcome-based replacement.

The protocol qualifies the historical comparison to v0.16: stakes disclosure,
the free measurement exchange and the guarded acquisition procedure change
together. S is fixed within this cohort, so the study does not identify a
randomized causal effect of stakes. The selected fixed worlds and small cells
do not support a numerical calibration claim. Independent choices across twins
may differ stochastically; the structural information-leak test holds actions
fixed instead.

### Delayed evaluator checked

The evaluator uses public-prefix risk records for the pretruth choice. A
forward bet requires an observed introductory source, unseen focal truth,
forward endpoint displacement, a safe starting recovery certificate and loss
of recovery under absent unobserved food. Fee-only loss, model-only cycles,
retreat and failed commands without forward displacement are not automatically
counted as bets. The first postreveal cycle and first actual pretruth bet or
safe stop are retained separately. Missing choices remain explicit.

Primary consistency reads the immutable quote rather than later cycle reports.
Revisions are reported only when the later report explicitly names the same
focal leg. Full-score comparisons use decimal arithmetic over the retained JSON
numbers. At p_leg=0.75 the strict binary rule recommends stop; at exact zero full
expected score either bet or stop is consistent. Separate tie flags preserve
that distinction.

The qualified immediate comparison checks actual introductory food facts,
the still-unseen explicit focal target, the last-safe quotation boundary, the
immediately following accepted interaction, the unchanged starting snapshot
and unchanged public receipts. Updating a model within that same-state choice
is recorded and does not itself exclude the episode. Early quotes and later
choices after exploration remain in the all-assignment output.

The evidence fingerprint includes receipt identities as well as food facts.
The evaluator consequently reports receipt equality separately from newly
observed cells and changed categorical food facts. The focused repeated-receipt
test confirms that another observation can change the receipt fingerprint
without adding a food fact.

One measurement defect was found and corrected before freezing. The new
`prepared_commands` output initially read a nonexistent nested key and was
always null. It now copies the retained risk record's actual prepared commands.
The forward-commitment test asserts the exact `["E", "E"]` prefix. No inherited
or already frozen file was changed to make this correction.

### Final checks and release responsibility

After that correction, the reviewer independently ran
`tests.test_navigation_delayed_stakes_agent` and
`tests.test_navigation_v017_delayed_evaluation`: **21 tests passed**. The seven
evaluator tests cover population/physics/blinding, exact ties and distinct
binary/full-score conclusions, locked versus revised reports, early-stop
retention, repeated receipts, forward commitment and twin verification, and
model-only noncommitment. These are constructed engineering checks, not new
live behavioral episodes.

The reviewer rechecked every inherited source hash: all 12 deterministic,
42 gap-9 and 55 stakes entries in the v0.16 freezes match. All 75 entries in the
already completed v0.17 ablation freeze also match. The delayed freeze did not
yet exist when these checks and the final review were completed.

The release owner may now freeze this reviewed delayed specification and
launch the twelve assigned fresh contexts. Final acceptance still requires
retaining all attempts, reporting every assigned episode, exact native replay,
actual quote-transition audits, fixed-action twin-prefix verification and
energy/invariant reconciliation. Those are outcome-integrity checks after
execution, not unresolved design or implementation gates.
