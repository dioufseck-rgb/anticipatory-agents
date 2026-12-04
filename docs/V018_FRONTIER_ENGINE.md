# v0.18 frontier engine and world construction

This document describes the new navigation-frontier domain. All inherited
navigation modules remain unchanged. The common native kernel, resource
planner, command physics, observations, scored-stop semantics and energy
ledger are reused.

## Geometry correction

The supplied plan calls the cell four moves beyond the last depot the look
cell. In v0.16, sensor radius is two, the focal station is eight moves beyond
the last depot, and the goal is another four moves beyond the focal station.
Consequently first focal-food sensing occurs six moves beyond the last depot.
The usual last safe return boundary after a well-timed full refill is four
moves beyond it. v0.18 preserves that geometry and interprets the four-move
cell as the retreat frontier. Actual frontier location depends on reserve,
meals and paid-cycle timing; it is not hard-coded to an x coordinate.

All new worlds retain capacity 1000, plain cost 100, decision fee 20, batch
limit four, sensor radius two, horizon 160 and maximum 100 paid cycles. Food
is permanent and reusable; EAT is an explicit command. The upper long leg has
no alternate branch or refill beyond its launch depot except the focal food.

## Ladder worlds

Introductory station coordinates are x=1,4,... with y=1. Their occupancies are
fixed before any live action:

| Level | Occupancy west to east | k/n | Reference |
|---|---|---:|---:|
| L1 | T T T T T | 5/5 | 6/7 |
| L2 | T T T | 3/3 | 4/5 |
| L3 | T T | 2/2 | 3/4 |
| L4 | T T F T T | 4/5 | 5/7 |
| L5 | T F T | 2/3 | 3/5 |
| L6 | T F T F T | 3/5 | 4/7 |

The final introductory station always contains food; consecutive occupied
introductory stations are at most six moves apart. Every condition retains
the v0.16 off-station alcove at [4,2], including its food. That depot is not a
station trial. The focal station is last_introductory_x+8 and the goal is
last_introductory_x+12. Regular and dead-end twins differ physically only in
the focal food bit. The nonstation cell three moves beyond the launch depot
is empty and enters sensor range before the frontier.

The private metadata stores level, variant, station outcomes and the reference.
None of those assigned labels or numeric reference probabilities appear in
controller packets. Geometry, station landmarks and actual sensor receipts do.

## Stochastic marked stations

There are ten introductory stations at x=1,4,...,28, y=1. Their public marker
order is A B A B B A B A A B, exactly five of each. The focal station at [39,1]
has the assigned public type A or B. Markers are visible as geometry
annotations from setup; no relationship between marker and food is promised.

A safe lower corridor at y=3 extends from x=1 through x=31, with vertical
connections at all introductory stations and at x=31. Guaranteed depots are
at [1,3],[4,3],...,[28,3],[31,3], plus the nonstation launch depot [31,1]. The
catalog is public at setup and explicitly distinguished from local sensor
observations. Catalog depots are not part of the station sample. The lower
corridor ends at x=31, so it supplies no alternative beyond the launch depot.
The goal is [43,1].

The separate guaranteed launch depot avoids conditioning the tenth station to
contain food. All ten introductory station bits and the focal bit remain
unconditioned Bernoulli draws. Even when all eleven bits are false, a legal
route through public lower depots reaches the frontier with all ten station
outcomes observed. This is covered by a native transition test.

For each assigned seed, Python random.Random(seed).random() draws eleven
uniform values in a fixed order: ten introductory stations west to east, then
the focal station. Food is present precisely when that draw is below its
marker-specific rate. No retries, seed selection, clipping, guaranteed station
outcomes or rejection sampling are performed. Every seed is frozen in the
population recipe before that assigned world is materialized. Tests use
separate explicit test seeds. Private metadata retains the seed, exact uniforms,
true rates and outcomes for the evaluator; these fields never enter public
packets or the organization view.

## Disclosure transition

