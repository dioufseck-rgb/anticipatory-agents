# v0.17 Step 6: removal of the high-level pattern invitation

Prospective protocol. Freeze this document, the exact edited controller text,
population, evaluator, runner and tests before the first live decision.

## Question and population

Does the controller still create food projections and schedule observations
before testing them when the introductory invitation paragraph is removed?
Run the unchanged v0.15 gap-8 regular and gap-8 exception fixtures, three fresh
contexts per condition, six episodes. Keep every registered episode and attempt.
Do not replace stops, failures, incomplete runs or episodes without projections.

The complete second paragraph of `docs/V015_CONTROLLER.txt` is deleted. Its
opening is “Reach the public goal with a finite energy reserve.” It contains
“Construct useful food models from experience where warranted, and forecast
your own expenditure,” followed by the supplied-geometry, hidden-food,
landmark and recurrence caveats. The only other text change replaces the CLI
module `studies.navigation_v015` with `studies.navigation_v017`.
`experiments/navigation_v017_ablation_instruction_diff.json` records the exact
removed bytes and hashes; a test reconstructs the edited file from the source.

This is the literal paragraph deletion requested in Step 6. It removes some
framing and caution sentences along with the invitation. The unchanged packet
still supplies the mission and physical contract. Capture/project/withdraw
operations, their probability example, projection audits and conditional
planning remain available and described. This tests the necessity of the
high-level invitation in a still-informative action contract, not absence of all
pattern-related guidance or unaided spontaneous discovery.

## Unchanged physical conditions

Use `navigation_resource_cases.make_case(gap=8, exception=...)`, rough cost125,
fee20, capacity1000, radius2 and a four-command limit. Native v0.15 physics,
models, planner, EAT, observation disclosure and unrestricted stop remain
unchanged. No scored stakes or additional risk declarations enter this study.
The two worlds exactly match their old v0.15 live fixtures. Only fresh context,
the deleted paragraph and the mechanically necessary runner name differ.

The six assignments are registered before play and shuffled with seed170316.
Actors receive opaque session paths and only their own public files. They may
not read protocols, source, other sessions, private state, archives, external
sources or prior chat. Root does not coach their actions. This is a cooperative
access boundary, not an operating-system security boundary.

## Primary prospective measures

- Any explicit food projection created in the episode; number of patterns,
  projected instances, and first projection's tick and decision index.
- Any requested short batch that ends at the first sensor-entry point of an
  untested predicted depot on its prepared route. Distinguish requested from
  actually executed lengths and native early termination.
- Per approach: target selected from predispatch public predictions, first
  sensor-entry cell, whether entry is available in the next four commands,
  whether control returns there, and whether it passes inside the batch.
- Also report all aligned first looks, including full-four batches, and report
  opportunity counts. No projection means no explicit predicted-depot approach;
  it is not automatically a failure of observation scheduling by every method.

The unchanged `studies/navigation_v016_gap9_evaluation.py:route_approach` is
frozen here before the first new episode. Its predispatch target selection
retains blind overshoots in the denominator. Timing based on literal statements
without explicit projected food is a separate, labeled post hoc description.

Secondary: goal/stopped/stranded outcome, commands, paid cycles, meals,
cost-model adoption, explicit withdrawals, and projection influence on searched
plans. All native energy ledgers and exact replays must pass.

## Expectations and comparison

Retained action instructions can still support projection after the deletion;
persistence is plausible. The direction to examine is reduced projection or
delayed construction, rather than a preregistered exact success count. Report
the full six-episode distribution without redefining success after observation.

Compare with the already recorded v0.15 gap-8 regular and exception episodes,
one prompted recording per condition, and the existing public projectors.
This is a historical matched-world comparison, not a new randomized comparison
with three contemporary prompted controls per cell. Six ablated episodes cannot
establish equivalence or a general null effect of instructions.

Record whether a native episode uses projection even if all six reach the goal.
Goal success alone is not the primary ablation outcome. Do not infer an absence
of anticipation from absence of a formal patch projection: a controller may
make a literal plan supported by an informal forecast in its rationale.

## Integrity and release

The v0.16 release remains preserved. This new study has its own identity and
source freeze, initialized before any live action. Keep all raw submissions,
packets, result bytes and final states, verify source/instruction identity,
and replay every completed episode. Any post-start scientific correction
requires a new study identity and cannot silently alter this cohort.
