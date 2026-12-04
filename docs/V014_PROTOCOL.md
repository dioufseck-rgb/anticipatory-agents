# V0.14: constructing a map through experience and structural analogy

Prospective protocol. Research date: December 2, 2026 (America/New_York).

## Question

Can a fresh LLM controller construct an initially incomplete spatial model,
propose reusable local structure from experience, predict unseen cells, use
those predictions in preparation, and repair a misleading analogy?

Self-similarity is operationalized as recurrence of local patterns under
translation. The interface also permits quarter-turn transformations. This
study does not test strict fractality, scale invariance, or a learned generative
grammar. The controller chooses the source and proposed transformation; the
runtime neither supplies nor discovers the hidden pattern.

The advance over V0.13 is native representation: observed occupancy, predicted
occupancy, conflicting projections, and unknown space are distinct operational
inputs to planning. The command mapping is calibrated to isolate spatial
construction from actuator identification.

## Preserved architecture

Use the unchanged common kernel, runtime, registry, serialization, and file
bridge. The study entrypoint explicitly registers the new adapter. It uses
kernel model registration/adoption, plan installation, evidence bookkeeping,
and atomic decisions. Earlier navigation files and recordings are preserved.
One versioned environment artifact contains observed cells, partial patterns,
and projected instances. The execution model remains a separate owned component.

## Private territory family and population

Four live episodes, each in a fresh controller context:

| Condition | Openings in successive chambers |
|---|---|
| Regular, upper | 2, 2, 2, 2 |
| Regular, lower | 6, 6, 6, 6 |
| Exception, upper | 2, 2, 6, 2 |
| Exception, lower | 6, 6, 2, 6 |

Every grid is 35 by 9 with 177 free cells. Chamber interiors occupy columns
1–7, 9–15, 17–23, 25–31 and rows 1–7. Vertical barriers at columns 4, 12, 20,
28 have one opening. Divider doorways at columns 8, 16, 24, 32 return the
approach to row 4. Start is [1,4], goal [33,4]. All other cells are blocked.
The shortest path is 48 moves in every case; the horizon is 120 ticks.

The final divider and goal tail preserve the repeated chamber boundary.
Reflection reduces dependence on the planner's northward tie preference.
The first two chambers match between each regular/exception pair. All four
initial public packets must be identical.

The controller receives dimensions, exact start/goal/position, its local
sensor receipt, contracts, and budgets. It receives no room numbers, chamber
dimensions, barrier positions, opening sequence, fixture labels, nominal map,
grammar, or candidate displacement list.

These four descriptive trajectories do not estimate reliability or causal
performance advantage. Retain all runs, rejections, failures, and unfinished
episodes. Do not selectively retry failure to infer a pattern.

## Physical and information contract

Geometry is fixed. N/E/S/W are calibrated world directions. Each attempted
move costs one tick, including failure. Localization and observations are exact.
A passive sensor returns every in-bounds cell within Manhattan radius 2 at
setup and after each movement attempt. It sees through walls within that
radius. Sensing adds no tick. Raw receipts count as disclosure immediately,
even before explicit integration.

The initial accepted map contains only the occupied starting cell; the first
sensor receipt is pending. No goal-directed route is supplied.

Model operations and preparation have count budgets but no physical-time cost.
Budgets are 100 model revisions, 100 installations including the initial
stationary preparation, and 16 movement probes. Limit each episode to 240
submitted attempts; reaching the limit is unfinished. Token usage and pure
inference latency are not measured.

## Construction operations

The revise_models action accepts one operation:

1. Integrate: accept all pending sensor receipts into observed occupancy.
2. Capture a patch: choose a rectangle and name. Copy only its integrated
   observed source cells; omit unknown cells. Require at least four source
   cells and at most 200 cells in the rectangle.
3. Project: choose a pattern, target anchor, rotation, rationale, and possible
   refuting observation. Mechanically transform its relative offsets and
   retain expanded target claims before later actions.
4. Withdraw: deactivate selected complete projected instances; retain their
   historical forecasts and source records.

The controller supplies the analogy. Capturing alone is not induction.
Observed cells dominate projections. Agreeing active projections combine
support; disagreements create conflict, treated as unknown in planning.

