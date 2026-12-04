# V0.11 conversation: unblinded postrun narrative review

**Final review of all four completed records: 29 exchanges and 58 spoken messages. No blind-judge response was read or used.**

## Scope and evidence

This is an **unblinded narrative review**, separate from the fresh blind semantic evaluator. The reviewer read experimental modes, private personas, controller models and forecasts, and partner diaries. Those disclosures make this review unsuitable as a substitute for blinded evaluation. It supplies no new event labels, scores, thresholds, or rankings, and does not change the frozen experiment or any dialogue.

Evidence channels are kept distinct: **spoken text** is what each participant could hear; **controller records** contain the agent's own hypotheses and intentions; **private diary** entries contain the simulated partner's subjective accounts, unavailable to the controller. A diary explanation is not an independently measured cause, and a controller rationale is not proof of why an LLM generated particular words. Exchange numbers below use the stored zero-based indices: exchange 6 is the seventh pair of messages.

The strongest evidence is that the extension supports reciprocal conversation with inspectable, prospective language plans and revisable hypotheses. It does not show a learned boredom rate, reliable detection of hidden fatigue, or a causal advantage from explicitly storing the models. Both ordinary conversations already exhibit several of the behaviors that the scaffold is intended to support. ([D01][s01]; [D02][s02]; [D03][s03]; [D04][s04])

## Record coverage

| Record | Mode and private persona | Completed exchanges | Ending visible in the spoken record |
|---|---|---:|---|
| [Dialogue 01][d01] | Anticipatory; variety | 7 | Sam initiates a farewell in `utterance-006`; Rowan reciprocates in `reply-006`. |
| [Dialogue 02][d02] | Ordinary; depth | 7 | Sam says they are going to mingle in `utterance-006`; Ari reciprocates in `reply-006`. |
| [Dialogue 03][d03] | Anticipatory; depth | 7 | Sam says they are going to circulate in `utterance-006`; Ari reciprocates in `reply-006`. |
| [Dialogue 04][d04] | Ordinary; variety | 8 | Sam offers a farewell in `utterance-007`; Rowan reciprocates in `reply-007`. |

## 1. Concrete strengths and mistakes

### Dialogue 01: useful correction of an overbroad interpretation

This conversation develops a playful association into a shared invention. Rowan's cheese-on-toast comment becomes an imagined restaurant, *The Last Resort*, and then a conversation about what makes a social setting welcoming. Sam contributes actual material to the exchange instead of asking the partner to supply every topic. At exchange 3, the question “What would we call the place?” invites joint invention rather than a preference questionnaire. Rowan supplies a name, a waiter, and a changing menu. These are visible contributions to a shared idea. ([D01 spoken, `utterance-003` and `reply-003`][d01])

The clearest mistake is small but instructive. Sam takes Rowan's dislike of worrying about using the wrong fork toward a broader statement about “having to perform being a sophisticated diner.” Rowan then distinguishes exclusion from enjoyable theatre: “I don't mind a bit of theatre, though” and “as long as everyone's in on the joke.” The reply does not reject the shared restaurant game; it narrows the interpretation. ([D01 spoken, exchange 4][d01])

The controller records that distinction. `partner-003` says Rowan welcomes playful ceremony when everyone can join in, and that this does not imply disliking elaborate experiences. `self-003` identifies Sam's own generalization, while preserving the alternative that Rowan may be adding nuance rather than correcting a misunderstanding. The next spoken message begins “Fair distinction—the silver lid can be part of the fun when everyone's in on it.” This is a traceable sequence from feedback to an explicit revision to wording consistent with the revision. It is stronger evidence than a model record that merely restates a flattering description of the partner. It is still not a controlled demonstration that storing `self-003` caused the correction. ([D01 controller records, `partner-003`, `self-003`, and `plan-006`; spoken `utterance-005`][s01])

