# v0.18: post-hoc projector variants, fixed before the outcome sweep

Date: 3 December 2026.

## Question and status

The retained gap-9 exception recordings identify a 0.20 reserve advantage from
meal and control-boundary timing. All three live controllers reach `[21,1]`
with 2.30 rather than the projectors' 2.10; a newly disclosed lower depot costs
2.20 including a new decision. They subsequently revise a food forecast and
use a nearer observed refill. This experiment asks which explicit simple
policy additions reproduce goal completion and what else they change.

These hypotheses and rules are **post hoc**, derived from v0.16/v0.17. Their
implementation, outcome population, and predictions are fixed before the
first new variant-population rollout. No live LLM episodes are added here.
No tuning or replacement follows the outcomes.

## Eight combinations of three switches

The zero-switch policy calls the exact preserved `projector_look` implementation.
It projects food at later station landmarks after food is observed at two
stations, treats admitted predictions as certain for planning, withdraws
refutations, and ends batches at first sensor entry for the next untested
route prediction. All variants retain the same native engine, fees, sensors,
resource planner, public information, budget limits, and basic recurrence.

1. **`reproject`: observed offset recurrence.** For each observed empty station,
   select the nearest observed nonstation food within twice the sensor radius
   in Manhattan distance; ties are row then column. Capture that food's offset
   relative to the empty station, and translate it to all later landmarks in
   public shortest-path order from the starting position. Skip walls, already
   observed cells, and cells with any previous projection. Retain unrefuted
   original station predictions. The existing refutation withdrawal rule also
   retires contradicted offset predictions. The new projections, like the
   original projector's, are assumed certainty, not calibrated estimates.
2. **`bet`: outbound exploration without a recovery requirement.** When no
   conditional goal route exists, use the original observed-resource fallback's
   sensing-target order (closest to goal, then closest to current position,
   then row/column), but omit its established-depot return requirement. The
   outbound route must still be feasible from observed food and public upper
   expenditure laws. If no informative outbound route is feasible, use the
   unchanged recovery/stop fallback. This applies throughout the episode,
   including acquisition; it is not silently restricted to a favorable late
   checkpoint. Native stranding may follow an affordable outbound batch if no
   refill is found and a new movement/decision is unaffordable.
3. **`topup`: meal scheduling and fee restoration.** If a prepared batch includes
   a confirmed meal after movement, return control immediately after that meal
   instead of executing later commands in the same batch. At an observed
   departure depot, if the selected continuation does not already start with
   EAT and post-fee reserve is below capacity, prepend EAT. Execute at most the
   first four resulting commands and reapply the unchanged first-look rule.
   A starting EAT does not itself cause a one-command batch. If either edit
   changes a batch, install the exact literal prefix; the next decision
   replans from its actual packet. This switch deliberately bundles meal
   boundary alignment, route-prefix replacement, and fee-restoring EAT. It
   does **not** isolate the causal effect of an extra EAT alone.

All source evidence is public. There are no gap-, fee-, layout-, or
coordinate-specific action exceptions. Private case objects are held by the
runner/engine and are never passed to the policy decision interface. Policies
record every installed update, selected target, look, and scheduling change.

The retained v0.15 `stopped` semantics remain unchanged. A stopped rollout is
not automatically a certified safe stop under the later stakes semantics.

## Population and primary contrasts

- Fees: 0, 0.05, 0.10, 0.20, 0.30, 0.40.
- Gaps: 3 through 10; regular and exception layouts.
- Eight switch combinations: **768 deterministic rollouts**.
- Gap 9 exception, fee 0.20 is already a cell of this grid; it is not rerun
  as an additional independent observation.

For every combination, compare its 96 outcomes with the zero-switch outcomes:
total goals, total stranded, newly reached goals, lost goals, newly stranded
cells, and rescued stranding cells. Retain the exact cell lists. A new goal
means baseline non-goal to variant goal; a new stranding means baseline
non-stranded to variant stranded. Report both gains and harms even if they
occur in different cells. The primary mechanism result is the minimum number
of enabled switches reaching the focal gap-9 exception, reporting every tied
minimum. A full combination that fails is retained as a failure.

## Predictions before outcome runs

The focal prediction is that the observed resource shortfall is not repaired
by adding a later food claim alone or by removing a return certificate alone.
The `topup` scheduling bundle is expected to be required for the critical
recovery. It may not suffice for the later lower-corridor leg; `topup+reproject`
and `topup+bet` are predicted to complete, with all three also predicted to
complete. `topup` alone is predicted to stop later. `bet` without `topup` is
predicted to strand on the focal world, while `reproject` alone is predicted
to stop. These are fallible predictions of the specified policy, not assertions
already established by the old recordings.

For every other grid cell, the registered point prediction is the preserved
zero-switch outcome (a low-confidence no-change prediction). This intentionally
simple prior makes unexpected gains and losses visible; it is not based on
running candidate policies or searching for a favorable variant. The complete
768-row prediction file records the basis and confidence of each expectation.
Expected qualitative effects are more goal witnesses from meal scheduling and
more stranding from exploration without a guaranteed retreat. No numerical
gain or harm count is asserted before the sweep.

## Verification and retained artifacts

Synthetic helper tests cover information parity of hidden twins, exact
zero-switch delegation, native evidence provenance of offset projection,
withdrawal/observation precedence, look timing after top-up, and the distinction
between outbound feasibility and affordable retreat. These are not rollouts
of the fee-gap population.

The runner refuses to overwrite retained outcomes. Every final native state
(including its private world for retrospective audit, observations, model and
plan histories, decisions, forecasts, and receipts) is retained in a compressed
JSON file. Its digest is indexed by the result table. All native energy ledgers
must reconcile and all submissions must be accepted. The zero-switch outcomes
and core ledger/timing metrics must reproduce all 96 preserved v0.16 cells.

Interpretation remains limited to these fixed rules on this finite family.
Matching a live outcome identifies a sufficient simple policy here, not the
unique cause of that controller's reasoning or a universal replacement.
