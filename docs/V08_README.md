# Anticipatory agents V0.8 — terrain and anticipated contact

This version adds a height field, a vertical movement model, prospective contact
timing, a fixed immediate feedback rule, and explicit correction/replanning to
the existing model–plan–act framework. It is a synthetic computational experiment,
not a human gait or fall simulator.

Open `contact-v0.8-report.html` for the complete standalone report, recorded
controller replay, exact-data figures, a contact-equation explorer, and every
matched continuation. `FINDINGS.md` records the results and their interpretation.

## Model and action boundary

The agent owns a terrain-height estimate and an estimate of its vertical actuator
bias. Its finite self representation also refers to these models, the installed
plan, its memory, the LLM supervisor and the fixed contact-feedback controller.
Physical terrain and actual actuator behavior remain outside those estimates.

For believed relative height `d_hat` and believed actuator bias `b_hat`, a prepared
step issues `u = d_hat - b_hat`. Contact occurs at

    t_contact = 300 + (u + true_bias - true_height_delta) / 0.2   milliseconds.

Every prepared step commits to its expected contact before the physical action.
The two errors can have the same observed residual, or cancel. A local independent
height measurement plus a recorded contact can identify both quantities for that
edge under the pilot's static-terrain assumption.

A diagnostic does not update a model. A model revision does not rewrite an
installed route. An explicit replan compiles revised estimates into new commands.
The common numerical planner receives only owned models and public geometry.

The motion-time cost is a gait base plus `round(0.5 * u**2)`. Both gaits use the
same descending speed; the cautious gait allows a wider contact timing window
and costs more time. These are declared toy constants, not measured biological
parameters. Cost, prediction accuracy, and model accuracy are distinct measures.

## Reproduction

The simulation, bridge, controls, transcript replay, and independent checker use
Python's standard library. From this extracted directory:

```bash
python -m unittest discover -s tests -v
python -m anticipatory_agents.experiment_contact
python scripts/validate_contact_results.py
```

The experiment command verifies the source freeze, reruns the deterministic
controls, replays the four recorded LLM transcripts, and recreates the five
matched continuations at each qualifying checkpoint. **Transcript replay does
not perform fresh LLM inference.** The source archive preserves the original
fresh contexts' actual submissions and receipts under `live-contact/`.

To rebuild the report and figures, install the optional plotting dependencies
listed in `requirements-contact.txt`, then run:

```bash
python scripts/build_contact_report.py
node scripts/check_contact_report.js
```

The JavaScript checker uses a minimal DOM harness. It checks calculations,
replay states and controls, but is not an actual browser/CSS layout test. Saved
scientific figures are separately inspected as images.

### Start a new interactive episode

```bash
python -m anticipatory_agents.contact_bridge start --session /tmp/contact-demo --scenario both
```

Read `/tmp/contact-demo/public/request.json`. Write one decision JSON containing
its current `packet_id`, an `action`, a `rationale`, and the action's documented
arguments. For example, an `advance` action needs `steps` from 1 to 4. Then submit:

```bash
python -m anticipatory_agents.contact_bridge step --session /tmp/contact-demo --decision /tmp/contact-decision.json
```

Read the next public request and choose the next decision. Valid actions are
`advance`, `scan_heights`, `probe_body`, `revise_models`, and `replan`. The full
contract and schema accompany every public request. A caller-provided executable
can also be used with the bridge's `command` mode; see `--help`.

Fresh experimental controllers should receive only opaque public session paths,
not a scenario argument, source code, evaluator files, or another controller's
results. The original pilot used separate fresh contexts and an explicit read
boundary. The shared filesystem was not an adversarial security sandbox.

## Source guide

| File | Role |
|---|---|
| `anticipatory_agents/contact_cases.py` | Four predeclared private physical cases |
| `anticipatory_agents/contact_world.py` | Height measurements, actuator state, contact equation and action costs |
| `anticipatory_agents/contact_planner.py` | Deterministic Dijkstra planning from owned models only |
| `anticipatory_agents/contact_agent.py` | Owned models, self references, immutable plans, expectations and public action API |
| `anticipatory_agents/contact_bridge.py` | File/CLI interface, transcripts, rejection records and exact replay |
| `anticipatory_agents/contact_experiments.py` | Public-evidence ordinary controls and local frozen continuations |
| `anticipatory_agents/experiment_contact.py` | Frozen-input verification, result collection and reproduction |
| `docs/CONTACT_DESIGN.md` | Equations, prospective protocol, research motivation and scope |
| `docs/CONTACT_PRELIVE_AUDIT.md` | Independent design audit as frozen |
| `experiment_plan_v08.json` | Cases, assignments, budgets and pre-outcome source hashes |
| `results-contact/results.json` | All ordinary/reference runs, LLM records and matched continuations |
| `scripts/validate_contact_results.py` | Independent numerical and provenance checks without simulator imports |
| `validation/` | Test, replay, independent numerical, report and packaging evidence |

## What this pilot does and does not test

There is one constructed world, four intervention conditions, and one fresh LLM
context per condition. The ordinary adaptive comparator receives the same public
observations and count budgets. A separately labeled current-truth reference has
privileged information and is not a proven optimum.

Matched continuations hold the physical checkpoint fixed and compare the
remaining prepared actions under current or previous models. They do not
regenerate the later choices of an alternative adaptive controller. Optional
LLM-written residual predictions are reported separately from the mandatory
command-level preparation.

The study does not measure consciousness, a benefit from self-reference, human
walking safety, policy transfer between worlds, pure LLM inference latency or
token cost. It does not show that the LLM discovered the supplied physics or
numerical solver. The immediate feedback controller is fixed; the LLM operates
at subsequent decision boundaries.

## Previous release

The exact V0.7 archive is retained at `history/anticipatory-agents-v0.7.zip`.
Its SHA256 is
`77b029726d0a9cecb63d3d7dc41b0681fc13107a255cafbc33593656d89fd723`.
Prior runtime and test files are retained unchanged, apart from the package's
version declaration. V0.7's overview and findings are under `docs/V07_README.md`
and `docs/V07_FINDINGS.md`; its full reports and transcripts remain in that exact
archive, including the earlier project history.
