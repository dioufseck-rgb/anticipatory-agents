# Anticipatory agents V0.6

## Models, persistent commitments and facility work

This version builds an LLM-controlled facility whose self-representation includes its world model, execution model, installed plan, memory, planner and command adapter. Models are fallible. Revising one does not silently repair a plan, and replanning cannot cancel an accepted command.

A real historical demand series drives a simulated facility with three mandatory jobs, overlapping deadlines, shared capacity, a battery and a hard feeder limit. Separate cases introduce an unannounced demand increase or command-delivery delay. The LLM can investigate, author bounded forecasting formulas, revise its execution belief, make prospective predictions, and explicitly rebuild its schedule.

The pilot includes six fresh LLM contexts on one new source day, fifteen conventional/reference runs, and local plan counterfactuals. Source, scoring, assignments and data were frozen before prospective operation. This is a structured research prototype; it does not isolate the causal value of self-reference or establish consciousness.

## Read the result

- `results-facility/facility-models-report.html`: standalone report with embedded figures, full score tables, selectable situations, all six decision histories and local counterfactuals.
- `results-facility/FINDINGS.md`: textual findings and numeric tables.
- `results-facility/summary.json`, `baselines.json`, `live-pilot.json`: machine-readable results.
- `results-facility/facility-results.png`: deadline comparison.
- `results-facility/facility-trajectories.png`: the first registered LLM replicate in each situation, selected before outcomes.
- `VALIDATION.json` and `validation/`: release gates, test logs and initial-session records.

The score is lexicographic: background energy unserved, work unfinished at its deadline, late-backlog area, final backlog, then energy cost adjusted for final battery inventory. A low bill caused by missed work is not a successful result. Displayed zeros use the declared 1e-6 tolerance; raw values are preserved.

## Reproduce the recorded experiment

From the extracted folder, use Python 3.12 and the pinned dependencies:

```bash
python3 -m pip install -r requirements-facility.txt
python3 -m unittest discover -s tests -v
python3 -m anticipatory_agents.experiment_facility --output reproduced-facility
python3 scripts/plot_facility_results.py --output reproduced-facility
python3 -m anticipatory_agents.facility_report --output reproduced-facility
```

The complete gate includes tests, exact output comparison, recorded replay, source continuity, public projections, initial-state binding and physical accounting:

```bash
python3 scripts/validate_facility_release.py
```

Exact replay uses stored LLM responses; it does not regenerate fresh reasoning. The runtime used Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0. Use pinned versions for byte-level numerical reproducibility. Matplotlib 3.10.8 generates the figures.

## Run a new controller episode

Create a session outside the recorded `live-facility/` directories:

```bash
python3 -m anticipatory_agents.facility_bridge start --session new-facility-session --scenario delay --hours 24 --start-origin 1008
```

Give the controller only its `public/*.json`, response files and public contract. Keep the scenario choice, source, `private/`, complete data, other sessions and evaluator output outside its information boundary. The protocol is an instructional restriction, not a filesystem sandbox. Reusing this now-observed day is a demonstration or reproduction, not a new held-out test.

Read `public/request.json`, write one JSON response and submit it:

```bash
python3 -m anticipatory_agents.facility_bridge step --session new-facility-session --decision new-facility-session/responses/001.json --provider your-controller
```

The packet documents `advance`, `inspect_execution`, `analyze_world`, `revise_models` and `replan`. Each response must bind to the current `packet_id`. The `command` subcommand supports an external command receiving one public request on standard input and returning one JSON decision on standard output. No API credentials are needed to replay the evidence.

Recorded fresh-context controllers chose every response individually; they were not prewritten scripts. Token usage and pure inference latency are unmeasured, generation randomness is uncontrolled, and underlying model version is not independently verified.

## Implementation map

| File | Responsibility |
|---|---|
| `anticipatory_agents/facility_world.py` | Physical dispatch, jobs, immutable deadlines, accepted-command FIFO |
| `anticipatory_agents/facility_planner.py` | Forecast- and execution-model-conditioned lexicographic LP |
| `anticipatory_agents/facility_agent.py` | Owned models, self-reference, beliefs, plans, diagnostics and predictions |
| `anticipatory_agents/facility_bridge.py` | Public/private projection, raw responses, atomic rejection and replay |
| `anticipatory_agents/facility_data.py` | Chronological trace extension and integrity |
| `anticipatory_agents/facility_experiments.py` | Three ordinary controls and two privileged references |
| `anticipatory_agents/experiment_facility.py` | Frozen checks, evidence collection and local branches |
| `docs/V06_METHOD.md` | Full operating and experimental mechanics |
| `docs/V06_PRELIVE_AUDIT.md` | Independent pre-live audit and verified fixes |
| `docs/V06_POSTRUN_AUDIT.md` | Independent recorded-outcome, accounting and attribution audit |
| `validation/v06-presentation-qa.json` | Numeric, structural, JavaScript and scientific-figure QA |
| `experiment_plan_v06.json` | Frozen source, protocol, assignments, data, cases and analysis rules |

The initial model is `mean7` with immediate execution. Only released jobs enter ordinary planning. A diagnostic advances an hour while the installed plan runs. A formula can become invalid on new observations; the computation error remains observable and explicitly correctable. The runtime never replaces the model or plan merely because it has failed.

## Comparisons and interpretation

Ordinary controls use a fixed model with four-hour replanning, that same model with hourly replanning, or a four-residual demand rule with charged receipt inspections. Their planning/revision limits exceed the LLM's, so comparisons are not compute-matched. The current-execution reference knows the present true delay and queue. Hindsight knows future demand and jobs and removes delay; it is an optimistic physical relaxation, not an exact optimum for the delayed system.

Local branches compare the actual replan, retaining the old plan, and replanning with old model identities at the same observed state. The latter keeps current inspection evidence and released jobs. A pending pulse plus FIFO can make the delay declaration redundant for a particular plan. Early cutoff scores include not-yet-due backlog, so earlier service is not automatically a demonstrated final deadline benefit. Branches do not regenerate subsequent LLM choices.

## Data and earlier versions

The source is the first named T1 series of the [Electricity Hourly Dataset](https://zenodo.org/records/4656140). Publisher attribution, CC BY 4.0 details and transformations are in `data/facility/provenance.json`. Published source values are retained; virtual kWh use a scale fitted only on the first 168 observations. Source-calendar timestamps are naive and retain the publisher's one-second offset; they are not asserted to be UTC.

V0.6 appends the immediately following 24 observations, giving 1,032 rows. The earlier 1,008-row CSV prefix is byte-identical. The baseline is historical, not a live feed. Jobs, physical scale, prices, limits, overlays and timing interventions are synthetic.

The exact V0.5 archive is preserved in `history/anticipatory-agents-v0.5.zip`, including earlier releases. Earlier runtime and tests remain intact apart from the package version marker. Earlier documentation is retained under `docs/V05_*`, and prior recorded results remain included.
