# Anticipatory agents V0.11 — conversation with another agent

This release adds a fifth domain to the common modeling and planning runtime:
a first conversation with an unfamiliar, independently responding LLM partner.
The partner's interests, preferred depth, current reactions and willingness to
continue are initially unknown. Questions, stories, jokes, acknowledgments and
changes of subject both affect the encounter and provide evidence about it.

The environment is another language agent. There is no scripted reply bank,
numeric boredom threshold, or deterministic conversational simulator. The
partner can contribute, ask back, redirect, disagree and leave. An interesting,
reciprocal and considerate encounter is the objective; reaching the maximum
turn count is not a reward.

## Start with the recorded experiment

- `results-v0.11/conversation-report.html`: self-contained report with full
  transcripts, forecasts, model records, blind assessments and separately
  labeled private partner accounts.
- `FINDINGS.md`: the observed outcomes and their limits.
- `results-v0.11/conversation-pilot.json`: validated machine-readable results.
- `live-conversation-v0.11/`: all four actual sessions, including exact raw
  submissions, any rejections, role packets and replay checkpoints.
- `VALIDATION.json`: release validation summary.
- `experiments/conversation_freeze.json`: source and protocol identity recorded
  before fresh dialogue began.

The pilot pairs two private fictional personas with two controller modes, once
per combination. One persona tends to appreciate sustained concrete discussion;
the other tends to appreciate movement and fresh associations. These are initial
dispositions, not fixed response laws. Every controller and every partner starts
in a fresh context. A separate fresh judge sees only opaque IDs and spoken text.
Both speakers have an 80-word utterance limit, and each encounter has an
eight-exchange recording cap. Natural partner departure, an explicit controller
closing move and the cap are distinct termination causes.

## What the agent owns

| Component | Conversation meaning |
|---|---|
| Partner model | Tentative hypotheses about interests, thread stamina, interaction preferences and current state, with evidence and alternatives. |
| Self model | Hypotheses about knowledge limits, response tendencies and effects on the interaction, with evidence and alternatives. |
| Plan | One exact utterance, its intent and conversational move, a conditional continuation, and the model IDs used to prepare it. |
| Anticipation | Probabilities that the next reply elaborates, asks back or signals a boundary, plus an expected and an alternative reply. |
| Observation | What the separate partner actually says and an observable departure, if any. |
| Memory and organization | The agent's dialogue, owned artifacts, revisions and dependency relationships, including its models of itself and the partner. |

"I keep asking questions without contributing" is a possible self-model claim.
"Ask one question next" is a plan. Adopting a new belief does not silently rewrite
an already prepared utterance or forecast. Recorded evidence establishes
provenance, not the psychological truth of a claim.

Self-reference here is operational: the controller receives a representation of
its current organization and owns the models and plans shown there. This is not
a demonstration of consciousness, a full account of its neural computation, or
unrestricted ability to redesign the framework.

## Two modes

**Anticipatory** mode externalizes partner and self hypotheses, prepares exact
utterances and commits forecasts before the partner replies. It revises beliefs
when warranted; there is no required number of revisions.

**Ordinary** mode receives the same public setup and complete spoken history. It
uses normal LLM reasoning to choose each utterance, without external model
revision or required numerical forecasts. An ordinary LLM can anticipate
implicitly. The comparison concerns an explicit modeling arrangement and changes
several prompt and operation components together.

The agent never receives the private persona or partner diary. The partner never
receives the controller's mode, models, forecasts, plans or rationale. The shared
filesystem is governed by role instructions, not an operating-system sandbox.

## The common code base

The five shared modules `kernel.py`, `runtime.py`, `bridge.py`, `serialization.py`
and `__main__.py` are byte-identical to V0.10. Energy, navigation, contact and
thermal behavior remain available through their configurations. Their recorded
trajectories still replay unchanged.

Conversation adds its own domain adapter and a dual-actor bridge. A reply now
arrives asynchronously from another agent, instead of being calculated by a
physical transition function. The adapter reuses the common `AgentRuntime`,
model stores, adoption operations, budgets, immutable plans, memory and
organization views. The common `execution` model role binds to the conversation's
self-model store; it does not imply a physical actuator.

1. Optionally adopt revised hypotheses from public evidence.
2. `replan` installs an exact utterance and its forecast.
3. `advance` sends that utterance and commits the expectation.
4. All controller actions wait while a reply is pending.
5. The separate partner submits its reply through its own actor-bound request.
6. The controller observes the spoken reply and decides again.

