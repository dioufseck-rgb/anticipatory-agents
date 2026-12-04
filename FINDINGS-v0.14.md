# Navigation v0.14: constructing a map through experience

Research date: December 2, 2026 (America/New_York).

## Finding

The recorded controllers constructed native spatial models from local experience,
committed predictions about unseen cells by reusing observed patches, used those
predictions in preparation, and revised misleading analogies. The strongest
example is selective repair: an observation overturned one doorway in a copied
two-doorway pattern, while another doorway in the same instance remained useful
for the next route.

These are explicit working models, preparations, observations, and recorded
choices. They do not expose neural internal representations. The result concerns
local pattern recurrence at a fixed scale. Strict fractality, scale invariance,
hierarchical place abstractions, and a learned generative grammar are outside
this version.

All 4 declared live episodes reached the goal, with 212 accepted decisions and 0 rejected submissions. All 4 exact recorded replays matched, and all 4 evaluator invariant audits passed. There were no failed movement attempts. These four trajectories are descriptive evidence, not a population success-rate estimate.

## What changed

V0.14 adds a navigation-learning adapter to the unchanged common kernel, runtime,
serialization, registry, and external decision bridge. The earlier navigation
implementation remains intact. The new map is an owned, versioned artifact with
four operational states:

| State | Meaning | Planning treatment |
|---|---|---|
| Observed | Exact occupancy integrated from a real sensor receipt | Free cells cost 1; walls are impassable |
| Predicted | Occupancy copied from an observed source patch to a controller-chosen location | Consistently predicted free cells cost 1; predicted walls are impassable |
| Conflict | Active projected instances disagree about occupancy | Traversable at cost 3 only in explore mode |
| Unknown | No accepted observation or resolved projected claim | Traversable at cost 3 only in explore mode |

Observed occupancy takes precedence. Raw sensor disclosure and explicit map
integration are separate events. A forecast is fresh only if its target has
never appeared in any earlier raw receipt, including receipts not yet integrated.

The controller can integrate evidence, capture a partial observed rectangle,
project it by translation and quarter-turn rotation, and withdraw projected
instances. Capture preserves source evidence and omits unknown cells. The LLM
selects the patch, target anchor, transformation, route target, planning policy,
and when to revise. The runtime performs the coordinate transformation and
deterministic planning. A captured patch alone is not evidence of induction;
committing and testing its use elsewhere is the relevant step.

Plans retain fixed commands, original model versions, and individual cell
assumptions. Confirming predicted-free cells as observed-free preserves compatible
commands. A new model version alone does not force replanning. Contrary occupancy
or removal of still-needed predictive support can invalidate a continuation.
No model revision silently substitutes a new route.

## How complex are the territories?

Each territory has 35 columns and 9 rows: 315 cells, of which 177 are traversable.
There are four chamber interiors separated by single-doorway dividers. Each
chamber also has an internal barrier with one opening. The start is [1,4], the
goal is [33,4], and every true shortest path requires 48 moves. The horizon is
120 movement ticks.

| Condition | Internal opening rows across the four chambers |
|---|---|
| Regular, upper | 2, 2, 2, 2 |
| Regular, lower | 6, 6, 6, 6 |
| Exception, upper | 2, 2, 6, 2 |
| Exception, lower | 6, 6, 2, 6 |

Divider openings are at row 4. The first two chambers match within each
regular/exception pair. All four initial public packets were identical as
JSON values. Controllers received the dimensions, start, goal, position, local
sensor receipt, action contract, and budgets. They were not supplied chamber
counts, opening sequences, source maps, pattern strides, or condition labels.

This is a small and deliberately regular family. Its geometric description is
short, and repeated bottlenecks dominate the route problem. The difficulty is
constructing a useful representation with incomplete information, choosing among
plausible analogies, and responding to exceptions. These cases do not establish
performance in a large, heterogeneous maze or realistic navigation environment.

The execution mapping and localization are exact. A passive sensor returns all
in-bounds cells within Manhattan radius 2 at setup and after every attempted
move, without wall occlusion. Sensing adds no tick. These supports make it
possible to discover a false doorway before attempting to cross it. Meta actions
have count budgets but no simulated time cost; token usage and inference latency
were not separately measured.

## Complete recorded results

