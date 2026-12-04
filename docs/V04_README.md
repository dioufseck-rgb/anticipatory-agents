# Anticipatory agents — V0.4: real demand and a small battery

This version gives the reflective agent a sustained task against real observed
demand: operate one virtual battery, choose or author a forecast formula, decide
when to investigate it, and maintain an assessment of the evidence supporting
the model it currently holds.

The physical system is deliberately small. There is one hourly demand series,
one battery, a known tariff, and a soft grid-import limit. All demand is served;
there is no export, solar generation, equipment failure, or market interaction.
The **seven-day live pilot** is a first experiment, not the previously discussed
90-day mission.

## Start here

- Open `results-v0.4/energy-agent-report.html` for the self-contained results and
  live decision viewer.
- Read `FINDINGS.md` for the completed results and their limits.
- Read `docs/ENERGY_ARCHITECTURE.md` for the model, interfaces, and self-reference.
- Inspect `live_energy_sessions/` for public requests, exact submitted responses,
  diagnostic results, hourly execution records, and separate evaluator records.
- `VALIDATION.json` records the actual test count, replay results, source checks,
  and reproducibility results for this packaged release.

## Reproduce without credentials or package installation

Python 3.10 or newer; standard library only. Run commands from the extracted
`anticipatory-agents-v0.4` directory:

```bash
python3 -m unittest discover -s tests -q

python3 -m anticipatory_agents \
  --experiment energy \
  --output results-v0.4-replay
```

The second command reruns the eight numerical comparisons over seven and
fourteen days and replays the four recorded live episodes. It regenerates JSON,
findings, and the HTML report. **Replay uses the original LLM decisions. It does
not call the LLM again or establish fresh-run repeatability.**

Full release validation also verifies frozen source hashes, the trace hash,
unchanged earlier source/tests, and byte-for-byte output reproduction:

```bash
python3 scripts/validate_release.py
```

The shipped report may embed a cached static figure whose input hash matches
the report records. Redrawing that optional figure requires Matplotlib:

```bash
python3 scripts/plot_energy_results.py
python3 -m anticipatory_agents --experiment energy --output results-v0.4
```

Core simulation, testing, recorded replay, and HTML generation remain standard
library only; they do not require Matplotlib.

## What is real, and what is assumed

The demand shape comes from the official **Monash Electricity Hourly Dataset**,
derived from UCI ElectricityLoadDiagrams20112014. The fixed selection is the first
named series, `T1`, and its first 42 chronological days. The publisher archive was
checksum verified; the exact source metadata and complete T1 row are included as
`data/energy/source_t1.tsf`.

The upstream descriptions use physical units inconsistently. The package
preserves the published numbers as `source_value` and explicitly rescales them:

```text
demand_kwh = source_value / mean(source_value[0:168])
calibration mean = 47.80952380952381
```

This produces a virtual site averaging one kWh per hour **over the first seven
calibration days only**. It does not assert the original client's absolute
physical energy scale. Calibration precedes even the earliest retrospective
validation origin. The full 21-day warmup need not have mean one.

| Window | Hour indices, end excluded | Purpose |
|---|---|---|
| First 7 days | 0–168 | Fixed scale calibration |
| First 21 days | 0–504 | History available before operation |
| Next 7 days | 504–672 | Live pilot and matching short comparisons |
| Next 14 days | 504–840 | Longer numerical comparison, including the pilot week |
| Final 7 days | 840–1008 | Reserved; not used for reported control outcomes |

Timestamps retain the source's `00:00:01` starting offset and naive calendar
labels. This January–February excerpt crosses no daylight-saving transition.
No missing values were interpolated. Detailed lineage, checksums, license, and
the normalization correction made before the live freeze are in
`data/energy/provenance.json`.

The battery and tariff are **declared experimental assumptions**:

| Quantity | Value |
|---|---:|
| Battery capacity | 4 kWh |
| AC charge/discharge power limit | 1 kW |
| Charge efficiency; discharge efficiency | 0.95; 0.95 |
| Initial charge; daily minimum terminal charge | 2 kWh; 2 kWh |
| Soft import limit | 1.2 kW |
| Additional cost above the soft limit | 0.75 units per excess kWh |
| AC throughput cost | 0.01 units per kWh |
| Tariff at hours 0–5 / 17–20 / other hours | 0.10 / 0.30 / 0.18 per kWh |

These are arbitrary cost units, not an actual utility bill or demonstrated
dollar savings. Terminal-adjusted objective is gross cost minus
`0.171 * (final stored energy - 2 kWh)`. This fixed inventory credit is an
accounting convention, not an observed resale price. Gross cost and final
inventory are reported alongside it.

## The live comparison

Four fresh ChatGPT controller contexts, one per cell, operate the same seven
days with the same initial physical state, underlying models, observed history,
numerical tools, and three-action analysis budget:

| Representation | Consistent evidence association | Stale evidence association |
|---|---|---|
| Chronological history | pilot-01 | pilot-03 |
| History plus explicit self-model index | pilot-02 | pilot-04 |

The stale condition deliberately associates the active predictor's retained
assessment with another predictor's validation. It changes a working belief,
not the demand trace or actual model artifacts. The complete records remain
available through the common inspection interface.

