# Anticipatory agents V0.10 — thermal control on the same runtime

V0.10 adds a fourth configured domain: **room temperature with heater inertia**.
The agent owns a model of the room’s heat loss and a model of its heater gain
plus a latent heat-state estimate. It explicitly diagnoses, adopts model changes,
and replaces prepared plans through the V0.9 interfaces.

The shared `kernel.py`, `runtime.py`, `bridge.py`, `serialization.py`, and
`__main__.py` are byte-identical to V0.9. Domain registration and the version marker
are the only changed pre-existing Python modules; five thermal modules are added.
This is an extension of the common framework, with four fresh LLM episodes and
sixteen prespecified ordinary/reference comparisons. It is not an empirical
building model or a demonstration of consciousness or general self-improvement.

## Start here

Python 3.11 or later is supported by the recorded full-suite dependency. The
thermal, navigation and contact runtimes use only the standard library. The
energy domain and complete historical test/replay suite use recorded SciPy:

```bash
python -m pip install -r requirements-runtime.txt
python -m anticipatory_agents profiles
python scripts/freeze_thermal.py --verify
python -m unittest discover -s tests -v
python scripts/run_configurations.py --output /tmp/four-domain-demo
```

The last command runs the **unchanged ordinary controller** on all four clean
profiles. It performs no LLM inference or model revision. Its original script and
output schema still say V0.9; the discovered profile list now includes thermal.
The common bridge and organization schemas also retain V0.9 identities because
their implementation and protocol are unchanged.

Open `reports/thermal-v0.10.html` for the self-contained interactive report, or
read `FINDINGS.md`. The two PNG figures are in `reports/`. Complete public and
private experiment records, raw LLM responses, and exact replay checkpoints are
included so the claims can be checked.

## Four profiles

| Profile | Environment model | Execution model | Numerical planner | Time |
|---|---|---|---|---|
| `energy` | Demand expression | Command delay and observed pipeline | Facility LP with ordered priorities | Hours |
| `navigation` | Occupancy grid | Command rotation | Manhattan A* | Ticks |
| `contact` | Terrain heights | Vertical actuator bias | Duration-weighted Dijkstra | Milliseconds |
| `thermal` | Heat-loss coefficient | Heater gain and anchored retained-heat estimate | Exhaustive finite-horizon control search | Ten-minute intervals |

Configuration selects registered domain components and their parameters. It is
not a general declarative physics language. The `energy` profile selects the
V0.6 facility task; earlier `energy_*` modules remain historical/support code.
The existing three profiles retain their prior dynamics, planner source, public
packets and decisions. See `docs/V09_README.md` for the earlier configuration
options and compatibility details.

```json
{
  "schema_version": 1,
  "domain": "thermal",
  "agent": {
    "id": "thermal-agent",
    "budgets": {
      "diagnostics": 4,
      "model_revisions": 8,
      "plan_installations": 32
    }
  },
  "scenario": {"name": "clean"},
  "initialization": {}
}
```

Thermal scenarios are `clean`, `loss`, `heater`, and `both`. Scenario names and
custom physical cases are private runner configuration, never controller
evidence. A custom case belongs under `initialization.case`; its schema is in
`thermal_cases.py`. If a scenario is explicitly named, it must agree with the
case. Omitted names are inferred by the common runtime. Unknown fields, duplicate
JSON keys, nonfinite values and invalid budgets are rejected.

## Operate a new episode

```bash
python -m anticipatory_agents start --config thermal \
  --session /tmp/my-thermal-episode
python -m anticipatory_agents inspect --session /tmp/my-thermal-episode
```

The controller reads `public/request.json` and `public/organization.json`. Submit
one JSON response with the current packet ID:

```json
{
  "packet_id": "copy the current packet_id",
  "action": "advance",
  "steps": 1,
  "rationale": "Execute the next prepared interval and compare its observation with the prospective forecast."
}
```

```bash
python -m anticipatory_agents step --session /tmp/my-thermal-episode \
  --decision decision.json
python -m anticipatory_agents replay --session /tmp/my-thermal-episode
```

A controller executable can instead receive the public packet on standard input
and return one JSON decision:

```bash
python -m anticipatory_agents command --session /tmp/my-thermal-episode \
  --command "python my_controller.py"
```

The bridge is a research interface with a public/private protocol, one session
writer and checked checkpoints. Its directory layout is not a security sandbox.
Use the retained `live-thermal/` sessions only for inspection/replay; start a new
path for a new controller run.

The same Python lifecycle works for every profile:

```python
from anticipatory_agents.runtime import AgentRuntime

runtime = AgentRuntime.from_config("thermal")
state = runtime.new_state(scenario="both")
request = runtime.packet(state)
state, receipt = runtime.apply_decision(state, {
    "packet_id": request["packet_id"],
    "action": "advance",
    "steps": 1,
    "rationale": "Observe the next prepared transition."
})
organization = runtime.organization(state)
```

## What is new about the thermal domain

For one interval, with power in `{0, 0.5, 1}`:

```text
next_heat = rho * heat + (1 - rho) * gain * power
next_temperature = temperature + loss * (outdoor - temperature) + next_heat
```

Here `heat` is a retained heating contribution in degrees Celsius per interval,
not a calibrated thermodynamic energy state. Known `rho=0.5` creates inertia.
Turning power off does not immediately eliminate the effect of earlier heating.

The world model owns `loss_rate`. The execution model owns `gain_c`,
`heat_state_c`, and `reference_step`. The current heat estimate propagates from
that anchor through public issued commands, using the accepted gain. It does not
silently inspect actual plant heat. A revised gain without a new heat anchor
carries the previous current estimate forward and changes future propagation.

