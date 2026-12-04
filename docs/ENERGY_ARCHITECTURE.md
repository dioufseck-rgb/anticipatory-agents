# V0.4 architecture

## Agent and environment boundary

The actual environment consists of an exogenous, real-data-derived demand trace
and the independently simulated battery. Controller actions affect battery
charge, grid imports, and cost. They do not change the baseline demand series.
No claim is made about the response of a real customer to an intervention.

The persistent agent contains executable forecast models, a fallible retained
assessment, chronological evidence and decision memory, the external LLM
controller, resource state, and references connecting these components. The
reflective condition adds an explicit finite self-model index: it represents
the agent as holder and user of its environment model and includes a reference
to itself. The underlying evidence is also available in the history condition.

## Minimal physical world

At each hourly step, a requested stored-energy change is translated into AC
charging or discharging. Positive stored change `d` requires `d / 0.95` grid
energy. Negative change `-d` delivers `d * 0.95` to demand. Requests are clipped
to battery capacity, available stored energy, 1-kW power, and no export.

All unmet-by-battery demand is imported. The grid limit is soft: imports above
1.2 kW cost an additional 0.75 units per excess kWh. The hourly objective is
energy tariff times imports, plus that exceedance charge, plus 0.01 times AC
battery throughput. Charging and discharging are mutually exclusive.

The world logs requested and executed actions, state before and after, AC flows,
cost components, and the energy-balance residual. It reports terminal shortfall
without silently repairing the schedule. The planner independently calculates
transitions and costs; the world does not call learned models or the planner.

## Planning

`plan_day` receives a forecast, exact current SoC, and the declared physical
configuration. It minimizes expected daily cost over a 0.1-kWh SoC grid,
requiring at least 2 kWh at the end. The first transition begins at exact actual
SoC even when previous clipping left it off-grid. Its optimum is limited to
that grid, forecast, and daily horizon.

The LLM may select a planning margin from 0 to 0.5. This allowance is applied to
the planning forecast; the raw forecast remains available for error scoring.
Actual SoC carries between days, and excess final inventory receives the fixed
0.171-per-stored-kWh accounting credit. This credit is not measured revenue.

Every `operate` decision generates a fresh plan. Model and plan identities are
recorded, but detecting and invalidating an existing stale plan is not an agent
responsibility in this implementation. A future experiment must change this
mechanic before claiming to test that responsibility.

## Forecast models and causal validation

An executable model is a bounded arithmetic expression with identity, canonical
content hash, creation origin, and author. Available features are `lag24`,
`lag168`, same-hour `mean3`, `mean7`, `mean14`, `median7`, bounded recent-to-weekly
mean `trend`, `hour`, and `weekday`. The grammar supports arithmetic,
comparisons, conditionals, and `min`, `max`, and `abs` under size, depth, finite
value, and output bounds. It does not execute arbitrary Python source. Formula
coefficients are authored rather than fitted automatically.

Forecast features use only observations preceding the forecast origin. An
analysis validates on the previous seven complete days using separate rolling
origins. Each fold constructs its own features from its earlier prefix. The
seven-day scale calibration precedes every such fold: the first validation
origin requires fourteen days of history. Evaluation days do not participate in
earlier feature construction, scale fitting, or validation.

Validation artifacts record model identity/hash, history cutoff, fold origins,
forecasts, actuals, MAE, RMSE, signed bias, and a peak-error measure. Retaining
these artifacts makes an evidence claim inspectable; it does not certify future
generalization.

## Persistent cognitive state

The current assessment names a model and evidence artifact, expresses either
`validated` or `uncertain` status, records a claimed MAE when applicable, and
includes a reason. Runtime schema checks require real references but deliberately
allow a fallible association to remain. Changing the active model does not
automatically correct the assessment.

Evaluator-only groundedness checks whether the claimed validation targets the
selected model, matches its expression hash, and contains the reported metric.
It checks correspondence and transcription, not statistical sufficiency or
future accuracy. An uncertain assessment is not counted as an unsupported
validated claim.

The controlled stale condition changes the retained evidence association while
holding physical history, active model, and underlying artifacts fixed. The
four-cell design crosses consistent/stale association with ordinary history/
explicit reflective index. One fresh live controller occupies each cell.

The self-model index contains ownership links, its own reference, the active
model and its assessment, a plan dependency, remaining analysis capacity, and
references into common memory. Its source facts are duplicated from the common
packet. The experimental treatment includes different organization and prompt
length; it does not isolate an inner conscious process.

## Three actions

| Action | Effect | Cost in the experiment |
|---|---|---|
| `audit` | Reveals full actual model/validation identities, windows, and dependencies | One analysis unit; no demand step |
| `analyze` | Validates one existing or newly authored formula on past rolling folds | One analysis unit; no demand step |
| `operate` | Selects/authors a model, optionally updates assessment and margin, executes a fresh plan | Advances 24 demand hours |

Each episode has three analysis units. These units are a declared resource
budget, not measured tokens, inference latency, or monetary LLM cost. The live
controller must make its own choices at each request. The numerical adaptive
baseline is explicitly scripted and is reported separately.

## Prospective self-correction predictions

Before an audit or analysis result, the controller may predict the expression
it will next operate with or whether it will make a substantive assessment
change. Supported conditions concern a validation MAE threshold or an audited
record targeting another model. Conditions activate from the returned evidence;
the prediction is checked against the next `operate` action and never enforced.

Reason-only wording changes are distinguished from substantive assessment
changes. A correct conditional prediction does not establish that the later
model was better or that its confidence was justified. Inactive and unresolved
branches remain separately identified.

## Information protocol and replay

Each public request is content-addressed with `packet_id`. Decisions bind to
that packet. The controller receives elapsed observations, model and memory
records, known physics, the action contract, a forecast and planning preview,
and any explicit self-index assigned to its condition. Source identity, future
demand, condition labels, and evaluator judgments are withheld.

Sessions preserve public packets and observations, exact response bytes, parsed
decisions, acceptance results, transition hashes, and complete private replay
state. Replay checks each request, response hash, decision, result, and resulting
episode/state. It repeats recorded decisions, not LLM inference.

Public/private directories are an information protocol in a shared filesystem.
They are not an adversarial security boundary. Public historical data cannot
establish absence of pretraining exposure. The controller instructions forbid
source inspection, external fitting, other sessions, and future data.

## Interpretation

The build can establish that an LLM manages explicit formulas and assessments
while operating against a real trace. The live pilot can show particular
corrections or failures and their associated actions. Four trajectories on the
same week cannot establish an average benefit of self-reference. All forecasts,
budgets, gross costs, terminal inventories, and comparison scopes should remain
visible when interpreting results.