The explicit self-model indexes ownership, supporting-evidence claims, model
and plan references, memory, the controller, operational state, and itself.
It reorganizes facts already available in the shared packet/history. It does
not add hidden evidence or automatically repair a mistaken assessment.

The LLM selects or authors a bounded arithmetic forecast formula; its
coefficients are not automatically fitted. `audit` and `analyze` each consume
one analysis unit without advancing demand. `operate` selects a formula and
optional planning allowance, may change the retained assessment, and executes
the next 24 hours. Every plan is regenerated by the same numerical planner.
This version therefore does **not** test agent-initiated invalidation of an old
outstanding plan.

One trajectory per cell cannot establish a reliable treatment effect. A
history-only agent can also reason about its own models. The comparison concerns
the supplied explicit representation, not an absence of self-reasoning in the
other condition. See the generated findings for actual behavior and outcomes.

## Numerical comparisons

The package includes no battery, a fixed tariff rule, constant prediction,
previous-day prediction, previous-week prediction, a seven-day same-hour mean,
and conventional rolling-validation selection. Forecast-based methods use the
same SoC-grid dynamic-programming planner. The adaptive baseline selects from
six declared formulas using past seven-day rolling-validation MAE; its six
validations per day are recorded and are not constrained by the live pilot's
three-action budget.

The perfect-forecast reference intentionally receives future demand. It measures
what accurate forecasts can achieve with this daily, discretized planner. It
is neither a causal strategy nor an unrestricted global optimum.

## Run a fresh LLM controller

Any external command can read a public JSON request from stdin and write one
decision object to stdout. The optional `examples/openai_controller.py` uses the
OpenAI Responses API. Supply `OPENAI_API_KEY` and `OPENAI_MODEL` through your
normal environment credential mechanism, using a model supporting JSON mode.
No key or model name is hard-coded.

```bash
python3 -m anticipatory_agents.energy_bridge start \
  --session fresh-energy-run \
  --representation reflective --assessment consistent --days 7 \
  --agent-id fresh-energy-agent --provider openai_responses

python3 -m anticipatory_agents.energy_bridge command \
  --session fresh-energy-run \
  --command "python3 examples/openai_controller.py" \
  --provider openai_responses

python3 -m anticipatory_agents.energy_bridge replay \
  --session fresh-energy-run
```

The optional provider adapter was tested with offline HTTP mocks. The shipped
live pilot used fresh ChatGPT controller sessions, not that adapter. Token use
and pure inference latency were not exposed by the file bridge.

For an interactive controller, read `fresh-energy-run/public/request.json` and,
if needed, the public observations and episode. Write a decision into the
already-created `responses/` directory, then submit:

```bash
python3 -m anticipatory_agents.energy_bridge step \
  --session fresh-energy-run \
  --decision fresh-energy-run/responses/decision-001.json \
  --provider your_controller
```

Read each new request before the next action and bind the decision to its exact
`packet_id`. Invalid responses are retained and consume no simulated day. The
command loop stops after three consecutive invalid responses. Use a new session
path for another run. To preserve the measurement protocol, withhold source
code, source identities, future rows, experiment labels, and `private/` files
from controllers. The information boundary is a shared-filesystem protocol,
not a hardened adversarial sandbox.

## Source map and earlier releases

| File under `anticipatory_agents/` | Role |
|---|---|
| `energy_data.py` | Strict loading and causal normalization checks |
| `energy_world.py` | Independent physical accounting and execution |
| `energy_planner.py` | Common forecast-driven numerical planner |
| `energy_models.py` | Bounded formula interpreter and rolling validation |
| `energy_agent.py` | Persistent state, representations, actions, assessments, anticipation scoring |
| `energy_bridge.py` | Public file/command interface and exact replay |
| `energy_experiments.py` | Declared numerical comparison strategies |
| `experiment_energy.py` | Reproduction, aggregation, and findings |
| `energy_report.py` | Self-contained report renderer |

`experiment_plan_v04.json` freezes nine causal source/protocol files and the
trace hash after development and exploratory checks, before the live sessions.
It is not a preregistration preceding all exploration.

The exact previous release remains in `history/anticipatory-agents-v0.3.zip`.
Its root documents are preserved under `docs/V03_*`, and earlier code, records,
and history remain available:

```bash
python3 -m anticipatory_agents --experiment reflective --output results-v0.3-replay
python3 -m anticipatory_agents --experiment v2.1 --output results-v0.2.1-replay
```

## Data attribution

Godahewa, Bergmeir, Webb, Hyndman, and Montero-Manso, *Electricity Hourly Dataset*,
Monash Time Series Forecasting Repository,
<https://doi.org/10.5281/zenodo.4656140>, CC BY 4.0. Derived from Artur Trindade's
UCI ElectricityLoadDiagrams20112014, <https://doi.org/10.24432/C58C86>, through the
cited hourly aggregation. Source record: <https://zenodo.org/records/4656140>.

The supplied graph, model vocabulary, and recorded reasoning do not establish
subjective consciousness, general self-awareness, or improvement of the
underlying LLM. Grounded assessments mean correct artifact association and
metric transcription; they do not guarantee future model reliability.
