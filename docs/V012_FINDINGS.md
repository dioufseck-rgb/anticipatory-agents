# V0.12 findings — commitments and the future of the agent’s own work

## Finding

The shared framework can represent an agent whose present work depends on
expected external events, its own future work, and obligations created by its
previous actions. The three recorded walkthroughs show coherent uses of those
representations. This is an expressiveness result in a small fictional domain,
not a claim about productivity, reliability, proposal quality, or superiority.

The most informative behavior was an anticipatory edit. In the normal run, the
agent changed assumptions wording **before review**, because it expected the
arrival of numbers to make the original wording obsolete. It explicitly
anticipated that editing the assumptions after review would invalidate that
review. The forecast concerned the future validity of its own artifact as well
as a future event in the environment. [Normal episode, plan-003][normal]

## The recorded walkthroughs

The task was to deliver a proposal by slot 10, Friday end. Inputs were initially
expected at slot 6, Thursday morning. The reviewer offered slots 4–5,
Wednesday. Structure and assumptions could be drafted and reviewed before the
numbers existed. Each work operation consumed one actual slot. Model adoption
and replanning were separate transitions without simulated work duration.
[Domain contract][agent]

All three actors received identical initial public packets and common
organization views. They used fresh independent contexts and the same
instructions, with opaque session paths and no private scenario mapping.
Their independently chosen first actions differed, so these are not matched
counterfactual continuations. [Study mapping][study] [Actor provenance][actors]

| Walkthrough | Observed behavior | Recorded completion |
| --- | --- | --- |
| Expected sequence | Reserved review; drafted; edited assumptions to remain valid after later data; sent structure and assumptions; obtained review; integrated Thursday numbers; verified and submitted | Slot 9, Friday PM |
| Early inputs | Observed Tuesday numbers; revised the arrival model; corrected assumptions; preserved the packet deadline; integrated data after sending the packet; verified and submitted | Slot 7, Thursday PM |
| Reviewer cancelled | Observed cancellation; revised availability; obtained explicit simulated owner waiver; corrected assumptions; integrated Thursday numbers; verified and submitted with disclosure | Slot 9, Friday PM |

These completion times describe the recorded fixtures. They do not measure an
anticipatory speed advantage. [Recorded summaries and replay][validation]

## 1. Anticipation can concern the future validity of an artifact

At clock 2 in the normal run, the draft assumptions said that participant and
session totals remained pending. They would soon be peer-reviewed, yet the
numbers were expected to arrive later. The controller recognized a future
problem: the assumptions could become obsolete after receiving data, and an
edit at that point would invalidate their review coverage.

It installed `plan-003` to replace that wording with a durable statement that
the provider-sourced numbers component was authoritative. The edit completed at
slot 3. Structure version 1 and assumptions version 2 were sent by slot 4 and
reviewed at slot 5. Numbers version 1 was added at slot 7 without changing those
reviewed versions. [Normal episode: plans 002–004, artifact registry,
review-000][normal]

This is an explicit chain connecting an expected future event, a predicted
change to the agent’s own work, a dependency on version-specific evidence, and
a present action. The public rationale and execution receipt support that
interpretation. They do not reveal the LLM’s internal causal reasoning.

The live episode did not actually edit an already-reviewed component. It
anticipated and avoided that transition. Tests separately demonstrate that an
edit after review invalidates the edited component’s old coverage while
preserving the other component’s coverage. [Domain tests][tests]

## 2. New information does not erase an accepted promise

The early-input controller drafted first, then reserved review. The reservation
completed at slot 2, creating a packet promise due at slot 4. Provider numbers
also arrived at slot 2: 120 participants and 3 sessions. The controller adopted
`world-001`, changing its arrival estimate from 6 to 2 and citing the observed
receipt. The adoption preserved both the installed plan and the commitment
ledger. [Early-input episode: decision index 4 and world model history][early]

It then corrected its assumptions, which had stated that the counts were not
yet known. At slot 3, it sent the packet before integrating the available
numbers, because integration first would miss the accepted packet deadline.
The packet arrived at 4; integration completed at 5; own verification completed
at 6; submission completed at 7. [Early-input episode: plans 003–007][early]

**Early arrival did not expand peer-review scope.** The packet contained only
structure version 1 and assumptions version 2. Numbers version 1 was integrated
after dispatch. The final submission accurately disclosed that the numbers
were covered by own consistency verification and had not been part of the
peer-review packet. [Early-input episode: review-packet-000, review-000,
verification-000, submission-000][early]

The correction is therefore specific: the model and preparation schedule
changed, while the packet promise continued to constrain the next action.

## 3. A changed model does not itself change authorization

In the cancellation case, the reviewer cancelled at slot 2. The event
explicitly released the active packet promise, but the independent delivery
obligation remained active and initially still required peer review.

The controller revised the expected review window from `[4,5]` to `null`.
That revision changed its belief, not the delivery terms. It then installed
and executed a waiver request. Only the simulated owner’s acceptance at slot 3
amended the ledger. The amended obligation retained the deadline, all three
components, a current own-verification receipt, and disclosure of missing
peer review. [Cancellation episode: observation-001, world-001, plan-003,
observation-002, commitment-event-003][cancel]

The agent corrected its assumptions to reflect the accepted waiver, completed
the later data-dependent work, and submitted with an explicit statement that
no peer review occurred. The final record contains no peer-review receipt and
does not fabricate coverage. Own verification remains a separate record.
[Cancellation episode: plan-004, verification-000, submission-000][cancel]

