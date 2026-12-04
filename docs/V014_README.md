# Anticipatory Agents v0.14: constructing a map through experience

The new navigation variant starts without a complete map. A live LLM controller
integrates local experience, selects partial spatial patches, proposes
transformed instances in unseen territory, and chooses when to plan, execute,
or revise. The native representation separates observed, predicted, conflicting,
and unknown occupancy.

This is a study of local structural recurrence, with deliberately introduced
exceptions. It does not implement strict fractal self-similarity or learned
scaling laws. The runtime executes patch extraction and coordinate transforms;
the LLM chooses the proposed analogy.

## Entry points

- results/v014/navigation-v0.14-report.html: complete recorded trajectory viewer.
- FINDINGS-v0.14.md: results and interpretation.
- results/v014/navigation-v0.14-evidence.json: recomputed evidence and frame data.
- docs/V014_PROTOCOL.md: prospectively frozen study design.
- runs/v014/study.json: post-study mapping from opaque session names to cases.
- experiments/navigation_v014_freeze.json: source identity frozen before live choices.

The root README, findings, validation, and manifest from V0.13 are preserved
under docs/V013_*. The earlier V0.13 navigation implementation and recordings
remain available. The original shared kernel, runtime, bridge, registry,
serialization, and entrypoint files are unchanged.

## Representation and planning

The environment model owns exact integrated observations, captured partial
patterns, and active/withdrawn projections. Direct observations override
predictions. Disagreeing projections remain explicit conflicts. Capturing a
patch copies only observed source cells and is not by itself an inductive act;
projecting it elsewhere proposes the reusable relation.

An independent calibrated execution model remains an owned component. The
planner is deterministic weighted A*, operating only on the accepted models,
position, target, and declared policy. The LLM chooses model construction,
waypoints, policy, and execution horizon.

Plans preserve their original versions and per-cell assumptions. Compatible
new evidence can preserve a continuation. Contradictory evidence, withdrawal
of needed predicted-free support, or origin drift can invalidate it. A model
operation never silently recompiles the commands.

The physical world is fixed, localization is exact, and a passive radius-2
Manhattan sensor sees local occupancy without occlusion. These are controlled
model-construction fixtures, not a realistic robotics perception benchmark.

## Run the checks

Python 3.10 or later is recommended. Runtime, tests, evaluation, and replay use
the standard library. From the extracted project root:

    python3 -m unittest discover -s tests -p 'test_navigation*.py'
    python3 -m studies.navigation_v014 verify

Replay a particular saved episode using its path from runs/v014/study.json:

    python3 -m studies.navigation_v014 replay --session runs/v014/SESSION_NAME

The study entrypoint registers this adapter before invoking the unchanged
common runtime/file bridge. Import and call
anticipatory_agents.navigation_learning_registration.register() before
constructing an AgentRuntime directly from the navigation-learning profile.

Rebuilding the report uses Matplotlib and NumPy:

    python3 scripts/report_navigation_v014.py

Rebuilding a report or replaying a recording does not produce fresh LLM
decisions. The report renderer is postrun apparatus; source, protocol,
controller instructions, evaluator, and targeted tests were frozen first.

## Fresh live operation

Do not overwrite retained recordings. A fresh experiment needs new opaque
session directories and an appropriate declared protocol/population. Each
recorded controller read only its own public files and response files under
a cooperative access contract. This is not an operating-system sandbox.

The bridge applies one externally chosen decision:

    python3 -m studies.navigation_v014 step --session ABSOLUTE_SESSION --decision NEW_RESPONSE_JSON
    python3 -m studies.navigation_v014 view --session ABSOLUTE_SESSION

The latter command only condenses the already public request. It selects no
actions. The controller instructions are retained in each session's
public/CONTROLLER.txt and in docs/V014_CONTROLLER.txt.

## Interpretation

There is one fresh LLM trajectory per private case: regular upper/lower and
third-chamber exception upper/lower. The instructions encourage constructing
and testing useful spatial hypotheses without providing the hidden pattern.
This is a scaffolded, descriptive pilot with no estimate of general reliability.

Prospective forecast scores distinguish initially unseen targets from prior
raw disclosures, unique first forecasts from repeated instances, tested claims
from unresolved claims, and retrospective private scoring from evidence
available during the run. Withdrawing an instance never erases its forecasts.

Each installed plan also retains a shadow computed from the same accepted
observations, target, policy, weights, and tie breaking with projections removed.
A path difference establishes operational influence under that planning rule.
It does not establish causal navigation benefit.

## Compact release

The source bundle retains the expanded project and recorded studies while
omitting nested older release ZIP files and generated Python caches. Earlier
studies requiring their exact archived implementation may still require that
earlier release archive. All code and data required for the V0.14 checks and
recorded replays are included. The packaging inventory is distinct from the
prospective source freeze.
