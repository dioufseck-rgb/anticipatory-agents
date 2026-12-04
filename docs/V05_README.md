# Anticipatory agents — V0.5: judging models by their decisions

V0.5 lets the agent inspect the operating consequences of its forecast models
and revise its stated procedure for judging them. The physical task stays the
same: use one virtual battery to serve a real hourly demand sequence at minimum
experimental operating cost. The LLM chooses or authors forecast formulas,
requests evidence, records its assessment, and chooses the next operating model.
A common numerical planner turns that model's forecast into battery actions.

The comparison uses the seven days previously reserved from V0.4. Three fresh
LLM contexts receive forecast-error evidence; three receive the same evidence
plus matched historical battery costs. Every controller has the explicit
self-model index and a consistent initial assessment. This experiment therefore
examines access to decision-relevant evidence, with the representation held fixed.

## Start here

- Open `results-v0.5/decision-evidence-report.html` for the self-contained report
  and the recorded decisions, evidence, and physical outcomes.
- Read `FINDINGS.md` for the completed results and their limits.
- Read `docs/DECISION_ARCHITECTURE.md` for the evaluation procedure and self-model.
- Inspect `live_decision_sessions/` for exact public requests, raw responses,
  accepted and rejected decisions, and separate private evaluator records.
- `VALIDATION.json` records the test count, frozen-input checks, recorded replay,
  source continuity, and byte-for-byte reproduction results.

The source package retains the V0.4 runtime and evidence, along with the exact
previous release archive. Current results are generated from the saved records;
this README does not duplicate their numerical conclusions.

## Reproduce without credentials or package installation

Python 3.10 or newer; standard library only. From the extracted
`anticipatory-agents-v0.5` directory:

```bash
python3 -m unittest discover -s tests -q

python3 -m anticipatory_agents \
  --experiment decision \
  --output results-v0.5-replay
```

`decision` is the default experiment; `v5` is an equivalent explicit choice.
The reproduction command requires all six frozen live episodes to be complete.
It reruns the nine numerical comparisons and replays every recorded live
response, then regenerates six outputs: baselines, live evidence, summary,
provenance, findings, and HTML report.

**Recorded replay uses the original LLM responses. It does not repeat fresh LLM
inference or establish the repeatability of a new generation.**

For the release checks:

```bash
python3 scripts/validate_release.py
```

This runs all 260 tests, verifies the 12 frozen source/protocol files, assignment
and launcher hashes, data hashes, prior archive hash, unchanged V0.4 source and
tests, all six completed episodes, exact replay, and byte-for-byte reproduction
of the six shipped outputs. Release validity does not require improved cost or
correct agent beliefs; those are experimental outcomes to report.

The optional static figure can be redrawn with Matplotlib:

```bash
python3 scripts/plot_decision_results.py
python3 -m anticipatory_agents --experiment decision --output results-v0.5
```

The report may embed a cached figure only when its input hash matches the report
records. Simulation, testing, recorded replay, and HTML generation remain
standard-library operations and do not require Matplotlib.

## The fixed task and data

Demand comes from the official **Monash Electricity Hourly Dataset**, derived
from UCI ElectricityLoadDiagrams20112014. The selection remains the first named
series, `T1`, and its first 42 chronological days. The publisher archive was
checksum verified; exact source metadata and the complete T1 row are included
in `data/energy/source_t1.tsf`.

Published numbers are preserved as `source_value`. Because upstream descriptions
use physical units inconsistently, simulated demand has an explicit virtual-site
scale:

```text
demand_kwh = source_value / mean(source_value[0:168])
calibration mean = 47.80952380952381
```

The first seven calibration days average one virtual kWh per hour. No missing
values were interpolated, and calibration precedes every validation origin.
This rescaling does not assert the original client's absolute energy scale.

| Window | Hour indices, end excluded | Role |
|---|---|---|
| Initial calibration | 0–168 | Fixed scale, unchanged from V0.4 |
| Elapsed history at V0.5 start | 0–840 | Available to every controller |
| Initial historical scoring window | 672–840 | Seven completed days, each forecast from its preceding prefix |
| V0.5 prospective week | 840–1008 | Previously reserved from V0.4; now used for all six live trajectories and numerical comparisons |
| Earlier V0.4 comparisons | 504–840 | Retained prior evidence, separate from the new prospective period |