| Condition | Arrival tick | Excess over 48 | Accepted decisions | Patches / projections | Live plans |
| --- | --- | --- | --- | --- | --- |
| Regular, upper | 52 | 4 | 45 | 3 / 4 | 6 |
| Regular, lower | 56 | 8 | 56 | 2 / 5 | 11 |
| Exception, upper | 56 | 8 | 53 | 2 / 4 | 9 |
| Exception, lower | 62 | 14 | 58 | 4 / 8 | 9 |

The 48-tick reference assumes complete knowledge of the actual territory. It is
not the outcome of a live controller deprived of projection. Every declared run,
response attempt, and outcome is retained; no unsuccessful trial was selectively
restarted to improve the result.

| Condition | Accepted observed | Still predicted | Unknown | Raw disclosed |
| --- | --- | --- | --- | --- |
| Regular, upper | 203 | 2 | 110 | 206 |
| Regular, lower | 203 | 18 | 94 | 212 |
| Exception, upper | 204 | 3 | 108 | 210 |
| Exception, lower | 207 | 7 | 101 | 216 |

The accepted-observed count differs from the raw disclosed count because the
last movement action ends the episode upon arrival. Its newly returned receipts
may remain pending. A terminal map can therefore retain predicted occupancy
already contradicted by a terminal receipt. The public audit still records that
contradiction, and historical forecast scores still include it. Arrival is not
equivalent to a complete or fully reconciled map.

## A visible sequence of hypothesis and revision

### Early generalizations can be wrong

Both upper-pattern controllers observed openings at [4,2] and [8,4], then
projected an opening at [12,6]. One translated a small doorway patch; the other
half-turned a longer partial barrier patch. The proposed progression was
reasonable to test but wrong: [12,6] is blocked in both territories.

The false opening first appeared in raw evidence at tick 15 during a movement
batch that returned at tick 16. Both controllers then integrated the evidence,
withdrew that projected instance, and installed a replacement route at tick 16.
They retained the observed source patch. After finding [12,2], their subsequent
projection at [16,4] followed an alternating-height hypothesis and was confirmed.

This sequence contains more than sensor accumulation: a structure was projected
before observation, influenced a prepared route, failed a test, and was revised.
The proposed trend and alternation appear in the controller's recorded choices
and rationales. The native artifact stores partial patches and instances, not a
general executable recurrence rule.

The regular lower run took a different path. It first predicted upper openings
at [8,2] and [12,2] by rotating its observed lower-opening patch. Both instances
were rejected. After observing [4,6], [8,4], and [12,6], it captured a larger
lower-opening/middle-opening pair and translated that pair by eight columns.
The later doorway predictions were confirmed. The terminal goal-side flank
differed from the copied chamber flank and produced additional retained errors.

### Selective repair in the upper exception

The upper exception run captured a partial pair containing 34 observed cells.
At decision index 27, tick 26, it projected openings at [20,2] and [24,4].
The [20,2] opening was false; the [24,4] opening was useful.

| Event | Physical time | Recorded response |
|---|---|---|
| Project the pair | Tick 26 | Commit the two-doorway prediction before approaching it |
| First disclose [20,2] as blocked | Tick 31 | Receipt arrives inside an already committed movement batch |
| Return control and integrate | Tick 32 | Adopt exact occupancy, overriding the false predicted cell |
| Prepare a replacement route | Tick 32 | Route toward the remaining unexplored part of the barrier |
| First disclose actual opening [20,6] | Tick 35 | New local evidence identifies a crossing |
| Integrate and replan | Tick 36 | Use observed [20,6] together with still-predicted [24,4] |

The larger projected instance remained active. Exact evidence corrected the
wrong part without discarding the still-useful remainder. The predicted-mode
route at decision index 36 used [24,4]; the same-policy shadow without projected
occupancy had no route to that target.

The one-tick interval between initial contradictory disclosure and control
return was execution remaining within the original batch. It was not a new
movement decision made after the controller had inspected that contradiction.

### Narrowing the analogy after an exception

The lower exception run made a different repair. After its predicted [20,6]
opening failed, it withdrew the two-barrier instance, proposed a half-turned
single barrier with an upper opening, and separately captured and projected the
center-opening component at [24,4]. This retained the supported relation without
retaining the failed pair as one active instance.

For the subsequent off-center barrier at x=28, it narrowed the source patch
further. The barriers at x=4,12,20 had different opening heights but shared a
solid middle segment at rows 3–5. It captured just that nine-cell patch and
projected it to x=28, explicitly leaving [28,2] and [28,6] unknown. All nine
predictions matched later disclosures; local exploration found the lower
crossing. This is a concrete case of selecting a smaller common structure after
an overbroad analogy failed. It still uses the supplied patch mechanism and
does not amount to learning a general symbolic abstraction algorithm.

