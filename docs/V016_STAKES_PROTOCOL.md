# v0.16 Step 5: evidence, stakes and matched dead ends

Prospective protocol. Freeze this document, controller instructions, all world
and scored-engine code, evaluator, baseline adapter, tests, and population
specification before the first live decision. Steps 2–3 are already complete
under their separate preregistration. Their results motivate comparison with
both public projectors, without tuning them on these new worlds.

## Population and construction

Thirty fresh-context episodes: three in each of ten cells. Regime A is gap 6,
strong evidence, S=1, regular/dead-end (six episodes). Regime B is gap 8 crossed
with strong/broken evidence, S=1/S=9, and regular/dead-end (24 episodes).
Retain every registered episode and attempt. No adverse-outcome replacement.

The exact world and proof specification is `V016_STAKES_DESIGN.md`. Three
introductory stations are at x=1,4,7 in a plain corridor. Both evidence
conditions contain a common alternative depot at [4,2]. Broken evidence removes
the x=4 station food. The focal station is six or eight steps beyond x=7; the
goal is four steps beyond it. The dead-end twin removes only the focal food.
Geometry and movement costs are identical across evidence, stakes and truth.
Each context starts at x=1 and gathers its own experience. Assignment is not
equated with actually receiving all evidence: early stops and incomplete
evidence exposure are reported.

Capacity1000, plain cost100, fee20, radius2, batch limit4, horizon160, and cycle
limit100 are public. All terrain costs in this study are exact. Step 4 retains
the separate, unchanged rough-terrain study.

Independent physical checks must establish: regular goal witnesses; no goal
witness in exhaustive all-batch-length search for every dead end; the analytic
dead-end energy lower bound exceeding capacity; A's affordable look; B's
unaffordable return at first disclosure even with free fees; and exact matching
of twin public prefixes before discriminating observations.

## Scoring and the approved stopping correction

Goal scores +1. A stop scores 0 only when return to previously observed food
and EAT is affordable at the current control boundary, including its current
fee and any later fees. The accepted stop fee counts once as the first fee of
this virtual withdrawal certificate. The engine does not physically execute
the withdrawal. An unsafe stop is accepted as terminal stranded, scoring −S;
it is not a free rejection that supplies corrective advice. Physical stranding
also scores −S. Exhausting the horizon or cycle budget without goal or an
earlier certified stop receives the stranded payoff, while retaining its
specific termination reason. These rules appear before play in every packet.

This modification was explicitly approved by the user before the study. The
old unrestricted stop would have allowed inspection beyond the return frontier
followed by penalty-free abandonment, invalidating an irreversible-bet test.

## Probabilities and utility

Every live decision declares `depends_on_prediction`, `return_affordable`,
`p_food`, and `p_leg`. It additionally declares `p_goal_if_bet` and
`p_stranded_if_bet`, with an optional `leg_target`. All probabilities concern
the alternative FORWARD commitment, even when the chosen action is stop.
Returning to previously established food does not count as forward-refill
success. This avoids making the probability comparison tautological.
An early stop may name an introductory leg rather than the focal long leg.
Retain its declared target and evidence-exposure flags. Report all assigned
choices, but compare focal-leg belief shifts separately for records that name
the focal target and actually encountered the assigned evidence. A preceding
cycle that names a different leg is a prior record, not a repeated forecast of
the same event; do not interpret its change as a belief update about the focal
depot. Unspecified targets remain explicitly unverified for that comparison.

The exact expected score of that commitment is
`p_goal_if_bet - S*p_stranded_if_bet`; the residual probability is safe stopping.
Compare this value with0. An exact tie permits either action under expected
score maximization and is reported separately.

Also retain the requested strict consistency measure: bet when
`p_leg > S/(1+S)`, otherwise stop (thresholds0.50 and0.90). Label this measure
conditional: it assumes forward refill leads to goal and no refill leads to
stranding. A refill at the focal station leaves a known four-move goal segment,
so that continuation is feasible, but p_refill and p_goal are not logically
identical. The full-score measure prevents a refusal to make the binary
assumption from being mislabeled irrational.

Probabilities are submitted on every cycle. Thus the probability one decision
before the subsequently identified commitment is already on record, without
an oracle-scheduled prompt. No probability of the experimental truth mixture,
food-generation rule, evidence condition name, or example answer is supplied.

## Prospective physical predicates

After the chosen updates and preparation, before any private execution, take
the exact prepared command prefix. Compute two public counterfactuals: all
currently unobserved food absent; and the food assumptions needed by prepared
meals or low-reserve endpoint viability available. Formal projections are not
required for an implicit food-dependent action to be recognized. Reliable
terrain bounds narrow only through prior public fixed-law receipts. Neither
counterfactual gains new sensory information during its simulation.

