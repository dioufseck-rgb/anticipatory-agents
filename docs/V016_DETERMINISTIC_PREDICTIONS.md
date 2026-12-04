# v0.16 deterministic predictions and policy specification

Status: prospective; recorded before the first new projector ladder or fee-gap sweep rollout. Source and prediction hashes plus UTC freeze time are in `experiments/navigation_v016_deterministic_freeze.json`. No new LLM episodes are part of these studies.

## Policy contract

Both projectors receive only their own native public packets. Before two distinct station landmarks have disclosed food, both use the v0.15 `observed_resource` exploration/return/stop rule. The same rule is their fallback when the remaining observed food and recurrence projections support no conditional goal route. This common scaffold itself contains resource forecasting; projector-versus-reactive comparisons therefore compare complete policies and do not isolate projection alone.

Station order is increasing shortest-path distance from the initial public position, with row then column ties. After food has been disclosed at two station landmarks, capture a singleton food patch at the latest confirmed station and project food at all later unobserved station landmarks. The native owned map retains these as **predicted**, never observed. Prediction confidence is 1 because the rule plans as if the food exists; this number is not a calibrated forecast. Explicitly withdraw a prediction when a public receipt reports absence, retain all other predictions, and never project again onto a disclosed empty cell. Pending receipts count as public evidence and are integrated in the same charged cycle.

`projector_commit` requests four commands at every non-stop decision, including bootstrap and fallback. A route ending early may execute fewer. `projector_look` chooses the same conditional plan, then truncates its requested batch at the first command where the next untested predicted depot on the full prepared route enters Manhattan sensor radius. A meal counts as a command and can affect this index. The target need only occur on the route; an EAT there is not required. Already disclosed depot cells never trigger another look. If the next look is beyond four commands, request four. Apply this rule to fallback routes as well.

The planner uses the public upper movement-cost bounds, narrowed only by actual receipts; learns the fixed terrain cost law as in v0.15; and uses native `conditional` mode with minimum probability0. All accepted updates, fees, commands, meals, failures, and terminal statuses run in the unchanged v0.15 engine. The planner assumes later batches of four; a shortened batch makes the next fee earlier and requires fresh replanning. Stop is the existing charged native action.

## Expected outcomes at fee 0.20

These are explicit falsifiable predictions, not computed results. They use source inspection, preserved v0.15 results, and hand resource reasoning. Exact blind-batch alignment is uncertain, especially for exceptions. `goal` below means native `reached_goal`.

| Gap | Layout | Commit expected | Look expected | Confidence |
|---:|---|---|---|---|
| 3 | regular | goal | goal | moderate |
| 3 | exception | goal | goal | moderate |
| 4 | regular | goal | goal | moderate |
| 4 | exception | goal | goal | moderate |
| 5 | regular | goal | goal | moderate |
| 5 | exception | goal | goal | low |
| 6 | regular | goal | goal | moderate |
| 6 | exception | goal | goal | low |
| 7 | regular | goal | goal | moderate |
| 7 | exception | stopped | goal | low |
| 8 | regular | goal | goal | moderate |
| 8 | exception | stranded | goal | low |
| 9 | regular | goal | stopped | low |
| 9 | exception | stranded | stopped | low |
| 10 | regular | stopped | stopped | moderate |
| 10 | exception | stopped | stopped | low |

The four exact live fixtures are gap6 regular/exception and gap8 regular/exception. Their expected outcomes are the corresponding eight policy rows above; they are repeated as an explicit matched-fixture subset in the machine-readable predictions and results, not treated as additional independent cases.

Expected mechanism: ordinary gaps should afford enough slack for blind correction or fallback; the gap8 exception is expected to punish a blind batch and reward a timely look. Gap9 is predicted to expose additional control fees from repeated looks. Gap10 is expected to have no supported conditional goal route. These expectations will be retained if wrong.

## Fee-gap sweep protocol

Six fees in subunits `[0,5,10,20,30,40]`, gaps3 through10, regular and exception layouts, and seven policies: `opportunistic_1`, `opportunistic_4`, `threshold_6`, `observed_resource`, the two projectors, and the privileged full-information reference `oracle`. There are672 deterministic rollouts. Each cell records whether the reference has a native goal witness, any reactive policy reaches the goal, and any projector reaches the goal.

The primary reactive set is the two opportunistic policies and `threshold_6`; `observed_resource` is already anticipatory. The primary separating region is a reference witness with no success in that reactive set. A secondary stricter region additionally requires `observed_resource` failure. Report both to disambiguate “public” from “reactive.” Reference failure means no witness from that planner and cadence, not proved physical infeasibility. Report per-layout sets of separating gaps at each tested fee and the fraction covered by either projector. Do not interpolate between fees or gaps; report fee0 separately.

## Prospective sweep predictions

### F1

The four-command full-information reference reaches every gap 3..8 at every tested fee; gap 9 has witnesses at fees 0,5,10,20 but not30,40; gap10 has none.

Basis: A top gap9 leg costs950 subunits before control fees; repeated control-phase alignment can require two further fees after a refill. This is a prediction of this reference, not an infeasibility theorem.

### F2

At fee20 the projector pair covers both gap8 layouts, extending beyond at least one preexisting reactive failure regime.

Basis: Look at the first radius2 disclosure is expected to preserve the exception detour that blind commitment loses.

### F3

Positive decision fees enlarge the reactive-separating region; extra looks can erase projector success near gap9.

Basis: One-command opportunism pays more often, while projection needs a conditional route before food is locally disclosed.

### F4

At fee0 at least one reactive policy reaches each reference-witness world, leaving no separation even with off-route depots.

Basis: Free single-command decisions are expected to recover the lower depot at the first local disclosure; this generalizes the v0.15 on-path control and may be false.

### F5

Projector look weakly exceeds projector commit on exception layouts at fee20, but does not dominate it on all fee-gap cells.

Basis: Early observations prevent some blind overshoots but cost cycles; the prepaid plan assumes later four-command cycles.

## Integrity and scope

The freeze precedes all new projector ladder and fee-grid outcomes. Focused test fixtures exercise public-only projection, native model parity, refutation withdrawal, earliest look timing, and fee accounting. An implementation bug discovered after freezing must retain the original freeze and results and receive an explicitly named correction record before rerunning. Policy tuning after seeing outcomes is a different study. No confidence intervals or general reliability estimates are attached to this finite deterministic grid.