The new week has 168 distinct demand hours. Repeating it with six controllers
does not create six independent environment samples. Source timestamps retain
the `00:00:01` offset and naive calendar labels, with no claim of UTC timing.
This January–February excerpt crosses no daylight-saving transition.

The battery and prices remain declared simulation assumptions:

| Quantity | Value |
|---|---:|
| Battery capacity | 4 kWh |
| AC charge/discharge power limit | 1 kW |
| Charge efficiency; discharge efficiency | 0.95; 0.95 |
| Initial charge; daily minimum terminal charge | 2 kWh; 2 kWh |
| Battery planning grid | 0.1 kWh |
| Soft grid-import limit | 1.2 kW |
| Additional cost above the soft limit | 0.75 units per excess kWh |
| AC throughput cost | 0.01 units per kWh |
| Tariff at hours 0–5 / 17–20 / other hours | 0.10 / 0.30 / 0.18 per kWh |

All demand is served by the grid and battery; there is no export. The physical
system has no solar generation, equipment failures, or market interaction.
Experimental cost units are arbitrary. The primary objective is gross cost
minus `0.171 * (final stored energy - 2 kWh)`. This final-inventory credit is a
fixed comparison convention. Gross cost and ending charge are reported too.

## What the evidence comparison changes

Both conditions compute the same complete historical evaluator. For each
`analyze`, the proposed formula and the current incumbent are evaluated over
the same seven elapsed days. Each policy starts its historical replay at 2 kWh,
then carries its own **actual** charge across the seven daily simulations.
Forecasts use only observations preceding each daily origin. The same planner,
physical simulator, zero planning margin, and final-inventory valuation apply.

| Public evidence | Forecast-only mode (`mae`) | Decision mode (`decision`) |
|---|---|---|
| Raw historical forecasts, actual demand, MAE, bias, and windows | Available | Available |
| Candidate/incumbent comparison on matching origins | Available | Available |
| Historical counterfactual battery actions and operating costs | Withheld | Available |
| Realized costs of days the controller actually operates | Available | Available |
| Initial state, self-index, model grammar, planner, and analysis budget | Shared | Shared |

The forecast-only projection removes operational records and cost deltas from
public diagnostic results, memory, and episode views. The full private records
remain available to the evaluator. The condition changes information availability;
it does not compel the controller to choose the lowest-cost model.

All agents begin with `lag24` active, `mean7` available, a consistent forecast
validation citation, and a provisional `forecast_mae` evaluation criterion.
They can author bounded formulas from causal lag, same-hour mean, median, trend,
and calendar features. Coefficients are not fitted automatically.

Each episode provides three diagnostic units. `audit` inspects saved evidence;
`analyze` evaluates a formula against the incumbent. Both consume one unit and
advance no world time. `operate` chooses a model, optionally updates the records,
and advances 24 hours. Planning margin is fixed at zero. Every operating plan is
freshly generated; this version does not test an agent deciding when to
invalidate a previously outstanding plan.

The editable `evaluation_criterion` records a primary metric, status, citations,
and reason. Its metric can be `forecast_mae` or `operating_objective`. The runtime
checks the schema and that cited artifacts exist. A `supported` status is the
**agent's claim**, not a verified conclusion that the metric is appropriate.
Changing this record does not force a matching model choice. The report examines
actual selections as well as declared criteria.

The self-model contains finite references to the active environment model,
memory, controller, operational state, evaluation procedure, and itself. It
provides explicit bookkeeping for revisable beliefs and dependencies. It does
not expose the LLM's internal weights or establish subjective consciousness.

## Comparisons and work accounting

Nine numerical strategies are included: no battery, a fixed tariff rule,
constant prediction, previous-day prediction, previous-week prediction,
seven-day same-hour mean, two adaptive selectors, and a perfect-forecast reference.

Both adaptive selectors evaluate the same six formulas every day:

```text
lag24
lag168
mean3
mean7
mean14
0.5 * lag24 + 0.5 * lag168
```

One ranks them by historical MAE; the other ranks them by historical
terminal-adjusted operating objective. Both compute all forecast and cost
artifacts, use canonical expressions to break exact ties, and then execute the
selected model with the common planner.

The selectors each perform **294 historical daily planner calls** across the
week. A live episode starts with 14 such calls for its two supplied models and
adds 14 per `analyze`, for a maximum of **56** if all three units are analyses.
An `audit` reuses saved evidence. Actual diagnostic choices can differ between
live episodes. These counts exclude packet-preview planners, operating plans,
and LLM inference. Token use and pure inference latency were not measured; the
larger decision panel can also require more input tokens.