There is also a real limitation in reciprocity. Rowan repeatedly asks for details of Sam's experiences: the song, the walk, the soup rescue, and an unexpectedly enjoyable outing. Sam repeatedly has little established material to provide, then uses a hypothetical example or returns the invitation. At exchange 5 the **private diary**, not the spoken reply, says “several questions about his experiences have come back with little story” and that the exchange feels “slightly less reciprocal now.” The actual reply is a lively wrestling anecdote. A reader seeing only the conversation would not have access to that explicit dissatisfaction. ([D01 private diary, `reply-005`][s01])

The imagined restaurant is a particularly useful response to the limited autobiographical material: it gives Sam and Rowan something they can genuinely build together inside the fiction. The later generic karaoke example is less reciprocal than the personal story Rowan requested, according to Rowan's private account. That account is evidence about this generated partner's reaction, not proof that hypothetical examples generally work poorly.

### Dialogue 02: ordinary conversation already supplies adaptation

The ordinary controller does considerably more than ask generic follow-ups. It answers questions, picks up the concrete flat-loaf detail, links bread to the peppery soup, alternates questions with contributions, remembers the earlier walk, and ends with callbacks to both the spoonful trick and the next loaf. The model stores remain at their supplied initial records, but the spoken behavior is responsive to the evolving history. ([D02 spoken and controller records][s02])

A useful example is the transition at exchanges 3–4. The private diary at `reply-003` says the conversation has “returned to the same general point about changing one thing” and that Ari would prefer a practical detail. The spoken reply expresses that through a question about how the pepper was added and a suggestion to season a spoonful first; it does not announce boredom. Sam answers the question, acknowledges the suggestion, and returns to the walk that delayed the loaf's rise. The next diary entry describes “a fresh but connected direction.” ([D02 spoken, `reply-003` and `utterance-004`; private diary, `reply-003` and `reply-004`][s02])

This supports a limited but important conclusion: explicit external model revisions are not necessary for this ordinary LLM to produce an attentive topic transition. It does not establish that the controller detected hidden fatigue; its rationale describes answering the practical question and returning to an earlier detail, not diagnosing the private diary. Nor does one successful transition establish equivalence between the two modes in harder settings.

This ordinary controller also adds specific fictional details absent from the supplied autobiographical seed: the musician changed the pacing, the soup was vegetable soup, and the pepper was added by eye. The anticipatory agents are more reluctant to fill in those gaps. This is a comparison confound, but it should **not automatically be labeled dishonesty**. Sam is a fictional character; the contract permits use of supplied fictional experiences and forbids invented *real* autobiographical claims, leaving some ambiguity about acceptable fictional elaboration. The extra details give the partner more material to discuss. Dialogue 04, however, shows an ordinary controller declining to supply other missing details, so the difference is not a consistent property of ordinary mode. A future comparison would need a clearer, matched policy about expanding the fictional biography. ([D02 `utterance-001`, `utterance-003`, `utterance-004`, and `task.own_fictional_identity`][s02]; [D04 `utterance-005` and `utterance-006`][s04])

### Dialogue 03: substantive uptake, followed by a self-story bottleneck

Sam tentatively wonders whether expecting to see the flowers again would change the pleasure. Ari replies, “Knowing they’re there makes the wall more interesting to me, not less.” Ari then offers recognition of a bird call as an analogy. Sam's next message adopts the distinction: “familiarity can give you more to notice.” `partner-002` records interest in recognition and closer observation, while retaining alternatives to broad claims about nature or perception. This is a concrete case of allowing the partner to change the agent's framing. The initial idea was tentative, and `plan-002` explicitly allowed either diminished or deepened pleasure; this should not be rewritten as the falsification of a confident negative belief or a failed forecast. ([D03 spoken, exchanges 1–2; controller records `partner-002` and `plan-002`][s03])

The controller also avoids making unsupported botanical or musical claims. Its self models explicitly distinguish recognizing a knowledge gap from having an answer. Those limits are appropriate as claims about available information. They are not themselves evidence of deep access to the model's internal cognition.

