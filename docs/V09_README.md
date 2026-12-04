# Anticipatory agents V0.9 — one runtime, three configurations

Energy/facility, navigation, and terrain/contact now run through one configured
runtime and a shared agent kernel. The kernel owns decision transactions,
model and evidence bookkeeping, explicit adoption, plan installation, budgets,
memory, and finite self-reference. Domain modules supply dynamics, model
payloads, diagnostic semantics, and numerical planners.

This release consolidates the existing experiments. It does not introduce a new
LLM model, new physical world, or new claim of learning across tasks.

## Start here

Use Python 3.11 or later. Navigation and contact use the standard library. For
energy and the complete test/replay suite, install the recorded solver version:

```bash
python -m pip install -r requirements-runtime.txt
python -m anticipatory_agents profiles
python scripts/run_configurations.py
```

The last command runs the same ordinary controller in all three clean profiles.
It writes public episodes, decisions, organization descriptions, and a summary
to `results-v0.9/`. The controller alternates execution with periodic replanning.
It performs no LLM inference, diagnosis, or model revision.

## Three profiles

| Profile | Environment model | Execution model | Planner | Time |
|---|---|---|---|---|
| `configs/energy.json` | Demand expression | Command delay and observed pipeline | Facility LP with ordered priorities | Hours |
| `configs/navigation.json` | Occupancy grid | Command rotation | Manhattan A* | Ticks |
| `configs/contact.json` | Terrain heights | Vertical actuator bias | Duration-weighted Dijkstra | Milliseconds |

The `energy` profile selects the V0.6 facility task. The earlier V0.4 `energy_*`
modules remain historical/support code.

Configuration has three editable sections: `agent` (identity and count budgets),
`scenario` (private condition and optional navigation layout), and
`initialization` (domain-specific initial inputs). `domain` selects registered
model, dynamics, planning, and diagnostic components. This is component
selection with parameters, not a general declarative physics language.

```json
{
  "schema_version": 1,
  "domain": "contact",
  "agent": {
    "id": "contact-agent",
    "budgets": {
      "diagnostics": 4,
      "model_revisions": 8,
      "plan_installations": 6
    }
  },
  "scenario": {"name": "clean"},
  "initialization": {}
}
```

Supported conditions are `clean/demand/delay` for energy,
`clean/closure/rotation/both` for navigation, and `clean/terrain/body/both` for
contact. Navigation layouts are `A` and `B`. Custom navigation/contact cases
belong under `initialization.case` and use their existing case schemas. A case
and an explicitly named scenario/layout must agree. If the name is omitted,
the case supplies it. Energy accepts `hours`, `start_origin`, and optional `rows`;
without rows it loads the bundled historical demand trace.

Scenario and initialization records are private runner inputs, never controller
evidence. Unknown fields, duplicate keys, invalid budgets, and nonfinite JSON
are rejected. Defaults preserve historical budgets. Energy diagnostic budgets
are 0–3, navigation 0–4, and contact 0–100; revision budgets are 0–100 and plan
budgets 1–100. Every initial plan consumes one installation.

## One Python interface

```python
from anticipatory_agents.runtime import AgentRuntime

runtime = AgentRuntime.from_config("contact")  # or a JSON path or config dict
state = runtime.new_state(scenario="both")
request = runtime.packet(state)
state, receipt = runtime.apply_decision(state, {
    "packet_id": request["packet_id"],
    "action": "advance",
    "steps": 1,
    "rationale": "Execute the next prepared contact and inspect the result."
})
organization = runtime.organization(state)
```

Energy `advance` takes `hours`; navigation/contact take `steps`. The common
organization descriptor lists action fields, active model IDs, owned model
history, installed-plan dependencies, clocks, and budgets. The demo controller
reads this information without branching on the domain name.

Original public packet shapes and hashes remain intact for compatibility. The
common organization descriptor is an additional public view. Its operation
effects are declared architectural information, not learned predictions of the
modeling process or evidence of consciousness.

## One controller bridge