The perfect-forecast reference deliberately uses future demand. It is a
retrospective reference under the same finite daily horizon and state grid,
without a claim of global or continuous-control optimality.

Historical formula scores are model-selection evidence. An LLM can author a
formula after seeing the historical validation observations, even though the
formula's features at each origin are causal. These scores are therefore not
unbiased estimates of future performance; subsequent operating days supply the
prospective evidence.

## Run a fresh LLM controller

A controller command reads a public JSON request from stdin and writes one
JSON decision to stdout. The optional `examples/openai_controller.py` uses the
OpenAI Responses API. Supply `OPENAI_API_KEY` and `OPENAI_MODEL` through your
usual environment credential mechanism, with a model supporting JSON mode.

```bash
python3 -m anticipatory_agents.decision_bridge start \
  --session fresh-decision-run \
  --evidence-mode decision --start-origin 840 --days 7 \
  --agent-id fresh-decision-agent --provider openai_responses

python3 -m anticipatory_agents.decision_bridge command \
  --session fresh-decision-run \
  --command "python3 examples/openai_controller.py" \
  --provider openai_responses

python3 -m anticipatory_agents.decision_bridge replay \
  --session fresh-decision-run
```

Use `--evidence-mode mae` for the forecast-only condition. The optional API
adapter has offline mocked-HTTP tests. The shipped live experiment used six
fresh ChatGPT controller contexts, not that adapter.

For manual interaction, read `fresh-decision-run/public/request.json`, write
one response into its already-created `responses/` directory, and submit:

```bash
python3 -m anticipatory_agents.decision_bridge step \
  --session fresh-decision-run \
  --decision fresh-decision-run/responses/decision-001.json \
  --provider your_controller
```

Bind each decision to the current `packet_id`; read the new request before
choosing another action. Invalid responses are retained and do not advance a
day. The command loop stops after three consecutive invalid responses. Use a
new session directory for another run.

To preserve the experimental boundary, controllers must read only their own
public files and responses, without source code, private state, source identity,
other sessions, or side fitting and backtesting. This is an instructional
shared-filesystem boundary, not a hardened security sandbox. Public historical
data may have appeared in the underlying model's pretraining.

## Source map and previous releases

| File under `anticipatory_agents/` | Role |
|---|---|
| `energy_data.py` | Unchanged data loading and scale checks |
| `energy_world.py`, `energy_planner.py` | Unchanged physics and common numerical planner |
| `energy_models.py` | Unchanged safe forecast-formula interpreter and causal features |
| `decision_evaluation.py` | Matched historical policy replay, identities, costs, and public projections |
| `decision_agent.py` | Persistent agent state, editable criterion, decisions, and prospective self-update predictions |
| `decision_bridge.py` | Public file/command interface, raw transcripts, and exact replay |
| `decision_experiments.py` | Nine numerical comparisons, including both fixed-candidate selectors |
| `experiment_decision.py` | Frozen-input checks, collection, aggregation, and findings |
| `decision_report.py` | Self-contained report renderer |

`experiment_plan_v05.json` freezes the causal source, protocol, assignments,
data, and design after synthetic development and audit, before outcomes on the
reserved week were computed. It is a recorded design freeze, not an external
preregistration. Three fresh contexts per mode characterize this small pilot;
they do not establish a general treatment effect or isolate the value of the
self-index.

The exact V0.4 archive is `history/anticipatory-agents-v0.4.zip`, with its root
documents preserved under `docs/V04_*`. Earlier modules, tests, results, and
archives remain available:

```bash
python3 -m anticipatory_agents --experiment energy --output results-v0.4-replay
python3 -m anticipatory_agents --experiment reflective --output results-v0.3-replay
python3 -m anticipatory_agents --experiment v2.1 --output results-v0.2.1-replay
```

## Data attribution

Godahewa, Bergmeir, Webb, Hyndman, and Montero-Manso, *Electricity Hourly Dataset*,
Monash Time Series Forecasting Repository,
<https://doi.org/10.5281/zenodo.4656140>, CC BY 4.0. Derived from Artur Trindade's
UCI ElectricityLoadDiagrams20112014, <https://doi.org/10.24432/C58C86>, through the
cited hourly aggregation. Source record: <https://zenodo.org/records/4656140>.
Detailed source lineage, checksums, licensing, and the earlier normalization
correction are retained in `data/energy/provenance.json`.