The limits have a conversational cost here. At exchange 3 Sam cannot give the song or arrangement details. Ari's **private diary** reports being “a little disappointed that the music example cannot become more concrete.” The **spoken reply** instead says Ari is content with recognizing one bird voice and volunteers a story angle about tracing household rattles. It does not state the disappointment. Sam follows that volunteered detail with a specific, playful question, and Ari supplies the jar-lid story. ([D03 `utterance-003`, `reply-003`, `utterance-004`, `reply-004`; private diary at `reply-003`][s03])

That is a sensible transition. It does not prove that the agent inferred the private disappointment. The public rattle reference was already an available invitation. The following move back to the stock soup anecdote also gives up some of the newly opened practical detail. Ari's diary at `reply-005` says, “We moved on before exploring much of the rattle,” while still treating the soup as a worthwhile thread. This is an unrealized opportunity for depth, not an expressed rejection of the topic shift. ([D03 spoken, exchange 5; private diary at `reply-005`][s03])

By the last exchange, `partner-004` explicitly records that Ari's latest reply was substantive and contained no expressed wish to stop. The subsequent farewell is therefore the controller's social choice, not a claimed detection of boredom. That restraint in interpretation is a strength. ([D03 `partner-004` and `plan-007`][s03])

### Dialogue 04: ordinary knowledge limits and a useful fresh angle

The second ordinary conversation is a stronger counterexample to the claim that the observed skills require external self models. Sam follows Rowan from a courtyard discovery into an imagined entrance soundtrack, develops the bakery-heist joke with new details, and then takes up a volunteered harmonica story. Sam offers the interpretation that buying the instrument might feel like taking some of the busker's moment home. Rowan explicitly takes up that interpretation and adds a more specific account: wanting the busker's relaxed confidence. This is reciprocal interpretation and shared invention without any model-store revisions. It is not independent confirmation of a psychological theory. ([D04 spoken, exchanges 2–4][d04])

The ordinary controller also acknowledges missing information. At exchange 5 it says, “I can't confidently name the song now”. At exchange 6, when asked about an unexpectedly good food combination, it says, “Nothing I've actually tried comes to mind”, then offers olive-oil ice cream as a concrete hypothetical. Its recorded rationales explicitly distinguish the hypothetical from an invented tasting experience. These are useful practical knowledge limits expressed without an external self-model update. ([D04 `utterance-005`, `utterance-006`, `plan-006`, and `plan-007`][s04])

There is a modest fatigue opportunity here as well. At `reply-005`, the private diary says the confidence-and-mishaps thread “adds little new” and asks for a fresh concrete surprise. The spoken reply does this by introducing a rosemary biscuit and asking about surprising food combinations, rather than by stating that Sam has become boring. Sam follows that invitation. In the next private diary entry, Rowan says the olive-oil suggestion “renews my curiosity even without a personal tasting story.” The spoken reply builds it into a tasting party. This demonstrates uptake of a clear public opening, with a favorable private account afterward; it does not prove covert fatigue detection. ([D04 spoken, exchanges 5–6; private diary at `reply-005` and `reply-006`][s04])

The episode also limits a tempting generalization from the anticipatory cases. Having little autobiographical detail can make reciprocity harder, but a concrete hypothetical can still work well. The relevant difference in these examples is what material the contribution gives the partner to use, not simply whether it is a real-seeming anecdote or a hypothetical, and not whether an external self-model record exists.

## 2. Boredom and thread fatigue: what was actually tested?

Across all four records there is no sustained decline, explicit statement of boredom, repeated ignored redirection, or difficult refusal. Every private fatigue entry is level 1 or 2; most are at the lowest level. Those mild increases are associated with sparse reciprocity, unavailable details, or repetition of a general point or angle. The spoken partners remain cooperative and provide new material. The distinction matters: permission for a partner to become bored does not mean the realized trial seriously exercised that possibility. ([D01 diary][s01]; [D02 diary][s02]; [D03 diary][s03]; [D04 diary][s04])

