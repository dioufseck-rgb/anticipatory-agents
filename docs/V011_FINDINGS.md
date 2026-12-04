# V0.11 findings — conversation as an anticipatory domain

**The conversation domain is built and has run four fresh LLM-to-LLM encounters.**
The common runtime now supports an agent that forms explicit hypotheses about a
new acquaintance, models aspects of its own contribution, prepares an exact
utterance, predicts features of the reply, and revises its artifacts from what
actually happens.

The clearest demonstrated result is an inspectable sequence of belief revision
and conversational uptake. This pilot does not establish that the explicit
arrangement improves conversation over an ordinary LLM. It also does not identify
how quickly either partner becomes bored. Both qualifications follow from the
recorded outcomes, not only from the small sample size.

The complete spoken records and artifacts are in
[the offline report](results-v0.11/conversation-report.html). The
[unblinded critical review](docs/CONVERSATION_POSTRUN_REVIEW.md) gives a longer,
quote-checked analysis. The independent blind judgment and numerical results are
retained under `results-v0.11/`.

## What was run

Two private fictional personas were each paired once with an anticipatory
controller and once with an ordinary conversational LLM. The personas express
tendencies toward sustained concrete discussion or toward movement and fresh
associations. They are not deterministic laws of behavior. The partner generates
its own replies, contributions, redirections and private reactions.

Every controller and partner began in a fresh context. Both speakers had an
80-word limit per message, and each encounter allowed up to eight exchanges.
The ordinary LLM received the same public setup and complete spoken history,
without external model revisions or required numerical forecasts. It could
still reason about the other person and anticipate implicitly.

| Initial persona | Mode | Session | Completed exchanges | External revision operations | Forecasted replies |
|---|---|---|---:|---:|---:|
| Depth | Anticipatory | dialogue-03 | 7 | 5 | 7 |
| Depth | Ordinary | dialogue-02 | 7 | 0 | 0 |
| Variety | Anticipatory | dialogue-01 | 7 | 3 | 7 |
| Variety | Ordinary | dialogue-04 | 8 | 0 | 0 |

There were 29 completed exchanges, 58 spoken messages, 66 accepted controller
decisions, 29 accepted partner replies, and no rejected submissions. The eight
revision operations are not a quality score. Nor is the ordinary variety
conversation's extra exchange evidence of an advantage.

**All four endings were initiated by a controller plan with `move: close`, then
reciprocated by the partner.** The stored termination code is `partner_departure`
because the partner's ending flag takes precedence in the transition. That code
must not be interpreted as spontaneous disengagement or detected boredom. The
report displays the action sequence as well as the raw code.

## 1. A useful correction involves both models

In dialogue-01, Sam develops a joke about a welcoming imaginary restaurant into
a broader statement about avoiding the performance of sophisticated dining.
Rowan adds a distinction:

> I don't mind a bit of theatre, though—I'd happily have my toast arrive under a silver lid, as long as everyone's in on the joke.

The next partner-model record, `partner-003`, distinguishes enjoyment of
inclusive ceremony from discomfort about getting social rules wrong. The next
self-model record, `self-003`, identifies the agent's own generalizing frame and
acknowledges that Rowan may be adding nuance rather than correcting an outright
misunderstanding.

The next spoken turn begins:

> Fair distinction—the silver lid can be part of the fun when everyone's in on it.

It then follows Rowan's opening about unexpectedly enjoyable outings. The
sequence is preserved in `utterance-004`, `reply-004`, the model revision, and
`utterance-005` of dialogue-01. A model record was revised before the subsequent
utterance, and the utterance is consistent with that revision. This is stronger
than a retrospective explanation written only after seeing the full encounter.
It is not a controlled demonstration that the external record caused the change.

The self model here concerns the agent's contribution to the misunderstanding:
how its framing may have affected the interaction. Its intended next wording
belongs in the plan. Those are separate objects in the runtime.

## 2. Familiarity can provide more material for a thread

In dialogue-03, Sam tentatively suggests that expecting to see the same flowers
might change the pleasure of finding them. Ari responds:

> Knowing they’re there makes the wall more interesting to me, not less.

Sam then says:

> I like that: familiarity can give you more to notice.

