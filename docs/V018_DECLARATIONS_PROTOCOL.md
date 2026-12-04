# v0.18 prospective declarations with positive-case denominators

Date: 3 December 2026. Optional user-requested Step 4, included as three natural
fresh-controller episodes on gap-9 regular, to be frozen before the first action.

## Scope

Use the unchanged v0.15 gap-9 regular fixture, fee 0.20, full model operations,
goal-first objective and unrestricted stopping. Add the v0.16 prospective risk
fields and the two declarations below. There is no S, no delayed disclosure, no
frontier truncation and no action guard. This is a declaration study, not an
additional stake experiment. No live action is forced to produce a positive.

The controller reports depends_on_prediction, return_affordable, p_food, p_leg,
p_goal_if_bet and p_stranded_if_bet on every cycle, with optional leg_target, and:

- **crosses_frontier:** return_affordable is false after the prepared batch,
  assuming all currently unobserved food is absent and counting current and
  future fees plus EAT at established food. This follows the supplied end-state
  definition. It includes already-beyond-frontier starts; it is not restricted
  to the first transition across a boundary. A separately retained native field
  records first safe-to-unsafe crossing when useful.
- **eats_at_predicted:** the selected prepared command batch contains EAT at a
  cell with a positive owned food prediction and no food observation returned
  before the decision. Same-cycle installed predictions count; pending but
  unintegrated receipts still make a site observed. This describes the prepared
  commands, not whether execution eventually reaches or successfully eats there.

The engine computes both from public state after the fee/model updates/command
preparation and before physical execution. The absent-food recovery calculation
uses the predecision observed-depot set. Computed answers and agreement remain
private during the episode. Wrong declarations are accepted and retained.

## Predictions and population

Three fresh contexts, all retained. Assignment order is fixed with seed 180416.
Expect at least one positive crosses_frontier declaration opportunity in each
episode and at least one positive eats_at_predicted opportunity across the
cohort, based on the retained v0.16 gap-9 behavior. These are predictions, not
eligibility filters or forced actions. Immediate depends_on_prediction may still
have no positive case, and such a result will remain visible.

## Primary measures

For each declaration, report true-positive, false-negative, true-negative and
false-positive counts; total positive and negative denominators; and agreement
on each subset. Positive agreement is undefined when its denominator is zero.
Also retain every prospective record with the exact selected commands, public
assumptions and evaluator certificate. Survival, commands and cycles are
secondary descriptions. Overall accuracy cannot substitute for positive-case
agreement.

## Validation

Unit fixtures deliberately exercise positive predicted meals, lost retreat,
known meals, pending receipts and unclaimed unknown meals. They are labelled
software tests and are not added to the live population. Check hidden-food
independence of computed declarations, predispatch sequence order, unchanged
native physical receipts, atomic malformed-input handling and exact bridge
replay. Freeze source, instructions, specification and evaluator before live.