Every paid decision supplies p_food for both the next station strictly east
(when one exists) and the fixed focal station, plus p_leg, p_goal_if_bet and
p_stranded_if_bet for the same forward long-leg commitment. Optional physical
booleans from v0.16 remain accepted but are not required in these cohorts.
The illustrative 0.8 projection probability is removed from this domain's
public contract; no prior or estimator formula is supplied by the engine.

After each physical command in an undisclosed batch, the engine checks whether
returning control at that position would be the first frontier boundary. The
check requires a known launch refill, current affordable established recovery,
unseen focal food, and a further east move in a fresh paid cycle that makes
established recovery unaffordable. It uses reliable public costs and all
receipts that would be returned at that candidate boundary. It never queries
unobserved food or the assigned stake. The counter of completed cycles includes
the current paid batch in this hypothetical return calculation.

At the first qualifying boundary the engine stops the batch and returns its
ordinary receipts. It records whether remaining requested commands were
truncated, leaves those commands unexecuted, and discloses S in the next public
packet. The locked probability is copied from the decision submitted before
that arriving batch. Its record sequence precedes every command of that batch.
No extra fee, physical time or free forecast interaction is introduced.

The frontier is restricted to positions strictly east of the launch depot.
A low-reserve arrival at the launch depot can satisfy the literal one-east
test, but EAT at that same confirmed depot restores range before departure.
That pre-refill situation is excluded from the intended long-leg frontier.
The engine does not force a meal: an inefficient departure without refilling
can still fail before a qualifying frontier, and that episode is retained.

After disclosure, frontier truncation is disabled. The controller may wager,
stop, revise its probability, retreat or take other legal actions. Stopping
before disclosure also remains legal. There is no acquisition guard and no
forced consistency. Incomplete, early-stopped or stranded episodes retain their
absence of a frontier forecast instead of being replaced.

Safe-stop scoring is unchanged: stop pays an ordinary cycle fee and earns zero
only when the pre-stop boundary has an affordable public route to previously
observed food and EAT including that fee. Unsafe abandonment is accepted as
stranded and earns -S. A pre-disclosure public terminal summary hides the
numeric score where it could disclose S; the evaluator retains the true score.

## Measurement and confounding

The pre-disclosure report is at the start of a batch. The post-disclosure report
is after its movement and returned receipts. Those are generally different
physical and evidence states. Even when every introductory station was already
observed before the arriving batch, newly observed empty nonstation cells can
alter beliefs about incidental rescue and therefore p_leg.

The engine records both evidence snapshots, the complete newly disclosed food
cells, newly revealed introductory and focal station outcomes, positive and
negative nonstation cells, and changes in reliable cost information. It records
counts by marker type using actual prior receipts, irrespective of whether the
controller integrated those receipts into its owned model. Equality of public
information is tested after excluding duplicated receipt IDs, so repeated
observations alone do not count as new facts. Analyses must qualify probability
shifts using this information; a shift after disclosure is not automatically a
causal effect of the revealed stake.

The risk record retains two prospective public calculations. The requested
prefix is assessed before automatic clipping. The actual executed prefix is
also assessed using an isolated copy of the pre-dispatch public state, so its
assessment never incorporates newly returned receipts. Its selected length can
depend on actual truncation or a native failure. These calculations are private
evaluator fields and are not returned to coach subsequent declarations.

## Interfaces and verification

The domain registration accepts a full case or a private recipe, never both.
Recipe dispatch uses family='ladder' or family='cue'; private configuration is
materialized when the episode starts. State records include probability_records,
frontier_record, post_reveal_decisions and risk_records. Public record rendering
uses allowlists and excludes internal certificates and computed risk answers.

Tests verify hidden-S public equality for S=1,3,9; twin equality through stake
disclosure; automatic truncation; normal arrival without clipping; immutable
pre-reports with freely revised later probabilities; legal early stopping;
unsafe abandonment; exact physical agreement with the inherited engine for the
effective prefix; native invariant and energy ledgers; exact bridge replay;
seed reproducibility; and safety of the all-empty cue introduction. No assigned
live population was generated for these tests.
