# What the reflective self contains

The actual agent is the persistent organization of ongoing state, memory,
models, goals and the controller. Its environment model is inside that
organization, while the environment being represented is outside its chosen
boundary. Its self-model represents the agent as holder and user of both models.

## Finite self-reference

`self_graph(registry)` returns a finite JSON graph with the agent, self-model,
environment model, controller, memory, resources and goals. Ownership edges
identify components of this agent. Uses/revises edges represent the controller's
relation to its models. A self-reference points to the same self-model object.
No complete model is recursively copied into itself.

References include owner and version, such as `agent-04/self@2` and
`agent-04/environment@1`. The self version increments when its represented
environment-model reference changes. That maintenance is bookkeeping and must
not be counted as another learned discovery.

Each decision identifies these active references and describes explicit model
fields or evidence influencing its choice. Hypotheses and limitations are
recorded. A `reflect` operation can expand the graph, model history, pending
planning evidence and earlier declared decision dependencies.

## Actual dynamics and learned dynamics

`ReflectiveWorld` produces outcomes independently; it does not import the learned
expression evaluator. The controller receives observations and receipts, not
hidden coefficients or schedules. Its expression is a separate, fallible
prediction of those outcomes.

The actual world includes the agent's operational condition and external
conditions. Placing physical transitions inside the evaluator does not redefine
the agent's conceptual self as only its software models.

The self-model initially estimates unit cost; the environment model estimates
demand and stores an expression coupling them. The expression can also use
recorded work streak and a coupling coefficient. The prototype permits bounded
arithmetic and conditionals, but does not permit arbitrary new sensors or variables.

## Evidence and representations

Receipts receive immutable IDs. Revisions cite those IDs; the runtime rejects
invented references and contradictions with the latest cited direct measurement
of a changed parameter. Earlier differing observations may represent historical
regimes. A diagnostic records a time, not a guarantee of future constancy.

Work alone can leave internal efficiency and external demand underdetermined.
The runtime records that ambiguity; it does not manufacture a unique explanation.
The expression `6.0` can improve a forecast while leaving the factors unresolved.

The model version and prediction preceding each action are preserved before
execution. Later corrections never change those old predictions or their errors.

## Cognitive operations are actions

`revise` requires a proposed change, actual evidence IDs and an explanation. It
consumes a time step and base energy. Other actions cannot smuggle in free model
adoption. Invalid or stale proposals are rejected without advancing the world;
their raw responses remain recorded.

`reflect` also consumes time and energy. Ordinary packets already contain active
models, evidence and recent decisions, so it mainly expands model/dependency
history. None of the six live controllers selected it. This release does not
establish a benefit from a separately charged introspection step.

LLM calls occur at every live decision. Their token cost and pure inference
latency are not exposed by the ChatGPT bridge. Simulation costs are a declared
convention, not measured provider costs.

## Anticipating changes to oneself

A decision can prospectively record:

```json
{
  "when": {"field": "measurement.demand", "min": 2, "max": 2},
  "expected_revision": {"environment_parameters": {"demand": 2}},
  "next_action": "revise",
  "within_decisions": 1
}
```

The interval is inclusive and refers to that action's public receipt. If
activated, its next action and later adopted revision are checked within the
declared deadline. The runtime never executes the forecast automatically and
never rejects an otherwise valid later decision because it contradicts it.

Outcomes are fulfilled, contradicted, inactive, or censored by termination.
An empty expected revision concerns a next decision with no revision; it does
not promise that no revision will occur throughout the whole deadline window.
The pilot fulfilled three revision predictions and two next-action-only
predictions; four branches were inactive.

## Live transport and replay

`packet_id` binds a decision to the exact current request independently of model
version. Original response bytes and requests are retained with hashes, including
rejected attempts. Replay verifies the request, applies the recorded response,
and compares the complete public episode.

The six live sessions had fresh controller contexts. Task instructions restricted
them to their own public packets and response files. This is a protocol boundary,
not a hardened filesystem sandbox. Evaluator data is included in the package for
the human researcher, and is absent from the agent packets.

## What remains to investigate

The graph represents ownership and model use. It does not show that the LLM
learned the organization of its own neural computation. A recorded self-assessment
can be wrong. The belief pair varies an explicit belief while holding the
physical world and measured memory constant; it shows a particular correction
with an operational cost. Repeated interventions and ablations would be needed
to estimate the causal contribution of the reflective representation itself.

The interaction pilot visited work streak zero only. An independent evaluator
check at streak one found predicted extra cost 6 versus actual extra cost 7.
The live trajectory therefore did not recover the full mechanism.

A useful next experiment would make choice of cognitive operation consequential:
which memory to retrieve, which model to challenge, and how much computation to
spend, compared with alternatives having the same evidence and resources.