### Confirmed commands can survive withdrawal

Near the upper exception run's goal, [33,2] and [33,3] contradicted a projected
open flank. By tick 54, both remaining route destinations, [32,4] and [33,4],
had been integrated as observed free. The controller withdrew the final
projection and then executed the same remaining E,E commands. The route stayed
valid and arrived at tick 56. Later terminal receipts refuted additional flank
forecasts, which remained in the historical score despite withdrawal.

## How prediction was scored

The primary denominator is the first eligible forecast for each target cell
within each episode. A target is eligible only if it was undisclosed at forecast
creation. Repeated projections, if any, remain in secondary instance-level
records rather than becoming independent samples.

Two scores answer different questions. The later-observed score compares each
forecast with its first subsequent raw disclosure. Unresolved forecasts stay
unresolved. The retrospective score also compares unvisited targets with the
private fixed territory. This second score is an evaluator view, never knowledge
credited to the controller.

| Condition | Forecast instances | Unique targets | Later observed: correct / tested | Unresolved targets | All targets: retrospective |
| --- | --- | --- | --- | --- | --- |
| Regular, upper | 87 | 87 | 80/84 (95.2%) | 3 | 83/87 (95.4%) |
| Regular, lower | 124 | 124 | 99/107 (92.5%) | 17 | 116/124 (93.5%) |
| Exception, upper | 98 | 98 | 85/91 (93.4%) | 7 | 92/98 (93.9%) |
| Exception, lower | 135 | 108 | 97/105 (92.4%) | 3 | 100/108 (92.6%) |

Across episodes, 444 forecast instances covered 417 unique episode-cell targets. Of these, 361/387 first forecasts matched later observations; 30 targets remained unresolved. Retrospective private scoring was 391/417. Only the lower exception run repeated previously forecast but still-undisclosed targets: 135 instances covered 108 cells. Those repetitions are not extra independent successes.

| Condition | Predicted free / actually free | False free | False blocked | Predicted blocked / actually blocked |
| --- | --- | --- | --- | --- |
| Regular, upper | 62 | 4 | 0 | 18 |
| Regular, lower | 76 | 6 | 2 | 23 |
| Exception, upper | 64 | 6 | 0 | 21 |
| Exception, lower | 72 | 6 | 2 | 25 |

This confusion table uses later-observed first forecasts. The aggregate contains 22 false-free and 4 false-blocked target predictions. All 26 errors were subsequently disclosed; the retrospective all-target score adds 30 correct but untested cells. This happens in these recordings and is not an assumption about future unvisited predictions.

Cellwise accuracy must be interpreted with the crossing examples. One false-free
doorway can invalidate a passage even when almost all neighboring cells were
predicted correctly. Conversely, a false-blocked doorway can conceal a useful
route. These error types are retained separately. Targets in the same copied
patch share structure; the cell counts are not independent experimental trials.

## Did the predictions affect navigation?

Each actual preparation has a shadow using the same accepted observations,
position, execution mapping, target, planning mode, weights, and tie rules, with
projected occupancy removed. The shadow is a deterministic comparison of one
planning call. It is not another live trajectory.

| Condition | Plans incl. setup | Uses predicted cells at installation | Changed path | Changed reachability | Changed cost |
| --- | --- | --- | --- | --- | --- |
| Regular, upper | 7 | 3 | 3 | 3 | 0 |
| Regular, lower | 12 | 5 | 5 | 5 | 0 |
| Exception, upper | 10 | 5 | 4 | 2 | 3 |
| Exception, lower | 10 | 6 | 3 | 0 | 6 |

In total, 19 preparations used predicted route cells when installed, and 15 paths differed from their projection-free shadow.

These comparisons show that predictions influenced the supplied planner.
They do not establish a causal performance benefit. In predicted mode, removing
predictions makes unknown cells impassable by definition, so a reachability
difference partly reflects the selected planning policy. Estimating benefit
requires a declared live comparison without projection, with appropriate matched
tasks and budgets. A changed estimated cost, a changed path, and use of predicted
route cells are distinct findings.

The evaluator fields `installed_plan_depended_on_projection` and
`installed_plan_depended_on_cell` describe assumptions at original preparation.
They do not recompute current dependence of the remaining route after compatible
refinement. The upper exception's final withdrawal illustrates that distinction.
Similarly, `first_replan` is the first later accepted replan; temporal succession
alone does not establish that a particular forecast caused that replan. The
consequential doorway repairs above were checked against the recorded actions.

