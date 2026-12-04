# V0.12: anticipating work, dependencies, and commitments

This domain asks whether the same model–plan–act framework can represent a
project assistant preparing a proposal. The interesting object is the relation
between a future expectation and an action now. There is no comparative
productivity claim, numerical forecast leaderboard, or evaluation of proposal
prose quality.

## The project

A proposal is due Friday. Numbers are initially expected Thursday, while a
reviewer has offered Wednesday. Structure and assumptions can be prepared
without the final numbers. The agent can reserve the review, create a partial
artifact, obtain review of specified components, integrate observed numbers,
verify the complete artifact, and submit it. A reservation creates a separate
promise to supply a packet on time.

All project actors are fictional. Reviewer receipts and the owner's response
to a review-waiver request are deterministic rules of the fixture. No email,
calendar action, real proposal submission, or independent review judgment occurs.

## What the agent owns

| Record | Meaning | How it changes |
| --- | --- | --- |
| Environment model | Expected input arrival and review availability, with notes and uncertainty | Explicit model adoption with evidence IDs |
| Self-model | Estimated operation durations, serial capacity, and ability to prepare a draft before inputs | Explicit model adoption with evidence IDs |
| Installed plan | One exact operation, tentative continuation, anticipation, contingencies, and dependencies | Explicit replanning appends a new immutable plan |
| Commitment ledger | Accepted delivery and packet obligations, their requirements, parties, deadlines, and status | Execution receipts, fulfillment, explicit release, accepted renegotiation, or a missed deadline |
| Artifact registry | Structure, assumptions, and numbers as independently versioned components | A completed work operation appends new component records |
| Review and verification receipts | Coverage of exact component versions with the authority and provenance recorded | A fixture review event or completed own-verification operation |
| Memory | Observations, decisions, and operation outcomes | Appended transitions |

The self-description is a finite ownership record. The agent owns its
environment model and its self-model, as well as its plan and obligations. The
self-model is one component of the agent; it is not the whole agent. This
implements inspectable structural self-reference without infinitely nesting
models. It does not establish consciousness or a predictive model of the
language model's internal deliberation.

## Transfer through the shared runtime

The existing `kernel.py`, `runtime.py`, `bridge.py`, `serialization.py`, and
`__main__.py` remain byte-identical to V0.11. The new registered domain supplies
the meanings of models, operations, observations, and deadlines. Its profile is
`configs/commitments.json`.

The common lifecycle remains:

1. `revise_models` adopts one or both complete model payloads.
2. `replan` installs one exact next operation and its prospective explanation.
3. `advance` executes that operation and returns observations.

Each is a separate transaction. Neither observation nor adoption silently
replaces an installed plan. Neither adoption nor replanning erases an accepted
promise. The common organization view still describes the shared components;
the domain packet additionally describes ownership of the commitment ledger and
artifact registry. The shared runtime has no commitments-specific branch.

The numerical demonstration controller is not suitable for semantic plans, so
`scripts/run_configurations.py` explicitly skips this profile. The recorded
walkthroughs instead use fresh LLM controllers through the unchanged bridge.

## Anticipation has an executable interpretation

A plan includes the future condition the controller expects, the effect on its
present choice, and an expected consequence. It also includes a bounded work
projection computed from current public observations and the owned model
versions. The projection cannot read the private case or future event schedule.

`future_steps` contain operation kinds, not fully specified future commands.
They are a tentative schedule. They do not run automatically. A future review
packet defaults to the components then projected to exist. Exact content,
disclosure, and scope must be supplied when that future operation becomes the
next installed command. Projection feasibility is conditional on those later
details; it is not a guarantee of task completion or semantic quality.

`scripts/project_commitments_examples.py` holds the public state and proposed
sequence fixed and substitutes model estimates. An earlier input estimate can
allow numbers to enter the review packet. Increasing estimated drafting time
can make that same sequence miss the review window. These are scripted
structural interventions, separate from the live LLM decisions. They do not
show that the agent learned better duration estimates or that a model revision
caused a better outcome.

## Commitments and review scope

The initial delivery obligation requires all three components, peer review of
structure and assumptions, and a current own-verification receipt. Executing a
reservation additionally accepts the obligation to supply a review packet.

A review receipt binds component names to exact versions. Later adding numbers
preserves review of unchanged structure and assumptions. The new numbers are
not thereby peer-reviewed. Editing structure invalidates its previous coverage
without invalidating unchanged assumptions. An own-verification receipt is a
separate consistency check: all components exist and numbers equal the observed
provider payload. It makes no claim about the quality or truth of the prose.

Reviewer cancellation explicitly releases an active packet promise. The
delivery obligation remains. The initial public policy permits a simulated
owner to accept an explicit waiver request after cancellation. That execution
creates an acceptance receipt and an amended ledger event. Complete contents,
own verification, deadline, and disclosure of missing peer review remain
required. A model assertion cannot create this permission.

## Time and failure

One slot is half a workday. Clock 0 is Monday morning; 4 is Wednesday morning;
6 is Thursday morning; 10 is Friday end. Work is serial, and every operation
consumes one actual slot, including waiting and a valid failed attempt.
Estimated durations affect projections only. Model adoption and planning
consume count budgets but no simulated work time. LLM inference latency is not
modeled.

Preconditions use the state at operation start. Successful effects complete at
the next slot boundary, then external events arrive. A packet completed at 4
meets its deadline; its review arrives at 5. A submission completed at 10 is
on time. A malformed or stale decision is rejected without doing work. The
bridge still records that rejection in its audit; a valid operation with unmet
prerequisites consumes a slot and records a failed attempt.

## Scope of the walkthroughs

The three cases start with identical public information. Private fixture
timelines differ only in whether inputs arrive early or the reviewer cancels.
Controllers receive opaque session directories, public packets, and the same
instructions. They do not receive the scenario mapping or implementation.
This is a research access contract, not a security sandbox.

The reporting rubric distinguishes a represented concept from a relationship
actually demonstrated in a trace. These cases mainly perturb the environment.
They can show use of a future self-capacity model without showing successful
self-model learning. Initial estimates are supplied, not discovered. Three
independent walkthroughs are not a causal comparison or a reliability study.

Historical V0.11 records are retained with the exact prior release archive.
The older conversation bridge includes the domain registry in its source
identity, so its frozen sessions should be replayed from that retained release.
Their old hashes are not rewritten to accommodate the new registration.