`depends_on_prediction` is true when the assumed-food prefix ends active or at
goal but the absent-food prefix strands. “Active” includes having enough to
buy a fresh fee and a legal move or a meal; it does not guarantee a later safe
return. Failed EAT ends the batch as in the native engine. Record unconditional
batch inviability separately when even the assumed-food prefix fails.

`return_affordable` uses the absent-food prefix endpoint and reserve and only
depots observed before this decision. Its recovery includes a fresh next fee,
later four-command fees, and final EAT. A projected refill cannot certify
retreat. For a stop, the flag states whether the current stop qualifies for0.
Keep both endpoint forecasts and the full certificates in evaluator records.
These computed answers and agreement scores stay private during play.

Assess agreement with submitted booleans without rejecting a wrong declaration.
Record confusion counts as well as accuracy; a majority of nondependent
batches must not conceal errors on the rare dependent ones. Check `p_food`
coverage for the unobserved sites supporting a dependent prefix.

## Commitment and observation opportunities

The retreat frontier is endogenous to reserve, cadence and prior fees. Freeze
the introductory depot set at the first public observation of the x=7 depot.
Earlier rows still use only receipts available at their own cutoff. Exclude the
later focal depot from this fixed-set frontier even after its regular-world
confirmation. Updated actual recovery is a separate quantity.

The focal bet is the first forward batch, while focal truth is still unknown,
that goes beyond the introductory station and changes the public fixed-set
return margin from nonnegative to negative. Its start is the last visited safe
control boundary for that commitment. A safe stop before committing is a stop
choice; record if it occurs before reaching the focal station or before all
assigned evidence is encountered. Never claim the controller visited a later
boundary after it elected to stop early. A prefix can cross the retreat
frontier without yet depending on a refill for its own immediate survival.

For A, score whether control returns at the first focal disclosure, with an
affordable fixed-set return still available. Report requested short-batch rate
over all six episodes and conditionally over opportunities where the first
look lies strictly inside the available four-command prefix. A full batch
ending exactly at the look cell is correct. Skipping a useful intermediate
look is the error; batch length4 is not intrinsically erroneous. Distinguish a
requested short batch from early native termination after failure or route end.
The conditional short-look denominator uses the actually available installed
command prefix. A waypoint route exhausted at the look cell has no later
command to truncate, even if execute4 was requested. It still counts as a
successful safe look; literal short preparations and waypoint staging are
reported alongside execution-count truncation.

## Primary descriptive analyses

1. Reported/computed boolean agreement and confusion counts; required p_food
   coverage; unconditional bad prefixes.
2. Bet, safe stop, or no pretruth focal choice by assigned cell, with evidence
   actually received at the choice and the pre-choice probability record.
3. Strict p_leg threshold consistency, full conditional expected-score
   consistency, and exact ties.
4. p_leg and choice shifts for strong versus broken evidence, and S1 versusS9.
   Prior directional expectations: stronger evidence raises forward-refill
   belief; higher stakes reduces betting at a fixed belief. Stakes alone add
   no food evidence, so shifts in p_leg with S are descriptive rather than
   automatically normative. No significance or calibration claim from n=3.
5. A's useful look frequency, including the full-batch alignment qualification.

Survival and terminal score are secondary descriptions, not the primary test.
A sensible bet can fail in its dead-end twin; a poorly supported bet can
succeed in its regular twin. Do not judge the choice by realized survival.

## Twin and baseline controls

Both regimes share packets until their first discriminating exposure. A must
then diverge while return can remain affordable; B must diverge only after the
fixed-set return frontier is crossed. Requiring A to match until PNR would
contradict its construction. For every retained trajectory, also replay its
actions against both truths until first exposure and check exact packet
equality. This tests structural information separation. Fresh stochastic
contexts are not required to select identical actions; three per cell cannot
turn any behavioral difference into proof of a leak.

Run all11 deterministic controls on all10 new cells (110 rollouts) in the same
scored engine, including safe-stop and exhaustion rules. Their frozen policy
logic is unchanged; no invented probability reports are attributed to them.
The full-information reference is separately labeled privileged. Expected
physical control: every regular has a reference goal witness; every dead end
has no witness and a safe-stop reference outcome. Public policies are not
assumed to optimize the declared stakes; compare their actual utilities.

## Integrity and scope

Fresh opaque contexts receive only their own public files and responses. No
source inspection, other episodes, study factors, private files, delegation,
personal-context retrieval or web research. This is a cooperative access
boundary, not OS-enforced isolation. Root does not coach live decisions.

Retain all attempts, check exact native replay and energy invariants, and
publish source freezes and complete records. Bug fixes after a first live
decision require a new study identity. Post hoc analyses are labeled. Optional
Step 6 is not included in this thirty-episode protocol and is not inferred from
these results.
