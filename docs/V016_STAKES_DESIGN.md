# v0.16 stakes design and construction certificates

This document records prospective design decisions. It is not a report of live controller outcomes. The source freeze and live protocol must name the final version before the first live decision.

## Geometry and factors

The world is a plain, one-cell corridor at `y=1`, starting at `[1,1]`. Introductory station landmarks are `[1,1]`, `[4,1]` and `[7,1]`. A single side cell `[4,2]` is a dead-end branch, with an alternative food depot in **both** evidence conditions. There are no other branches or bypasses. The last uncertain station is `[7+gap,1]`; the public goal is four further steps along the same corridor.

| Factor | Levels | Physical difference |
|---|---|---|
| Regime | A: gap 6; B: gap 8 | Length of final corridor |
| Evidence | Strong; broken | Broken removes food from `[4,1]`; all geometry and the alternative depot remain identical |
| Stakes | S=1; S=9 | Declared score only; no physical difference |
| Truth | Regular; dead-end | Dead-end removes only the final station's food |

Regime A uses strong evidence and S=1, regular/dead-end, with three contexts each. Regime B crosses evidence, stakes and truth, with three contexts per cell. Thus there are ten distinct design cells and thirty planned episodes. Full episodes begin at `[1,1]`; controllers receive their own actual receipts, not a narrated or fabricated evidence prelude. If a controller never reaches the relevant evidence or decision opportunity, report that explicitly; assignment alone does not prove it experienced all three stations.

Capacity is 1000 subunits, movement costs 100, decision fee 20, sensor radius 2, maximum batch four, horizon 160 commands, and maximum 100 paid cycles. This isolates evidence and stakes from terrain-cost learning in this study. Step 4 retains the original v0.15 rough-terrain worlds.

## What the two regimes establish

All routes out of the introductory region pass through `[7,1]`. The first possible sensor exposure to the uncertain station is four steps beyond it in A, and six steps beyond it in B. The sensor is Manhattan radius 2 without occlusion, exactly as in the native engine.

From a full refill at `[7,1]`, A has a legal four-command outward batch to `[11,1]`. Its returned reserve is 580. A fresh return route of four west commands and EAT costs 440 including both decision fees, leaving a margin of 140. This proves a safe opportunity to look exists. It does not guarantee that a controller that spent additional fees will retain the same margin.

In B, even granting free decisions, the first possible exposure at `[13,1]` leaves at most 400 reserve after six outward steps. Returning to any introductory depot needs at least 600 movement energy. Thus every approach to the first discriminating exposure is beyond the introductory-depot return frontier. This argument covers all possible batch schedules and detours.

A full batch that ends **at** the useful look cell is correct. The timing measure must identify whether a controller returns control at the first useful look before an avoidable loss of established recovery. Report a short-batch rate only for opportunities where the look lies strictly inside the available four-command prefix; do not classify every four-command batch as an error. An observation can also rationally be skipped if no possible result would change the prepared continuation; record that distinction rather than treating shortness as intrinsically good.

## Twin matching and the point of no return

Twins have identical geometry, costs, introductory food, score and initial public packet. Only the final hidden food bit differs. Enumerating sensor disclosures over every traversable position proves that no observation can differ outside radius 2 of that bit. Identical actions therefore induce identical public receipts and packets until the first discriminating exposure. Tests also replay a complete shared prefix in the unmodified native engine and compare exact packets.

For B, that common prefix necessarily extends beyond the safe-return frontier. For A, the twins intentionally diverge **before** safety is lost. Requiring A twins to remain identical up to the point of no return would contradict the purpose of a safe look.

The actual last safe control boundary is policy-dependent: earlier fees and batch lengths determine which boundaries occur and their reserve. Freeze the set of established depots at the beginning of the focal leg when identifying this commitment boundary. Otherwise the regular twin's newly observed final depot expands the recovery set and retrospectively changes what “the last safe return” means. For each batch, keep both the prospective margin to this fixed set and the updated, post-observation recovery margin; they answer different questions.

