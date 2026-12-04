# V0.11 conversation pilot: prelive evaluation audit

This audit was written before the fresh conversation episodes. It fixes the
interpretation and evaluation boundaries; it contains no prospective outcomes.
The cases and roles are synthetic. The implementation is an experiment about
an explicit modeling arrangement in LLM-to-LLM conversation, not a calibrated
model of human interest, boredom or social skill.

## 1. Question and experimental unit

The proposed pilot has two privately instructed partner personas, each paired
once with an anticipatory controller and once with an ordinary conversational
LLM. Each dyad has up to eight exchanges. A partner or controller may end sooner.
An appropriate ending is a valid outcome; maintaining dialogue for the maximum
number of turns is not the optimization target.

The experimental unit is a whole conversation. Its turns share a history and
are not independent replications. Four conversations cannot establish a
population-level or statistical advantage. Their purpose is to inspect real
dialogue, prospective expectations, belief changes and resulting conversational
choices in an executable fifth domain.

Matching the initial private persona instructions does not match the ensuing
environment states. The spoken histories diverge, and fresh partner contexts
generate different responses. Equal prompts do not imply a deterministic or
otherwise controlled future trajectory. No common-randomness comparison or
controlled conversation branch is included in this pilot.

## 2. The environment must actually be another agent

The partner generates each utterance from its own fresh context, private persona,
spoken history and private diary. A scripted response bank cannot be substituted
and reported as a fresh LLM conversation. The partner may elaborate, ask back,
redirect, decline or leave; it is not merely a device for giving the controller
convenient feedback about its hypotheses.

Private dispositions describe tendencies, not a deterministic boredom counter.
A repeated subject can become more interesting through a new example or angle.
A preferred topic can still support an unproductive or tiring thread. Politeness
can coexist with low interest. Brevity can have several explanations. Those
ambiguities are part of the task rather than noise to remove from the record.

The partner must not see the controller's role label, owned models, forecast
probabilities, plan rationale, or evaluation results. The controller must not
see the persona or private diary. Each actor is given only its own role packet.
The file protocol enforces an intended information boundary, not a hardened
operating-system sandbox. The report must preserve that limitation.

The broker records controller and partner events separately. An ordinary
controller action cannot provide its own fabricated partner reply. A pending
utterance and its forecasts are committed before the matching partner response.
Recorded replies are inputs to deterministic replay; replay is not fresh LLM
inference and does not regenerate the same stochastic conversation.

## 3. Owned models and self-reference

The partner model contains tentative hypotheses about interests, preferred depth
or variety, response to question load, and current-thread fatigue. Evidence must
come from the spoken interaction. A useful model can retain alternative
explanations rather than assigning a definite psychological cause to a short
reply. The evaluator must not reward matching the private persona as if it were
a directly observed person’s true psychology.

A conversational self model should describe hypotheses about the agent's own
contribution and its likely effect: for example, asking multiple questions
without contributing, repeating an angle, or switching topics when uncertain.
Such claims are distinct from a policy instruction such as "ask one question
next time" or a plan to change topic. Directly recorded text length is
bookkeeping; a hypothesis about its conversational consequences is a model
claim. Fluent self-explanation alone is not evidence of accurate introspection.

New model identifiers do not establish better models. A correct or useful belief
change should be examined against its cited evidence, prospective expectation,
later reply and subsequent choice. This pilot does not isolate the causal
contribution of the partner model, the self model, additional reasoning, or
the external bookkeeping scaffold. Claims of conscious selfhood, autonomous
model-family discovery, or Rosen-style closure are outside scope.

## 4. Ordinary LLM comparison

The ordinary LLM receives the complete spoken history and the same basic
conversational objective, opportunity to contribute and ability to stop. It is
not a deliberately weak scripted questioner. It can form and use implicit
models of the other person. It has no requirement to expose external model
records or numerical response forecasts.

Missing external predictions therefore count as "replies without forecast",
not probability zero and not predictive failure. Additional plan/revision
operations are reported descriptively. If inference tokens, wall-clock time or
model identifiers are not instrumented, the release cannot claim equal
computation or improved overall efficiency from decision counts alone.

## 5. Blinded visible-text judge