```bash
python -m anticipatory_agents start --config contact --session /tmp/contact-v09
python -m anticipatory_agents start --config navigation --session /tmp/navigation-v09
python -m anticipatory_agents start --config energy --session /tmp/energy-v09
```

Use a new session directory for each episode. `--config` also accepts an edited
JSON file. `--scenario both` selects a private intervention where supported.

Read `public/request.json`, write one decision matching its current packet ID,
then submit it:

```bash
python -m anticipatory_agents step --session /tmp/contact-v09 --decision decision.json
python -m anticipatory_agents inspect --session /tmp/contact-v09
python -m anticipatory_agents replay --session /tmp/contact-v09
```

An executable controller can consume a public packet from stdin and return a
JSON decision on stdout:

```bash
python -m anticipatory_agents command --session /tmp/contact-v09 --command "python my_controller.py"
```

That executable may call an LLM; credentials and a provider are not bundled.
Only the public packet is supplied to the process. Public files also include
episode, observations, organization, and last result. Configuration, simulator
state, and evaluator output stay under `private/`. This is an experimental
access boundary, not a hardened filesystem sandbox. The bridge supports one
writer per session and detects inconsistent recorded checkpoints.

Legacy domain bridge entry points remain available. New sessions use the shared
V0.9 bridge with strict JSON, atomic file replacement, raw-response transcripts,
and complete-state/configuration replay checks.

## Common invariants

Each domain's `apply_decision()` calls `kernel.run_decision()`. The transaction
validates the request, creates a detached state, prepares prospective records,
dispatches the action, finalizes the event, and commits the counter on success.
Common helpers manage models, evidence, plans, budgets, memory, and self-reference.

- Diagnostics acquire evidence without automatically adopting a belief.
- Model adoption preserves installed commands.
- Replanning preserves accepted facility pulses.
- Planners use owned models and permitted observations, not hidden truth.
- Prospective records exist before physical execution.
- Invalid decisions leave the original simulation state unchanged.

The grid planners retain their original deterministic implementations and source
identities; the facility retains its separate LP solver. Their agent lifecycle
and plan management are shared.

## Verification

```bash
python -m unittest discover -s tests -v
python scripts/validate_consolidation.py
```

The independent equivalence validator loads the original V0.8 archive separately
and finds historical sessions through its nested archives. The recorded check
covers **18 sessions: six energy, eight navigation, four contact; 376 accepted
decisions, one rejection, and 4,650 exact comparisons**. Original packet IDs,
complete successor states, results, and final artifacts match. No packet IDs are
rebound and no numerical tolerances are applied. No fresh LLM inference occurs.

Final evidence is in `validation/v09-equivalence.json`,
`validation/v09-tests.json`, and `VALIDATION.json`. The original archive is
bundled under `history/` with SHA256:

```text
30ccd2232b70dc601aca20ad79f50283bc52f15fc63725cf2c642ed6f69834bc
```

For older frozen experiment runners, extract and run their archived release.
Their source freezes intentionally describe older code. Earlier reports retain
their original version labels; `FINDINGS.md` describes this consolidation.

## Source guide

| File | Responsibility |
|---|---|
| `anticipatory_agents/kernel.py` | Shared transactions, model/evidence/plan stores, budgets, memory |
| `anticipatory_agents/runtime.py` | Configuration and common lifecycle/organization interface |
| `anticipatory_agents/domain_registry.py` | Registered domain components |
| `anticipatory_agents/bridge.py` | Shared CLI, sessions, controller process, replay |
| `anticipatory_agents/serialization.py` | Strict JSON and atomic writes |
| `configs/*.json` | Three named profiles |
| `facility_agent.py`, `navigation_agent.py`, `contact_agent.py` | Domain operations using the common kernel |
| `scripts/validate_consolidation.py` | Independent exact comparison with V0.8 |
| `examples/periodic_controller.py` | One ordinary controller across all profiles |
| `docs/CONSOLIDATION.md` | Architecture, boundaries, extension contract |

V0.9 establishes shared implementation of the model–plan–act organization.
New model families, predictions of the agent's own modeling operations,
cross-world learning, and organizational closure remain separate extensions.
