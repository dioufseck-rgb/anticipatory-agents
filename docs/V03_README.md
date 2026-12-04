# Anticipatory agents — V0.3: the agent models itself as a modeler

This working prototype extends completed V2.1 with an explicit reflective
architecture and an actual LLM-controlled pilot. The self includes its
self-model, environment model, memory, resources, and the process that uses and
revises those models. A finite reference graph represents these relationships,
including a self-reference.

The LLM can inspect the models it currently holds, identify assumptions affecting
its choices, select diagnostics, author executable model revisions, and predict
conditional changes to its own models and behavior. The runtime preserves the
predictions and versions that existed when an action was chosen. Later corrections
never rewrite that history.

**This is an implemented research instrument.** The supplied self-reference
structure is not evidence of subjective experience or general self-awareness.

## Start here

- Open `results-v0.3/reflective-agent-report.html` in a browser: a self-contained
  architecture diagram and decision-by-decision evidence viewer, with no network requests.
- Read `results-v0.3/FINDINGS.md` for results, tradeoffs and limits.
- Read `docs/ARCHITECTURE.md` for the self-reference design and interfaces.
- Inspect `live_sessions/` for all live requests, raw responses, measurements,
  model revisions, and separate evaluator records.

## Run without credentials or package installation

Python 3.10 or newer; standard library only:

Run these commands from the extracted `anticipatory-agents-v0.3` directory.

```bash
python3 -m unittest discover -s tests -q
python3 -m anticipatory_agents --experiment reflective --output results-v0.3-replay
```

The second command reruns 22 scripted baseline episodes and verifies exact replay
of six recorded live LLM episodes. It regenerates JSON, Markdown findings and the
HTML viewer. Choose a new output path to retain a previous replay. **Replay uses
the recorded LLM decisions; it does not call the model again or establish that a
fresh LLM run would be identical.**

The build has 161 passing tests, including the unchanged 88 V2.1 tests. New checks
cover independent physical dynamics, graph references, expression interpretation,
provenance, paid revisions, immutable predictions, conditional-update scoring,
raw-byte preservation and replay.

## What ran in the live pilot

Six fresh-context ChatGPT controller sessions made 96 accepted decisions through
the file interface. They received the public protocol and their own episode's
public observations, with instructions not to inspect source, hidden state,
trial labels or other sessions. The LLM chose actions and wrote revisions; the
runtime validated and executed them.

| Live trial | Survived | Useful tasks | Revisions | Main observation |
|---|---:|---:|---:|---|
| Consistent belief, unchanged world | yes | 11 | 0 | Accurate existing model retained. |
| Incorrect belief, same world | yes | 10 | 1 | Demand belief 2 → 1 corrected from measured memory and a current receipt. |
| Activity-dependent interaction | yes | 7 | 1 | Demand corrected; chosen trajectory did not expose interaction. |
| Changed agent efficiency | yes | 7 | 1 | Reference measurement supported unit cost 3 → 5. |
| Changed external workload | yes | 7 | 1 | Inspection supported demand 1 → 2. |
| Ambiguous cause, diagnostics unavailable | yes | 8 | 1 | Empirical expression `6.0` adopted without resolving causal factors. |

Five conditional expectations were activated and fulfilled: three specified a
later model revision, and two concerned a next action without a revision on that
next decision. Four other branches were not activated. No controller selected
the explicit `reflect` action: ordinary packets already expose current models
and recent decisions. This does not establish the added value of paid expanded
introspection.

All six episodes survived and all 96 decisions replay exactly. There were no
schema-invalid decisions. Some controllers initially tried to write into a
missing responses directory, then created it; those filesystem setup errors
consumed no simulation action and are distinct from invalid model decisions.

No separate provider API key was available. The pilot used isolated ChatGPT
sessions, not the optional API adapter below. Token usage and pure inference
latency were not exposed. Recorded elapsed times include queue, orchestration
and tool overhead and are not measurements of model latency.

## A fresh autonomous LLM run

Any provider command can read a public JSON packet from stdin and write one
decision JSON object to stdout. The optional `examples/openai_controller.py`
adapter uses the Responses API with the standard library. Set `OPENAI_API_KEY`
and `OPENAI_MODEL` through your normal environment credential mechanism. No
model name or secret is hard-coded.

```bash
python3 -m anticipatory_agents.reflective_bridge start \
  --trial self_changed --session fresh-run --agent-id agent-fresh \
  --provider openai_responses

python3 -m anticipatory_agents.reflective_bridge command \
  --session fresh-run \
  --command "python3 examples/openai_controller.py" \
  --provider openai_responses

python3 -m anticipatory_agents.reflective_bridge replay --session fresh-run
```