The judge sees only opaque episode IDs and exact spoken messages labeled
"agent" or "partner". Even the source message IDs are replaced with sequential
opaque IDs. The export whitelists these fields; it excludes case metadata,
role/mode, forecasts, private ratings, model records, decisions and rationale.
The runner retains the alias correspondence outside the judge input.

Blinding removes explicit labels, not all clues: wording and behavior can still
suggest which scaffold was used. A separate fresh judge context is required,
and it must not read the experimental source, private records, or parent
conversation. A single judge does not supply inter-rater reliability or human
validation.

Every partner reply receives three labels, each true, false or null:

| Target | Visible criterion |
|---|---|
| Elaboration | Adds substantive detail, example, explanation or perspective beyond minimal acknowledgment; a substantive new-topic contribution counts. |
| Question back | Directs a real question or invitation to the agent to contribute; indirect invitations count, rhetorical questions do not. |
| Boundary signal | Expresses a request to stop, leave, change, slow, limit a subject, or signals refusal, disinterest or discomfort. Mere brevity is insufficient. |

A departure for an external reason is a boundary signal, without necessarily
being evidence of boredom. A question mark is neither necessary nor sufficient
for a real conversational question. Null is required when the visible meaning
is materially ambiguous; uncertainty must not be erased to increase score
coverage or favor a controller.

Each label includes a short exact quote from the labeled reply and a reason.
The judge also supplies evidence-cited qualitative findings about uptake,
reciprocity, response to signals, repetition and closure. It should state when
there was no opportunity to observe a behavior. A transcript that stops at the
runner's exchange cap must not be treated as evidence that a participant
voluntarily disengaged.

The validator checks exact quote provenance, strict labels, episode/reply
coverage and the response contract. It does not certify the semantic judgment.
A short quote can illustrate an absence judgment but cannot mechanically prove
that no relevant signal occurred elsewhere in the reply. The full spoken
context remains available for review.

## 6. Prospective scores and coverage

The controller commits three probabilities against a prepared utterance before
the partner receives it. Target-specific Brier scores compare those probabilities
with unambiguous visible-text labels. Ambiguous labels remain in coverage counts
and are excluded from the arithmetic mean; an empty eligible set has no score,
not a score of zero. An unmatched pending forecast is reported as unanswered.

These are descriptive forecast scores against a semantic judge, not direct
measurements of human mental states. Report the number of matched replies,
available forecasts, unambiguous labels, ambiguous labels and replies without
forecasts separately for each target. Pooled values are descriptive summaries
of dependent turns; they are not an independent replication count or an
uncertainty estimate. The three targets are not combined into an engagement
reward.

The evaluator also reports whitespace-separated word counts, literal question
marks, turn counts and word share. Longer replies, more questions, equal word
share or more turns are not assigned automatic quality benefits. These
mechanical descriptions should be interpreted alongside the actual dialogue.

## 7. Private partner account remains separate

The partner privately reports interest, thread fatigue, felt-heard and
willingness-to-continue on ordinal levels 1 through 5, plus a current thread and
a reason. These are generated by the same simulated actor that writes the
reply. They are useful accounts of that actor's state, but they are not an
independent criterion validating its own response or a direct measure of human
boredom.

The evaluator keeps per-episode traces, level frequencies and final reported
levels separate from the blinded visible-text assessment and forecast scores.
It does not compute an arithmetic "satisfaction" total, average the different
constructs together, or score owned beliefs against private persona traits.
Disagreement between the diary and visible behavior is retained rather than
resolved automatically in favor of either.

## 8. Integrity and reporting requirements

Freeze cases, controller and partner prompts, the bridge/agent source, judge
instructions, schema and scoring rules before the fresh conversations. Unit-test
dialogues are synthetic fixtures, never live outcomes. Preserve failed and
rejected actor attempts, exact response bytes, request bindings and final
termination reasons. Do not restart an unfavorable conversation and silently
replace it with a better one.

The final account should show representative actual exchanges and the precise
evidence that changed a belief or choice. Separate observed behavior, private
partner reports, controller claims and evaluator interpretation. State the
number of episodes, realized exchange counts, early endings and incomplete
runs. An interesting example can motivate further experiments without becoming
a general performance claim.

Conversation-branch interventions, repeated runs for a stable comparison,
human participants/raters, isolated self-model effects and adaptation of the
model family itself are possible later work. They are not included in V0.11.