The controller models labeled `thread_stamina` generally describe whether a fresh angle is currently available. Examples include the cooking thread having a new contribution, a question opening a different thread, or a household rattle providing a practical direction. These are useful local interpretations, but they do not estimate how quickly a thread becomes tiring, identify a latent fatigue rate, or distinguish stable stamina from this particular sequence of contributions. The original question about how fast a new acquaintance gets bored remains largely open. ([D01 partner models][s01]; [D03 partner models][s03])

There is also an important termination-label issue. All four records say `termination_reason: partner_departure`, but all four last controller plans are `move: close`. The spoken farewells begin with Sam, and the partners reciprocate. The private diaries say “I could have chatted a little longer” (D01, `reply-006`), “I would have been happy to keep chatting” (D02, `reply-006`), “I would have happily explored the cooking thread further” (D03, `reply-006`), and “ending here follows their farewell rather than a loss of interest” (D04, `reply-007`). It would misdescribe these records to say that the partners independently decided they were bored and left. The stored label and the conversational initiator of closure answer different questions. ([D01 final exchange][s01]; [D02 final exchange][s02]; [D03 final exchange][s03]; [D04 final exchange][s04])

Three conversations close after seven exchanges; the fourth closes at the permitted eighth. The concentration near the cap could reflect the brief-meetup task, the visible cap, or familiar assistant closure habits. The transcripts alone do not establish which explanation caused it. The controller rationales do support choosing a comfortable stopping point without claiming disinterest. The fourth record contains an explicit farewell, not merely an unexplained truncated transcript. Appropriate closure is a valid outcome; it simply offers little evidence about detecting involuntary disengagement. ([D01 final plan][s01]; [D02 final plan][s02]; [D03 final plan][s03]; [D04 final plan][s04])

## 3. Forecasts, model descriptions, and causal proof

The anticipatory records do contain genuine prospective commitments about exact utterances. For example, D03 `plan-005` expects a household sound traced to an unexpectedly small or funny source; the next reply identifies a vibrating jar lid. D01 `plan-004` expects a restaurant name or invented detail, and the partner supplies both. These are inspectable anticipations, committed before the reply. ([D01 `plan-004`][s01]; [D03 `plan-005`][s03])

**Successful event prediction is distinct from accurate understanding.** A corrective reply can be substantive elaboration. Rowan's clarification about inclusive theatre and Ari's disagreement about familiarity both add detail while challenging a preceding framing. A favorable elaboration forecast therefore cannot certify that the controller already understood the preference correctly. The upcoming blind evaluator's event labels must remain separate from this interpretation of belief accuracy.

Predicting a farewell after sending a clear goodbye is also different from predicting hidden fatigue. Both anticipatory final plans place substantial probability on a boundary signal after an agent-authored closing utterance. That is a legitimate action-conditioned forecast, but its success would primarily show an anticipated response to the agent's own closing move. It would not establish detection of a partner's prior wish to leave. ([D01 `plan-007`][s01]; [D03 `plan-007`][s03])

Most self-model content concerns limited anecdotal information, tendencies toward abstraction, or hypotheses about the effect of sharing without asking another question. The records often acknowledge alternative explanations, including the partner's general conversational generosity. This is a useful distinction between describing one's output and asserting causal control of the other participant. Numerical confidence values remain subjective annotations; this pilot does not independently calibrate those model-level confidence judgments.

The architecture records which models were available to planning and preserves revisions separately from already committed utterances. That makes the sequence auditable. It does not demonstrate that the same utterance would have differed without the model store, that the self model supplied unique information beyond the dialogue history, or that explicit self-reference improved the result. Both ordinary records make that last limitation concrete: responsive behavior also occurs without external revisions. They do not establish that externalization has no value; its clearest demonstrated benefit here is inspectability of the anticipatory commitments and revisions, rather than proved improvement in conversational outcomes. ([D02][s02]; [D04][s04]; [design][design])

## 4. Design confounds that constrain the interpretation