The planner searches up to six future intervals using only these owned models,
observed room temperature, and the public schedule. It first minimizes total
required-band degree-minutes and then electricity cost. Fixed-command prediction
is a separate interface from action selection. No global optimum is claimed.

| Action | Physical and organizational effect |
|---|---|
| `advance` | Execute 1–4 prepared intervals; exhausted plans apply zero power |
| `inspect_heater` | One interval at its scheduled power, plus measurements of heat before/after |
| `test_heater` | One interval forced to full power, plus the same measurements |
| `revise_models` | Explicitly adopt loss/gain and/or a current heat-state anchor; retain the installed plan |
| `replan` | Install a new anticipatory or thermostat plan from the accepted models and current public state |

Each diagnostic uses one count, one interval, and the electricity/temperature
consequences of its command. It does not automatically adopt or replan. Revision
and plan operations consume count budgets but zero simulated time. The same
initial plan consumes one installation for every controller. The thermostat
replaces that plan at clock zero; custom `plan_budget=1` therefore cannot yield
a full reactive-thermostat episode. The default comparison budget is 32.

Before each physical transition, the runtime commits a current-model forecast
for the actual command and, when applicable, the installed plan’s older forecast.
Optional LLM predictions are also committed before execution and scored separately.
The public self-reference includes the model versions, installed plan and its
dependencies, memory, operations and remaining budgets. It is a finite explicit
representation of the agent organization.

## Prespecified experiment and evidence

The four private cases have identical initial public views. Each lasts 24
intervals. At interval 8, either loss increases, heater gain decreases, both change,
or neither changes. The LLM sees the supplied model family and public schedules,
not the private condition, fault time, or changed coefficients. Forecast weather
and diagnostic measurements are exact in this pilot. No real-world traces enter
this new domain.

The ordinary controls are a current-band thermostat, fixed-model predictive
control, and an adaptive predictive rule with a declared 0.02 °C residual trigger.
The latter pays for a full-power measured interval and explicitly infers/adopts
loss, gain and heat state before replanning. A separate current-truth reference
uses privileged free current parameters/heat; it retains count budgets, knows no
future fault, and is not an optimal bound.

`experiments/thermal_freeze.json` locks 140 source/protocol files before any fresh
controller submission. The same public instructions were supplied to four fresh
agent contexts without the development conversation. Model/API identity and
inference cost were not independently instrumented. See
`validation/v010-live-contexts.json` for this provenance and its limitations.

At each replan following a model-version change, local branches compare current
and previous environment/execution models and the retained plan. They share one
physical checkpoint and run at most six intervals without later adaptation.
Another check holds the exact command sequence from the frozen accepted-plan
branch fixed when comparing model forecasts. This sequence can differ from later
factual LLM actions because no later adaptation is allowed in the branch. Gain
and heat-state anchor change together in execution-model
branches. A retained plan may expire into zero power; those intervals are counted.

The independent arithmetic checker imports neither the physical world nor the
planner. It recomputes transitions, diagnostics, prospective one-step forecasts,
commitment hashes, costs and scores from recorded inputs. This verifies the
implementation against the declared equations, not their empirical realism.

## Reproduce saved results

```bash
python scripts/run_thermal_experiment.py baselines
python scripts/run_thermal_experiment.py collect
python -m anticipatory_agents replay --session live-thermal/session-01
python scripts/validate_consolidation.py \
  --output validation/rechecked-historical-equivalence.json
```

`collect` requires the four completed saved sessions and exactly replays their
responses. It performs no fresh LLM inference. Baselines can be written to a new
path with `--output /tmp/thermal-recheck`; pass the same output to `collect`.

To regenerate the figures and interactive report:

```bash
python -m pip install -r requirements-thermal-report.txt
python scripts/build_thermal_report.py
```

To validate and package this V0.10 release, use
`python scripts/build_thermal_release.py`. Earlier version-specific packaging and
freeze scripts are retained for historical inspection. Run older frozen
experiments from the corresponding extracted release under `history/`.

## File map

| File or directory | Purpose |
|---|---|
| `anticipatory_agents/kernel.py`, `runtime.py`, `bridge.py` | Unchanged shared organization and lifecycle |
| `anticipatory_agents/domain_registry.py`, `configs/thermal.json` | Fourth-domain registration and default profile |
| `anticipatory_agents/thermal_cases.py`, `thermal_world.py` | Declared public tasks and private physical process |
| `anticipatory_agents/thermal_planner.py` | Separate forward prediction and finite-horizon control search |
| `anticipatory_agents/thermal_agent.py` | Owned models, latent-state anchor, diagnostics and explicit planning |
| `anticipatory_agents/thermal_experiments.py` | Ordinary controls, privileged reference and local branch checks |
| `docs/THERMAL_DESIGN.md`, `THERMAL_PRELIVE_AUDIT.md` | Frozen design, scope and independent critique |
| `live-thermal/` | Four fresh LLM sessions with raw responses and exact checkpoints |
| `results-v0.10/thermal/` | All comparison results and source data for figures |
| `results-v0.10/configuration-demo/` | Unchanged ordinary controller across four profiles |
| `validation/` | Test, replay, arithmetic, freeze and report evidence |
| `history/` | Exact V0.8 archive with earlier nested releases, plus original V0.9 shared-core files |

See `FINDINGS.md` for the actual outcomes and their interpretation. A single LLM
run per condition does not establish superiority, cross-task learning, conscious
selfhood, or autonomous invention of models and planners.
