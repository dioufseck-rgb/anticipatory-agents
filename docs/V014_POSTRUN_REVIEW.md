# V0.14 postrun review and visual verification

This review inspected the completed `regular_upper` and `exception_upper`
episodes independently of their live controllers. It did not select new
actions, edit recordings, or rerun live trials. The other two controllers were
still active when this bounded review began. Final population aggregation and
package verification are recorded separately.

## Verified upper-episode results

Recomputing the pure evaluator exactly reproduced each retained
`private/evaluation.json` evaluation. Both invariant audits had zero issues.

| Measure | Regular upper | Exception upper |
|---|---:|---:|
| Arrival tick | 52 | 56 |
| True shortest path, retrospective | 48 | 48 |
| Accepted decisions / rejected submissions | 45 / 0 | 53 / 0 |
| Failed movement attempts | 0 | 0 |
| Unique fresh forecast targets | 87 | 98 |
| Correct / later observed targets | 80 / 84 | 85 / 91 |
| Targets unresolved by observation | 3 | 7 |
| Correct / all targets, private retrospective scoring | 83 / 87 | 92 / 98 |
| Plans using predicted cells at installation | 3 | 5 |
| Paths differing from the projection-free shadow | 3 | 4 |
| Changed shadow reachability | 3 | 2 |
| Final observed / predicted / unknown cells | 203 / 2 / 110 | 204 / 3 / 108 |
| Raw disclosed cells | 206 | 210 |

These two episodes did not repeatedly forecast the same unseen target, so
instance and first-per-cell denominators coincide. Contiguous cells within a
copied patch remain dependent measurements. Every error in these episodes was
false-free: four in the regular episode and six in the exception episode.
Overall cell accuracy can conceal a consequential wrong doorway prediction.

## Repair interpretation

Both controllers initially predicted an opening at `[12,6]` after observing
openings at `[4,2]` and `[8,4]`. The false opening was disclosed at tick 15
inside an action returning at tick 16. Both then integrated at decision 16,
withdrew the specific instance at decision 17, and replanned at decision 18,
all at tick 16. The observed source patch remained available. The following
movement action approached the actual upper opening.

In the exception episode, the later broad projection predicted openings at
`[20,2]` and `[24,4]`. The first was disclosed blocked at tick 31 in an action
returning at tick 32. Decision 32 integrated the contradiction, and decision
33 replanned at the same tick. After locating the actual opening at `[20,6]`,
decision 36 prepared a route through that observed opening and still-predicted
`[24,4]`. The larger instance remained active. This supports selective local
repair with continued use of another part of the analogy.

Near the goal, the exception controller withdrew a different projected
instance after both remaining route destinations had become observed free.
It executed the same remaining `E,E` commands with valid continuation. This
demonstrates compatible refinement rather than automatic invalidation whenever
the map version or projection set changes.

## Labels requiring care

- `plans_using_predicted_cells` counts assumptions at plan installation.
- `installed_plan_depended_on_projection` and
  `installed_plan_depended_on_cell` inspect original plan assumptions. They do
  not recompute current dependence of the remaining route after observations
  refine those assumptions. The final exception route retains historical
  projection provenance while no longer requiring projected free space.
- `first_replan` names the first later accepted replan in time. The field alone
  does not establish why it occurred. The consequential doorway repairs above
  were checked against their specific decisions and subsequent movement.
- An intermediate sensor receipt's tick precedes controller access when the
  action batches several movements. Remaining batch ticks are not a fresh
  controller decision to defer repair.
- Final accepted-map counts exclude newly disclosed cells left pending at
  episode termination. They are different from all information received.

The standalone report explains these distinctions alongside its detailed JSON,
and its influence plot explicitly says predicted cells are counted at
installation. No frozen evaluator output was changed.

## Boundaries of the evidence

The shadow uses the same accepted observations, position, target, planning
mode, execution mapping, weights, and ties, removing projections. A changed
path establishes influence under that policy, not episode-level performance
benefit. There is no separate live controller without projection.

The public audit supplies contradiction feedback. The controller chooses the
response. Observed provenance is enforced by the representation. The task
encourages construction and supplies capture/project operations, while leaving
source selection and transformations to the controller. This is same-scale
partial patch reuse, not a learned general grammar. The recorded owned state
is an external symbolic representation, not neural-state access.

Source inspection found private occupancy at the physics/sensor boundary and
retrospective evaluator, not in the planner arguments or public packet. The
controller access boundary is a cooperative research contract, as declared in
the protocol.

## Postrun presentation changes

Only the unfrozen report script and a new storyboard script were changed for
presentation. Frozen implementation, protocol, instructions, and live sessions
were untouched.

`scripts/report_navigation_v014.py` now computes SVG cell size from the actual
map container width. Axis labels are sparse and at least 11 CSS pixels; dense
cell letters disappear when cells are small. Predicted free and predicted wall
use distinct hatch fills. Resize handling recomputes geometry without a fixed
minimum-width map or horizontal map scrolling. Long code labels can wrap.

`scripts/plot_navigation_v014_story.py` selects six states from the completed
exception episode by recorded forecasts, native map states, and plan
provenance. Its default collection verifies exact replay and retained
evaluation. It writes `results/v014/navigation-v0.14-map-evolution.png`.

| Story stage | Tick | State after decision | Accepted map | Prepared plan |
|---|---:|---:|---|---|
| Initial accepted cell and pending receipt | 0 | Setup | map-000 | plan-000 |
| Broader projected pair used in preparation | 26 | 28 | map-013 | plan-006 |
| Contradiction disclosed, integration pending | 32 | 31 | map-013 | plan-006 |
| Accepted correction and replacement route | 32 | 33 | map-014 | plan-007 |
| Observed exception plus retained predicted opening | 36 | 36 | map-015 | plan-008 |
| Goal arrival and remaining uncertainty | 56 | 52 | map-021 | plan-009 |

Decision indices are zero-based. The six maps, routes, pending overlays, and
counts are read from recorded post-action states. The separate full territory
panel is clearly labeled as a retrospective evaluator view.

## Verification performed

- Python syntax parsing passed for both presentation scripts.
- Extracted report JavaScript passed `node --check`.
- A minimal DOM stand-in exercised all 54 exception-episode frames in three
  layers at container widths 320, 736, and 1200: 486 rendered states. Checks
  covered step controls, disabled bounds, stage updates, finite SVG geometry,
  exact container-width view boxes, and labels at least 11 pixels.
- The storyboard's default collection reproduced the completed exception
  episode and its evaluation. The PNG was rendered and visually inspected;
  the initial overlapping layout was corrected with separate header, map, and
  caption areas before delivery.
- Source freeze verification still matched
  `d70e74caff514bf3c88d70c8b7c6bae5e8da1939cae29a90fef7c2590e5a175e`.

The DOM check establishes behavior and generated geometry; it is not a browser
layout screenshot. The all-run final report build is a separate completion gate
and was not invoked by this bounded artifact task.