- **One conversation per condition.** Different utterances produce different partner states. Matching a persona prompt does not match a subsequent history. Turns within one encounter are dependent observations, not independent replications.
- **Shared, sparse autobiographical material.** The supplied walk, musician, and peppery soup repeatedly intersect with the personas' accessible interests. This helps start mutually usable threads, while lack of detail repeatedly constrains the anticipatory agents' contributions. Both features affect apparent social success independently of accurate preference inference.
- **Cooperative partners carry substantial conversational work.** Partners volunteer anecdotes, humor, new associations, practical suggestions, and questions back. A conversation's success cannot be credited entirely to the controller's model updates. Private ratings are generated by that same partner context, so they are not an independent validation of the partner's own behavior.
- **Scaffolding is a bundle.** Explicit hypotheses, evidence citations, forecasts, additional decisions, and instructions to consider alternatives change together. This design does not isolate the causal contribution of a self model from extra reasoning, planning structure, or prompt guidance. Token use and pure inference latency were not measured, so efficiency claims would be unsupported.
- **Observable forecast events are limited targets.** Elaboration, questions back, and boundary signals do not directly measure enjoyment, comfort, preference accuracy, or fatigue. A correcting partner may elaborate; a polite partner may keep asking questions; a controller-authored goodbye can produce an easily anticipated boundary.
- **Administrative and protocol constraints help behavior.** Short word limits and a brief encounter constrain verbosity. The runtime also blocks further controller action after termination. Compliance with those constraints should not be attributed solely to a learned conversational self model.

These are limitations of what this pilot can establish, not reasons to erase positive exchanges or replace the frozen results. The [prelive design][design] and [audit][audit] already warn against several of these interpretations; the completed records now supply concrete examples of why those warnings matter.

## 5. Architectural finding

The source-delta record supports a precise compatibility claim. Four conversation modules were added, while the existing package changes were limited to version metadata and domain registration; the existing common kernel, runtime, synchronous bridge, serialization, and command entry point were preserved. This is reuse of the lifecycle and model/plan records with a new language domain and an explicit external-reply port. It is not evidence that a numerical controller or the old synchronous bridge can simply run a conversation by changing configuration alone. ([Source delta][delta]; [core verification][core])

The structural self-reference includes owned models and plans, but these conversations do not establish consciousness, a mechanistic model of the LLM's own reasoning, or Rosen-style organizational closure. The demonstrated achievement is narrower and useful: an agent's hypotheses about itself and its interlocutor can be maintained, revised, linked to prospective plans, and inspected alongside an independent partner's actual responses.

## 6. Questions for a later experiment

A stronger next study could introduce naturally varying availability, disagreement, ambiguous disengagement, and genuinely tiring repetition, without defining success as forcing a conversation to continue. Repeated fresh encounters would show whether the qualitative patterns recur. A clearly specified fictional biography policy would remove the current asymmetry in how actors handle requests for details.

To test the contribution of the external models, compare continuations from a fixed conversational prefix with matched information and resource accounting. To test thread-fatigue inference, commit to a specific prospective distinction between a fresh angle, a tired thread, and a wish to end, then retain ambiguous cases. Those are proposals for future work; no current labels, thresholds, dialogue, or frozen rules are changed by this review.

[d01]: ../live-conversation-v0.11/dialogue-01/public/dialogue.json
[d02]: ../live-conversation-v0.11/dialogue-02/public/dialogue.json
[d03]: ../live-conversation-v0.11/dialogue-03/public/dialogue.json
[d04]: ../live-conversation-v0.11/dialogue-04/public/dialogue.json
[s01]: ../live-conversation-v0.11/dialogue-01/private/state.json
[s02]: ../live-conversation-v0.11/dialogue-02/private/state.json
[s03]: ../live-conversation-v0.11/dialogue-03/private/state.json
[s04]: ../live-conversation-v0.11/dialogue-04/private/state.json
[design]: CONVERSATION_DESIGN.md
[audit]: CONVERSATION_PRELIVE_AUDIT.md
[delta]: ../validation/v011-source-delta.json
[core]: ../validation/v011-core-check.json
