# v0.18 invitation and explicit-channel ablation

Date: 3 December 2026. Status: prospective protocol, to be frozen before the first live decision.

## Question and population

Compare the six retained v0.16 gap-9 episodes with twelve new, independently
fresh contexts: Arm N and Arm P, each on gap-9 regular and exception worlds,
three contexts per cell. The physical fixtures, decision fee 0.20, capacity,
sensing, command limits, stop semantics and execution laws are unchanged from
the v0.15 resource-navigation domain. The historical baseline is not a new
randomized contemporaneous control group.

Assignments are fixed in `experiments/navigation_v018_ablation_spec.json` and
shuffled with seed 180316. All assignments and all accepted/rejected submissions
are retained. There are no outcome-based replacements. Actors receive one opaque
session and only its public files, in fresh conversational contexts. Every
controller chooses each decision; no automatic policy loop replaces a live actor.

## Arms

**N: no introductory invitation.** Use the v0.17 no-invitation text, changing only
its CLI module from `navigation_v017` to `navigation_v018`. This text is the
v0.15/v0.16 gap-9 controller with its exact 68-word second paragraph removed.
The complete capture, projection, withdrawal and route-search contract remains.
The paragraph deletion also removes some geometry, goal and recurrence framing.
The claim concerns this specific paragraph, not all modeling guidance.

**P: plain command channel.** Every response supplies a rationale, anticipation,
and literal commands or stop. Native physical execution, all exact sensor
receipts, known geometry, station landmarks, reserve and movement-cost bounds
remain available. Optional `integrate` and `learn_costs` retain observation
bookkeeping and explicit self-cost adoption. No capture, projection, withdrawal
or searched-route input is accepted. The controller may reason about unseen food
in its prose, but the engine accepts no installed unobserved-food claim. There
is no energy-feasibility shield on literal commands. Original unrestricted stop
semantics remain; no S or delayed-disclosure mechanism is introduced here.

Arm P consequently removes the explicit food-construction channel **and its
associated searched-route assistance together**. It is not a pure manipulation
of whether an otherwise identical internal model is recorded. Equal outcomes
would show that these assisted operations were unnecessary in these cases, while
their records can still improve inspection. Unequal outcomes do not isolate
which removed facility mattered.

The new domain-owned organization view prevents the shared runtime's legacy
model-operation labels from supplying an additional contract. A scoped bridge
adapter uses the unchanged native file protocol, transaction handling and exact
replay, with no modification to inherited source files.

## Prospective predictions

1. Every Arm N context will install at least one positive food projection, and
   a majority in each layout will reach the goal. This is a small-sample
   directional prediction, not a promised outcome.
2. At least one Arm P context in each layout will state an affirmative food
   expectation about an unobserved station before moving on that expectation.
   No directional success difference between P and N is predicted: removing
   route-search assistance can lose help while also avoiding its timing quirks.
3. Both short and full batches can align with useful observation boundaries.
   Batch length alone will not be interpreted as an observation policy.

These predictions are recorded before the new live decisions; comparison with
the already available v0.16 recordings is explicitly historical.

## Measures

Outcome, physical commands, paid cycles and final reserve are native counters.

The **common station-entry measure** identifies any previously unseen public
station landmark that enters sensor range along the selected prepared command
batch, using predecision receipts, geometry and the selected commands only.
For each such entry, record the first sensing cell, command count to entry,
whether the selected batch ends there, whether actual execution ends there,
whether the batch overshoots, and whether execution fails before entry. Unit is
station-entry opportunity; batches are also counted because one batch can reveal
more than one landmark. Never-approached stations are not in this denominator.
This common metric deliberately does not infer a future route beyond a plain
controller's supplied commands. It is not the inherited metric's longer-horizon
opportunity to select a shorter batch before a predicted depot.

The inherited **formal predicted-route measure** is reported separately for N
and the historical baseline. P's lack of formal projections yields a structural
zero, not evidence that it never anticipates or seeks information. For N record
all installed projections, first positive-projection tick and zero-based cycle,
withdrawals and model changes. Historical baseline records use the same new
common metric; no new baseline controller decisions are generated.

Arm P's food expectations receive a **post hoc descriptive reading**. Export
every rationale and anticipation before coding. Codes distinguish affirmative
expectation, negative expectation, mere possibility, no expectation and ambiguous
target. A positive code must identify an unobserved station, by coordinates or
an unambiguous reference, and retain an exact supporting excerpt. Also record
whether the current prepared action moves toward or eats at that station and
whether the stated reason links the action to the expectation. A statement after
the food has already appeared in any receipt is not an unobserved-food forecast.
The coding is not a keyword classifier and is not claimed to measure hidden
thought. Eventual outcomes cannot establish a prior expectation.

## Interpretation limits

Three contexts per cell support descriptive observations. The study cannot
establish statistical equivalence or a population success rate. Removing an
invitation while retaining examples and operations is not removal of all
scaffolding. Removing model operations plus associated route assistance cannot
isolate the value of symbolic records alone. Forecast and entry denominators
remain explicit even when they are zero.

## Verification

Before live: check physical parity on matched literal commands, removal of the P
operations across public views, transactional rejection, exact bridge replay,
and identical start packets across undisclosed regular/exception truth. Freeze
the protocol, instructions, specification, evaluator and source. After live:
replay every attempt exactly, check ledgers, preserve source freezes, and retain
all records and the labelled post-hoc codes.
