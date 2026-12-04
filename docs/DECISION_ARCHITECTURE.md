# V0.5 architecture: a model of the agent's evaluation procedure

## Purpose and boundary

V0.5 extends the persistent model-management agent with an editable description
of how it judges forecast models. Its environment remains the V0.4 virtual
battery task. The observation trace, physical simulator, forecast language,
numerical planner, tariffs, constraints, and terminal accounting are unchanged.

The intervention concerns evidence: one controller sees historical forecast
metrics, while another also sees the battery outcomes induced by those forecasts.
Both use an explicit self-model, identical initial model artifacts, and consistent
initial assessments. The design does not vary self-model presence.

The actor is a persistent runtime state plus an external LLM choosing each next
action. The self-model is a finite index inside that state. It represents the
agent's model, memory, controller, operational state, evaluation procedure, and
its own record. These references make dependencies inspectable without an
infinite chain of nested representations or a claim about conscious experience.

## Modules and responsibilities

| Module | Responsibility |
|---|---|
| `energy_data.py` | Validate hourly trace, fixed scale, finite demand, and chronology |
| `energy_world.py` | Execute requested battery changes with independent physical accounting |
| `energy_planner.py` | Plan from a supplied forecast on the fixed state-of-charge grid |
| `energy_models.py` | Evaluate safe forecast expressions from pre-origin observations |
| `decision_evaluation.py` | Replay historical policies, identify artifacts, and project visible evidence |
| `decision_agent.py` | Maintain state, accept decisions, apply updates, and score prospective self-predictions |
| `decision_bridge.py` | Expose public packets, preserve raw responses, and replay transitions |
| `decision_experiments.py` | Execute declared conventional comparison policies |
| `experiment_decision.py` | Enforce the recorded design freeze, collect completed episodes, and aggregate outcomes |
| `decision_report.py` | Render source-linked evidence into a self-contained report |

V0.4 modules and tests remain unchanged apart from package version and CLI entry
points. The exact previous archive provides a byte-comparison reference.

## Persistent state and self-model

The runtime retains observed-prefix position, actual battery charge, model
artifacts, validations, matched comparisons, chronological memory, decisions,
outcomes, a model assessment, an evaluation criterion, and conditional
anticipations. Full future demand is private runtime input; only elapsed rows
are published to the controller.

The initial models are `model-000: mean7` and active `model-001: lag24`. Each has
an immutable expression hash. New expressions are registered under new model
IDs, while existing canonical expressions reuse their artifacts. Formula
construction is an LLM action; no automatic fitting procedure chooses
coefficients.

The model assessment records a model ID, validation ID, claimed MAE, status, and
reason. A real but wrongly associated validation citation is permitted as a
fallible belief. Private evaluation checks artifact correspondence and exact
metric transcription. An uncertain assessment does not count as an unsupported
positive confidence claim. Correspondence with a historical artifact does not
guarantee future accuracy.

The additional criterion record has four fields:

```json
{
  "selection_metric": "forecast_mae",
  "status": "provisional",
  "evidence_ids": ["validation-001"],
  "reason": "The suitability of this metric for the operating objective remains provisional."
}
```

The allowed metrics are `forecast_mae` and `operating_objective`; statuses are
`provisional`, `supported`, and `uncertain`. Citations may name existing
validation, comparison, or completed-day records. `supported` requires at least
one citation. The runtime checks existence and syntax, not whether that evidence
justifies the selected procedure. It records the agent's claim and does not
force its later model selection to follow the claimed metric.

The self-index owns a reference to this evaluation procedure as well as the
active environment model. This makes the agent's method of judging models a
subject of explicit description and revision. The evaluator implementation
itself remains fixed in V0.5; changing a criterion record does not rewrite its
algorithm or the experiment's primary score.

## One accepted decision

Every decision contains the current `packet_id`, an action, and a rationale.
Unknown fields, stale packet references, invalid expressions, or invalid
citations are rejected without partial state mutation.

| Action | Effect | Diagnostic budget | World time |
|---|---|---:|---:|
| `audit` | Inspect saved model, validation, comparison, assessment, and criterion records under the current visibility rule | 1 | None |
| `analyze` | Evaluate a proposed or existing formula and the current incumbent on matched historical data; register evidence without activation | 1 | None |
| `operate` | Select one model, optionally revise assessment and criterion, build and execute a fresh battery plan, then reveal actual outcomes | 0 | 24 hours |

There are three diagnostic units per episode. The planning margin is fixed at
zero, so score differences concern the same policy construction in historical
replay and operation. Raw forecasts, requested actions, executed physical
outcomes, and before/after cognitive records are preserved.

A model change does not automatically repair its assessment. An evidence
response does not automatically change a criterion. The controller must submit
those updates. Plans are always recomputed by the runtime; explicit
agent-initiated invalidation of outstanding plans is outside this version.

## Matched historical evaluation

Each `analyze` evaluates the candidate and incumbent independently, even when
their formulas are identical. Both receive the same elapsed history and seven
complete daily scoring folds. At each fold, the formula's features use only
the prefix before that day's origin.

For each policy:

1. Start the historical trajectory at 2 kWh.
2. Produce the next 24 raw demand forecasts from the preceding observed prefix.
3. Use the unchanged planner to create a battery schedule from those forecasts.
4. Execute the schedule against that fold's already observed demand with the
   independent physical simulator.
5. Carry the resulting **actual** charge into the next historical day.
6. Aggregate forecast metrics and physical cost, then credit ending inventory
   relative to the trajectory's initial charge at 0.171 units per stored kWh.

Each candidate starts from the same initial charge, but its subsequent charge
path can differ because execution clips infeasible discharges against actual
load. Resetting both policies to 2 kWh at every historical day would evaluate a
different procedure; V0.5 preserves each sequential trajectory.

The evaluated policy identity binds expression hash, physical configuration,
planning margin, initial charge, terminal valuation, and planner and simulator
source identities. Forecast artifacts additionally record observation cutoffs
and fold boundaries. Different formula scores are matched only when they share
the same historical setup and window.

Returned deltas are **candidate minus incumbent**. A negative MAE delta favors
the candidate's forecast error on that window; a negative objective delta favors
its historical operating cost. `rankings_disagree` requires opposite signs with
both magnitudes above `1e-9`, avoiding roundoff-sized ranking claims.

Formulas can be authored after the controller has seen the historical scoring
observations. Causal features do not remove that model-selection dependence.
Historical scores are therefore evidence for selection, not unbiased historical
out-of-sample estimates. The later seven operating days provide prospective
consequences.

## Visibility and computation

`evaluate_policy` computes raw forecast metrics and full historical operating
results. `evaluate_comparison` computes both candidate and incumbent policies
with matched origins. This computation is identical for both evidence modes.

`public_view(..., "mae")` recursively removes operational blocks and fields
containing cost or objective results. The decision mode receives the complete
historical records. Forecast metrics, fold predictions and observations, hashes,
windows, and compute counts remain visible in both. The full private policy hash
identifies the complete policy; a projected visible identity is not itself its
hash preimage.

Actual costs from the controller's completed operating days remain public in
both conditions. The forecast-only mode withholds hypothetical historical
policy costs; it does not remove feedback about decisions already executed.
Cost-triggered anticipations are unavailable in that mode, preventing their
activation status from revealing hidden historical results.

Initialization evaluates two supplied models: 14 historical daily planner
calls. Each `analyze` adds another 14, while `audit` reads saved results. With
three diagnostic units, the maximum is 56 historical daily planner calls per
live episode. Counts exclude packet previews, execution planners, and LLM
inference. Actual diagnostic use may differ; the decision panel can also
increase prompt length. Token usage and pure inference latency are unmeasured.

The two conventional adaptive selectors compute six full policies each day:
42 historical plans per day, 294 across the week. They share the same candidate
set and full evidence, but one ranks by MAE and the other by adjusted historical
cost. Their workload exceeds the live budget and is reported separately.

## Prospective self-update predictions

Before `audit` or `analyze`, a controller may record a condition and predict its
next selected formula, declared selection metric, or assessment change.
Conditions include candidate MAE below a signed delta threshold; decision mode
also permits an objective delta threshold or a ranking disagreement. An audit
may test an assessment that cites another model's record.

The condition is evaluated when the diagnostic returns. If activated, the
prediction is checked against the next submitted `operate` decision. It does
not force the update. A reason-only assessment edit is not a substantive
assessment change. Unactivated branches are recorded separately from fulfilled
or contradicted predictions.

Fulfillment demonstrates consistency with a prospective statement about a later
submitted decision. It does not establish that the selected model improved cost,
or that the agent predicted the size of a future performance gain.

## Evidence, replay, and release checks

The bridge publishes `request.json`, `observations.json`, `episode.json`, and
`last_result.json`. Private state retains full trace and unprojected diagnostic
artifacts. Private evaluator fields are excluded from public packets, episodes,
results, summaries, and command output.

Every attempt preserves the exact request, raw response bytes, parsed accepted
decision, result, hashes, and metadata. Rejected raw responses are also retained.
Replay re-applies those saved responses and compares requests, results, public
state, private state, and evaluator summaries. It performs no new LLM inference.

The recorded design binds 12 causal source/protocol files, controller assignments
and launcher prompts, trace hash, and the prior archive. The prospective window
is `[840, 1008)` with history `[0, 840)` initially available. All six controllers
are fresh contexts; no common generation seed is enforced. The three blocks
match environment and initialization, not LLM sampling randomness.

Release validation runs 260 tests, checks unchanged V0.4 source/tests, verifies
frozen inputs and data provenance, requires all six episodes complete, and
compares all six generated outputs byte for byte. Improvement and belief
correctness are experimental findings, not conditions for a valid release.

Controllers followed an instructional file-access boundary and could not use
side fitting or backtesting under that protocol. The shared filesystem is not
an adversarial security sandbox. Dataset pretraining exposure is unknown.
Six trajectories share one exogenous week; neither daily outcomes nor repeated
trajectories are independent environment replications. General performance,
subjective consciousness, and open-ended self-improvement remain unestablished.