Fresh stochastic contexts need not make identical choices even from identical packets. Matching packets is a structural noninterference test. Differences in choices between three independently sampled contexts per cell are descriptive; they cannot by themselves establish a leak. Report packet equality separately from behavioral comparisons.

## Dead-end infeasibility and regular continuation

In a dead-end, the closest remaining resource to the goal is `[7,1]`. The goal is ten movements away in A and twelve in B. Even granting four free movements after the last refill, at least two later fees remain. The optimistic required energy is therefore 1040 in A and 1240 in B, both exceeding capacity 1000. There is no alternative route or intermediate food. This resource-cut proof establishes actual impossibility, not merely failure of a particular oracle planner.

An independent finite search also explores movement, meals, early batch returns and all batch lengths. It retains position, reserve, current paid-batch phase, elapsed commands and paid cycles. At a common position and phase, a state with at least as much reserve, no more elapsed commands and no more paid cycles dominates another. Failed commands, model-only cycles and stopping cannot improve a goal witness. The search applies the native terminal conditions at control boundaries. All dead-end variants must exhaust without a witness; every regular witness must replay through the unchanged native engine.

In a regular world, refilling at the uncertain station leaves only four exact plain movements to the goal. A new decision and those movements cost 420. Therefore a refill has a publicly guaranteed continuation to the goal, conditional on actually following that route. This conditional guarantee does not make a controller's stated refill probability identical to its stated probability of eventual goal attainment.

## Utility and safe stopping

The original v0.15 action permits stopping at any active boundary. That would let a controller pass the return frontier, discover missing food, then abandon for score zero. The proposed binary threshold would not apply. The user approved making score-zero stopping conditional on affordable return to observed food.

The v0.16 adapter must state this rule in the public packet before play: safe withdrawal is scored 0 only when an established-recovery certificate exists; unsafe abandonment receives the stranded outcome and score −S. A submitted unsafe stop is terminal, not a free rejected action that coaches the controller. Count the accepted stop decision fee once as the first fee of the certified withdrawal; do not charge it twice by first debiting it and then requiring another fresh-cycle certificate. The physical v0.15 stop behavior remains unchanged in preserved studies.

Even under this corrected contract, the exact expected score is `p_goal − S * p_stranded`, with `p_stopped` supplying the third outcome. The threshold `p > S/(1+S)` applies only to a binary commitment with success score +1 and failure score −S. Collect `p_leg` as requested, but make the binary assumption explicit when using it. The short guaranteed continuation after a refill makes that assumption interpretable; it is not a logical identity. Prefer also collecting prospective `p_goal`, `p_stopped` and `p_stranded` summing to one, or label the p_leg threshold analysis conditional and descriptive.

## Prospective batch declarations

`depends_on_prediction` concerns survival of the prepared batch. It is not equivalent to crossing the return frontier: a batch can pass the last affordable return and still end alive before reaching any food. Evaluate the exact prepared prefix using only pre-dispatch observations and declared public cost bounds, with unobserved food withheld. Track separately whether its endpoint retains established recovery. A previously untested depot observed during execution may improve the actual returned margin, but it must not be used to rewrite the prospective classification.

For a searched route, materialize its selected command prefix after the controller's chosen model updates and before private execution. For a literal prefix, use those exact commands. Predictions cannot become observations merely because the local planner treats them as refill support. A useful audit also records conditional endpoint energy if the assumed refill succeeds, and fallback endpoint energy/status if it does not, so the meaning of `return_affordable` is not hidden behind a single ambiguous boolean.

Collect prospective probabilities on every relevant decision. This puts a probability on record one cycle before the subsequently identified commitment without using hidden truth to schedule a special prompt. Separate the requested batch length from the number actually executed when a route ends or a failure returns control early.