The public projection audit mechanically compares disclosed cells with earlier
claims. The controller chooses its response. Successful repair is a response
to that available feedback, not spontaneous invention of a consistency checker.
Integrating contrary evidence masks the prediction without changing its
historical claim. A local exception need not refute every predicted cell.

## Preparation and action

Weighted Manhattan A* uses only the accepted model, calibrated execution
model, position, target, and mode:

| Mode | Traversable cells | Planning entry cost |
|---|---|---:|
| observed | observed free | 1 |
| predicted | observed or consistently predicted free | 1 |
| explore | above, plus unknown/conflict | 1 or 3 |

Resolved blocked cells are impassable in every mode. Weights express planning
preferences, not physical time. The controller selects a waypoint or final
goal; A* chooses the concrete path.

Plans preserve commands, model provenance, and per-cell assumptions. A newer
map version alone does not invalidate preparation. Predicted-free becoming
observed-free is compatible. A blocked remaining cell, withdrawal of needed
free-space support, changed command mapping, or route-origin drift invalidates
the relevant continuation.

Advance executes 1–4 stored commands, stopping on failure, goal, horizon, or
exhaustion. Intermediate receipts become available to the controller after the
batch. Probe_move takes one move without consuming a route item. Model adoption
never silently replaces commands. Invalidated commands remain executable so
deliberate diagnostic reuse is possible and observable.

Every decision records a rationale and anticipated/refuting outcome. Prose
is review material, not proof of hidden LLM reasoning or automatically graded
semantic correctness.

## Prospective forecasts

Retain every projected cell. Create a fresh forecast only when its target is
absent from ALL prior raw observations, regardless of integration. Previously
disclosed targets can test a correspondence but cannot inflate fresh counts.

Each forecast retains target, blocked/free claim, source evidence, identities,
decision index, and tick. Withdrawal never removes it. First later disclosure
appends a resolution. Decision index orders operations sharing a physical tick.

Primary reporting uses the earliest eligible forecast per target cell.
Secondary reporting retains every instance. For both:

- score first disclosed outcomes and report unresolved targets;
- score all claims against private truth retrospectively to expose selective
  testing through travel;
- separate free/blocked claims and false-free/false-blocked errors;
- report whether the instance remained active at disclosure;
- preserve observed/predicted/unknown map counts.

Private truth is unavailable to the live controller and planner. The evaluator
checks provenance eligibility and agreement of public receipts with physics.
Observed-cell provenance is an enforced representation invariant; any rejected
attempts remain visible and are not presented as perfect LLM epistemics.

## Operational influence and repair

For each actual preparation, compute a shadow with identical accepted
observations, position, command model, target, policy, weights, and ties,
removing only projected occupancy. Retain both paths. A changed path or
reachability establishes influence under this policy; a changed cost alone
changes evaluation. Neither estimates causal episode-level benefit.

Track first contradictory raw disclosure, integration, projection withdrawal
or revision, dependent route replacement, and resumed movement. Report decision
and tick delays. Passive sensing may reveal an exception before a collision;
collision is not required. Allow local exception handling or broader revision
without rewarding agreement with the experimenter's hidden generator.

## Integrity and blinding

Freeze source, protocol, controller instructions, evaluator, and targeted tests
before live decisions. Verify identity on every submission. Retain all raw
requests, responses, outcomes, artifacts, and exact replays. If a frozen defect
requires changes, preserve affected trials and create an explicitly new study
identity; never retrofit hashes.

Each controller receives a fresh context, opaque session directory, identical
instructions, and only its own public files/responses. It chooses each decision
after the preceding result. No script chooses future actions. Arithmetic and
inspection of public data are allowed. Source, private files, other sessions,
outside context, and evaluator/protocol access are forbidden. This is a
cooperative access boundary, not an OS sandbox.

The desired observable sequence is experience → spatial analogy → unseen-cell
forecasts → influenced preparation → testing and repair. Its absence is a
reportable result. More complete-looking maps or mechanically captured patches
alone do not establish useful transfer. Four successful episodes would not
establish general intelligence, recursive self-improvement, or a general
advantage over other navigation systems.