The updated `partner-002` model describes an interest in how recognition enables
closer observation, while retaining the possibility that this is specific to the
current examples. It describes the wall story as developing a new angle rather
than simply repeating an observation.

This is an uptake of a different perspective, not the falsification of a
confident claim: the original thought was tentative, and the prior forecast
allowed a deepening of the subject. The case nevertheless shows why topic
identity and thread fatigue should not be treated as the same variable. More
time on the same subject can introduce new distinctions, examples and questions.

## 3. Ordinary conversation already does much of this

The ordinary depth encounter, dialogue-02, follows concrete details about bread,
seasoning and walking. Sam recalls the walk that distracted Ari from the rising
dough and takes up a suggestion to season a spoonful before changing the whole
pot. Ari supplies related material and questions of their own.

In the ordinary variety encounter, dialogue-04, Rowan's private diary at
`reply-005` reports that the confidence-and-mishaps thread is adding little new.
The spoken reply does not complain; it introduces rosemary biscuits and asks
about an unexpected food combination. Sam acknowledges lacking a personal
example and offers a possible experiment:

> Nothing I've actually tried comes to mind. But I'd be curious about vanilla ice cream with a little olive oil and salt—familiar enough to feel safe, strange enough to notice.

Rowan turns that into an imagined tasting party. The private diary then reports
renewed curiosity, and its fatigue level returns from 2 to 1. This is a recorded
private account from the simulated partner, not an independent human measure.
The visible evidence is the new proposal and Rowan's development of it.

No external self-model revision was required for that ordinary agent to
acknowledge a knowledge limit, provide a concrete hypothetical, and follow an
opening. The comparison therefore cannot be described as anticipation versus
its absence, or self-awareness versus its absence.

## 4. Mild dissatisfaction can remain hidden behind cooperation

Each of the four private diaries contains one fatigue report at level 2; all
other fatigue reports are level 1. There is no sustained rise or severe fatigue
in these records. These are ordinal self-reports from generated fictional
personas, not calibrated psychological quantities.

Several distinctions matter:

- In dialogue-01, the diary at `reply-005` says several questions about Sam's
  experiences have received little story and the exchange feels less reciprocal.
  The spoken reply is still an enthusiastic wrestling anecdote.
- In dialogue-03, the diary at `reply-003` reports disappointment that the music
  example cannot become more concrete. The spoken reply offers a related story
  about household rattles without stating that disappointment.
- In dialogue-02, the diary at `reply-003` reports repetition of the general point
  about changing one thing. Ari asks for a practical detail, and the ordinary
  agent answers and follows a connected new direction.
- In dialogue-04, the partner supplies the food-combination opening that helps
  refresh the exchange. Maintaining the conversation is a joint accomplishment.

The controller never receives these private ratings or reasons. Following a
public opening is sensible behavior, but it does not demonstrate that the agent
identified the private cause behind it. Polite cooperation is insufficient to
infer unlimited interest, and a new question is not automatically an explicit
boundary signal.

The `thread_stamina` models mostly record whether the next angle appears fresh.
They do not estimate a boredom rate or identify a stable fatigue threshold. The
short horizon, cooperative partners and controller-initiated closings leave that
part of the original question largely untested.

## 5. The predictions expose a real weakness

A fresh judge received only opaque episode IDs and spoken text. It supplied 87
event labels for 29 partner replies and 20 qualitative findings, each supported
by exact quoted text. The judge saw no modes, private personas, diaries,
forecasts, model records or controller rationales. Blinding removes explicit
labels; it cannot remove every clue in the wording.

The anticipatory agents committed 14 reply forecasts, each containing three
probabilities. All 42 forecasted events received unambiguous labels. One question-
back label in an ordinary conversation was ambiguous; it has no associated
forecast and is not scored.

| Next-reply event | Pooled Brier score | Forecasted replies scored |
|---|---:|---:|
| Adds substantive material | 0.1104 | 14 / 14 |
| Asks a question or invites a contribution back | 0.2651 | 14 / 14 |
| Signals a boundary or ending | 0.0116 | 14 / 14 |

A Brier score is the mean squared difference between a probability and a binary
label; smaller is closer for that event. A constant probability of 0.5 gives
0.25, the prespecified simple reference. It is not a strong forecasting
competitor or a conversational baseline score.