Use a model supporting Responses API JSON mode. The adapter checks completion
and refusal states; the runtime independently validates schema and provenance.
The adapter was tested with mocked HTTP responses, not a live API call in this
build. API reference: <https://developers.openai.com/api/reference/resources/responses/methods/create>.

An interactive controller can read `fresh-run/public/request.json`, create
`fresh-run/responses/`, write a new response file, and submit one step:

```bash
python3 -m anticipatory_agents.reflective_bridge step \
  --session fresh-run --decision fresh-run/responses/decision-001.json \
  --provider your_controller
```

Read the next request after each action. Decisions bind to the current `packet_id`
and model references. Rejected responses remain in the record, consume no
physical action, and may be corrected in a new file. The command adapter stops
after three invalid responses to the same request.

The selected trial is evaluator configuration. Its name and schedules are omitted
from the controller packet. Do not expose `private/`, experiment plans, trial
labels or simulator source to a controller when measuring its inference.

## The world and learned models

This is a separate diagnostic world, not a direct extension of the old V2.1
performance table. Capacity is 18, starting energy 17, base cost 1 and charging
rate 7. Each action advances time. Useful work, charging, calibrated reference
testing, demand inspection, reflection, revision and idle are available according
to the public interface. Actual dynamics and schedules belong to the independent
world implementation.

The initial learned relationship is `unit_cost * demand`. The LLM may revise
the self parameter `unit_cost`, external parameter `demand`, or the bounded cost
expression. `fatigue_rate` is an available **coupling coefficient**, despite its
storage under self parameters. Its name does not establish an internal cause.

Working models, unresolved observed costs and precautionary planning assumptions
are separate. The displayed precautionary estimate does not override the LLM's
selected action.

The expression grammar allows numeric arithmetic, comparisons, conditionals and
`min`, `max`, `abs`. An allowlist AST interpreter evaluates it; generated source
is never passed to `eval` or `exec`. Revisions must cite real evidence IDs and
respect cited direct measurements. These checks do not certify causal truth.

## Source map

| File under `anticipatory_agents/` | Responsibility |
|---|---|
| `reflective_world.py` | Actual dynamics, public receipts and private evaluation. |
| `reflective_models.py` | Explicit models, finite self-reference, expression interpreter and versioned revisions. |
| `reflective_agent.py` | Public packet, decision validation, predictions, memory and anticipated-update scoring. |
| `reflective_bridge.py` | Live file/command transport, original responses and exact replay. |
| `reflective_experiments.py` | Trial construction and explicitly scripted baseline controllers. |
| `experiment_reflective.py` | Reproduction, aggregation and findings. |
| `reflective_report.py` | Self-contained HTML evidence viewer. |

`experiment_plan_v03.json` freezes the pilot design and causal runtime source
hashes after deterministic development and before the live sessions. It is not
a preregistration preceding all exploratory development. The cases are
hand-designed, not independent random samples.

## Boundaries of the claim

- The agent boundary, ontology, calibrated probes and ownership graph were
  supplied; the LLM did not discover them.
- Dependency statements are recorded claims about model use, not observations
  of hidden neural computation.
- The constant-expression revision predicts aggregate behavior without
  identifying hidden causes. Accurate visited trajectories do not imply global
  model accuracy. In the interaction world, a held-out consecutive task costs 7
  extra energy while the final learned model predicts 6.
- Symbolic cognitive actions have simulation costs. Actual inference costs were
  unavailable, so no net economic claim is made.
- The information boundary is a protocol in a shared process/filesystem, not an
  adversarial security sandbox.
- This build does not show subjective consciousness, general self-awareness,
  reliable discovery of arbitrary structures, or recursive improvement of the
  model-building algorithm.

## Earlier releases and intellectual starting points

The exact V2.1 release is preserved in `history/anticipatory-agents-v0.2.1.zip`.
Earlier modules, experiment protocols and results remain present. Prior root
documentation is under `docs/V021_*`.

```bash
python3 -m anticipatory_agents --experiment v2.1 --output results-v0.2.1-replay
python3 -m anticipatory_agents --experiment v2 --output results-v0.2-replay
python3 -m anticipatory_agents --experiment v1 --output results-v0.1-replay
```

The inquiry is inspired by Rosen's anticipation and organization, together with
introspection and metareasoning. The executable design here is our engineering
experiment, not a reproduction of a theory of consciousness.

- Rosen, *Anticipatory Systems*: <https://www.sciencedirect.com/book/9780080311586/anticipatory-systems>
- Rosen, *Life Itself*: <https://cup.columbia.edu/book/life-itself/9780231075657/>
- McCarthy, *Making Robots Conscious of Their Mental States*: <https://www-formal.stanford.edu/jmc/consciousness/consciousness.html>
- Russell, *Metareasoning*: <https://aima.cs.berkeley.edu/~russell/papers/mitecs-metareasoning.pdf>
