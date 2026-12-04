# V0.7 findings — pathfinding with owned map and execution models

## Outcome

All **eight fresh LLM controllers reached their goals** within the 64-tick limit. They made four map changes and four execution-model changes across the six altered cases. Both unchanged cases finished on the initial shortest route without diagnostics, model edits or replanning. At episode end, the evaluator found no incorrect cells in any owned map and the correct current execution rotation in all eight cases.

The single predeclared joint adaptive rule also reached every goal. The LLM was faster in the two combined-change cases, tied in five cases and slower in one closure-only case. The result demonstrates that the framework transfers to this spatial task and can support evidence-based correction of both representations. It does not establish a general LLM performance advantage or isolate the contribution of the self-reference pointer.

The cases, runtime, controls, scoring and frozen-route comparison rules were fixed before complete benchmark outcomes. These are eight trajectories on two constructed deterministic maps, with one fresh context per layout/situation. No unsuccessful live context was discarded or rerun.

## Arrival times

All numbers are elapsed simulation ticks. **Failure** means the goal was not reached by tick 64. Reaching the goal has priority over time; failures tie on the primary score.

| Layout | Situation | LLM | Fixed models + replan | Map repair only | Joint adaptive rule | Current-state reference* | Hindsight optimum† |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Unchanged | 10 | 10 | 10 | 10 | 10 | 10 |
| A | Passage closes | 28 | Failure | 28 | 28 | 26 | 22 |
| A | Commands rotate | 12 | Failure | Failure | 12 | 10 | 10 |
| A | Both changes | 30 | Failure | Failure | 32 | 26 | 22 |
| B | Unchanged | 16 | 16 | 16 | 16 | 16 | 16 |
| B | Passage closes | 37 | Failure | 34 | 34 | 32 | 28 |
| B | Commands rotate | 18 | Failure | Failure | 18 | 16 | 16 |
| B | Both changes | 35 | Failure | Failure | 38 | 32 | 28 |
| **Goals reached** | **Out of eight** | **8** | **2** | **4** | **8** | **8** | **8** |

*The current-state reference receives free true current occupancy and rotation, then explicitly revises and replans. It keeps the ordinary count budgets but has different information and diagnostic costs.*

†*The hindsight reference knows future changes and searches time-expanded states with waiting available. A separate reachable-set calculation confirms all eight earliest arrival times. This is a noncausal privileged reference, not an equal-information controller.*

All three ordinary controls have the same four-diagnostic, six-installation and eight-revision limits as the LLM. The joint adaptive rule is a single prospectively specified policy. In these cases it also equals the retrospective best-of-three ordinary envelope, whose comparison is two LLM wins, five ties and one loss. That envelope should not be mistaken for a prospectively chosen switching policy.

### Why the arrival times differ

On layout B with a closing passage, the LLM advanced four items after reaching the eventual obstruction. All four failed before it requested a scan. The ordinary adaptive controls observed after one attempt. The LLM therefore arrived three ticks later: 37 instead of 34. It submitted fewer decisions than a one-tick monitoring policy, but inference latency and tokens were not measured, so no total-computation tradeoff is estimated.

In the combined-change cases, the LLM reached the goal two ticks sooner on A and three ticks sooner on B than the joint rule. The LLM used three diagnostics on A and two on B; the rule used four on each. These observed savings arise from particular diagnostic choices within the predeclared model vocabulary. They are case results, not an estimate of a general advantage in diagnosis.

## The distinction between world correction and self correction

The first four common eastward commands succeed. The next eastward command leaves the agent at [5,1] in all three altered situations. The public observation omits the actual attempted direction and target. The stationary outcome alone cannot determine whether the passage closed, the command adapter rotated or both.

In a rotation-only episode, a scan reports free cells east and west and walls north and south. A north-command probe then moves east. The controller keeps its map, changes its execution model from zero to one clockwise quarter-turn, and explicitly replans. In A, the replacement contains five north commands that physically move east; it reaches the goal at tick 12. In B, seven north commands followed by four east commands physically move east and then south; arrival is tick 18.

In a closure-only episode, the scan directly reports [6,1] blocked. The LLM patches that cell and installs a detour while retaining its original execution model. Successful subsequent displacement agrees with that choice. Neither scanning nor the map revision itself changes the previously installed commands.

The combined-change episodes show why the two representations need to be managed separately. The map correction is supported by direct occupancy evidence, yet its first replacement route still cannot execute as predicted. The controller then obtains evidence about its own actuator and changes that representation too.

### A complete combined-change trace: layout B

| Returned tick | Evidence or decision | Owned state and consequence |
| ---: | --- | --- |
| 4 | Four east commands have succeeded; position [5,1]. | Initial map, zero rotation and original route remain installed. |
| 5 | An east command leaves position unchanged. | Failure is ambiguous; no automatic model correction occurs. |
| 6 | A paid scan reports [6,1] blocked and [4,1] free. | The LLM patches [6,1], creates `map-001`, and explicitly installs a detour using the provisional zero-rotation model. |
| 7 | The detour's first west command fails despite the observed free west neighbor. | The corrected map has not explained the execution discrepancy. |
| 8 | A paid south probe moves west from [5,1] to [4,1]. | The LLM creates `execution-001` with one clockwise quarter-turn, then explicitly replans from the observed new position. |
| 35 | All 27 commands in the final route match predicted movement; the goal [13,5] is reached. | Actual arrival matches the route's tick-35 prediction. |