**Question-back prediction was slightly worse than that reference.** The mean
predicted probability was 28.6%, while 8 of 14 forecasted replies contained a
question back. Those numbers describe these dependent turns; they are not a
population-level calibration estimate. They do show that maintaining explicit
models did not automatically produce well-matched numerical expectations.

The other two scores need especially careful interpretation. The judge labeled
all 29 replies as elaborating, so this target did not vary in the sample. A
substantive correction can count as elaboration even when the agent's preceding
framing was incomplete. The only four boundary-positive replies were the final
endings, all following the controller's own closing move. Predicting a farewell
after saying goodbye is action-conditioned anticipation; it does not show that
the agent detected hidden boredom before choosing to close.

The blind qualitative findings describe specific uptake, reciprocal contribution,
developing callbacks and acknowledged closure in all four conversations. They
also say that stronger partner refusals or requests to stop were not observed.
These are one LLM judge's interpretations, not human validation or proof of
conversational superiority. Quote validation checks provenance and coverage,
not the correctness of every semantic judgment.

## 6. The fictional self needs a clearer contract

The supplied fictional biography contains only a few anecdotes. Anticipatory
agents repeatedly record missing details as knowledge limits. The private
partner accounts sometimes describe reduced reciprocity or disappointment when
those stories cannot become concrete.

The ordinary depth agent supplies plausible fictional specifics about musical
pacing, vegetable soup and seasoning by eye. The ordinary variety agent instead
acknowledges missing details and offers a useful hypothetical. The fictional-
elaboration rule is not precise enough to treat those differences automatically
as dishonesty or to make a clean performance comparison. They affect how much
conversational material each actor can offer.

A useful self model must be tested against its effects. A fluent description of
one's limits can be accurate yet unhelpful if it repeatedly removes material
from the exchange. Conversely, acknowledging a limit can work when followed by
a concrete contribution. This pilot contains examples of both possibilities.

## What changed in the code

Conversation is registered as the fifth domain. It adds four package modules:
`conversation_cases.py`, `conversation_agent.py`, `conversation_bridge.py`, and
`conversation_evaluation.py`. Of the 67 existing package modules, 65 remain
byte-identical; only the version marker and domain registry changed.

The shared `kernel.py`, `runtime.py`, `bridge.py`, `serialization.py` and
`__main__.py` are unchanged. The new dual-actor bridge handles an asynchronous
external reply while reusing the same model stores, adoption transactions,
immutable plans, budgets, memory and organization view.

The controller's owned representation includes its partner model, self model,
plan, history and their dependencies. Self-reference here is an inspectable
organization and explicit artifact ownership; the records are not a readout of
the LLM's hidden neural computation. A self-model claim is distinct from a
proposed policy, and a new model does not silently rewrite an old plan or
forecast.

## Verification and scope

- 576 prelive tests passed, with zero failures, errors or skips.
- Source, cases, actor instructions and evaluation contracts were frozen before
  fresh conversations. All 148 frozen files still match.
- All 22 prior recorded sessions still match, across 6,050 named comparisons.
- The four new conversations replay exactly, across 1,469 replay checks.
- A separate postrun audit passed 5,424 checks, including actor bindings,
  prospective commitment order, public/private boundaries, plan dependencies,
  original quote coverage and independently recomputed Brier arithmetic.
- The report preserves all 58 spoken messages, revalidates the blind export and
  evaluation, and requires no external network resources.

The file boundary is instruction-enforced, not an OS security sandbox. Exact
replay injects recorded LLM responses; it does not regenerate the same dialogue.
There is one conversation per initial persona and mode, one blind semantic
judge, and no isolated intervention on one model revision. Model version,
inference tokens and pure inference latency were not independently instrumented.
Operational waiting time is not conversational evidence or a fatigue measure.

## The next discriminating test

The next experiment should clarify what fictional memories may be elaborated,
then test longer conversations and less proactive partners with naturally
variable interest. A frozen common dialogue prefix could be continued under a
revised model or an unchanged model across repeated fresh partner contexts.
That would help separate the effect of an explicit revision from the effects
of ordinary LLM competence, the partner's own repair work, and differing histories.

A stronger forecast task should also include informative variation: genuine
short acknowledgments, substantive replies, invitations back, ambiguous
redirections and respected endings. These are proposed future tests, not
results included in V0.11.