The owner and reviewer are deterministic fixture actors. This demonstrates the
representation of an explicit accepted renegotiation; it does not establish
human negotiation skill or independent approval of the proposal.

## 4. Conditional alternatives were recorded before their triggers

Two live continuations explicitly linked back to prospective alternatives.

| Walkthrough | Earlier conditional record | Observed trigger | Linked continuation |
| --- | --- | --- | --- |
| Early inputs | `plan-001`, clock 0, `inputs_change` | `observation-001`, inputs arrived at 2 | `plan-005`, clock 4, integrate observed inputs |
| Cancellation | `plan-001`, clock 0, `reviewer_cancels` | `observation-001`, cancellation at 2 | `plan-003`, clock 2, request review waiver |

The original records predate the triggering observations. Future steps and
contingencies did not automatically execute; later replanning installed the
actual next operations. The normal run’s alternatives remained represented and
unexercised. [Conditional provenance validation][validation]

## 5. The world and self models have distinct executable effects

Each plan refers to an owned world-model version and an owned self-model
version. The self-model represents one-at-a-time work, operation duration
estimates, and the ability to draft before receiving numbers. The projection
uses these estimates alongside expected input arrival and reviewer availability.
[Domain and projection implementations][agent] [Projection module][projection]

A separate scripted exhibit holds the observed state and proposed sequence
fixed: reserve, draft, integrate, send, wait, verify, submit.

| Hypothetical estimates | Projection result |
| --- | --- |
| Inputs at 6; drafting takes 1 slot | Integration is scheduled before expected inputs, leaving prerequisite warnings |
| Inputs at 2; drafting takes 1 slot | The proposed sequence is feasible under those declared estimates |
| Inputs at 2; drafting takes 2 slots | The same sequence misses the review-packet window |

These substitutions show that the two models have distinct meanings in the
projection. They are deliberately hypothetical structural interventions, not
live controller revisions, learned estimates, or changed fixture durations.
[Model-substitution record][substitution]

**No live controller revised its self-model.** The supplied one-slot estimates
remained consistent with observed work. The live traces demonstrate explicit
future-work modeling and two world-model corrections. Successful learning or
correction of self-capacity remains untested.

## What transferred and what had to be added

The five shared files—kernel, runtime, common bridge, serialization, and common
entry point—remain byte-identical to V0.11. The new domain is selected through
a configuration and registry entry. [Source freeze][freeze]

The new meanings live in the adapter: project events, operation preconditions,
versioned artifacts, scoped review, and accepted obligations. The common
`revise_models → replan → advance` lifecycle did not need a domain-specific
branch.

The important representational additions are the **binding commitment ledger**
and **versioned artifact registry**. The current plan is only a tentative
choice; a promise created by a previous action survives a new plan. A review
receipt is evidence about particular versions, not a blanket property of the
current document.

The finite self-description owns both models as well as plans, memory,
commitments, and artifacts. This makes the environment model part of the
agent’s represented organization. It does not imply consciousness or a
predictive model of the LLM’s own internal deliberation. [Architecture][design]

## Validation and limits

The complete prelive suite passed **609 tests**, including 27 commitments-domain
tests and 6 report tests. The domain, case rules, controller protocol, and
rubric were frozen before the first live decisions. That freeze still matches.
All three common-bridge recordings replay with matching checkpoints. Across
the three recordings there are 52 accepted decisions, 25 work operations,
2 model-revision operations, no rejected decisions, and no failed work attempts.
Those are record counts, not quality measures. [Test receipt][prelive]
[Postrun validation][validation]

The report includes eight separate represented/demonstrated/not-demonstrated
checks with exact evidence references. The normal case did not need a model
correction; its correction-provenance check is therefore not demonstrated.
The cancellation case has no actual peer review; the review-scope distinction
is represented there. These are retained as differences in what each trace
shows, not collapsed into a total score. [HTML report][report]

The report’s source correspondence, HTML structure, anchors, and absence of
external resources were verified. Browser screenshot inspection was unavailable
because the installed browser launchers lacked their executable targets; no
visual-rendering validation is claimed. [Report validation][reportvalidation]

Three illustrative cases with supplied initial estimates do not establish
robustness or generality. The artifact checks do not judge prose quality,
real-world truth, staffing feasibility, or the wisdom of the workshop. Actual
work durations are fixed, inference costs are omitted, and the agent’s initial
state vocabulary is designed by us. The result supports building and inspecting
anticipatory representations in a different domain while keeping outcome
quality and causal contribution open.

[normal]: runs/v012/session-a/public/episode.json
[early]: runs/v012/session-b/public/episode.json
[cancel]: runs/v012/session-c/public/episode.json
[study]: runs/v012/study.json
[actors]: experiments/commitments_actor_provenance.json
[agent]: anticipatory_agents/commitments_agent.py
[projection]: anticipatory_agents/commitments_projection.py
[tests]: tests/test_commitments.py
[substitution]: results/commitments/model-substitution.json
[validation]: validation/v012-postrun.json
[prelive]: validation/v012-prelive-tests.json
[freeze]: experiments/commitments_freeze.json
[design]: docs/COMMITMENTS_DESIGN.md
[report]: results/commitments/index.html
[reportvalidation]: validation/v012-report-validation.json