Each submission is journaled with its role, exact response bytes, request hash,
acceptance status and state identities. Invalid inputs cannot mutate the state.
Replaying the journal injects recorded replies. It does not regenerate an LLM's
stochastic conversation.

## Run the checks

Use Python 3.12 in a POSIX environment and the pinned runtime dependencies. The
conversation bridge uses POSIX file locking; the recorded validation ran on Linux.

```bash
python -m pip install -r requirements-runtime.txt
python -m unittest discover -s tests -v
python scripts/freeze_conversation.py --verify
python scripts/replay_history.py
python scripts/run_conversation_pilot.py collect
python scripts/run_conversation_pilot.py judge --response results-v0.11/blind-judge/judgment.json
python scripts/build_conversation_report.py --png
```

The frozen prelive run passed 576 tests. Historical validation matched 22 recorded
sessions across 6,050 named comparisons. The original physical bridge's comparison
count is derived from its unchanged replay code; its output does not expose a
counter.

`run_configurations.py --output results-v0.11/configuration-demo` runs the same
ordinary deterministic controller in the four synchronous physical domains. It
explicitly reports conversation as requiring two external language actors; it
does not manufacture a fifth conversational demonstration.

## Start a new encounter

Fresh inference requires two independently operated LLM contexts. This repository
provides the protocol and complete actor instructions, not a bundled model or
API credential. Use a new session path and preserve its prompts and provider
identity.

```bash
python -m anticipatory_agents.conversation_bridge start \
  --session /tmp/new-conversation --scenario depth --mode anticipatory
mkdir -p /tmp/new-conversation/responses/controller /tmp/new-conversation/responses/partner
cp docs/CONVERSATION_CONTROLLER_INSTRUCTIONS.txt /tmp/new-conversation/public/actor-instructions.txt
cp docs/CONVERSATION_PARTNER_INSTRUCTIONS.txt /tmp/new-conversation/partner/actor-instructions.txt
```

Give the controller only `public/request.json`,
`docs/CONVERSATION_CONTROLLER_INSTRUCTIONS.txt` and its own response directory.
Give the partner only `partner/request.json`,
`docs/CONVERSATION_PARTNER_INSTRUCTIONS.txt` and its own response directory.
Copy the instructions into the role folders if using their exact path conventions.
They explain the separate `controller`, `partner` and bounded `wait` commands.
Neither actor should read the private cases, previous outcomes or the other's
records during the encounter.

```bash
python -m anticipatory_agents.conversation_bridge controller \
  --session /tmp/new-conversation --response /tmp/new-conversation/responses/controller/response-001.json
python -m anticipatory_agents.conversation_bridge partner \
  --session /tmp/new-conversation --response /tmp/new-conversation/responses/partner/response-001.json
python -m anticipatory_agents.conversation_bridge replay \
  --session /tmp/new-conversation
```

`run_conversation_pilot.py start` prepares or verifies the four **prespecified**
release sessions. It refuses to reset them or overwrite a different assignment.
It is not a command for silently rerunning an unfavorable outcome.

## Evaluation boundaries

The judge labels each partner reply for elaboration, a question back and a
boundary signal, using true, false or ambiguous. Each label and qualitative
assessment cites exact spoken text. Validation checks coverage, schema and quote
provenance; it does not certify the judge's interpretation.

Committed probabilities receive Brier scores against unambiguous labels,
separately for each event. Coverage and ambiguity remain visible. The constant-0.5
score of 0.25 is only a simple reference. Ordinary mode's missing external
forecasts are not failures. Turn counts, word counts and question marks remain
descriptive; there is no single conversation-quality reward.

The partner privately reports ordinal interest, fatigue, felt-heard and
willingness levels plus a reason. These are generated accounts of a fictional
persona's reaction. They are shown separately, never as measurements of real
human boredom or independent ground truth.

Four conversations with one judge cannot establish conversational superiority,
human validity or a causal benefit from one model revision. Matching initial
personas does not match the future states of diverging conversations. Token usage
and pure inference latency are not instrumented. See
`docs/CONVERSATION_PRELIVE_AUDIT.md` for the prospective interpretation rules.

## Retained releases

`history/anticipatory-agents-v0.10.zip` is the exact prior release, including its
nested V0.8 history. `scripts/replay_history.py` reads that nested reference in a
temporary directory for the old equivalence checks. Older whole-release freeze
commands should be run from their extracted release; their source inventory
intentionally differs from V0.11. Previous top-level documents are preserved
under `docs/V010_*`.