The self represented here is the complete acting system, including its environment model and its model of acting. The self-model is one object within that system, with references to the same agent, itself, owned representations, memory and installed route. The experiment implements those relationships and exercises model correction; it does not measure consciousness.

## Did the model edits change behavior?

The predeclared evaluator identifies every replan where active model identities differ from the prior installed route dependencies. At each such checkpoint it forks the same observed position, clock, goal and physical future into five branches: current models, prior installed map only, prior installed execution model only, both prior identities, or the retained installed commands and cursor. Each branch then follows its frozen route to goal or timeout, without new LLM decisions or diagnostics.

There are **eight checkpoints and forty branch executions**.

| Comparison with the actual replacement | Eligible checkpoints | Actual better | Tie | Actual worse |
| --- | ---: | ---: | ---: | ---: |
| Restore prior map, where map identity changed | 4 | 2 | 2 | 0 |
| Restore prior execution model, where execution identity changed | 4 | 4 | 0 | 0 |
| Restore both prior installed-model identities | 8 | 6 | 2 | 0 |
| Retain installed route and cursor | 8 | 6 | 2 | 0 |

In both closure-only cases, the corrected-map route reaches the goal and the corresponding prior-map or retained-route branches do not. At all four execution-changing checkpoints, the corrected execution model produces a successful frozen route and restoring the prior execution model produces failure.

The two map-comparison ties occur at the first map-only replan in the combined-change cases. The map is corrected, but execution remains wrong; all frozen branches fail. The later execution correction makes the route executable. Thus the evidence does not say that every individual correction is sufficient. Also, “prior models” means the identities on the immediately preceding installed route; at the later checkpoint, that route already uses the corrected map.

These are conditional route-execution comparisons, not whole-policy counterfactuals. An alternative adaptive controller could gather different evidence or correct itself later. That future behavior was intentionally not regenerated.

## Resource and prediction record

| Case | Failed moves | Scans | Probes | Installed routes | Model revisions | Accepted decisions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A unchanged | 0 | 0 | 0 | 1 | 0 | 10 |
| A closure | 1 | 1 | 0 | 2 | 1 | 30 |
| A rotation | 1 | 1 | 1 | 2 | 1 | 14 |
| A both | 3 | 1 | 2 | 3 | 2 | 34 |
| B unchanged | 0 | 0 | 0 | 1 | 0 | 16 |
| B closure | 4 | 1 | 0 | 2 | 1 | 15 |
| B rotation | 1 | 1 | 1 | 2 | 1 | 20 |
| B both | 2 | 1 | 1 | 3 | 2 | 39 |
| **Total** | **12** | **6** | **5** | **16** | **8** | **178** |

The exact transcript contains 179 submissions: 178 accepted decisions and one rejection. In A-rotation, an anticipation was attached to a replan even though the schema permits it only on a time-advancing action. The original bytes and error were preserved, and a new corrected response was accepted. The rejection changed no substantive state or simulation time.

Controllers submitted 160 prospective prediction records, producing 303 evaluated position/arrival checks: 266 fulfilled and 37 contradicted. Checks can share the same route and target arrival, so these counts are not independent samples or a calibrated accuracy estimate. Contradicted predictions remain in the record rather than being rewritten after correction.

## Verification and deliverables

The pre-live full suite passed **398 tests** with no failures, errors or skips. The frozen runtime, protocol, method, cases, tests and assignments remain unchanged. Exact recorded replay matches all eight LLM sessions, including the rejected submission. The complete previous V0.6 archive is preserved, and 75 inherited runtime/test source files are unchanged apart from the separately updated package version file.

The release validator reproduces the live records, controls and aggregate results. Separate direct-grid code checks all **1,448 physical ticks** in the 48 trajectories, **32 scans**, and **1,817 ticks** across the 40 frozen branches. A separate layered reachable-set computation confirms all eight hindsight arrival optima. Independent pre-live and post-run reviews are included under `docs/`.

Open `navigation-v0.7-report.html` for the standalone report. Its selector and tick slider compare physical occupancy with the owned map, show the original installed-route predictions and actual path, and expose model identities, movement mappings, budgets and decision rationales. The physical view is evaluator-only information; it was not shown to controllers. Tick views include completed zero-time revisions and replans. Exact JSON inputs, source hashes, controller responses and release checks are retained in the archive.

The two scientific PNGs are separate exportable artifacts. Report checking includes JavaScript execution against a DOM test double, all recorded frames, control behavior, HTML structure and visual inspection of the PNGs. Actual browser rendering, CSS layout and responsive behavior were not tested.

## Practical scope

This version supplies a complete initial map, reliable global localization and a four-member actuator-rotation family. The LLM authors explicit changes within that vocabulary and selects when to use the common A* planner. It does not invent arbitrary model classes or change its weights. The world is synthetic and deterministic. One context per case cannot estimate stochastic reliability, and two constructed layouts cannot support broad navigation claims.

The experiment supports a concrete transfer of the framework: maintain owned world and execution models, preserve action commitments, investigate contradictions, revise the relevant representation, and explicitly rebuild a route that can execute. A strong non-LLM adaptive rule succeeds too. The finite self-reference is present, while its separate contribution remains an open experimental question.
