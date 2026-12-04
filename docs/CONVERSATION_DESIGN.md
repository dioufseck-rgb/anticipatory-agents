# V0.11: first conversation with another agent

## Purpose

The fifth domain is a conversation between two live LLM agents. A conversational
agent has just met another person in a fictional social setting. It does not
know what that partner finds interesting, whether they prefer depth or variety,
or when a particular thread will become tiresome. It must infer cautiously from
what is actually said while also examining its own contribution to the exchange.

This is a change in the nature of the environment. The partner interprets words,
contributes intentions and topics, and chooses replies. No fixed transition law
turns a topic into engagement; no numeric social actuation gain is introduced.
The partner's private prose persona conditions its behavior but is not a set of
objectively observed psychological parameters.

The aim is a reciprocal, interesting, comfortable conversation. More exchanges
are not a reward. A natural ending or a respected redirection can be appropriate.
The eight-exchange cap is an administrative limit, not proof of disengagement.

## Model ownership

The partner model contains explicit hypotheses about topic affinity, thread
stamina, interaction preferences and current conversational state. Claims carry
confidence, citations to existing public evidence, and alternative explanations.
Interest in a broad subject is kept conceptually distinct from interest in the
current thread or its present angle. A polite short reply is compatible with
several causes; the architecture does not automatically interpret it as boredom.

The self model contains hypotheses about the agent's own knowledge limits,
response tendencies, current state, or effects on the exchange. For example,
repeatedly asking follow-up questions without offering anything may make the
interaction feel like an interview. Such an account is a model of behavior;
choosing to contribute a story on the next turn is a plan. The self-model
statements remain the LLM's hypotheses, not privileged access to its neural
computation or proof that a claimed tendency caused a partner response.

Both models are owned, versioned records. The structural self-reference includes
them along with plans, dependencies, memory, permitted operations and budgets.
The existing runtime's historical role name `execution` binds to the conversational
self-model store. The role name does not impose physical-control semantics.

## A language-authored plan

The LLM authors the exact next utterance, its conversational intent, topic and
move, a conditional continuation, and prospective reply forecasts. The three
forecast events are substantive elaboration, a question back, and an explicit
boundary/change/ending signal. Probabilities and alternative replies are
recorded before the partner sees the utterance. The exact wording matters; a
topic name or intended effect alone is not the action.

`revise_models` adopts partner and/or self hypotheses without changing a prepared
utterance. `replan` installs an immutable utterance artifact. `advance(steps=1)`
sends its literal words and marks the session as awaiting the partner. No further
controller decision is accepted until the external reply arrives. An inert
bootstrap plan is charged equally to both comparison modes; it cannot be spoken.

There is no privileged inspection of the other agent. Asking about preferences,
trying a different angle, or offering a story all happen in the dialogue and
consume a spoken turn. Public word and question-mark counts describe the text;
they do not determine its social meaning or conversational quality.

## Separate environment input

A new two-actor bridge wraps the unchanged common agent runtime and transaction
kernel. The existing synchronous bridge cannot silently acquire another LLM's
reply while preserving its original deterministic interface. The extension makes
that new environmental input port explicit:

1. A controller prepares an utterance and its forecasts.
2. Execution commits the utterance and publishes it to the partner.
3. The independent partner actor authors a response in its own context.
4. A separate environment transaction validates and accepts that response.
5. The public observation makes the reply available for interpretation and repair.

Controller and partner submissions share an ordered journal containing role,
exact request, raw response, acceptance/error, and pre/post state and artifact
hashes. Short file locks prevent simultaneous writes. Invalid or stale responses
preserve state. Replay injects the recorded partner inputs; it does not ask an LLM
to regenerate an identical conversation.

The controller sees natural dialogue and its own modeling artifacts. The partner
sees natural dialogue, its private persona and its own private diary. Neither
sees the other's internal modeling channel. The evaluator can inspect the full
record after operation. This is an instruction-enforced research information
boundary in a shared filesystem, not a hardened security sandbox.

## Prespecified pilot

Four conversations combine two private personas with two conversational modes.
One persona tends to enjoy sustained concrete discussion; the other tends to
enjoy variety, playful associations and fresh angles. Both have particular
interests and boundaries. They are instructed to respond to the actual exchange,
not follow a deterministic boredom countdown or make the controller succeed.

Each conversation has a fresh controller context and a separate fresh partner
context, with at most eight exchanges and at most 80 words per spoken message.
The ordinary mode retains complete spoken history and normal LLM reasoning but
does not maintain required external models or prospective forecasts. It is not
a "no-model" agent: it may model and anticipate implicitly. The anticipatory
mode adds the explicit model/forecast apparatus and can revise when useful;
there is no reward or quota for revisions.

Matching initial persona instructions does not match later environmental states:
different utterances create different conversations. One conversation per
persona/mode cannot establish general superiority or attribute an effect to one
specific self-model update. All source, profiles, instructions and evaluation
contracts are frozen before these live conversations; no cherry-picked reruns
or edits to spoken records are permitted.

## Evaluation

A separate fresh evaluator receives only opaque episode identifiers and spoken
dialogue. It does not receive mode, persona, controller models, rationale,
forecasts, or private ratings. It labels each partner reply for the three
prespecified forecast events, allowing true, false or ambiguous. It also provides
evidence-cited qualitative observations about uptake, reciprocity, response to
signals, repetition and closure. Quotes must match the cited text exactly. This
is one model-based evaluator, not an independent human assessment or a validated
measure of human conversational experience.

Brier scores use only unambiguous event labels and report coverage separately
for each event. The constant 0.5 forecast provides a descriptive reference. The
ordinary dialogue mode has no required explicit forecasts, so missing forecasts
are not treated as failures or scored as zero. No composite engagement reward
is constructed.

The partner privately reports ordinal interest, thread fatigue, felt-heard and
willingness-to-continue values plus a short reason. These are the partner's
simulated subjective accounts. They are neither hidden human ground truth nor
the sole validation standard. Their distributions and trajectories are reported
separately from observable reply events and the blinded qualitative assessment.

The primary evidence is the actual dialogue, the anticipatory agent's changing
hypotheses, its prospective commitments, and what the partner says next. A model
dependency edge proves which records were available to planning; it does not
prove that the model caused a particular wording or outcome.

## Compatibility boundary

The five shared V0.9/V0.10 components remain unchanged. Existing domains retain
their original semantics and recorded trajectories. The simple periodic numerical
controller still runs the four synchronous profiles. Its demonstration runner
explicitly reports conversation as requiring a live partner and language-authored
plan, rather than manufacturing dialogue to claim universal controller reuse.

This pilot tests a working extension and inspectable anticipation in conversation.
It does not establish true psychological inference, conscious selfhood, autonomous
invention of model families, or a causal performance gain from explicit self
modeling. Frozen-prefix conversational branch experiments, repeated trials,
alternative partner models and human evaluation are outside this first version.