## What the result supports, and its limits

The records support a bounded claim: with this representation and tool contract,
fresh LLM controllers can choose spatial analogies from experience, commit
unseen-cell predictions, use them in preparation, and respond to errors through
both full-instance withdrawal and local observed exceptions.

The scaffold matters. The task explicitly encourages useful spatial hypotheses;
patch extraction and transformation are supplied operations. Exact sensors,
localization, calibrated commands, weighted A*, and a public contradiction audit
are also supplied. The controller chooses its response to that audit; it does
not invent the consistency checker. The observed-cell provenance invariant is
enforced by the interface. Zero invariant violations do not measure unconstrained
epistemic discipline.

Four small trajectories provide examples, not a reliability estimate. No
confidence intervals or significance claims are attached to the many dependent
cells, plans, or decisions. The run contract used fresh contexts and opaque
session names, with access restricted by instruction to each controller's own
public files and responses. That boundary was cooperative, not operating-system
isolation. Backend model identity, token counts, and pure inference latency were
not independently verified by this study.

"Self-similarity" here means reuse of local structure under translation, with
rotation available. The territory is not a fractal, and no scale-changing
operator or hierarchical grammar was learned. Larger patches were recaptured
from integrated cells; they were not built as nested symbolic compositions of
earlier patches. These limits are part of the result rather than hidden future
capabilities.

## Validation and reproducibility

The source, controller instructions, protocol, evaluator, and targeted tests were
frozen before the first live choice. The freeze covers 23 files, including 11
preserved files identical to V0.13. Its SHA-256 is:

`d70e74caff514bf3c88d70c8b7c6bae5e8da1939cae29a90fef7c2590e5a175e`

Before live execution, all 137 navigation tests passed, source bytes remained
stable during that test run, and the earlier V0.13 freeze still matched. A native
projection/disclosure/integration sequence passed the evaluator invariant audit.

All four final sessions replayed exactly, their retained private evaluations reproduced, and their invariant audits reported zero issues. The release validation record also records the extracted-package navigation tests and replays, file inventory, figure inspection, and JavaScript checks. Presentation checks using a minimal DOM are labeled as such and do not claim a browser layout screenshot.

From the extracted project root:

```sh
python3 -m unittest discover -s tests -p 'test_navigation*.py'
python3 -m studies.navigation_v014 verify
python3 -m studies.navigation_v014 replay --session runs/v014/session-3f4c833122
python3 scripts/report_navigation_v014.py
python3 scripts/plot_navigation_v014_story.py
```

The study manifest gives the other three session paths. Runtime, tests, and
replay use the Python standard library; rebuilding figures requires Matplotlib
and NumPy. Replay checks retained request packets, response bytes, state,
evaluation, and source/instruction identities without generating new LLM choices.
The release inventory is distinct from the prospective source freeze.

## Next discriminating experiment

The next useful extension would measure whether constructing reusable structure
improves held-out navigation. A declared comparison should vary recurrence,
exceptions, sensing, and resource costs, while matching live runs with and
without projection. Larger heterogeneous maps would separate local pattern reuse
from solving a short repeated corridor.

A separate extension could make the representation itself hierarchical: local
cells form doorway or corridor units, units form rooms, and repeated room
relations support a larger map. Such an experiment would need to distinguish
discovering reusable units from being supplied the correct units. Cross-scale
similarity would additionally require explicit scale transformations and tests
on new scales. None of those extensions is claimed as implemented here.

## Evidence locations

- `docs/V014_PROTOCOL.md`: prospectively frozen population and interpretation rules.
- `validation/v014-prelive.json`: original targeted-test record and preserved-source comparison.
- `runs/v014/study.json`: all four retained episodes and their condition mapping.
- `results/v014/navigation-v0.14-evidence.json`: exact replays, native frames, forecast histories, scores, and repair records.
- `results/v014/navigation-v0.14-report.html`: complete offline trajectory viewer, recorded rationales and anticipations, public model layers, and labeled retrospective maps.
- `results/v014/navigation-v0.14-map-evolution.png`: source-derived upper-exception storyboard.
- `results/v014/navigation-v0.14-results.png`: four-run summary figure.
- `VALIDATION.json` and `MANIFEST.json`: release verification and inventory.
